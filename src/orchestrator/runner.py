import math
import json
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from src.cleaning.engine import clean, features
from src.llm_interpreter.summary import summarize
from src.profiling.metadata import (
    DEFAULT_CONFIG,
    load_config,
    read_table,
    table_metadata,
)
from src.profiling.profile import describe, normalized_frame, render_charts
from src.validation.engine import FORMATS, validate


FILES = (
    "metadata_report.json",
    "profiling_report.json",
    "cleaning_log.json",
    "cleaned_data.csv",
    "validation_report.json",
    "summary.json",
    "features.csv",
    "profiling.png",
)
DEFAULTS = {
    "cleaning": {
        "imputation": "median",
        "deduplicate": True,
        "fill_categories": True,
        "similarity": 0.95,
    },
    "validation": {
        "high_missing": 0.3,
        "iqr_factor": 1.5,
        "min_model_rows": 10,
        "contamination": 0.05,
        "rules": {},
    },
    "llm": {"enabled": False, "model": "llama3.2"},
}


def settings_for(path, method=None):
    config = load_config(path)
    for section, defaults in DEFAULTS.items():
        values = config.get(section, {})
        if not isinstance(values, dict) or set(values) - set(defaults):
            raise ValueError(f"Pengaturan {section} tidak dikenal.")
        config[section] = {**defaults, **values}
    cleaning, validation, llm = (config[key] for key in DEFAULTS)
    if method is not None:
        cleaning["imputation"] = method
    if cleaning["imputation"] not in (
        "median",
        "mean",
        "most_frequent",
        "knn",
        "iterative",
    ):
        raise ValueError("Metode imputasi tidak dikenal.")
    for flag in (cleaning["deduplicate"], cleaning["fill_categories"], llm["enabled"]):
        if type(flag) is not bool:
            raise ValueError("Opsi aktif harus berupa boolean.")
    if not isinstance(llm["model"], str) or not llm["model"].strip():
        raise ValueError("Nama model diperlukan.")
    for value, lower, upper in (
        (cleaning["similarity"], 0, 1),
        (validation["high_missing"], 0, 1),
        (validation["contamination"], 0, 0.5),
        (validation["iqr_factor"], 0, 100),
    ):
        if type(value) not in (int, float) or not lower < value <= upper:
            raise ValueError("Ambang konfigurasi di luar rentang.")
    if (
        type(validation["min_model_rows"]) is not int
        or validation["min_model_rows"] < 3
    ):
        raise ValueError("min_model_rows minimal 3.")
    rules = validation["rules"]
    if not isinstance(rules, dict):
        raise ValueError("rules harus berupa mapping nama kolom.")
    for name, rule in rules.items():
        if (
            not isinstance(name, str)
            or not isinstance(rule, dict)
            or set(rule) - {"required", "format", "range", "allowed"}
        ):
            raise ValueError("Aturan kolom tidak dikenal.")
        if "format" in rule and rule["format"] not in (*FORMATS, "id"):
            raise ValueError("Format aturan tidak dikenal.")
        if "required" in rule and type(rule["required"]) is not bool:
            raise ValueError("required harus berupa boolean.")
        if "allowed" in rule and (
            not isinstance(rule["allowed"], list)
            or not all(isinstance(item, str) for item in rule["allowed"])
        ):
            raise ValueError("allowed harus berupa daftar string.")
        if "range" in rule:
            bounds = rule["range"]
            if (
                not isinstance(bounds, list)
                or len(bounds) != 2
                or not all(type(v) in (int, float) and math.isfinite(v) for v in bounds)
                or bounds[0] > bounds[1]
            ):
                raise ValueError("range harus berupa dua angka terurut.")
    return config


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2),
        encoding="utf-8",
    )


@contextmanager
def output_lock(directory):
    lock = directory / ".pipeline-running"
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise ValueError(
            "Folder output sedang digunakan. Pilih folder lain."
        ) from error
    try:
        yield
    finally:
        lock.rmdir()


def publish(stage, directory):
    backup = stage / "previous"
    backup.mkdir()
    replaced = []
    try:
        for name in FILES:
            target = directory / name
            if target.is_dir() or target.is_symlink():
                raise ValueError(f"Tujuan laporan harus file biasa: {name}")
            if target.exists():
                target.replace(backup / name)
            (stage / name).replace(target)
            replaced.append(target)
    except BaseException:
        for target in replaced:
            target.unlink()
        for path in backup.iterdir():
            path.replace(directory / path.name)
        raise


def run_pipeline(
    source,
    output,
    config_path=DEFAULT_CONFIG,
    delimiter=",",
    method=None,
    llm=False,
    baseline=None,
):
    source, output = Path(source), Path(output)
    protected = {source.resolve(), Path(config_path).resolve()}
    if baseline:
        protected.add(Path(baseline).resolve())
    if any((output / name).resolve() in protected for name in FILES):
        raise ValueError("Lokasi hasil bertabrakan dengan file masukan.")
    config = settings_for(config_path, method)
    reference = None
    if baseline:
        reference = json.loads(Path(baseline).read_text(encoding="utf-8"))
        if (
            not isinstance(reference, dict)
            or not isinstance(reference.get("columns"), list)
            or not all(
                isinstance(column, dict)
                and isinstance(column.get("name"), str)
                and "type" in column
                and isinstance(column.get("statistics") or {}, dict)
                for column in reference["columns"]
            )
        ):
            raise ValueError("Baseline harus berupa profiling_report.json.")
    names, rows = read_table(source, delimiter)
    metadata = table_metadata(names, rows, config)
    frame = normalized_frame(names, rows, config)
    profile = describe(frame, metadata, config["validation"])
    cleaned, log = clean(frame, profile, config)
    log["trimmed_cells"] = sum(value != value.strip() for row in rows for value in row)
    validation = validate(cleaned, profile, config, reference)
    summary = summarize(
        profile,
        log,
        validation,
        config["llm"]["model"] if llm or config["llm"]["enabled"] else None,
    )
    output.mkdir(parents=True, exist_ok=True)
    with output_lock(output), TemporaryDirectory(dir=output) as temp:
        stage = Path(temp)
        for name, contents in (
            ("metadata_report", metadata),
            ("profiling_report", profile),
            ("cleaning_log", log),
            ("validation_report", validation),
            ("summary", summary),
        ):
            write_json(stage / (name + ".json"), contents)
        cleaned.to_csv(stage / "cleaned_data.csv", index=False)
        transformed = features(cleaned, profile)
        transformed.index = range(1, len(cleaned) + 1)
        transformed.to_csv(stage / "features.csv", index_label="record")
        render_charts(frame, profile, stage / "profiling.png")
        publish(stage, output)
    return {
        "profile": profile,
        "cleaning": log,
        "validation": validation,
        "summary": summary,
    }

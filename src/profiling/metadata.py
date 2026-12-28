import csv
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml


NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
PADDED = re.compile(r"0\d+")
EMAIL = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")
CODE = re.compile(r"[A-Za-z]+[-_]?\d+")
UUID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "pipeline_config.yaml"


def load_config(path=DEFAULT_CONFIG):
    with Path(path).open(encoding="utf-8-sig") as stream:
        settings = yaml.safe_load(stream)
    keys = {"category_ratio", "semantic_ratio", "missing_tokens", "date_formats"}
    sections = {"cleaning", "validation", "llm"}
    if not isinstance(settings, dict) or not keys.issubset(settings) or set(settings) - keys - sections:
        raise ValueError("Periksa empat parameter wajib dalam konfigurasi.")
    for key in ("category_ratio", "semantic_ratio"):
        value = settings[key]
        if type(value) not in (int, float) or not 0 < value <= 1:
            raise ValueError(f"{key} harus lebih dari 0 dan maksimal 1.")
    for key in ("missing_tokens", "date_formats"):
        values = settings[key]
        if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
            raise ValueError(f"{key} harus berupa daftar string.")
    for pattern in settings["date_formats"]:
        try:
            reference = datetime(2024, 12, 22)
            datetime.strptime(reference.strftime(pattern), pattern)
        except (ValueError, IndexError) as error:
            raise ValueError(f"Format tanggal tidak valid: {pattern}") from error
    return settings


def value_type(value, date_formats):
    if PADDED.fullmatch(value):
        return "string"
    if NUMBER.fullmatch(value):
        return "numeric"
    for pattern in date_formats:
        try:
            datetime.strptime(value, pattern)
            return "date"
        except ValueError:
            continue
    return "string"


def semantic_pattern(value):
    if EMAIL.fullmatch(value):
        return "email"
    if PADDED.fullmatch(value) or CODE.fullmatch(value) or UUID.fullmatch(value):
        return "id"
    words = value.split()
    if 2 <= len(words) <= 4 and all(
        part.isalpha() and part[0].isupper()
        for word in words
        for part in re.split("[-'’]", word)
    ):
        return "name"
    return None


def infer_column(values, settings):
    missing_tokens = {item.strip().casefold() for item in settings["missing_tokens"]}
    present = []
    missing = 0
    for raw in values:
        value = raw.strip()
        if not value or value.casefold() in missing_tokens:
            missing += 1
        else:
            present.append(value)
    types = Counter(value_type(value, settings["date_formats"]) for value in present)
    semantic = None
    if not types:
        kind = "empty"
    elif len(types) > 1:
        kind = "mixed"
    elif "string" not in types:
        kind = next(iter(types))
    else:
        ratio = len(set(present)) / len(present)
        kind = "categorical" if ratio <= settings["category_ratio"] else "text"
        matches = Counter(semantic_pattern(value) for value in present)
        label, count = matches.most_common(1)[0]
        if count / len(present) >= settings["semantic_ratio"] and list(matches.values()).count(count) == 1:
            semantic = label
    return {"type": kind, "semantic": semantic, "missing": missing, "type_counts": dict(types)}


def read_table(path, delimiter=","):
    if len(delimiter) != 1 or delimiter in '\r\n"\0':
        raise ValueError("Delimiter harus satu karakter pemisah CSV.")
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=delimiter, strict=True)
        names = [name.strip() for name in next(reader, [])]
        if not names or not all(names) or len(set(names)) != len(names):
            raise ValueError("CSV memerlukan header unik dengan nama kolom terisi.")
        rows = []
        for row in reader:
            if not row:
                continue
            if len(row) != len(names):
                raise ValueError(f"Jumlah sel tidak sesuai header pada baris {reader.line_num}.")
            rows.append(row)
    return names, rows


def table_metadata(names, rows, settings):
    return {
        "row_count": len(rows),
        "columns": [
            {"name": name, **infer_column((row[index] for row in rows), settings)}
            for index, name in enumerate(names)
        ],
    }


def extract_metadata(path, settings, delimiter=","):
    names, rows = read_table(path, delimiter)
    return table_metadata(names, rows, settings)

import json
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from src.workflow.charts import plot_eda
from src.workflow.data import typed_frame
from src.workflow.features import FeaturePipeline
from src.workflow.filtering import filter_rows
from src.workflow.methods import CHARTS, MODELS
from src.workflow.modeling import cluster, splits, supervised
from src.workflow.parameters import validate_params


def plan(frame, info, recipe):
    if (
        not isinstance(recipe, dict)
        or type(recipe.get("version")) is not int
        or recipe["version"] != 1
    ):
        raise ValueError("Versi resep workflow tidak didukung.")
    allowed = {
        "version",
        "roles",
        "features",
        "filters",
        "deduplicate",
        "complete_rows",
        "preprocessing",
        "column_options",
        "reduction",
        "charts",
        "task",
        "target",
        "model",
        "evaluation",
        "parameters",
        "comparisons",
        "k",
    }
    if set(recipe) - allowed:
        raise ValueError("Resep berisi tahap yang tidak dikenal.")
    data, roles = typed_frame(frame, info, recipe.get("roles", {}))
    data = filter_rows(data, roles, recipe.get("filters", []))
    features = recipe.get("features")
    if (
        not isinstance(features, list)
        or not features
        or not all(isinstance(name, str) and name in roles for name in features)
        or len(set(features)) != len(features)
    ):
        raise ValueError("Pilih sedikitnya satu fitur unik yang ada pada dataset.")
    task = recipe.get("task", "none")
    target = recipe.get("target")
    options = recipe.get("preprocessing", {})
    if not isinstance(options, dict):
        raise TypeError("Pengaturan preprocessing tidak valid.")
    feature_roles = {name: roles[name] for name in features}
    pipeline = FeaturePipeline(feature_roles, recipe)
    if task not in ("none", *MODELS):
        raise ValueError("Jenis pemodelan tidak dikenal.")
    if task != "none" and recipe.get("model") not in MODELS[task]:
        raise ValueError("Pilih model yang sesuai dengan tugas.")
    alternatives = recipe.get("comparisons", [])
    if (
        not isinstance(alternatives, list)
        or len(alternatives) > 3
        or not all(
            isinstance(key, str) and key in MODELS.get(task, {}) for key in alternatives
        )
        or len(set(alternatives)) != len(alternatives)
        or recipe.get("model") in alternatives
    ):
        raise ValueError(
            "Pilih maksimal tiga model pembanding berbeda untuk tugas yang sama."
        )
    supervised_task = task in ("regression", "classification")
    if supervised_task:
        if target not in roles or target in features:
            raise ValueError("Pilih target terpisah dari fitur.")
        if task == "regression" and roles[target] != "numeric":
            raise ValueError("Target regresi harus numerik.")
        if task == "classification" and roles[target] != "categorical":
            raise ValueError(
                "Target klasifikasi harus kategorikal. Koreksi tipe untuk label berkode angka."
            )
    elif target is not None:
        raise ValueError("Tugas ini tidak memakai target.")
    for flag in ("deduplicate", "complete_rows"):
        if type(recipe.get(flag, False)) is not bool:
            raise ValueError("Pengaturan baris tidak valid.")
    selected = features + ([target] if supervised_task else [])
    rows = data[selected].copy()
    if recipe.get("deduplicate"):
        rows = rows.drop_duplicates()
    if supervised_task:
        rows = rows.dropna(subset=[target])
    if recipe.get("complete_rows"):
        rows = rows.dropna()
    if rows.empty:
        raise ValueError("Tidak ada baris yang tersisa.")
    train_size = len(rows)
    if task != "none" or pipeline.reduction != "keep":
        for name, role in feature_roles.items():
            options = pipeline.settings[name]
            transform = {
                "categorical": "encoding",
                "date": "dates",
                "text": "text",
            }.get(role)
            if role in ("empty", "mixed") or (
                transform and options.get(transform, "keep") == "keep"
            ):
                raise ValueError(
                    f"Fitur {name} masih bertipe {role}. Pilih transformasi, koreksi tipe, atau keluarkan fitur."
                )
            if rows[name].isna().any() and (
                (role == "numeric" and options.get("impute", "keep") == "keep")
                or role == "date"
            ):
                raise ValueError(
                    f"Fitur {name} masih kosong. Pilih imputasi atau buang baris yang kosong."
                )
    if task != "none":
        if task == "clustering":
            k = recipe.get("k", 3)
            if (
                type(k) is not int
                or len(rows) < 3
                or (
                    any(key != "dbscan" for key in [recipe["model"], *alternatives])
                    and not 2 <= k < len(rows)
                )
            ):
                raise ValueError(
                    "Jumlah cluster harus antara 2 dan jumlah baris dikurangi satu."
                )
        else:
            folds = splits(
                rows[features],
                rows[target],
                task,
                recipe.get("evaluation", "holdout20"),
            )
            train_size = min(len(train) for train, _ in folds)
    if pipeline.reduction != "keep":
        wide = any(
            opts.get("encoding") == "onehot"
            or opts.get("dates") == "calendar"
            or opts.get("text") in ("tfidf", "length")
            for opts in pipeline.settings.values()
        )
        if train_size < 2 or (len(features) < 2 and not wide):
            raise ValueError(
                "PCA memerlukan sedikitnya dua fitur hasil dan dua baris latih."
            )
    validate_params(recipe.get("model"), recipe.get("parameters", {}), train_size)
    charts = recipe.get("charts", [])
    if not isinstance(charts, list) or len(charts) > 12:
        raise ValueError("Pilih maksimal 12 grafik per workflow.")
    for spec in charts:
        if not isinstance(spec, dict) or spec.get("kind") not in CHARTS:
            raise ValueError("Grafik tidak dikenal.")
        axes = CHARTS[spec["kind"]][1]
        cols = spec.get("columns", [])
        if axes == ["numeric2"]:
            if list(roles.values()).count("numeric") < 2:
                raise ValueError("Heatmap korelasi membutuhkan dua kolom numerik.")
            axes = []
        if (
            not isinstance(cols, list)
            or len(cols) != len(axes)
            or not all(
                isinstance(name, str) and roles.get(name) == role
                for name, role in zip(cols, axes)
            )
            or len(set(cols)) != len(cols)
        ):
            raise ValueError("Kolom grafik tidak cocok dengan metode EDA.")
        if cols and data[cols].dropna().empty:
            raise ValueError("Grafik tidak memiliki record dengan nilai sumbu lengkap.")
    return data, rows, roles, feature_roles


def calculate_model(x, rows, roles, recipe, key, folder, parameters):
    if recipe["task"] == "clustering":
        return cluster(x, roles, recipe, key, recipe.get("k", 3), folder, parameters)
    return supervised(
        x,
        rows[recipe["target"]],
        roles,
        recipe,
        recipe["task"],
        key,
        recipe.get("evaluation", "holdout20"),
        folder,
        parameters,
    )


def run(frame, info, recipe, folder):
    data, rows, roles, feature_roles = plan(frame, info, recipe)
    features = list(feature_roles)
    x = rows[features]
    choices = recipe
    task = recipe.get("task", "none")
    charts = []
    for index, spec in enumerate(recipe.get("charts", []), 1):
        file = f"eda-{index}.png"
        charts.append((file, plot_eda(data, roles, spec, folder / file)))
    metrics = {}
    assessed = 0
    comparisons = []
    if task == "none":
        processed = FeaturePipeline(feature_roles, choices).apply(x, fit=True)
    else:
        result = calculate_model(
            x,
            rows,
            feature_roles,
            recipe,
            recipe["model"],
            folder,
            recipe.get("parameters", {}),
        )
        processed, predictions, metrics, evaluation_charts = result
        predictions.to_csv(folder / "predictions.csv", index=False)
        assessed = len(predictions)
        charts.extend(evaluation_charts)
        for key in recipe.get("comparisons", []):
            with TemporaryDirectory(dir=folder) as temp:
                other = Path(temp)
                _, prediction, scores, images = calculate_model(
                    x, rows, feature_roles, recipe, key, other, {}
                )
                prediction.to_csv(folder / f"{key}-predictions.csv", index=False)
                for filename, title in images:
                    destination = key + "-" + filename
                    (other / filename).replace(folder / destination)
                    charts.append((destination, MODELS[task][key][0] + " · " + title))
                comparisons.append({"model": key, "metrics": scores})
    if task in ("classification", "regression"):
        if recipe["target"] in processed:
            raise ValueError("Nama target bertabrakan dengan fitur hasil transformasi.")
        processed[recipe["target"]] = rows[recipe["target"]]
    processed.to_csv(folder / "processed.csv", index=False)
    pd.DataFrame(
        {"processed_record": range(1, len(rows) + 1), "source_record": rows.index + 1}
    ).to_csv(folder / "row_map.csv", index=False)
    statistics = []
    for name, role in roles.items():
        series = data[name]
        item = {
            "name": name,
            "role": role,
            "missing": int(series.isna().sum()),
            "unique": int(series.nunique()),
        }
        if role == "numeric":
            item.update(json.loads(series.describe().to_json()))
        if role == "categorical":
            item["frequencies"] = {
                str(value): int(count)
                for value, count in series.value_counts().head(20).items()
            }
        statistics.append(item)
    report = {
        "input": info["name"],
        "sheet": info["sheet"],
        "rows": len(frame),
        "filtered_rows": len(data),
        "processed_rows": len(processed),
        "processed_columns": len(processed.columns),
        "assessed_rows": assessed,
        "task": task,
        "model": recipe.get("model"),
        "metrics": metrics,
        "comparisons": comparisons,
        "statistics": statistics,
        "charts": charts,
        "preview": json.loads(
            processed.head(10).to_json(orient="split", date_format="iso")
        ),
    }
    for name, value in (("workflow.json", recipe), ("report.json", report)):
        (folder / name).write_text(
            json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2),
            encoding="utf-8",
        )
    files = sorted(file.name for file in folder.iterdir())
    with zipfile.ZipFile(folder / "workflow.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for name in files:
            archive.write(folder / name, name)
    return {**report, "files": [*files, "workflow.zip"]}

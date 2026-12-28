from collections import Counter
from math import isfinite

import numpy as np
import pandas as pd

from src.profiling.metadata import semantic_pattern


def finite_number(value):
    try:
        number = float(value)
        return number if isfinite(number) else np.nan
    except (TypeError, ValueError, OverflowError):
        return np.nan


def normalized_frame(names, rows, config):
    missing = {token.strip().casefold() for token in config["missing_tokens"]} | {""}
    return pd.DataFrame(
        [
            [
                None if value.strip().casefold() in missing else value.strip()
                for value in row
            ]
            for row in rows
        ],
        columns=names,
        dtype=object,
    )


def quality(frame):
    cells = frame.size
    missing = int(frame.isna().sum().sum())
    duplicates = int(frame.duplicated().sum())
    completeness = 1 - missing / cells if cells else 0
    uniqueness = 1 - duplicates / len(frame) if len(frame) else 0
    return {
        "score": round(100 * completeness * uniqueness, 2),
        "missing": missing,
        "duplicates": duplicates,
        "rows": len(frame),
    }


def describe(frame, metadata, config):
    columns = []
    numeric = {}
    for column in metadata["columns"]:
        name = column["name"]
        values = frame[name].dropna()
        counts = column["type_counts"]
        consistency = (
            max(counts.values(), default=0) / len(values) if len(values) else None
        )
        patterns = Counter(semantic_pattern(value) for value in values)
        pii = [key for key in ("email", "name", "id") if patterns[key]]
        flags = []
        if column["type"] in {"mixed", "empty"}:
            flags.append(column["type"])
        if len(frame) and column["missing"] / len(frame) >= config["high_missing"]:
            flags.append("high_missing")
        entry = {
            **column,
            "unique": int(values.nunique()),
            "consistency": consistency,
            "potential_pii": pii,
            "flags": flags,
            "statistics": None,
        }
        if column["type"] == "numeric":
            numbers = frame[name].map(finite_number).astype(float)
            numeric[name] = numbers
            summary = numbers.describe(percentiles=[0.25, 0.5, 0.75])
            entry["statistics"] = {
                key: float(value) if np.isfinite(value) else None
                for key, value in summary.items()
            }
        columns.append(entry)
    corr = pd.DataFrame(numeric).corr()
    return {
        "rows": len(frame),
        "columns": columns,
        "quality": quality(frame),
        "correlations": {
            name: {
                other: float(value) if np.isfinite(value) else None
                for other, value in corr[name].items()
            }
            for name in corr
        },
    }


def render_charts(frame, profile, destination):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    figure = Figure(figsize=(10, 8), constrained_layout=True)
    FigureCanvasAgg(figure)
    missing_ax, numeric_ax, correlation_ax = figure.subplots(3)
    missing_ax.set_title("Missing cells · first 100 rows and 20 columns")
    if len(frame):
        missing_ax.imshow(
            frame.iloc[:100, :20].isna().to_numpy(),
            aspect="auto",
            interpolation="nearest",
            cmap="Purples",
            vmin=0,
            vmax=1,
        )
        missing_ax.set_xticks(
            range(min(20, len(frame.columns))), frame.columns[:20], rotation=25
        )
    names = list(profile["correlations"])[:8]
    numeric_ax.set_title("Numeric distributions · up to 8 columns")
    distributions = [frame[name].map(finite_number).dropna() for name in names]
    valid = [
        (name, values) for name, values in zip(names, distributions) if len(values)
    ]
    if valid:
        numeric_ax.boxplot([values for _, values in valid], orientation="horizontal")
        numeric_ax.set_yticks(range(1, len(valid) + 1), [name for name, _ in valid])
    correlation_ax.set_title("Pearson correlation · up to 8 columns")
    if names:
        matrix = pd.DataFrame(profile["correlations"]).loc[names, names].astype(float)
        correlation_ax.imshow(matrix, vmin=-1, vmax=1, cmap="coolwarm", aspect="auto")
        correlation_ax.set_xticks(range(len(names)), names, rotation=25)
        correlation_ax.set_yticks(range(len(names)), names)
    else:
        for axis in (numeric_ax, correlation_ax):
            axis.text(
                0.5, 0.5, "No numeric columns", ha="center", transform=axis.transAxes
            )
    figure.savefig(destination, dpi=120)

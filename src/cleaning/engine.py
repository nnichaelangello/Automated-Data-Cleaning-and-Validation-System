from collections import Counter, defaultdict
from datetime import datetime
from difflib import SequenceMatcher

import numpy as np
from sklearn.experimental import enable_iterative_imputer
from sklearn.impute import IterativeImputer, KNNImputer, SimpleImputer

from src.profiling.classifier import classify
from src.profiling.profile import finite_number, quality


def iso_date(value, formats):
    if value is None:
        return None
    for pattern in formats:
        try:
            parsed = datetime.strptime(value, pattern)
            return (
                parsed.isoformat()
                if any(token in pattern for token in ("%H", "%I", "%M", "%S", "%z"))
                else parsed.date().isoformat()
            )
        except ValueError:
            continue
    return value


def similar_rows(frame, limit, threshold):
    buckets = defaultdict(list)
    candidates = []
    for index, row in frame.iterrows():
        parts = [str(value or "").casefold() for value in row]
        signature = " | ".join(parts)
        key = tuple(part[:1] for part in parts)
        for previous, text in buckets[key]:
            similarity = SequenceMatcher(None, signature, text).ratio()
            if similarity >= threshold:
                candidates.append(
                    {
                        "records": [previous + 1, index + 1],
                        "similarity": round(similarity, 3),
                    }
                )
                if len(candidates) >= limit:
                    return candidates
        buckets[key] = (buckets[key] + [(index, signature)])[-20:]
    return candidates


def clean(frame, profile, config):
    options = config["cleaning"]
    result = frame.copy()
    before = quality(frame)
    removed = []
    if options["deduplicate"]:
        removed = [index + 1 for index in result.index[result.duplicated()]]
        result = result.drop_duplicates().copy()
    changes = []
    numeric = []
    hints = classify(frame.columns)
    for column in profile["columns"]:
        name = column["name"]
        original = result[name].copy()
        format_hint = config["validation"]["rules"].get(name, {}).get("format") or hints[name]
        if format_hint in {"phone", "postcode", "id", "email", "name"}:
            continue
        if column["type"] == "date":
            result[name] = original.map(
                lambda value: iso_date(value, config["date_formats"])
            )
        elif column["type"] == "categorical" and not column["semantic"]:
            counts = Counter(original.dropna())
            canonical = {}
            for value, _ in counts.most_common():
                canonical.setdefault(value.casefold(), value)
            result[name] = original.map(
                lambda value: canonical.get(value.casefold()) if value else None
            )
            if options["fill_categories"] and counts:
                result[name] = result[name].fillna(result[name].mode().iloc[0])
        elif column["type"] == "numeric" and original.notna().any():
            numeric.append(name)
        changed = int((result[name].fillna("") != original.fillna("")).sum())
        if changed:
            changes.append(
                {"column": name, "action": "normalize_or_fill", "cells": changed}
            )
    matrix = (
        result[numeric].apply(lambda series: series.map(finite_number)).astype(float)
    )
    usable = [
        name
        for name in numeric
        if matrix[name].notna().any()
        and not (result[name].notna() & matrix[name].isna()).any()
    ]
    if usable and matrix[usable].isna().any().any():
        method = options["imputation"]
        if method == "knn":
            model = KNNImputer(n_neighbors=min(5, len(result)))
        elif method == "iterative":
            model = IterativeImputer(random_state=42, max_iter=10)
        else:
            model = SimpleImputer(strategy=method)
        filled = model.fit_transform(matrix[usable])
        for index, name in enumerate(usable):
            mask = result[name].isna()
            if mask.any():
                result.loc[mask, name] = [
                    format(value, ".15g") for value in filled[mask, index]
                ]
                changes.append(
                    {"column": name, "action": method, "cells": int(mask.sum())}
                )
    after = quality(result)
    return result, {
        "before": before,
        "after": after,
        "score_change": round(after["score"] - before["score"], 2),
        "removed_source_records": removed,
        "changes": changes,
        "near_duplicate_candidates": similar_rows(result, 100, options["similarity"]),
    }


def features(frame, profile):
    import pandas as pd

    encoded = {}
    for column in profile["columns"]:
        name = column["name"]
        series = frame[name]
        if column["type"] == "numeric":
            values = series.map(finite_number)
            spread = values.std(ddof=0)
            encoded[name + ".z"] = (values - values.mean()) / (spread or 1)
        elif column["type"] == "categorical":
            frequency = series.value_counts(normalize=True)
            encoded[name + ".frequency"] = series.map(frequency)
        elif column["type"] == "date":
            encoded[name + ".year"] = series.str[:4]
    return pd.DataFrame(encoded, index=frame.index).replace([np.inf, -np.inf], np.nan)

import re
import warnings

import numpy as np
from scipy.stats import rankdata
from sklearn.ensemble import IsolationForest
from sklearn.exceptions import ConvergenceWarning
from src.profiling.classifier import classify

from sklearn.neighbors import LocalOutlierFactor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

from src.profiling.metadata import EMAIL, semantic_pattern, value_type
from src.profiling.profile import finite_number


FORMATS = {
    "email": EMAIL,
    "phone": re.compile(r"\+?(?=(?:\D*\d){7,15}\D*$)[\d ().-]+"),
    "postcode": re.compile(r"(?=[A-Za-z0-9 -]*\d)[A-Za-z0-9][A-Za-z0-9 -]{1,10}[A-Za-z0-9]"),
}


def build_schema(profile, options):
    predictions = classify([column["name"] for column in profile["columns"]])
    schema = {}
    for column in profile["columns"]:
        name = column["name"]
        counts = column["type_counts"]
        dominant = max(counts, key=counts.get) if counts else None
        expected = dominant if (column["consistency"] or 0) >= 0.7 else None
        field = {
            "type": expected,
            "inferred_format": column["semantic"],
            "header_hint": predictions[name],
            "range": None,
        }
        stats = column["statistics"]
        if stats and stats["25%"] is not None and stats["75%"] is not None:
            margin = (stats["75%"] - stats["25%"]) * options["iqr_factor"]
            field["range"] = [stats["25%"] - margin, stats["75%"] + margin]
        schema[name] = field
    return schema


def anomaly_scores(frame, columns, options):
    minimum = options["min_model_rows"]
    matrix = (
        frame[columns].apply(lambda series: series.map(finite_number)).astype(float)
    )
    matrix = matrix.loc[:, matrix.nunique() > 1]
    if len(matrix) < minimum or matrix.empty:
        return {
            "status": "insufficient_data",
            "features": list(matrix.columns),
            "records": [],
        }
    scaled = StandardScaler().fit_transform(matrix.fillna(matrix.median()))
    rate = options["contamination"]
    isolation = IsolationForest(n_estimators=80, contamination=rate, random_state=42)
    isolation.fit(scaled)
    local = LocalOutlierFactor(
        n_neighbors=min(20, max(2, len(frame) // 3)), contamination=rate
    )
    local.fit_predict(scaled)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        encoder = MLPRegressor(
            hidden_layer_sizes=(max(1, scaled.shape[1] // 2),),
            activation="tanh",
            solver="lbfgs",
            max_iter=150,
            random_state=42,
        )
        encoder.fit(scaled, scaled.ravel() if scaled.shape[1] == 1 else scaled)
    reconstruction = encoder.predict(scaled).reshape(scaled.shape)
    error = np.mean(np.square(scaled - reconstruction), axis=1)
    threshold = float(np.quantile(error, 1 - rate))
    isolation_score = isolation.decision_function(scaled)
    local_score = local.negative_outlier_factor_ - local.offset_
    records = []
    for index in range(len(frame)):
        votes = {
            "isolation_forest": isolation_score[index] < 0,
            "lof": local_score[index] < 0,
            "autoencoder": error[index] > threshold,
        }
        methods = [method for method, flagged in votes.items() if flagged]
        if methods:
            records.append(
                {
                    "record": index + 1,
                    "methods": methods,
                    "severity": "high" if len(methods) > 1 else "warning",
                    "reconstruction_error": float(error[index]),
                }
            )
    ranks = [
        rankdata(values) / len(frame)
        for values in (-isolation_score, -local_score, error)
    ]
    return {
        "status": "evaluated",
        "features": list(matrix.columns),
        "records": records,
        "scores": np.mean(ranks, axis=0).round(6).tolist(),
    }


def validate(frame, profile, config, baseline=None):
    options = config["validation"]
    schema = build_schema(profile, options)
    unknown = set(options["rules"]) - set(frame.columns)
    if unknown:
        raise ValueError(f"Kolom aturan tidak ditemukan: {', '.join(sorted(unknown))}")
    issues = []
    for name, field in schema.items():
        rule = options["rules"].get(name, {})
        condition = rule.get("format") or field["inferred_format"]
        if not condition and field["header_hint"] in FORMATS:
            condition = field["header_hint"]
        bounds = rule.get("range", field["range"])
        for record, value in enumerate(frame[name], 1):
            reasons = []
            if value is None:
                reasons.append(
                    ("missing", "high" if rule.get("required") else "warning")
                )
            else:
                kind = value_type(
                    value,
                    [
                        "%Y-%m-%d",
                        "%Y-%m-%dT%H:%M:%S",
                        "%Y-%m-%dT%H:%M:%S%z",
                        *config["date_formats"],
                    ],
                )
                if field["type"] and kind != field["type"]:
                    reasons.append(("type_mismatch", "warning"))
                if condition in FORMATS and not FORMATS[condition].fullmatch(value):
                    reasons.append(("invalid_" + condition, "high"))
                if condition == "name" and semantic_pattern(value) != "name":
                    reasons.append(("name_pattern", "warning"))
                if condition == "id" and semantic_pattern(value) != "id":
                    reasons.append(("id_pattern", "warning"))
                if bounds:
                    number = finite_number(value)
                    if not bounds[0] <= number <= bounds[1]:
                        reasons.append(("outside_range", "warning"))
                if "allowed" in rule and value not in rule["allowed"]:
                    reasons.append(("category", "high"))
            issues.extend(
                {"record": record, "column": name, "rule": label, "severity": severity}
                for label, severity in reasons
            )
    numeric = [
        column["name"] for column in profile["columns"] if column["type"] == "numeric"
    ]
    anomalies = anomaly_scores(frame, numeric, options)
    affected = {issue["record"] for issue in issues} | {
        item["record"] for item in anomalies["records"]
    }
    drift = []
    if baseline is not None:
        previous = {column["name"]: column for column in baseline["columns"]}
        current = {column["name"]: column for column in profile["columns"]}
        for name in sorted(previous.keys() | current.keys()):
            if name not in current or name not in previous:
                drift.append(
                    {
                        "column": name,
                        "change": "removed" if name in previous else "added",
                    }
                )
            elif previous[name]["type"] != current[name]["type"]:
                drift.append({"column": name, "change": "type"})
            else:
                past = previous[name].get("statistics") or {}
                present = current[name].get("statistics") or {}
                if past.get("mean") is not None and present.get("mean") is not None:
                    if abs(present["mean"] - past["mean"]) > 3 * (past.get("std") or 0):
                        drift.append({"column": name, "change": "mean_shift"})
    return {
        "schema": schema,
        "issues": issues,
        "anomalies": anomalies,
        "drift": drift,
        "health_score": round(100 * (1 - len(affected) / len(frame)), 2)
        if len(frame)
        else 0,
    }

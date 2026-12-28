import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from sklearn.metrics import (
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
    roc_curve,
)

from src.orchestrator.runner import run_pipeline, settings_for, write_json
from src.profiling.metadata import DEFAULT_CONFIG
from src.validation.engine import anomaly_scores, classify


HEADERS = {
    "reply_email": "email",
    "customer_email": "email",
    "work_telephone": "phone",
    "mobile_number": "phone",
    "shipping_postal_code": "postcode",
    "billing_zip_code": "postcode",
    "display_name": "name",
    "nama_pelanggan": "name",
    "product_identifier": "id",
    "transaction_id": "id",
    "ship_date": "date",
    "tanggal_lahir": "date",
    "stock": "unknown",
    "amount": "unknown",
    "quantity": "unknown",
}


def metrics(truth, predictions, labels, average):
    precision, recall, f1, _ = precision_recall_fscore_support(
        truth, predictions, labels=labels, average=average, zero_division=0
    )
    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "labels": labels,
        "confusion_matrix": confusion_matrix(
            truth, predictions, labels=labels
        ).tolist(),
    }


def evaluate(output):
    output.mkdir(parents=True, exist_ok=True)
    generator = np.random.default_rng(42)
    ordinary = generator.normal(size=(160, 3))
    unusual = generator.normal(loc=5, scale=0.5, size=(8, 3))
    frame = pd.DataFrame(np.vstack([ordinary, unusual]), columns=["a", "b", "c"])
    truth = [0] * len(ordinary) + [1] * len(unusual)
    model = anomaly_scores(
        frame, list(frame), settings_for(DEFAULT_CONFIG)["validation"]
    )
    flagged = {row["record"] for row in model["records"]}
    detected = metrics(
        truth,
        [int(index + 1 in flagged) for index in range(len(frame))],
        [0, 1],
        "binary",
    )
    scores = model["scores"]
    detected["roc_auc"] = float(roc_auc_score(truth, scores))
    x, y, _ = roc_curve(truth, scores)
    figure = Figure(figsize=(6, 4), constrained_layout=True)
    FigureCanvasAgg(figure)
    axis = figure.subplots()
    axis.plot(x, y, label=f"Ensemble · AUC {detected['roc_auc']:.3f}")
    axis.plot([0, 1], [0, 1], linestyle="dotted", color="gray")
    axis.set(
        xlabel="False positive rate",
        ylabel="True positive rate",
        title="Synthetic anomaly benchmark",
    )
    axis.legend()
    figure.savefig(output / "roc.png", dpi=120)
    predictions = classify(list(HEADERS))
    labels = sorted(set(HEADERS.values()))
    classification = metrics(
        list(HEADERS.values()),
        [value or "unknown" for value in predictions.values()],
        labels,
        "macro",
    )
    domains = {}
    for source in sorted(
        (DEFAULT_CONFIG.parents[1] / "data/test_datasets").glob("*.csv")
    ):
        report = run_pipeline(source, output / source.stem)
        domains[source.stem] = {
            "before": report["cleaning"]["before"],
            "after": report["cleaning"]["after"],
            "issues": len(report["validation"]["issues"]),
            "health": report["validation"]["health_score"],
        }
    result = {
        "seed": 42,
        "anomalies": detected,
        "column_classifier": classification,
        "domains": domains,
    }
    write_json(output / "metrics.json", result)
    print(output / "metrics.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Evaluasi pipeline pada fixture berlabel dan lima domain."
    )
    parser.add_argument("--output", type=Path, default=Path("outputs/evaluation"))
    evaluate(parser.parse_args().output)

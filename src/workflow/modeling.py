import math

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    davies_bouldin_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_fscore_support,
    r2_score,
    roc_auc_score,
    roc_curve,
    silhouette_score,
)
from sklearn.model_selection import KFold, StratifiedKFold, train_test_split

from src.workflow.charts import figure
from src.workflow.features import FeaturePipeline
from src.workflow.methods import MODELS


def require_matrix(data):
    if data.shape[1] == 0 or not all(
        pd.api.types.is_numeric_dtype(dtype) for dtype in data.dtypes
    ):
        raise ValueError(
            "Model memerlukan fitur numerik. Encode kategori, ubah tanggal/teks, atau keluarkan kolom tersebut."
        )
    if not np.isfinite(data.to_numpy(dtype=float)).all():
        raise ValueError(
            "Masih ada fitur kosong atau tak hingga. Pilih imputasi atau buang baris kosong."
        )
    return data


def estimator(task, key, size, groups, parameters):
    factory = MODELS[task][key][1]
    params = factory().get_params()
    options = {}
    if "random_state" in params:
        options["random_state"] = 42
    if "n_neighbors" in params:
        options["n_neighbors"] = min(5, size)
    if "n_clusters" in params:
        options["n_clusters"] = groups
    if key == "logistic":
        options["max_iter"] = 1000
    options.update(parameters)
    return factory(**options)


def splits(data, target, task, strategy):
    classify = task == "classification"
    if len(data) < 4:
        raise ValueError(
            "Model supervised membutuhkan sedikitnya empat baris berlabel."
        )
    if classify:
        counts = target.value_counts()
        if len(counts) < 2 or len(counts) > 50:
            raise ValueError("Klasifikasi membutuhkan 2 sampai 50 kelas.")
    if strategy in ("cv3", "cv5"):
        folds = int(strategy[-1])
        if len(data) < folds or (classify and counts.min() < folds):
            raise ValueError(
                f"Validasi {folds} fold memerlukan minimal {folds} baris per kelas atau dataset regresi."
            )
        engine = (
            StratifiedKFold(folds, shuffle=True, random_state=42)
            if classify
            else KFold(folds, shuffle=True, random_state=42)
        )
        return list(engine.split(data, target))
    if strategy not in ("holdout20", "holdout30"):
        raise ValueError("Strategi evaluasi tidak dikenal.")
    size = max(2, math.ceil(len(data) * int(strategy[-2:]) / 100))
    if classify and (
        counts.min() < 2 or size < len(counts) or len(data) - size < len(counts)
    ):
        raise ValueError(
            "Holdout tidak mencukupi untuk semua kelas. Tambah data, ubah split, atau pilih validasi silang."
        )
    return [
        train_test_split(
            np.arange(len(data)),
            test_size=size,
            random_state=42,
            stratify=target if classify else None,
        )
    ]


def supervised(data, y, roles, choices, task, key, strategy, folder, parameters):
    pairs = splits(data, y, task, strategy)
    results = []
    for fold, (train, test) in enumerate(pairs, 1):
        prep = FeaturePipeline(roles, choices)
        train_x = require_matrix(prep.apply(data.iloc[train], fit=True))
        test_x = require_matrix(prep.apply(data.iloc[test]))
        model = estimator(task, key, len(train), 0, parameters)
        model.fit(train_x, y.iloc[train])
        predicted = model.predict(test_x)
        block = pd.DataFrame(
            {
                "record": data.index[test] + 1,
                "aktual": y.iloc[test].values,
                "prediksi": predicted,
                "fold": fold,
            }
        )
        if task == "classification" and len(model.classes_) == 2:
            if hasattr(model, "predict_proba"):
                block["skor_positif"] = model.predict_proba(test_x)[:, 1]
            elif hasattr(model, "decision_function"):
                block["skor_positif"] = model.decision_function(test_x)
        results.append(block)
    predictions = pd.concat(results, ignore_index=True).sort_values("record")
    actual, guessed = predictions["aktual"], predictions["prediksi"]
    graphs = []
    if task == "regression":
        metrics = {
            "MAE": float(mean_absolute_error(actual, guessed)),
            "RMSE": float(mean_squared_error(actual, guessed) ** 0.5),
            "R²": float(r2_score(actual, guessed)) if actual.nunique() > 1 else None,
        }
        fig, ax = figure("Aktual dan prediksi")
        ax.scatter(actual, guessed, color="slateblue")
        bounds = [min(actual.min(), guessed.min()), max(actual.max(), guessed.max())]
        ax.plot(bounds, bounds, linestyle="dashed", color="gray")
        ax.set(xlabel="Aktual", ylabel="Prediksi")
        fig.savefig(folder / "evaluation.png")
        fig, ax = figure("Residual terhadap prediksi")
        ax.scatter(guessed, actual - guessed, color="slateblue")
        ax.axhline(0, linestyle="dashed", color="gray")
        ax.set(xlabel="Prediksi", ylabel="Residual")
        fig.savefig(folder / "residual.png")
        graphs = [
            ("evaluation.png", "Aktual dan prediksi"),
            ("residual.png", "Residual"),
        ]
    else:
        precision, recall, f1, _ = precision_recall_fscore_support(
            actual, guessed, average="macro", zero_division=0
        )
        metrics = {
            "Akurasi": float(accuracy_score(actual, guessed)),
            "Balanced accuracy": float(balanced_accuracy_score(actual, guessed)),
            "Precision macro": float(precision),
            "Recall macro": float(recall),
            "F1 macro": float(f1),
        }
        labels = sorted(y.unique())
        matrix = confusion_matrix(actual, guessed, labels=labels)
        fig, ax = figure("Confusion matrix")
        fig.colorbar(ax.imshow(matrix, cmap="Purples"), ax=ax)
        ax.set_xticks(range(len(labels)), labels, rotation=50, ha="right")
        ax.set_yticks(range(len(labels)), labels)
        ax.set(xlabel="Prediksi", ylabel="Aktual")
        if len(labels) <= 12:
            for i, j in np.ndindex(matrix.shape):
                ax.text(
                    j,
                    i,
                    str(matrix[i, j]),
                    ha="center",
                    va="center",
                    color="white" if matrix[i, j] > matrix.max() / 2 else "black",
                )
        fig.savefig(folder / "evaluation.png")
        graphs = [("evaluation.png", "Confusion matrix")]
        if "skor_positif" in predictions:
            binary = actual == labels[1]
            probs = predictions["skor_positif"]
            metrics["ROC-AUC"] = float(roc_auc_score(binary, probs))
            x, y_rate, _ = roc_curve(binary, probs)
            fig, ax = figure("ROC · kelas positif " + str(labels[1]))
            ax.plot(x, y_rate, color="slateblue")
            ax.plot([0, 1], [0, 1], linestyle="dashed", color="gray")
            ax.set(xlabel="False positive rate", ylabel="True positive rate")
            fig.savefig(folder / "roc.png")
            graphs.append(("roc.png", "Kurva ROC"))
    if len(pairs) > 1:
        prep = FeaturePipeline(roles, choices)
        transformed = prep.apply(data, fit=True)
    else:
        transformed = prep.apply(data)
    return transformed, predictions, metrics, graphs


def cluster(data, roles, choices, key, groups, folder, parameters):
    matrix = require_matrix(FeaturePipeline(roles, choices).apply(data, fit=True))
    if len(data) < 3 or (key != "dbscan" and not 2 <= groups < len(data)):
        raise ValueError(
            "Clustering memerlukan sedikitnya tiga baris dan k lebih kecil dari jumlah baris."
        )
    if key in ("agglomerative", "dbscan") and len(data) > 5000:
        raise ValueError("Gunakan K-means untuk lebih dari 5.000 baris.")
    model = estimator("clustering", key, len(data), groups, parameters)
    labels = model.fit_predict(matrix)
    valid = labels != -1
    n = len(set(labels[valid]))
    metrics = {
        "Jumlah cluster": n,
        "Noise": int((~valid).sum()),
        "Silhouette": None,
        "Davies–Bouldin": None,
    }
    if 1 < n < valid.sum():
        metrics["Silhouette"] = float(
            silhouette_score(
                matrix[valid],
                labels[valid],
                sample_size=min(2500, int(valid.sum())),
                random_state=42,
            )
        )
        metrics["Davies–Bouldin"] = float(
            davies_bouldin_score(matrix[valid], labels[valid])
        )
    projected = (
        PCA(n_components=2, random_state=42).fit_transform(matrix)
        if matrix.shape[1] > 1
        else np.column_stack([matrix.iloc[:, 0], np.zeros(len(matrix))])
    )
    fig, ax = figure("Proyeksi cluster")
    fig.colorbar(
        ax.scatter(projected[:, 0], projected[:, 1], c=labels, cmap="viridis"),
        ax=ax,
        label="Cluster",
    )
    ax.set(
        xlabel="PC 1" if matrix.shape[1] > 1 else matrix.columns[0],
        ylabel="PC 2" if matrix.shape[1] > 1 else "",
    )
    fig.savefig(folder / "clusters.png")
    return (
        matrix,
        pd.DataFrame({"record": data.index + 1, "cluster": labels}),
        metrics,
        [("clusters.png", "Proyeksi cluster")],
    )

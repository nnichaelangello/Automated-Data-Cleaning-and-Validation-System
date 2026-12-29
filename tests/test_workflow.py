import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.model_selection import train_test_split

from src.profiling.metadata import load_config
from src.workflow.data import load_dataset
from src.workflow.engine import plan, run
from src.workflow.methods import CHARTS, MODELS


def source():
    rows = [
        {
            "value": index + 0.2,
            "another": (index % 9) ** 2,
            "kind": "one" if index % 2 else "two",
            "batch": "east" if index % 3 else "west",
            "day": f"2026-01-{index % 28 + 1:02d}",
        }
        for index in range(60)
    ]
    return load_dataset(
        pd.DataFrame(rows).to_csv(index=False).encode(), "custom.csv", load_config()
    )


def recipe(task="none", key=None):
    target = {"regression": "another", "classification": "kind"}.get(task)
    return {
        "version": 1,
        "task": task,
        "target": target,
        "model": key,
        "features": ["value"],
        "preprocessing": {"scale": "standard"},
        "charts": [],
        "evaluation": "holdout30",
    }


@pytest.mark.parametrize(
    "task,key", [(task, key) for task, methods in MODELS.items() for key in methods]
)
def test_models(task, key, tmp_path):
    data, info = source()
    report = run(data, info, recipe(task, key), tmp_path)
    assert report["assessed_rows"] == (60 if task == "clustering" else 18)
    assert report["metrics"]
    assert report["charts"]
    with zipfile.ZipFile(tmp_path / "workflow.zip") as files:
        assert {
            "predictions.csv",
            "processed.csv",
            "report.json",
            "workflow.json",
        } <= set(files.namelist())


def test_plots_and_recipe_roundtrip(tmp_path):
    data, info = source()
    columns = {
        "numeric": ["value", "another"],
        "categorical": ["kind", "batch"],
        "date": ["day"],
    }
    spec = recipe()
    for key, (_, axes) in CHARTS.items():
        chosen = []
        for role in axes:
            if role != "numeric2":
                chosen.append(
                    next(name for name in columns[role] if name not in chosen)
                )
        spec["charts"].append({"kind": key, "columns": chosen})
    report = run(data, info, spec, tmp_path)
    assert len(report["charts"]) == len(CHARTS)
    assert json.loads((tmp_path / "workflow.json").read_text()) == spec
    for path, _ in report["charts"]:
        assert (tmp_path / path).read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize(
    "change",
    [
        {"preprocessing": {"encoding": "onehot"}},
        {"features": ["missing"]},
        {"task": "regression", "model": "ridge", "target": "kind"},
        {
            "task": "classification",
            "model": "tree",
            "target": "kind",
            "features": ["kind", "value"],
        },
        {"task": "classification", "model": "unknown", "target": "kind"},
        {
            "task": "regression",
            "model": "knn",
            "target": "another",
            "parameters": {"n_neighbors": 80},
        },
        {"charts": [{"kind": "scatter", "columns": ["value", "value"]}]},
        {"version": 2},
    ],
)
def test_invalid_recipe(change):
    data, info = source()
    with pytest.raises(ValueError):
        plan(data, info, {**recipe(), **change})


def test_excel_sheets_and_csv_delimiter():
    stream = io.BytesIO()
    with pd.ExcelWriter(stream, engine="openpyxl") as book:
        pd.DataFrame({"sample": [1, 2]}).to_excel(book, sheet_name="First", index=False)
        pd.DataFrame({"when": [pd.Timestamp("2026-02-28")], "code": ["0002"]}).to_excel(
            book, sheet_name="Second", index=False
        )
    frame, info = load_dataset(
        stream.getvalue(), "table.xlsx", load_config(), sheet="Second"
    )
    assert info["sheets"] == ["First", "Second"] and frame.loc[0, "code"] == "0002"
    assert info["columns"][0]["type"] == "date"
    data, _ = load_dataset(b"code;value\n0001;5\n0002;6", "table.csv", load_config())
    assert data.iloc[0].tolist() == ["0001", "5"]


def test_holdout_uses_training_statistics(tmp_path):
    data, info = source()
    spec = recipe("regression", "ridge")
    report = run(data, info, spec, tmp_path)
    train, test = train_test_split(np.arange(len(data)), test_size=18, random_state=42)
    values = data["value"].astype(float)
    expected = (values - values.iloc[train].mean()) / values.iloc[train].std(ddof=0)
    processed = pd.read_csv(tmp_path / "processed.csv")
    np.testing.assert_allclose(processed["value"], expected)
    predicted = pd.read_csv(tmp_path / "predictions.csv")
    assert set(predicted.record) == set(test + 1)
    assert report["assessed_rows"] == 18


@pytest.mark.parametrize("split", ["cv3", "cv5"])
def test_cv_and_encoding(split, tmp_path):
    data, info = source()
    spec = {
        **recipe("classification", "logistic"),
        "features": ["value", "day", "batch"],
        "preprocessing": {"encoding": "onehot", "dates": "calendar", "impute": "knn"},
        "evaluation": split,
    }
    report = run(data, info, spec, tmp_path)
    assert report["assessed_rows"] == 60
    predictions = pd.read_csv(tmp_path / "predictions.csv")
    assert predictions.record.is_unique and predictions.fold.nunique() == int(split[-1])
    assert "kind" in pd.read_csv(tmp_path / "processed.csv")


def test_numeric_only_and_role_override(tmp_path):
    data, info = load_dataset(
        b"x,y\n1,0\n2,1\n3,0\n4,1\n5,0\n6,1", "coded.csv", load_config()
    )
    spec = {
        **recipe("classification", "tree"),
        "features": ["x"],
        "target": "y",
        "roles": {"y": "categorical"},
    }
    assert run(data, info, spec, tmp_path)["metrics"]["Akurasi"] >= 0
    with pytest.raises(ValueError):
        plan(data, info, {**spec, "roles": {}})


def test_legacy_xls():
    fixture = Path(__file__).parent / "fixtures" / "worksheet.xls"
    frame, info = load_dataset(
        fixture.read_bytes(), "test.xls", load_config(), sheet="Records"
    )
    assert frame.iloc[0].tolist() == ["0001", "4"]
    assert info["sheets"] == ["Intro", "Records"]


def test_filters_overrides_pca_and_model_comparison(tmp_path):
    data, info = source()
    spec = {
        **recipe("regression", "ridge"),
        "features": ["value", "batch"],
        "column_options": {
            "value": {"scale": "minmax"},
            "batch": {"encoding": "onehot"},
        },
        "filters": [
            {"column": "value", "method": "above", "value": "15"},
            {"column": "batch", "method": "present"},
        ],
        "reduction": "pca2",
        "comparisons": ["linear", "tree"],
    }
    result = run(data, info, spec, tmp_path)
    assert result["rows"] == 60 and result["filtered_rows"] == 45
    assert result["preview"]["columns"] == ["PC1", "PC2", "another"]
    main = pd.read_csv(tmp_path / "predictions.csv")
    for key in spec["comparisons"]:
        comparison = pd.read_csv(tmp_path / f"{key}-predictions.csv")
        assert main["record"].equals(comparison["record"])
    assert pd.read_csv(tmp_path / "row_map.csv").iloc[0].tolist() == [1, 16]
    assert {row["model"] for row in result["comparisons"]} == {"linear", "tree"}


@pytest.mark.parametrize(
    "options",
    [
        {"column_options": {"value": {"encoding": "onehot"}}},
        {"filters": [{"column": "value", "method": "contains", "value": "1"}]},
        {"filters": [{"column": "value", "method": "above", "value": "800"}]},
        {"comparisons": ["forest"]},
        {"features": ["batch"], "reduction": "pca95"},
    ],
)
def test_incompatible_features(options):
    data, info = source()
    with pytest.raises(ValueError):
        plan(data, info, {**recipe(), **options})


@pytest.mark.parametrize("method", ["ordinal", "onehot", "frequency"])
def test_unseen_categories(method):
    from src.workflow.features import FeaturePipeline

    spec = {"preprocessing": {"encoding": method, "category_fill": "mode"}}
    transform = FeaturePipeline({"input": "categorical"}, spec)
    train = transform.apply(pd.DataFrame({"input": ["A", "A", "B", None]}), fit=True)
    test = transform.apply(pd.DataFrame({"input": ["Z", None]}))
    assert list(train) == list(test)
    assert np.isfinite(test.to_numpy()).all()


@pytest.mark.parametrize("method", ["length", "tfidf"])
def test_text_features(method, tmp_path):
    data, info = load_dataset(
        b"memo,x\nfirst sentence,4\nsecond thought,6\nthird message,8\nfourth text,1",
        "text.csv",
        load_config(),
    )
    result = run(
        data,
        info,
        {**recipe(), "features": ["memo"], "preprocessing": {"text": method}},
        tmp_path,
    )
    assert result["processed_columns"] >= 2

import csv
import json
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from src.llm_interpreter.summary import summarize
from src.orchestrator.runner import FILES, run_pipeline, settings_for
from src.profiling.metadata import DEFAULT_CONFIG
from src.profiling.classifier import classify


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/test_datasets"


@pytest.mark.parametrize(
    "dataset", sorted(DATA.glob("*.csv")), ids=lambda path: path.stem
)
def test_complete_domain(dataset, tmp_path):
    report = run_pipeline(dataset, tmp_path)
    assert all((tmp_path / name).is_file() for name in FILES)
    assert (tmp_path / "profiling.png").read_bytes().startswith(b"\x89PNG")
    with (tmp_path / "cleaned_data.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    log = report["cleaning"]
    assert len(rows) - 1 == log["after"]["rows"]
    assert log["after"]["score"] >= log["before"]["score"]
    assert all(len(row) == len(rows[0]) for row in rows)
    if dataset.stem == "logistics":
        model = report["validation"]["anomalies"]
        assert model["status"] == "evaluated"
        assert any(record["record"] == 12 for record in model["records"])
        assert log["removed_source_records"] == [13]
        assert len(model["scores"]) == len(rows) - 1


@pytest.mark.parametrize(
    "method", ["median", "mean", "most_frequent", "knn", "iterative"]
)
def test_imputation_preserves_identifiers(method, tmp_path):
    result = run_pipeline(DATA / "finance.csv", tmp_path, method=method)
    assert result["cleaning"]["after"]["missing"] == 1
    with (tmp_path / "cleaned_data.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[0]["ledger"] == "0001" and float(rows[4]["amount"]) >= -20


def test_rules_drift_and_failed_publish(tmp_path):
    config = yaml.safe_load(DEFAULT_CONFIG.read_text())
    config["validation"]["rules"] = {
        "contact": {"format": "email", "required": True},
        "stage": {"allowed": ["paid"]},
        "units": {"range": [1, 2]},
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    base = tmp_path / "base"
    run_pipeline(DATA / "finance.csv", base)
    output = tmp_path / "results"
    result = run_pipeline(
        DATA / "retail.csv", output, path, baseline=base / "profiling_report.json"
    )
    assert {issue["rule"] for issue in result["validation"]["issues"]} >= {
        "missing",
        "category",
        "outside_range",
    }
    assert result["validation"]["drift"]
    preserved = (output / "metadata_report.json").read_bytes()
    (output / "features.csv").unlink()
    (output / "features.csv").mkdir()
    with pytest.raises(ValueError):
        run_pipeline(DATA / "education.csv", output)
    assert (output / "metadata_report.json").read_bytes() == preserved


def test_empty_and_literal_content(tmp_path):
    source = tmp_path / "test.csv"
    source.write_text("x,y\n", encoding="utf-8")
    output = tmp_path / "out"
    assert run_pipeline(source, output)["cleaning"]["after"]["rows"] == 0
    source.write_text(
        'x,y\n"<tag>hello, world</tag>",\n"<tag>hello, world</tag>",\n',
        encoding="utf-8",
    )
    report = run_pipeline(source, output)
    assert report["cleaning"]["after"]["rows"] == 1
    assert report["profile"]["columns"][1]["type"] == "empty"
    with pytest.raises(ValueError):
        run_pipeline(output / "cleaned_data.csv", output)


def test_classifier_and_settings(tmp_path):
    hints = classify(["email", "phone", "kode_pos", "full_name", "tanggal"])
    assert list(hints.values()) == ["email", "phone", "postcode", "name", "date"]
    config = yaml.safe_load(DEFAULT_CONFIG.read_text())
    config["validation"]["contamination"] = 1
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    with pytest.raises(ValueError):
        settings_for(path)


def test_optional_llm_success_and_fallback(tmp_path):
    result = run_pipeline(DATA / "retail.csv", tmp_path)
    args = result["profile"], result["cleaning"], result["validation"], "local-model"
    with patch("src.llm_interpreter.summary.urlopen") as request:
        response = request.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"response": "Periksa satu kontak yang kosong."}
        ).encode()
        assert summarize(*args)["source"] == "ollama"
        assert "ayu@example.org" not in request.call_args.args[0].data.decode()
        request.side_effect = OSError("offline")
        assert summarize(*args)["source"] == "statistics"


def test_contacts_and_invalid_ranges(tmp_path):
    source = tmp_path / "contacts.csv"
    source.write_text(
        "phone,postcode,amount\n123456789,AB12,2\n,ABCDE,unknown\n1234567890123456,12345,3\n",
        encoding="utf-8",
    )
    config = yaml.safe_load(DEFAULT_CONFIG.read_text())
    config["validation"]["rules"] = {
        "phone": {"format": "phone", "required": True},
        "postcode": {"format": "postcode"},
        "amount": {"range": [0, 10]},
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    result = run_pipeline(source, tmp_path / "out", path)
    issues = {(issue["record"], issue["rule"]) for issue in result["validation"]["issues"]}
    assert {(2, "missing"), (2, "invalid_postcode"), (2, "outside_range"), (3, "invalid_phone")} <= issues

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.profiling.metadata import extract_metadata, infer_column, load_config


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "test_datasets"
CASES = [
    ("finance", 6, ["text/id", "date", "numeric", "categorical", "text"], [0, 0, 1, 0, 1]),
    ("retail", 5, ["text/id", "text/name", "text/email", "numeric", "categorical"], [0, 0, 1, 0, 0]),
    ("healthcare", 7, ["text/id", "date", "mixed", "categorical"], [0, 0, 1, 0]),
]


@pytest.mark.parametrize("domain,rows,labels,missing", CASES)
def test_domain_cli_and_header_independence(domain, rows, labels, missing, tmp_path):
    source = DATA / f"{domain}.csv"
    subprocess.run(
        [sys.executable, str(ROOT / "pipeline.py"), "--input", str(source), "--output", str(tmp_path)],
        check=True,
        cwd=tmp_path,
    )
    report = json.loads((tmp_path / "metadata_report.json").read_text(encoding="utf-8"))
    assert report["row_count"] == rows
    columns = report["columns"]
    assert ["/".join(filter(None, [c["type"], c["semantic"]])) for c in columns] == labels
    assert [c["missing"] for c in columns] == missing
    assert all(sum(c["type_counts"].values()) + c["missing"] == rows for c in columns)
    with source.open(newline="", encoding="utf-8") as stream:
        header, *records = csv.reader(stream)
    assert [c["name"] for c in columns] == header
    renamed = tmp_path / "renamed.csv"
    with renamed.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(range(len(header)))
        writer.writerows(records)
    other = extract_metadata(renamed, load_config(), delimiter=";")
    for index, column in enumerate(columns):
        assert other["columns"][index] == {**column, "name": str(index)}


@pytest.mark.parametrize(("values", "kind", "semantic"), [
    ([], "empty", None),
    ([" ", " n/a ", "NULL"], "empty", None),
    (["-23", "+7.12", ".6", "1e-3"], "numeric", None),
    (["2024-02-29", "2023-02-29"], "mixed", None),
    (["2024-01-01", "1", "oops"], "mixed", None),
    (["001", "002"], "text", "id"),
    (["Acme", "Acme", "Other", "Other"], "categorical", None),
    (["Élodie D’Arcy", "Anita López"], "text", "name"),
    (["hello@", "invalid.address"], "text", None),
    (["550e8400-e29b-41d4-a716-446655440000"], "text", "id"),
])
def test_inference(values, kind, semantic):
    result = infer_column(values, load_config())
    assert (result["type"], result["semantic"]) == (kind, semantic)


@pytest.mark.parametrize("body", ["", "x,x\n", ",y\n", "x,y\n1\n", "x\n1,2\n", 'x\n"unfinished'])
def test_invalid_csv(body, tmp_path):
    source = tmp_path / "invalid.csv"
    source.write_text(body, encoding="utf-8")
    with pytest.raises((ValueError, csv.Error)):
        extract_metadata(source, load_config())


def test_header_only(tmp_path):
    source = tmp_path / "empty.csv"
    source.write_text("x,y\n", encoding="utf-8")
    report = extract_metadata(source, load_config())
    assert report["row_count"] == 0
    assert [column["type"] for column in report["columns"]] == ["empty", "empty"]


def test_custom_settings(tmp_path):
    config = tmp_path / "custom.yaml"
    config.write_text(
        'semantic_ratio: 0.6\ncategory_ratio: 0.75\nmissing_tokens: ["skip"]\ndate_formats: ["%m.%d.%Y"]',
        encoding="utf-8",
    )
    settings = load_config(config)
    assert infer_column(["12.31.2025", "SKIP"], settings)["type_counts"] == {"date": 1}
    assert infer_column(["A-03", "A-05", "unknown"], settings)["semantic"] == "id"
    assert infer_column(["a", "a", "b"], settings)["type"] == "categorical"


def test_failed_run_preserves_report(tmp_path):
    target = tmp_path / "metadata_report.json"
    target.write_text("existing", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "pipeline.py"), "--input", "missing.csv", "--output", str(tmp_path)],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode == 2
    assert "Gagal:" in result.stderr
    assert target.read_text(encoding="utf-8") == "existing"


def test_invalid_config(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        load_config(config)

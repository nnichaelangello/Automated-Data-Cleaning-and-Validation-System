import csv
import io
import json
import secrets
import zipfile
from pathlib import Path
from shutil import rmtree
from xml.etree.ElementTree import ParseError

import pandas as pd
from sklearn.datasets import load_diabetes, load_iris
from xlrd import XLRDError

from src.profiling.metadata import load_config
from src.workflow.data import load_dataset
from src.workflow.engine import plan, run
from src.workflow.methods import catalog


def initialize(server):
    server.datasets = {}
    server.workflows = {}


def get_result(handler, path):
    if path == "api/catalog":
        handler.json_reply(catalog())
        return True
    parts = path.split("/")
    if len(parts) != 3 or parts[0] != "workflow-results":
        return False
    output = handler.server.workflows.get(parts[1])
    if output is None or parts[2] not in output["files"]:
        handler.send_error(404)
    else:
        name = parts[2]
        png = name.endswith(".png")
        handler.reply(
            (handler.server.storage / parts[1] / name).read_bytes(),
            "image/png" if png else "application/octet-stream",
            attachment=None if png else name,
        )
    return True


def read_upload(handler, expected, limit):
    if handler.headers.get_content_type() != expected:
        raise ValueError("Format permintaan tidak sesuai.")
    size = int(handler.headers.get("Content-Length", -1))
    if not 0 <= size <= limit:
        raise ValueError("Ukuran unggahan melebihi batas.")
    return handler.rfile.read(size)


def import_data(handler, params, listing):
    raw = read_upload(handler, "application/octet-stream", 8 * 1024 * 1024)
    name = params.get("name", ["dataset.csv"])[0]
    sample = params.get("sample", [""])[0]
    if sample:
        if sample not in ("iris", "diabetes"):
            raise ValueError("Dataset contoh tidak ditemukan.")
        example = (load_iris if sample == "iris" else load_diabetes)(as_frame=True)
        frame = example.frame.copy()
        if sample == "iris":
            frame["target"] = [example.target_names[value] for value in example.target]
        raw, name = frame.to_csv(index=False).encode(), sample + ".csv"
    if listing:
        suffix = Path(name).suffix.lower()
        if suffix not in (".xlsx", ".xls"):
            raise ValueError("Pilih workbook Excel.")
        if suffix == ".xlsx":
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if (
                    sum(item.file_size for item in archive.infolist())
                    > 96 * 1024 * 1024
                ):
                    raise ValueError("Workbook terlalu besar.")
        with pd.ExcelFile(
            io.BytesIO(raw), engine="openpyxl" if suffix == ".xlsx" else "xlrd"
        ) as book:
            handler.json_reply({"sheets": book.sheet_names})
        return
    frame, info = load_dataset(
        raw,
        name,
        load_config(handler.server.config_path),
        params.get("sheet", [None])[0],
        params.get("delimiter", ["auto"])[0],
    )
    key = secrets.token_hex(12)
    datasets = handler.server.datasets
    datasets[key] = frame, info
    if len(datasets) > 4:
        del datasets[next(iter(datasets))]
    handler.json_reply({**info, "id": key})


def handle(handler, path, params):
    folder = None
    try:
        if path in ("/api/dataset", "/api/sheets"):
            import_data(handler, params, path.endswith("sheets"))
            return
        payload = json.loads(read_upload(handler, "application/json", 256 * 1024))
        if not isinstance(payload, dict) or not isinstance(payload.get("dataset"), str):
            raise TypeError("Dataset diperlukan.")
        entry = handler.server.datasets.get(payload["dataset"])
        if entry is None:
            raise ValueError("Sesi dataset telah berakhir. Impor kembali dataset.")
        frame, info = entry
        recipe = payload.get("recipe")
        if path == "/api/check":
            _, rows, _, _ = plan(frame, info, recipe)
            handler.json_reply({"rows": len(rows)})
            return
        key = secrets.token_hex(12)
        folder = handler.server.storage / key
        folder.mkdir()
        report = run(frame, info, recipe, folder)
        runs = handler.server.workflows
        runs[key] = {"files": report["files"]}
        if len(runs) > 10:
            oldest = next(iter(runs))
            del runs[oldest]
            rmtree(handler.server.storage / oldest)
        folder = None
        handler.json_reply({**report, "id": key})
    except (
        ValueError,
        TypeError,
        KeyError,
        csv.Error,
        OSError,
        XLRDError,
        zipfile.BadZipFile,
        ParseError,
        IndexError,
        OverflowError,
    ) as error:
        handler.json_reply({"error": str(error) or "Data tidak dapat diproses."}, 400)
    finally:
        if folder is not None:
            rmtree(folder, ignore_errors=True)

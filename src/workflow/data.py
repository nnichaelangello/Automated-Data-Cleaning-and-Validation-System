import csv
import io
import zipfile
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from xlrd import XLRDError

from src.profiling.metadata import table_metadata
from src.profiling.profile import normalized_frame

ROLES = ("numeric", "categorical", "date", "text", "mixed", "empty")


def cell_text(value):
    if pd.isna(value):
        return ""
    if isinstance(value, (date, datetime)):
        return (
            value.isoformat(sep=" ")
            if isinstance(value, datetime) and value.time() != datetime.min.time()
            else value.strftime("%Y-%m-%d")
        )
    return str(value)


def load_dataset(raw, name, config, sheet=None, delimiter="auto"):
    suffix = Path(name).suffix.lower()
    sheets = []
    if suffix in (".xlsx", ".xls"):
        try:
            if suffix == ".xlsx":
                with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                    if (
                        sum(item.file_size for item in archive.infolist())
                        > 96 * 1024 * 1024
                    ):
                        raise ValueError("Workbook terlalu besar setelah diekstrak.")
            with pd.ExcelFile(
                io.BytesIO(raw), engine="openpyxl" if suffix == ".xlsx" else "xlrd"
            ) as book:
                sheets = book.sheet_names
                sheet = sheets[0] if sheet is None else sheet
                if sheet not in sheets:
                    raise ValueError("Worksheet tidak ditemukan.")
                grid = book.parse(
                    sheet, header=None, dtype=object, keep_default_na=False
                )
            records = [
                [cell_text(value) for value in row]
                for row in grid.itertuples(index=False, name=None)
            ]
        except (zipfile.BadZipFile, KeyError, XLRDError, IndexError, OSError) as error:
            raise ValueError(
                "Workbook rusak atau format Excel tidak sesuai."
            ) from error
    elif suffix == ".csv":
        text = raw.decode("utf-8-sig")
        if delimiter == "auto":
            try:
                delimiter = (
                    csv.Sniffer().sniff(text[:16384], delimiters=",;\t|").delimiter
                )
            except csv.Error:
                delimiter = ","
        if delimiter not in [",", ";", "\t", "|"]:
            raise ValueError("Pemisah CSV tidak dikenal.")
        records = [
            row
            for row in csv.reader(
                io.StringIO(text, newline=""), delimiter=delimiter, strict=True
            )
            if row
        ]
    else:
        raise ValueError("Gunakan CSV, XLSX, atau XLS.")
    if not records:
        raise ValueError("Dataset kosong.")
    names = [value.strip() for value in records[0]]
    if not all(names) or len(set(names)) != len(names):
        raise ValueError("Setiap header harus unik dan terisi.")
    if len(names) > 256 or len(records) > 100001 or len(names) * len(records) > 1500000:
        raise ValueError(
            "Batas per worksheet adalah 256 kolom, 100.000 baris, dan 1,5 juta sel."
        )
    rows = records[1:]
    if any(len(row) != len(names) for row in rows):
        raise ValueError("Lebar baris tidak sama dengan header.")
    extended = {
        **config,
        "date_formats": list(
            dict.fromkeys(
                [*config["date_formats"], "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"]
            )
        ),
    }
    frame = normalized_frame(names, rows, extended)
    schema = table_metadata(names, rows, extended)["columns"]
    for col in schema:
        values = frame[col["name"]].dropna()
        col["unique"] = int(values.nunique())
        col["valid"] = len(values)
        col["min_class"] = int(values.value_counts().min()) if len(values) else 0
    return frame, {
        "name": name,
        "rows": len(frame),
        "columns": schema,
        "sheet": sheet,
        "sheets": sheets,
        "preview": frame.head(8).values.tolist(),
        "date_formats": extended["date_formats"],
    }


def as_dates(series, formats):
    result = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    for pattern in formats:
        missing = result.isna() & series.notna()
        if not missing.any():
            break
        parsed = pd.to_datetime(
            series[missing], format=pattern, errors="coerce", utc=True
        )
        result.loc[missing] = parsed.dt.tz_convert(None)
    return result


def typed_frame(frame, info, overrides):
    roles = {col["name"]: col["type"] for col in info["columns"]}
    if not isinstance(overrides, dict) or set(overrides) - set(roles):
        raise ValueError("Kolom override tidak ditemukan.")
    roles.update(overrides)
    data = frame.copy()
    for name, role in roles.items():
        if role not in ROLES:
            raise ValueError("Tipe kolom tidak dikenal.")
        if role == "numeric":
            data[name] = pd.to_numeric(frame[name], errors="coerce").replace(
                [np.inf, -np.inf], np.nan
            )
        elif role == "date":
            data[name] = as_dates(frame[name], info["date_formats"])
        if data[name].isna().sum() > frame[name].isna().sum() or (
            role == "empty" and frame[name].notna().any()
        ):
            raise ValueError(f"Nilai pada {name} tidak cocok dengan tipe {role}.")
    return data, roles

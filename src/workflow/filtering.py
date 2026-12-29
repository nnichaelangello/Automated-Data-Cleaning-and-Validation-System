import math
import operator

import pandas as pd

FILTERS = {
    "equal": ("Sama dengan", "numeric categorical text mixed date"),
    "different": ("Berbeda dari", "numeric categorical text mixed date"),
    "above": ("Lebih besar / sesudah", "numeric date"),
    "below": ("Lebih kecil / sebelum", "numeric date"),
    "contains": ("Mengandung teks", "text categorical mixed"),
    "missing": ("Kosong", "numeric categorical text mixed date empty"),
    "present": ("Terisi", "numeric categorical text mixed date empty"),
}


def filter_rows(data, roles, filters):
    if not isinstance(filters, list) or len(filters) > 12:
        raise ValueError("Gunakan maksimal 12 filter.")
    mask = pd.Series(True, index=data.index)
    comparisons = {
        "equal": operator.eq,
        "different": operator.ne,
        "above": operator.gt,
        "below": operator.lt,
    }
    for rule in filters:
        if not isinstance(rule, dict):
            raise TypeError("Filter tidak valid.")
        name, method = rule.get("column"), rule.get("method")
        if (
            name not in roles
            or method not in FILTERS
            or roles[name] not in FILTERS[method][1].split()
        ):
            raise ValueError("Filter tidak sesuai dengan tipe kolom.")
        values = data[name]
        if method == "missing":
            selected = values.isna()
        elif method == "present":
            selected = values.notna()
        else:
            value = rule.get("value")
            if not isinstance(value, str) or not value:
                raise ValueError("Isi nilai pembanding untuk filter.")
            if roles[name] == "numeric":
                value = float(value)
                if not math.isfinite(value):
                    raise ValueError("Nilai filter harus numerik terhingga.")
            elif roles[name] == "date":
                value = pd.to_datetime(
                    value, format="ISO8601", errors="raise", utc=True
                ).tz_convert(None)
            if method == "contains":
                selected = values.str.contains(value, case=False, regex=False, na=False)
            else:
                selected = comparisons[method](values, value) & values.notna()
        mask &= selected
    return data.loc[mask]

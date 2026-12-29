import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import KNNImputer, SimpleImputer
from sklearn.preprocessing import (
    MaxAbsScaler,
    MinMaxScaler,
    OneHotEncoder,
    OrdinalEncoder,
    RobustScaler,
    StandardScaler,
)

from src.workflow.methods import PREP


class Preparation:
    def __init__(self, roles, choices):
        self.roles = roles
        self.options = {name: choices.get(name, "keep") for name in PREP}
        if set(choices) - set(PREP):
            raise ValueError("Tahap preprocessing tidak dikenal.")
        for key, value in self.options.items():
            role, label, options = PREP[key]
            if value not in options or (value != "keep" and role not in roles.values()):
                raise ValueError(f"{label} memerlukan fitur {role} yang sesuai.")
        self.numeric = [name for name, role in roles.items() if role == "numeric"]
        self.imputer = None
        self.bounds = None
        self.scaler = None
        self.category = {}
        self.vectorizers = {}

    def numeric_values(self, frame, fit):
        values = frame[self.numeric].astype(float)
        if not self.numeric:
            return values
        method = self.options["impute"]
        if fit and method != "keep":
            models = {
                "median": SimpleImputer(strategy="median"),
                "mean": SimpleImputer(strategy="mean"),
                "mode": SimpleImputer(strategy="most_frequent"),
                "zero": SimpleImputer(strategy="constant", fill_value=0),
                "knn": KNNImputer(n_neighbors=min(5, len(values))),
            }
            self.imputer = (
                models[method].set_params(keep_empty_features=True).fit(values)
            )
        if self.imputer:
            values = pd.DataFrame(
                self.imputer.transform(values), index=frame.index, columns=self.numeric
            )
        clip = self.options["clip"]
        if fit and clip == "iqr":
            low, high = values.quantile(0.25), values.quantile(0.75)
            self.bounds = low - 1.5 * (high - low), high + 1.5 * (high - low)
        elif fit and clip == "percentile":
            self.bounds = values.quantile(0.01), values.quantile(0.99)
        if self.bounds is not None:
            values = values.clip(*self.bounds, axis=1)
        transform = self.options["transform"]
        if transform == "log":
            values = np.sign(values) * np.log1p(values.abs())
        elif transform == "sqrt":
            values = np.sign(values) * np.sqrt(values.abs())
        scale = self.options["scale"]
        if fit and scale != "keep":
            factory = {
                "standard": StandardScaler,
                "minmax": MinMaxScaler,
                "robust": RobustScaler,
                "maxabs": MaxAbsScaler,
            }
            self.scaler = factory[scale]().fit(values)
        if self.scaler:
            values = pd.DataFrame(
                self.scaler.transform(values), index=frame.index, columns=self.numeric
            )
        return values

    def category_values(self, series, fit):
        name = series.name
        encoding = self.options["encoding"]
        if fit:
            modes = series.dropna().mode()
            missing = "(kosong)"
            while missing in set(series.dropna()):
                missing += "_"
            fill = (
                modes.iloc[0]
                if self.options["category_fill"] == "mode" and len(modes)
                else missing
            )
            values = series.fillna(fill)
            model = None
            if encoding == "onehot":
                model = OneHotEncoder(
                    handle_unknown="ignore", sparse_output=False, max_categories=48
                ).fit(values.to_frame())
            elif encoding == "ordinal":
                model = OrdinalEncoder(
                    handle_unknown="use_encoded_value", unknown_value=-1
                ).fit(values.to_frame())
            frequencies = values.value_counts(normalize=True)
            self.category[name] = fill, model, frequencies
        fill, model, frequencies = self.category[name]
        values = series.fillna(fill)
        if encoding == "keep":
            return (
                series if self.options["category_fill"] == "keep" else values
            ).to_frame()
        if encoding == "frequency":
            return values.map(frequencies).fillna(0).to_frame(name + " · frekuensi")
        transformed = model.transform(values.to_frame())
        return pd.DataFrame(
            transformed, index=series.index, columns=model.get_feature_names_out([name])
        )

    def apply(self, frame, fit=False):
        numeric = self.numeric_values(frame, fit)
        parts = []
        width = 0
        for name, role in self.roles.items():
            series = frame[name]
            if role == "numeric":
                block = numeric[[name]]
            elif role == "categorical":
                block = self.category_values(series, fit)
            elif role == "date" and self.options["dates"] == "calendar":
                block = pd.DataFrame(
                    {
                        name + " · " + part: getattr(series.dt, part)
                        for part in ("year", "month", "day", "dayofweek")
                    }
                )
            elif role == "date" and self.options["dates"] == "epoch":
                block = (
                    (series - pd.Timestamp("1970-01-01")) / pd.Timedelta(days=1)
                ).to_frame(name + " · hari")
            elif role == "text" and self.options["text"] != "keep":
                values = series.fillna("")
                if self.options["text"] == "length":
                    block = pd.DataFrame(
                        {
                            name + " · karakter": values.str.len(),
                            name + " · kata": values.str.split().str.len(),
                        }
                    )
                else:
                    if fit:
                        vectorizer = TfidfVectorizer(
                            max_features=64, analyzer="char", ngram_range=(1, 2)
                        )
                        self.vectorizers[name] = (
                            vectorizer.fit(values) if values.str.len().sum() else None
                        )
                    vectorizer = self.vectorizers[name]
                    block = pd.DataFrame(index=series.index)
                    if vectorizer:
                        block = pd.DataFrame(
                            vectorizer.transform(values).toarray(),
                            index=series.index,
                            columns=[
                                name + " · " + token
                                for token in vectorizer.get_feature_names_out()
                            ],
                        )
            else:
                block = series.to_frame()
            width += len(block.columns)
            if width * len(frame) > 4000000:
                raise ValueError(
                    "Hasil transformasi melebihi empat juta sel. Kurangi fitur atau pilih encoding lain."
                )
            parts.append(block)
        result = pd.concat(parts, axis=1)
        if not result.columns.is_unique:
            raise ValueError(
                "Nama fitur hasil transformasi bertabrakan. Kurangi fitur yang dipilih."
            )
        return result

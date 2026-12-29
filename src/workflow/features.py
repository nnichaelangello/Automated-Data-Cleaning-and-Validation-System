import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

from src.workflow.methods import PREP
from src.workflow.prepare import Preparation


class FeaturePipeline:
    def __init__(self, roles, recipe):
        defaults = recipe.get("preprocessing", {})
        Preparation(roles, defaults)
        overrides = recipe.get("column_options", {})
        if not isinstance(overrides, dict) or set(overrides) - set(roles):
            raise ValueError("Pengaturan kolom harus memakai fitur yang dipilih.")
        self.reduction = recipe.get("reduction", "keep")
        if self.reduction not in ("keep", "pca2", "pca95"):
            raise ValueError("Reduksi dimensi tidak dikenal.")
        groups = {}
        self.settings = {}
        for name, role in roles.items():
            specific = overrides.get(name, {})
            relevant = {
                key for key, (required, _, _) in PREP.items() if required == role
            }
            if not isinstance(specific, dict) or set(specific) - relevant:
                raise ValueError(f"Transformasi tidak sesuai untuk {name}.")
            choices = {
                key: specific.get(key, defaults.get(key, "keep"))
                for key in sorted(relevant)
            }
            if not all(isinstance(value, str) for value in choices.values()):
                raise ValueError("Pengaturan kolom tidak valid.")
            self.settings[name] = choices
            groups.setdefault(tuple(choices.items()), {})[name] = role
        self.blocks = [
            Preparation(features, dict(options)) for options, features in groups.items()
        ]
        self.pca = None

    def apply(self, frame, fit=False):
        blocks = [block.apply(frame, fit) for block in self.blocks]
        result = pd.concat(blocks, axis=1)
        if not result.columns.is_unique or result.size > 4000000:
            raise ValueError(
                "Nama fitur bertabrakan atau hasil melebihi empat juta sel."
            )
        if self.reduction == "keep":
            return result
        if (
            not all(pd.api.types.is_numeric_dtype(kind) for kind in result.dtypes)
            or not np.isfinite(result.to_numpy(dtype=float)).all()
        ):
            raise ValueError("PCA membutuhkan fitur numerik lengkap.")
        if fit:
            if min(result.shape) < 2 or not (result.nunique() > 1).any():
                raise ValueError(
                    "PCA memerlukan variasi, minimal dua fitur hasil dan dua baris latih."
                )
            self.pca = PCA(
                n_components=2 if self.reduction == "pca2" else 0.95, svd_solver="full"
            ).fit(result)
        values = self.pca.transform(result)
        return pd.DataFrame(
            values,
            index=frame.index,
            columns=[f"PC{index + 1}" for index in range(values.shape[1])],
        )

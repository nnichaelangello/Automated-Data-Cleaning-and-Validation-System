import math

PARAMETERS = {
    "n_estimators": ("Jumlah pohon", 100, 10, 300, 1),
    "max_depth": ("Kedalaman maksimum", 5, 1, 40, 1),
    "n_neighbors": ("Jumlah tetangga", 5, 1, 100, 1),
    "C": ("Regularisasi C", 1.0, 0.01, 100, 0.01),
    "alpha": ("Penalti alpha", 1.0, 0.001, 100, 0.001),
    "eps": ("Radius tetangga", 0.5, 0.001, 100, 0.001),
    "min_samples": ("Minimum anggota", 5, 2, 100, 1),
    "learning_rate": ("Learning rate", 0.1, 0.01, 1, 0.01),
}
BY_MODEL = {
    "tree": ("max_depth",),
    "forest": ("n_estimators", "max_depth"),
    "extra": ("n_estimators", "max_depth"),
    "boost": ("n_estimators", "learning_rate"),
    "knn": ("n_neighbors",),
    "logistic": ("C",),
    "svm": ("C",),
    "ridge": ("alpha",),
    "lasso": ("alpha",),
    "dbscan": ("eps", "min_samples"),
}


def validate_params(key, values, size):
    if not isinstance(values, dict) or set(values) - set(BY_MODEL.get(key, ())):
        raise ValueError("Parameter tidak sesuai dengan algoritme.")
    for name, value in values.items():
        _, _, minimum, maximum, step = PARAMETERS[name]
        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not minimum <= value <= maximum
            or (step == 1 and type(value) != int)
        ):
            raise ValueError(f"Nilai parameter {name} tidak valid.")
        if name == "n_neighbors" and value > size:
            raise ValueError("Jumlah tetangga melebihi ukuran data latih terkecil.")

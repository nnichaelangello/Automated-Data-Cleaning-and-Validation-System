from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.ensemble import (
    ExtraTreesClassifier,
    ExtraTreesRegressor,
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import Lasso, LinearRegression, LogisticRegression, Ridge
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.svm import SVC, SVR
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from src.workflow.filtering import FILTERS
from src.workflow.parameters import BY_MODEL, PARAMETERS

PREP = {
    "impute": (
        "numeric",
        "Imputasi numerik",
        {
            "keep": "Tanpa imputasi",
            "median": "Median",
            "mean": "Rata-rata",
            "mode": "Modus",
            "zero": "Nol",
            "knn": "KNN",
        },
    ),
    "clip": (
        "numeric",
        "Penanganan outlier",
        {
            "keep": "Pertahankan",
            "iqr": "Batasi pagar IQR",
            "percentile": "Winsor 1–99%",
        },
    ),
    "transform": (
        "numeric",
        "Transformasi distribusi",
        {"keep": "Tanpa transformasi", "log": "Log bertanda", "sqrt": "Akar bertanda"},
    ),
    "scale": (
        "numeric",
        "Penskalaan",
        {
            "keep": "Tanpa penskalaan",
            "standard": "Standard scaler",
            "minmax": "Min–max",
            "robust": "Robust scaler",
            "maxabs": "Max absolute",
        },
    ),
    "category_fill": (
        "categorical",
        "Imputasi kategori",
        {
            "keep": "Pertahankan kosong",
            "mode": "Modus",
            "constant": "Kategori kosong terpisah",
        },
    ),
    "encoding": (
        "categorical",
        "Encoding kategori",
        {
            "keep": "Pertahankan kategori",
            "onehot": "One-hot",
            "ordinal": "Ordinal",
            "frequency": "Frekuensi",
        },
    ),
    "dates": (
        "date",
        "Fitur tanggal",
        {
            "keep": "Pertahankan tanggal",
            "calendar": "Tahun, bulan, hari, hari pekan",
            "epoch": "Hari sejak 1970",
        },
    ),
    "text": (
        "text",
        "Representasi teks",
        {
            "keep": "Pertahankan teks",
            "length": "Panjang dan jumlah kata",
            "tfidf": "TF-IDF",
        },
    ),
}
MODELS = {
    "classification": {
        "logistic": ("Regresi logistik", LogisticRegression),
        "tree": ("Decision tree", DecisionTreeClassifier),
        "forest": ("Random forest", RandomForestClassifier),
        "extra": ("Extra trees", ExtraTreesClassifier),
        "boost": ("Gradient boosting", GradientBoostingClassifier),
        "knn": ("K-nearest neighbors", KNeighborsClassifier),
        "svm": ("Support vector classifier", SVC),
        "bayes": ("Gaussian naive Bayes", GaussianNB),
    },
    "regression": {
        "linear": ("Regresi linear", LinearRegression),
        "ridge": ("Ridge", Ridge),
        "lasso": ("Lasso", Lasso),
        "tree": ("Decision tree", DecisionTreeRegressor),
        "forest": ("Random forest", RandomForestRegressor),
        "extra": ("Extra trees", ExtraTreesRegressor),
        "boost": ("Gradient boosting", GradientBoostingRegressor),
        "knn": ("K-nearest neighbors", KNeighborsRegressor),
        "svm": ("Support vector regression", SVR),
    },
    "clustering": {
        "kmeans": ("K-means", KMeans),
        "agglomerative": ("Agglomerative", AgglomerativeClustering),
        "dbscan": ("DBSCAN", DBSCAN),
    },
}
CHARTS = {
    "missing": ("Sel kosong per kolom", []),
    "correlation": ("Heatmap korelasi Pearson", ["numeric2"]),
    "spearman": ("Heatmap korelasi Spearman", ["numeric2"]),
    "histogram": ("Histogram", ["numeric"]),
    "box": ("Boxplot", ["numeric"]),
    "ecdf": ("Distribusi kumulatif", ["numeric"]),
    "scatter": ("Scatter plot", ["numeric", "numeric"]),
    "frequency": ("Frekuensi kategori", ["categorical"]),
    "group": ("Rata-rata per kategori", ["categorical", "numeric"]),
    "line": ("Tren waktu", ["date", "numeric"]),
    "crosstab": ("Tabulasi silang", ["categorical", "categorical"]),
}


def catalog():
    return {
        "filters": {
            key: {"label": label, "roles": roles.split()}
            for key, (label, roles) in FILTERS.items()
        },
        "parameters": PARAMETERS,
        "model_parameters": BY_MODEL,
        "prep": {
            key: {"role": role, "label": label, "choices": choices}
            for key, (role, label, choices) in PREP.items()
        },
        "models": {
            task: {key: item[0] for key, item in options.items()}
            for task, options in MODELS.items()
        },
        "charts": {
            key: {"label": label, "axes": axes} for key, (label, axes) in CHARTS.items()
        },
    }

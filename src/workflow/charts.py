import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from src.workflow.methods import CHARTS


def figure(title):
    fig = Figure(figsize=(7.6, 4.5), constrained_layout=True)
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    ax.set_title(title, loc="left", fontweight="bold", pad=15)
    return fig, ax


def plot_eda(data, roles, spec, path):
    if not isinstance(spec, dict) or spec.get("kind") not in CHARTS:
        raise ValueError("Grafik tidak dikenal.")
    kind = spec["kind"]
    label, axes = CHARTS[kind]
    fields = spec.get("columns", [])
    nums = [name for name in data if roles[name] == "numeric"]
    if axes == ["numeric2"]:
        if len(nums) < 2:
            raise ValueError("Korelasi memerlukan dua kolom numerik.")
        axes = []
    if (
        not isinstance(fields, list)
        or len(fields) != len(axes)
        or len(set(fields)) != len(fields)
        or any(roles.get(name) != role for name, role in zip(fields, axes))
    ):
        raise ValueError(f"Pilih kolom berbeda dengan tipe yang sesuai untuk {label}.")
    title = label + (" · " + " / ".join(fields) if fields else "")
    fig, ax = figure(title)
    selected = data[fields].dropna() if fields else data
    if selected.empty:
        raise ValueError(f"Tidak ada nilai lengkap untuk {label}.")
    x = selected.iloc[:, 0]
    if kind == "missing":
        fraction = data.isna().mean().sort_values(ascending=False).head(20) * 100
        ax.barh(fraction.index, fraction.values, color="mediumpurple")
        ax.set_xlabel("Sel kosong (%)")
    elif kind in ("correlation", "spearman"):
        cols = nums[:20]
        matrix = data[cols].corr(method="spearman" if kind == "spearman" else "pearson")
        image = ax.imshow(matrix, cmap="coolwarm", vmin=-1, vmax=1)
        ax.set_xticks(range(len(cols)), cols, rotation=50, ha="right")
        ax.set_yticks(range(len(cols)), cols)
        fig.colorbar(image, ax=ax)
    elif kind == "histogram":
        ax.hist(x, bins="sturges", color="mediumpurple", edgecolor="white")
    elif kind == "box":
        ax.boxplot(x, orientation="horizontal")
    elif kind == "ecdf":
        ax.step(np.sort(x), np.arange(1, len(x) + 1) / len(x))
    elif kind == "frequency":
        counts = x.value_counts().head(20)
        ax.barh(counts.index.astype(str), counts.values, color="mediumpurple")
    elif kind == "group":
        means = selected.groupby(fields[0])[fields[1]].mean().nlargest(20)
        ax.barh(means.index.astype(str), means.values, color="mediumpurple")
    elif kind == "crosstab":
        top = [selected[name].value_counts().head(15).index for name in fields]
        cross = pd.crosstab(x, selected.iloc[:, 1]).reindex(
            index=top[0], columns=top[1], fill_value=0
        )
        fig.colorbar(ax.imshow(cross, cmap="Purples", aspect="auto"), ax=ax)
        ax.set_xticks(range(len(cross.columns)), cross.columns, rotation=45, ha="right")
        ax.set_yticks(range(len(cross)), cross.index)
    elif kind == "scatter":
        ax.scatter(x, selected.iloc[:, 1], alpha=0.65, color="slateblue")
    elif kind == "line":
        trend = selected.groupby(fields[0])[fields[1]].mean().sort_index()
        ax.plot(trend.index, trend.values, color="slateblue")
        fig.autofmt_xdate()
    if fields and kind not in ("group", "frequency", "crosstab"):
        ax.set_xlabel(fields[0])
        if len(fields) == 2:
            ax.set_ylabel(fields[1])
    fig.savefig(path, dpi=110)
    return title

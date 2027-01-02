"""Publication figures from computed results only. Palette: validated reference palette, fixed slot order."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .common import FIGURES

BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
SERIES = [BLUE, ORANGE, AQUA]
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK, "xtick.color": MUTED,
    "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "lines.linewidth": 2,
    "legend.frameon": False, "svg.fonttype": "none", "pdf.fonttype": 42, "figure.constrained_layout.use": True,
})


def save(fig, name: str) -> list[str]:
    FIGURES.mkdir(exist_ok=True)
    out = []
    for ext in ("png", "svg", "pdf", "tiff"):
        path = FIGURES / f"{name}.{ext}"
        kwargs = {"pil_kwargs": {"compression": "tiff_lzw"}} if ext == "tiff" else {}
        fig.savefig(path, dpi=300 if ext in ("png", "tiff") else None, bbox_inches="tight", facecolor="white", **kwargs)
        out.append(f"figures/{name}.{ext}")
    plt.close(fig)
    return out


def dot_interval(name: str, labels: list[str], estimates: list[float], intervals: list, xlabel: str, title: str,
                 reference: float | None = None, log: bool = False) -> list[str]:
    """One series: estimate with 95% interval per category."""
    fig, ax = plt.subplots(figsize=(6.4, 0.34 * len(labels) + 1.2))
    y = list(range(len(labels)))[::-1]
    for yi, est, ci in zip(y, estimates, intervals):
        if ci:
            ax.plot(ci, [yi, yi], color=BLUE, linewidth=2, solid_capstyle="round")
        ax.plot(est, yi, "o", color=BLUE, markersize=7, markeredgecolor="white", markeredgewidth=1.2)
    if reference is not None:
        ax.axvline(reference, color=MUTED, linewidth=1, linestyle="--")
    if log:
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_yticks(y, labels)
    ax.set_xlabel(xlabel)
    ax.set_title(title, loc="left", fontsize=10)
    ax.grid(axis="y", visible=False)
    return save(fig, name)


def lines(name: str, series: list[tuple], xlabel: str, ylabel: str, title: str, step: bool = False,
          vline: float | None = None, ylim=None, diagonal: bool = False) -> list[str]:
    """series = [(label, x, y, band_or_None)], at most three, palette slots in fixed order."""
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    for (label, x, y, band), color in zip(series, SERIES):
        ax.plot(x, y, color=color, label=label, drawstyle="steps-post" if step else "default")
        if band:
            ax.fill_between(x, band[0], band[1], color=color, alpha=0.15, linewidth=0, step="post" if step else None)
    if vline is not None:
        ax.axvline(vline, color=MUTED, linewidth=1, linestyle="--")
    if diagonal:
        ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle="--")
    if ylim:
        ax.set_ylim(*ylim)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title, loc="left", fontsize=10)
    if len(series) > 1:
        ax.legend()
    return save(fig, name)

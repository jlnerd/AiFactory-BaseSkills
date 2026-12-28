"""Publication-quality figures rendered twice: dark and light.

Each figure is drawn once per theme and saved as SVG (for the report) and PNG
(so a reviewer can look at it). Import from your report's figure script:

    sys.path.insert(0, "<skill>/scripts")
    from figures import save_themed, interval_plot

The backgrounds are pitch black and white; ``use_surfaces`` sets them to a docs site's own.

Palette: fixed categorical order, checked for colour-vision deficiency on
white (#ffffff) and pitch black (#000000). The first three colours are safe in
any pairing; with more series, markers and line styles carry identity too.
Some light-mode colours are under 3:1 contrast, so keep direct labels and ship
the data table (``data=``).
"""

from __future__ import annotations

import csv
import dataclasses
import re
from pathlib import Path
from typing import Callable, Mapping, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


@dataclasses.dataclass(frozen=True)
class Theme:
    name: str
    surface: str
    ink: str
    muted: str
    grid: str
    axis: str
    series: tuple[str, ...]

    def color(self, index: int) -> str:
        """Colour for series ``index``. Colour follows the method, never its rank."""
        if not 0 <= index < len(self.series):
            raise ValueError("more than 8 series: use small multiples or group into 'Other'")
        return self.series[index]


LIGHT = Theme(
    "light", "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2",
    ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"),
)
DARK = Theme(
    "dark", "#000000", "#efefef", "#9c9c9c", "#262626", "#474747",
    ("#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"),
)
THEMES = (LIGHT, DARK)


def use_surfaces(light: str | None = None, dark: str | None = None) -> None:
    """Set the figure backgrounds (hex), e.g. to the ``bg`` values docs_theme.py prints."""
    global LIGHT, DARK, THEMES
    for value in (light, dark):
        if value is not None and not re.fullmatch(r"#(?:[0-9a-fA-F]{3}){1,2}", value):
            raise ValueError(f"a figure background must be a hex colour, not {value!r}")
    LIGHT = dataclasses.replace(LIGHT, surface=light or LIGHT.surface)
    DARK = dataclasses.replace(DARK, surface=dark or DARK.surface)
    THEMES = (LIGHT, DARK)


MARKERS = ("o", "s", "^", "D", "v", "P", "X", "*")
LINESTYLES = ("-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1)), (0, (1, 1)), (0, (7, 2)))


def _rc(theme: Theme, salt: str) -> dict:
    return {
        "figure.facecolor": theme.surface,
        "axes.facecolor": theme.surface,
        "savefig.facecolor": theme.surface,
        "text.color": theme.ink,
        "axes.labelcolor": theme.muted,
        "axes.edgecolor": theme.axis,
        "xtick.color": theme.axis,
        "ytick.color": theme.axis,
        "xtick.labelcolor": theme.muted,
        "ytick.labelcolor": theme.muted,
        "grid.color": theme.grid,
        "grid.linewidth": 0.8,
        "axes.grid": True,
        "axes.axisbelow": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 10,
        "axes.titlesize": 11,
        "lines.linewidth": 2.0,
        "lines.markersize": 6,
        "legend.frameon": False,
        "figure.dpi": 100,
        "savefig.dpi": 200,
        "svg.hashsalt": salt,  # same input, same SVG bytes
    }


def picture_snippet(name: str, alt: str, figures_dir: str = "figures") -> str:
    """Markdown/HTML showing the light SVG to light-mode readers, else the dark one."""
    alt = alt.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    return (
        "<picture>\n"
        f'  <source media="(prefers-color-scheme: light)" srcset="{figures_dir}/{name}-light.svg">\n'
        f'  <source media="(prefers-color-scheme: dark)" srcset="{figures_dir}/{name}-dark.svg">\n'
        f'  <img alt="{alt}" src="{figures_dir}/{name}-dark.svg">\n'
        "</picture>"
    )


def save_themed(
    name: str,
    draw: Callable[[plt.Axes, Theme], None],
    out_dir: str | Path,
    *,
    data: Sequence[Mapping[str, object]] | None = None,
    figsize: tuple[float, float] = (6.4, 3.8),
) -> list[Path]:
    """Call ``draw(ax, theme)`` for both themes; write SVG, PNG and optional CSV.

    ``data`` is the plotted numbers, written next to the figure as ``<name>.csv``
    so every value can be traced and read without seeing colour.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for theme in THEMES:
        with plt.rc_context(_rc(theme, name)):
            fig, ax = plt.subplots(figsize=figsize, layout="constrained")
            try:
                draw(ax, theme)
                for suffix, meta in (("svg", {"Date": None}), ("png", {})):
                    path = out / f"{name}-{theme.name}.{suffix}"
                    fig.savefig(path, metadata=meta)
                    written.append(path)
            finally:
                plt.close(fig)
    if data:
        path = out / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
        written.append(path)
    return written


def _stack(values: Sequence[float], every_row: Sequence[Sequence[float]]) -> tuple[list[float], list[float]]:
    """Values with a downward offset for each near-coincident one, so none hides."""
    flat = [v for row in every_row for v in row]
    tolerance = (max(flat) - min(flat)) * 0.012
    groups: list[list[float]] = []
    for value in sorted(values):
        if groups and value - groups[-1][0] <= tolerance:
            groups[-1].append(value)
        else:
            groups.append([value])
    step = min(0.09, 0.5 / max(len(group) for group in groups))
    return ([v for group in groups for v in group],
            [i * step for group in groups for i in range(len(group))])


def interval_plot(
    labels: Sequence[str],
    estimates: Sequence[float],
    lows: Sequence[float],
    highs: Sequence[float],
    *,
    xlabel: str,
    reference: float | None = None,
    reference_label: str = "",
    fmt: str = "{:.3f}",
    points: Sequence[Sequence[float]] | None = None,
    colors: Sequence[int] | None = None,
):
    """Dot-and-interval plot: the default for "method A vs method B" results.

    Use it instead of bars: the axis need not start at zero and the uncertainty
    is the visual subject. ``reference`` draws a dashed line (zero for paired
    differences, or a published baseline). ``points`` adds the individual runs
    under each row, stacked so that equal values stay countable. ``colors`` gives
    each row the series index of its method, to match other figures.
    """

    def draw(ax: plt.Axes, theme: Theme) -> None:
        rows = range(len(labels))
        for row in rows:
            color = theme.color(colors[row] if colors else 0)
            ax.hlines(row, lows[row], highs[row], color=color, linewidth=2.5, capstyle="round")
            ax.plot(estimates[row], row, "o", color=color, markersize=8,
                    markeredgecolor=theme.surface, markeredgewidth=1.5)
            ax.annotate(fmt.format(estimates[row]), (estimates[row], row), xytext=(0, 7),
                        textcoords="offset points", ha="center", color=theme.ink, fontsize=9,
                        bbox={"facecolor": theme.surface, "edgecolor": "none", "pad": 1})
            if points:
                xs, ys = _stack(points[row], points)
                ax.plot(xs, [row + 0.18 + y for y in ys], "o", color=color, markersize=4,
                        markeredgecolor=theme.surface, markeredgewidth=0.5, linestyle="none")
        ax.set_yticks(list(rows), labels)
        ax.set_ylim(len(labels) - (0.2 if points else 0.5), -0.7)
        ax.set_xlabel(xlabel)
        ax.grid(axis="y", visible=False)
        if reference is not None:
            ax.axvline(reference, color=theme.muted, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
            if reference_label:
                ax.annotate(reference_label, (reference, 1), xycoords=("data", "axes fraction"),
                            xytext=(4, -10), textcoords="offset points", color=theme.muted, fontsize=9)

    return draw


def line_plot(
    series: Mapping[str, tuple[Sequence[float], Sequence[float], Sequence[float], Sequence[float]]],
    *,
    xlabel: str,
    ylabel: str,
    logx: bool = False,
):
    """Curves with uncertainty bands: ``{name: (x, centre, low, high)}``.

    Keep the dict order the same across figures so each method keeps its colour.
    """

    def draw(ax: plt.Axes, theme: Theme) -> None:
        for index, (label, (x, centre, low, high)) in enumerate(series.items()):
            color = theme.color(index)
            ax.fill_between(x, low, high, color=color, alpha=0.15, linewidth=0)
            ax.plot(x, centre, color=color, label=label, marker=MARKERS[index],
                    linestyle=LINESTYLES[index], markeredgecolor=theme.surface)
        if logx:
            ax.set_xscale("log")
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        if len(series) > 1:
            ax.legend(loc="best")

    return draw

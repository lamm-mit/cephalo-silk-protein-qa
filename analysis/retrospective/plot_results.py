"""Draw the follow-up figure in the style of the manuscript's performance and recall figures."""
import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
import numpy as np


def paper_font():
    installed = {font.name for font in font_manager.fontManager.ttflist}
    for family in ("Arial", "Helvetica", "Helvetica Neue"):
        if family in installed:
            return family
    raise RuntimeError("Install Arial or Helvetica to reproduce the manuscript typography.")


def plot(folder):
    with (folder / "similarity-subgroup-scores.csv").open() as f:
        subgroup = {(row["task"], row["group"]): row for row in csv.DictReader(f)
                    if row["profile"] == "general_only"}
    with (folder / "matched-pair-scores.csv").open() as f:
        matched = {row["task"]: row for row in csv.DictReader(f)}

    tasks = ("stability", "hydrophobicity", "pI")
    labels = ("Instability index", "Hydrophobicity", "Theoretical pI")
    green, blue, gray = "#378C4C", "#386BAD", "#777777"
    plt.rcParams.update({
        "font.family": paper_font(), "font.size": 21, "axes.titlesize": 26,
        "axes.titleweight": "bold", "axes.labelsize": 25, "xtick.labelsize": 21,
        "ytick.labelsize": 22, "axes.linewidth": 1, "pdf.fonttype": 42,
        "ps.fonttype": 42, "svg.fonttype": "none", "axes.grid": False,
    })
    fig = plt.figure(figsize=(17.2, 5.9), facecolor="white")
    grid = fig.add_gridspec(1, 3, left=0.145, right=0.935, bottom=0.20, top=0.73,
                            width_ratios=(1.05, 1.05, 0.045), wspace=0.27)
    a, b, cax = (fig.add_subplot(grid[0, i]) for i in range(3))

    for y, task in enumerate(tasks):
        for group, offset, marker in (("no_hit_at_90", -0.14, "o"), ("at_least_90", 0.14, "s")):
            row = subgroup[task, group]
            score, lo, hi = (100 * float(row[key]) for key in ("balanced_accuracy", "ba_ci_low", "ba_ci_high"))
            a.errorbar(score, y + offset, xerr=[[score - lo], [hi - score]], fmt=marker,
                       color=green, elinewidth=1.5, capsize=4.2, capthick=1.5, markersize=9,
                       markerfacecolor="white" if marker == "o" else green,
                       markeredgewidth=1.8, zorder=3)
        a.plot(50, y, "D", color=gray, markersize=7.7, zorder=2)
    a.set_title("a  Training-sequence similarity", loc="left", pad=16)
    a.set_yticks(range(3), labels)
    a.set_ylim(2.5, -0.5)
    a.set_xlim(-2, 102)
    a.set_xticks([0, 25, 50, 75, 100])
    a.set_xlabel("Balanced accuracy (%)")
    a.spines[["top", "right"]].set_visible(False)
    a.tick_params(axis="both", direction="out", length=4.5, width=1)

    counts = np.array([[int(matched[t][k]) for k in ("both_correct", "same_label", "both_reversed")]
                       for t in tasks])
    totals = counts.sum(axis=1)
    percentages = 100 * counts / totals[:, None]
    cmap = LinearSegmentedColormap.from_list("manuscript_blue", ["#ffffff", blue])
    heatmap = b.imshow(percentages, cmap=cmap, vmin=0, vmax=100, aspect="auto", interpolation="nearest")
    b.set_title("b  Opposite-label pairs", loc="left", pad=16)
    b.set_xticks(range(3), ["Both\ncorrect", "Same\nanswer", "Both\nwrong"])
    b.set_yticks([])
    b.set_xticks(np.arange(-0.5, 3, 1), minor=True)
    b.set_yticks(np.arange(-0.5, 3, 1), minor=True)
    b.grid(which="minor", color="white", linewidth=1.6)
    b.tick_params(axis="both", which="both", length=0)
    b.tick_params(axis="x", pad=9)
    for spine in b.spines.values():
        spine.set_visible(False)
    for i in range(3):
        for j in range(3):
            value = percentages[i, j]
            color = "white" if value >= 65 else "#111111"
            b.text(j, i - 0.16, f"{value:.1f}%", ha="center", va="center",
                   color=color, fontsize=24, fontweight="bold")
            b.text(j, i + 0.20, f"{counts[i, j]}/{totals[i]}", ha="center", va="center",
                   color=color, fontsize=19)
    colorbar = fig.colorbar(heatmap, cax=cax, ticks=np.arange(0, 101, 20))
    colorbar.outline.set_visible(False)
    colorbar.ax.tick_params(length=0, pad=4)
    colorbar.set_label("Pairs (%)", fontsize=23)

    handles = [
        Line2D([], [], marker="o", lw=0, color="#333333", markerfacecolor="white", markeredgewidth=1.8,
               markersize=9, label="No detected ≥90% match"),
        Line2D([], [], marker="s", lw=0, color="#333333", markerfacecolor="#333333",
               markersize=9, label="≥90% training match"),
        Line2D([], [], marker="D", lw=0, color=gray, markersize=8, label="Majority-class reference"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.52, 0.995), frameon=False,
               ncol=3, fontsize=20, columnspacing=1.45, handletextpad=0.45)
    fig.savefig(folder / "additional-controls.pdf", bbox_inches="tight", pad_inches=0.16)
    fig.savefig(folder / "additional-controls.png", dpi=160, bbox_inches="tight", pad_inches=0.16,
                facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path(__file__).resolve().parent)
    plot(parser.parse_args().results)

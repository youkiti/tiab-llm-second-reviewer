"""Figure 1 of the manuscript: four screening strategies and the reference.

Boxes and arrows show who reads the records, when human checking stops,
and which records proceed to full-text assessment. No results data are used.

Usage:
    python -B scripts/plot_strategies_figure1.py
    python -B scripts/plot_strategies_figure1.py --out docs/figures/strategies_figure1
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch  # noqa: E402

HUMAN = "#c6deed"
LLM = "#f6dfac"
INK = "#222222"
STRATEGY4_READERS = ("LLM (Jev)", "LLM (Qwen)")
OUT = Path(__file__).resolve().parents[1] / "docs" / "figures" / "strategies_figure1"


def box(ax, x, y, width, height, text, color="#f5f5f5"):
    patch = FancyBboxPatch(
        (x, y - height / 2), width, height,
        boxstyle="round,pad=0.015,rounding_size=0.035",
        facecolor=color, edgecolor=INK, linewidth=0.7,
    )
    ax.add_patch(patch)
    ax.text(x + width / 2, y, text, ha="center", va="center",
            fontsize=7, linespacing=1.15, color=INK)


def arrow(ax, start, end):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>",
                                mutation_scale=8, linewidth=0.8, color=INK))


def build_figure():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7})
    fig, ax = plt.subplots(figsize=(6.25, 5))
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set_xlim(0, 6.25)
    ax.set_ylim(0, 5)
    ax.axis("off")
    titles = [
        "Dual independent screening (reference)",
        "Strategy 1: second-reviewer strategy",
        "Strategy 2: audit strategies (2a, 2b)",
        "Strategy 3: set-depth rules",
        "Strategy 4: LLM-only screening",
    ]
    for i, title in enumerate(titles):
        top = 4.86 - i * 0.92
        y = top - 0.44
        ax.text(0.10, top, title, fontsize=8, fontweight="bold", va="top", color=INK)
        box(ax, 0.10, y, 0.58, 0.42, "All\nrecords")
        box(ax, 5.06, y, 1.08, 0.42, "Full-text\nassessment")
        if i in (0, 1, 4):
            readers = {
                0: [("Human A: reads every record", HUMAN), ("Human B: reads every record", HUMAN)],
                1: [("One human: reads every record", HUMAN), ("LLM: judges every record", LLM)],
                4: [(f"{name}: judges every record", LLM) for name in STRATEGY4_READERS],
            }[i]
            for offset, (text, color) in zip((0.15, -0.15), readers):
                box(ax, 1.04, y + offset, 2.65, 0.24, text, color)
                arrow(ax, (0.70, y), (1.02, y + offset))
                arrow(ax, (3.71, y + offset), (5.04, y))
            selected = "Flagged by\neither" if i == 4 else "Selected by\neither"
            ax.text(4.35, y + 0.12, selected, ha="center", va="bottom", fontsize=7)
        else:
            box(ax, 0.91, y, 0.82, 0.46, "LLM ranks\nall records", LLM)
            arrow(ax, (0.70, y), (0.89, y))
            if i == 2:
                text = ("Humans check down the ranking,\nincluding records the LLM rejected.\n"
                        "Stopping test: random sample of\nunchecked records decides when to stop.")
            else:
                text = ("Humans read the top of the ranking.\nDepth predicted from six review features.\n"
                        "No stopping test.")
            box(ax, 1.96, y, 2.84, 0.58, text, HUMAN)
            arrow(ax, (1.75, y), (1.94, y))
            arrow(ax, (4.82, y), (5.04, y))
            ax.text(5.60, y - 0.26, "Human-selected", ha="center", va="top", fontsize=7)
        effort = ["1.0", "0.5", "depends on the review", "depends on the review", "0"][i]
        ax.text(0.10, top - 0.77, f"Human effort: {effort}", fontsize=7, va="top", color=INK)
        if i < 4:
            ax.plot([0.10, 6.14], [top - 0.87, top - 0.87], color="#cccccc", linewidth=0.5)
    ax.legend(handles=[Patch(facecolor=HUMAN, edgecolor=INK, label="Human"),
                       Patch(facecolor=LLM, edgecolor=INK, label="LLM")],
              loc="lower right", bbox_to_anchor=(0.99, 0.006), ncol=2,
              frameon=False, fontsize=7, borderaxespad=0)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT,
                        help="output path without extension (.png and .svg are written)")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig = build_figure()
    for extension in ("png", "svg"):
        path = args.out.parent / f"{args.out.name}.{extension}"
        fig.savefig(path, dpi=300)
        print(f"Wrote {path}")
    plt.close(fig)


if __name__ == "__main__":
    main()

"""Figure 1 of the manuscript: what was observed or simulated, and the four screening strategies.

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


def box(ax, x, y, width, height, text, color="#f5f5f5", linestyle="solid"):
    patch = FancyBboxPatch(
        (x, y - height / 2), width, height,
        boxstyle="round,pad=0.015,rounding_size=0.035",
        facecolor=color, edgecolor=INK, linewidth=0.7, linestyle=linestyle,
    )
    ax.add_patch(patch)
    ax.text(x + width / 2, y, text, ha="center", va="center",
            fontsize=7, linespacing=1.15, color=INK)


def arrow(ax, start, end):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>",
                                mutation_scale=8, linewidth=0.8, color=INK))


def build_figure():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7})
    fig, ax = plt.subplots(figsize=(6.25, 7.05))
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set_xlim(0, 6.25)
    ax.set_ylim(0, 7.05)
    ax.axis("off")
    ax.text(0.10, 6.99, "a  What was observed and what was simulated",
            fontsize=8, fontweight="bold", va="top", color=INK)
    yc = 6.14
    upper, lower = yc + 0.42, yc - 0.38
    box(ax, 0.10, yc, 0.55, 0.46, "All\nrecords")
    box(ax, 0.73, yc, 1.42, 0.52, "LLM outputs\n(one stored run per record)", LLM)
    box(ax, 2.33, upper, 1.99, 0.58,
        "Human decisions, simulated\nDevelopment: 186 reviews\nEvaluation 1: 61 test reviews\n(sensitivity 0.87, specificity 0.80)",
        HUMAN, linestyle=(0, (3, 2)))
    box(ax, 2.33, lower, 1.99, 0.46,
        "Human decisions, recorded\nEvaluation 2: 10 real-decision\ntest reviews (two reviewers)", HUMAN)
    box(ax, 4.40, yc, 0.64, 0.44, "Strategies\n(panel b)")
    box(ax, 5.12, yc, 1.02, 0.56, "Final inclusions\n(reference standard,\nobserved)")
    arrow(ax, (0.67, yc), (0.71, yc))
    ax.plot([0.37, 0.37, 2.24], [yc + 0.25, upper, upper], color=INK, linewidth=0.8)
    arrow(ax, (2.24, upper), (2.31, upper))
    ax.plot([0.37, 0.37, 2.24], [yc - 0.25, lower, lower], color=INK, linewidth=0.8)
    arrow(ax, (2.24, lower), (2.31, lower))
    arrow(ax, (2.17, yc), (4.38, yc))
    arrow(ax, (4.34, upper), (4.42, yc + 0.12))
    arrow(ax, (4.34, lower), (4.42, yc - 0.12))
    arrow(ax, (5.06, yc), (5.10, yc))
    ax.text(5.63, yc + 0.34, "scored against", ha="center", va="bottom", fontsize=6.5, color=INK)
    ax.text(0.10, 5.40,
            "Observed: records, LLM outputs, title-and-abstract labels and final inclusions.\n"
            "Simulated: one imperfect human reviewer. No record was re-screened by a human for this study.",
            fontsize=6.5, va="top", linespacing=1.4, color=INK)
    ax.text(0.10, 4.95, "b  The four strategies and dual independent screening",
            fontsize=8, fontweight="bold", va="top", color=INK)
    titles = [
        "Dual independent screening (reference)",
        "Strategy 1: second-reviewer strategy",
        "Strategy 2: audit strategies (2a, 2b)",
        "Strategy 3: set-depth rules",
        "Strategy 4: LLM-only screening",
    ]
    for i, title in enumerate(titles):
        top = 4.77 - i * 0.92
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
                       Patch(facecolor=LLM, edgecolor=INK, label="LLM"),
                       Patch(facecolor="white", edgecolor=INK, linestyle=(0, (3, 2)), label="Simulated")],
              loc="lower right", bbox_to_anchor=(0.99, 0.006), ncol=3,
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

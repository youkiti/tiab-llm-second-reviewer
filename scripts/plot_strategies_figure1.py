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
GREY = "#f5f5f5"
MUTED = "#555555"
DASH = (0, (3, 2))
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


def _cell(ax, x, y, width, height, text, color, linestyle="solid"):
    ax.add_patch(FancyBboxPatch(
        (x, y - height / 2), width, height,
        boxstyle="round,pad=0.015,rounding_size=0.035",
        facecolor=color, edgecolor=INK, linewidth=0.7, linestyle=linestyle))
    ax.text(x + width / 2, y, text, ha="center", va="center",
            fontsize=6.5, linespacing=1.15, color=INK)


def _arrow(ax, start, end):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=8,
                                 linewidth=0.8, color=INK))


def draw_panel_a(ax, top, left=0.10, right=6.14):
    """Draw panel a with its top edge at `top` (inches). Returns the y of its lowest ink."""
    ax.text(left, top, "a  What was observed and what was simulated",
            fontsize=8, fontweight="bold", va="top", color=INK)

    # Three stage columns to the right of a label column.
    col_x0 = 1.74
    gap = 0.08
    col_w = (right - col_x0 - 2 * gap) / 3
    cols = [col_x0 + i * (col_w + gap) for i in range(3)]
    centres = [x + col_w / 2 for x in cols]

    # Stage header: a timeline arrow, then the stage name and its count.
    y_note, y_arrow, y_name = top - 0.25, top - 0.28, top - 0.34
    ax.plot([centres[0]], [y_arrow], marker="o", markersize=2.2, color=INK)
    _arrow(ax, (centres[0], y_arrow), (centres[1] - 0.02, y_arrow))
    _arrow(ax, (centres[1] + 0.02, y_arrow), (centres[2] - 0.02, y_arrow))
    ax.text((centres[0] + centres[1]) / 2, y_note, "strategies and settings fixed, applied once",
            ha="center", va="bottom", fontsize=6.5, color=MUTED)
    ax.text((centres[1] + centres[2]) / 2, y_note, "added later",
            ha="center", va="bottom", fontsize=6.5, color=MUTED)
    stages = [("Development reviews", "186 Cochrane reviews"),
              ("Test reviews", "61 Cochrane reviews"),
              ("Real-decision reviews", "10 reviews")]
    for cx, (name, count) in zip(centres, stages):
        ax.text(cx, y_name, name, ha="center", va="top", fontsize=7, fontweight="bold", color=INK)
        ax.text(cx, y_name - 0.13, count, ha="center", va="top", fontsize=6.5, color=INK)

    # Rows: label, height, cells as (first column, last column, text, colour, linestyle).
    rows = [
        ("Records", 0.20,
         [(0, 2, "Observed", GREY, "solid")]),
        ("LLM outputs\n(one stored run per record)", 0.20,
         [(0, 2, "Observed", LLM, "solid")]),
        ("Team title-and-abstract labels\n(error-free checks, strategies 2, 3)", 0.20,
         [(0, 2, "Observed", HUMAN, "solid")]),
        ("Individual reviewer decisions\n(strategy 1, dual screening)", 0.29,
         [(0, 1, "Simulated: one imperfect reviewer\n(sensitivity 0.87, specificity 0.80)", HUMAN, DASH),
          (2, 2, "Observed, as recorded:\ntwo reviewers", HUMAN, "solid")]),
        ("Included reports\n(reference standard)", 0.20,
         [(0, 2, "Observed, every strategy (panel b) is scored against it", GREY, "solid")]),
    ]
    y = y_name - 0.27
    row_gap = 0.045
    for index, (label, height, cells) in enumerate(rows):
        if index == len(rows) - 1:
            y -= 0.04  # set the scoring reference slightly apart from the inputs
        yc = y - height / 2
        ax.text(left, yc, label, ha="left", va="center", fontsize=6.5, linespacing=1.15, color=INK)
        for first, last, text, color, style in cells:
            x = cols[first]
            _cell(ax, x, yc, cols[last] + col_w - x, height, text, color, style)
        y -= height + row_gap
    return y + row_gap


def build_figure():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7})
    fig, ax = plt.subplots(figsize=(6.25, 7.05))
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set_xlim(0, 6.25)
    ax.set_ylim(0, 7.05)
    ax.axis("off")
    draw_panel_a(ax, top=6.99)
    ax.text(0.10, 4.85, "b  The four strategies and dual independent screening",
            fontsize=8, fontweight="bold", va="top", color=INK)
    titles = [
        "Dual independent screening (reference)",
        "Strategy 1: second-reviewer strategy",
        "Strategy 2: audits of LLM-excluded records (2a, 2b)",
        "Strategy 3: preset-depth reading",
        "Strategy 4: LLM-only screening",
    ]
    for i, title in enumerate(titles):
        top = 4.67 - i * 0.92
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

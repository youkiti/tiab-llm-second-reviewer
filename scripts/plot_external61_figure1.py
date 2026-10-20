"""Figure 1 of the manuscript: review-level sensitivity by procedure (external validation, 61 reviews).

One row per procedure. Each review is a dot at its sensitivity for final inclusions.
Filled dots (upper half of a row) count reports, the pre-specified unit of the primary judgement.
Open dots (lower half) count studies, a post hoc re-count (results record 7.2).
The dashed line marks the per-review target of 0.95.

Usage:
    python scripts/plot_external61_figure1.py \
        --reports simulation/results/external61-20261008/table/reviews.csv \
        --studies simulation/results/external61-20261008/posthoc-study/out/reviews.csv \
        --out simulation/results/external61-20261008/figure1/figure1
"""

import argparse
import csv
import random
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TARGET = 0.95
N_REVIEWS = 61

# Display order and labels. The first eight rows are the judged rows (protocol 13);
# the last four are reference rows without a judgement.
PROCEDURES = [
    ("s1_union_independent", "1. One human + Jev (independent errors)"),
    ("s1_union_dependent", "2. One human + Jev (correlated errors)"),
    ("s2a_hybrid", "3. Hybrid (2a)"),
    ("s2b_adaptive", "4. Adaptive with safety stratum (2b)"),
    ("s3_readdepth_round1", "5. Read to a set depth, rule 1"),
    ("s3_readdepth_round2", "6. Read to a set depth, rule 2"),
    ("s3_readdepth_round3", "7. Read to a set depth, rule 3"),
    ("s4_either", "8. Jev or Qwen positive"),
    ("ref_dual_independent", "Ref. Two humans (independent errors)"),
    ("ref_dual_dependent", "Ref. Two humans (correlated errors)"),
    ("ref_a_alone", "Ref. Jev alone"),
    ("ref_b_alone", "Ref. Qwen alone"),
]

REPORT_COLOR = "#2a5d9f"
STUDY_COLOR = "#6b6b6b"
INK = "#222222"
MUTED = "#6b6b6b"


def read_rows(path, sens_col, fail_col):
    """Return {procedure: [(review, sensitivity, failed, effort), ...]}; stop on gaps."""
    rows = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            sens = float(r[sens_col])
            failed = r[fail_col] == "True"
            if failed != (sens < TARGET):
                raise ValueError(f"{path}: fail flag disagrees with sensitivity for {r['procedure']} {r['review']}")
            rows.setdefault(r["procedure"], []).append((r["review"], sens, failed, float(r["effort"])))
    for proc, _ in PROCEDURES:
        got = rows.get(proc, [])
        if len(got) != N_REVIEWS or len({g[0] for g in got}) != N_REVIEWS:
            raise ValueError(f"{path}: {proc} has {len(got)} rows, expected {N_REVIEWS} distinct reviews")
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reports", required=True, help="table/reviews.csv (report unit)")
    ap.add_argument("--studies", required=True, help="posthoc-study/out/reviews.csv (study unit)")
    ap.add_argument("--out", required=True, help="output path without extension (.png and .pdf are written)")
    ap.add_argument("--seed", type=int, default=20261020, help="seed for the vertical jitter")
    args = ap.parse_args()

    reports = read_rows(args.reports, "sens_final", "fail")
    studies = read_rows(args.studies, "sens_study", "fail_study")
    rng = random.Random(args.seed)

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, ax = plt.subplots(figsize=(8.6, 6.4))
    xmin = 0.48
    n = len(PROCEDURES)
    for i, (proc, label) in enumerate(PROCEDURES):
        y = n - 1 - i
        if i == 8:
            ax.axhline(y + 0.5, color="#bbbbbb", linewidth=0.8)
        for data, offset, face in ((reports, 0.18, REPORT_COLOR), (studies, -0.18, "white")):
            xs = [s for _, s, _, _ in data[proc]]
            ys = [y + offset + rng.uniform(-0.12, 0.12) for _ in xs]
            edge = REPORT_COLOR if face != "white" else STUDY_COLOR
            ax.scatter(xs, ys, s=16, facecolors=face, edgecolors=edge, linewidths=0.8,
                       alpha=0.75 if face != "white" else 0.9, zorder=3)
        fail_r = sum(f for _, _, f, _ in reports[proc])
        fail_s = sum(f for _, _, f, _ in studies[proc])
        effort = statistics.median(e for _, _, _, e in reports[proc])
        ax.text(1.012, y, f"{fail_r:>2} ({fail_s})", va="center", ha="left", color=INK,
                transform=ax.get_yaxis_transform(), family="DejaVu Sans Mono")
        ax.text(1.20, y, f"{effort:.2f}", va="center", ha="left", color=INK,
                transform=ax.get_yaxis_transform(), family="DejaVu Sans Mono")
    ax.axvline(TARGET, color=INK, linestyle=(0, (4, 3)), linewidth=1, zorder=2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([label for _, label in reversed(PROCEDURES)], color=INK)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_xlim(xmin, 1.01)
    ax.set_xlabel("Sensitivity for final inclusions in each review", color=INK)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", colors=MUTED)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#999999")
    ax.grid(axis="x", color="#e6e6e6", linewidth=0.6, zorder=0)
    ax.text(1.012, n - 0.35, "Below 0.95\n(by study)", va="bottom", ha="left", color=MUTED,
            transform=ax.get_yaxis_transform(), fontsize=8)
    ax.text(1.20, n - 0.35, "Effort", va="bottom", ha="left", color=MUTED,
            transform=ax.get_yaxis_transform(), fontsize=8)
    ax.set_xticks([0.5, 0.6, 0.7, 0.8, TARGET, 1.0])
    ax.set_xticklabels(["0.5", "0.6", "0.7", "0.8", "0.95", "1.0"])
    handles = [
        ax.scatter([], [], s=16, facecolors=REPORT_COLOR, edgecolors=REPORT_COLOR, label="Counted by report (primary)"),
        ax.scatter([], [], s=16, facecolors="white", edgecolors=STUDY_COLOR, label="Counted by study (post hoc)"),
    ]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=2, frameon=False, fontsize=8)
    fig.subplots_adjust(left=0.33, right=0.74, top=0.92, bottom=0.15)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(out.with_suffix(f".{ext}"), dpi=300)
    print(f"wrote {out}.png and {out}.pdf ({n} procedures x {N_REVIEWS} reviews, report and study units)")


if __name__ == "__main__":
    main()

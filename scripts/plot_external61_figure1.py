"""Figure 1 of the manuscript: review-level sensitivity by strategy (61 test reviews).

One row per strategy. Each review is a dot at its sensitivity for final inclusions.
Filled dots (upper half of a row) count reports, the pre-specified unit of the primary judgement.
Open dots (lower half) count studies, a post hoc re-count (results record 7.2).
The dashed line marks the per-review target of 0.95.
The right-hand count column shows reviews reaching 0.95 by report and by study.

Usage:
    python scripts/plot_external61_figure1.py \
        --reports simulation/results/external61-20261008/table/reviews.csv \
        --studies simulation/results/external61-20261008/posthoc-study/out/reviews.csv \
        --out simulation/results/external61-20261008/figure1/figure1
"""

import argparse
import csv
import hashlib
import json
import subprocess
import random
import statistics
from pathlib import Path

from matplotlib.lines import Line2D

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TARGET = 0.95
XMIN = 0.48
N_REVIEWS = 61

# Display order and labels. The first eight rows are the judged rows (protocol 13);
# the last four are reference rows without a judgement.
PROCEDURES = [
    ("s1_union_independent", "Strategy 1: Second-reviewer strategy (independent errors)"),
    ("s1_union_dependent", "Strategy 1: Second-reviewer strategy (correlated errors)"),
    ("s2a_hybrid", "Strategy 2a: Audit of LLM-excluded records (positives first)"),
    ("s2b_adaptive", "Strategy 2b: Audit of LLM-excluded records (prevalence-guided)"),
    ("s3_readdepth_round1", "Strategy 3: Preset-depth reading (shallow)"),
    ("s3_readdepth_round2", "Strategy 3: Preset-depth reading (intermediate)"),
    ("s3_readdepth_round3", "Strategy 3: Preset-depth reading (deep)"),
    ("s4_either", "Strategy 4: LLM-only screening"),
    ("ref_dual_independent", "Comparator: Two humans (independent errors)"),
    ("ref_dual_dependent", "Comparator: Two humans (correlated errors)"),
    ("ref_a_alone", "Comparator: Jev alone"),
    ("ref_b_alone", "Comparator: Qwen alone"),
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
    lowest = min(g[1] for proc, _ in PROCEDURES for g in rows[proc])
    if lowest < XMIN:
        raise ValueError(f"{path}: sensitivity {lowest} is below the axis limit {XMIN}; widen XMIN")
    return rows


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reports", required=True, help="table/reviews.csv (report unit)")
    ap.add_argument("--studies", required=True, help="posthoc-study/out/reviews.csv (study unit)")
    ap.add_argument("--out", required=True, help="output path without extension (.png and .pdf are written)")
    ap.add_argument("--seed", type=int, default=20260719, help="seed for the vertical jitter (master seed; cosmetic only)")
    args = ap.parse_args()

    reports = read_rows(args.reports, "sens_final", "fail")
    studies = read_rows(args.studies, "sens_study", "fail_study")
    for proc, _ in PROCEDURES:
        if {g[0] for g in reports[proc]} != {g[0] for g in studies[proc]}:
            raise ValueError(f"{proc}: the report-unit and study-unit files cover different reviews")
    rng = random.Random(args.seed)

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, ax = plt.subplots(figsize=(11.6, 6.4))
    n = len(PROCEDURES)
    for i, (proc, label) in enumerate(PROCEDURES):
        y = n - 1 - i
        if proc.startswith("ref_") and not PROCEDURES[i - 1][0].startswith("ref_"):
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
        reaching_r = len(reports[proc]) - fail_r
        reaching_s = len(studies[proc]) - fail_s
        ax.text(1.012, y, f"{reaching_r:>2} ({reaching_s})", va="center", ha="left", color=INK,
                transform=ax.get_yaxis_transform(), family="DejaVu Sans Mono")
        ax.text(1.38, y, f"{effort:.2f}", va="center", ha="left", color=INK,
                transform=ax.get_yaxis_transform(), family="DejaVu Sans Mono")
    ax.axvline(TARGET, color=INK, linestyle=(0, (4, 3)), linewidth=1, zorder=2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([label for _, label in reversed(PROCEDURES)], color=INK)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_xlim(XMIN, 1.01)
    ax.set_xlabel("Sensitivity for included reports in each review", color=INK)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", colors=MUTED)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#999999")
    ax.grid(axis="x", color="#e6e6e6", linewidth=0.6, zorder=0)
    ax.text(1.012, n - 0.35, "Reviews reaching\nthe target, of 61,\nby report (by study)", va="bottom", ha="left", color=MUTED,
            transform=ax.get_yaxis_transform(), fontsize=8)
    ax.text(1.38, n - 0.35, "Human effort\n(median)", va="bottom", ha="left", color=MUTED,
            transform=ax.get_yaxis_transform(), fontsize=8)
    ax.set_xticks([0.5, 0.6, 0.7, 0.8, TARGET, 1.0])
    ax.set_xticklabels(["0.5", "0.6", "0.7", "0.8", "0.95", "1.0"])
    handles = [
        Line2D([], [], linestyle="none", marker="o", markersize=4, markerfacecolor=REPORT_COLOR,
               markeredgecolor=REPORT_COLOR, alpha=0.75, label="Counted by report (main analysis)"),
        Line2D([], [], linestyle="none", marker="o", markersize=4, markerfacecolor="white",
               markeredgecolor=STUDY_COLOR, alpha=0.9, label="Counted by study"),
    ]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=2, frameon=False, fontsize=8)
    fig.subplots_adjust(left=0.40, right=0.76, top=0.92, bottom=0.15)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    paths = [out.parent / f"{out.name}.{ext}" for ext in ("png", "pdf")]
    for p in paths:
        fig.savefig(p, dpi=300)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parent).stdout.strip()
    manifest = {
        "script_commit": commit,
        "seed": args.seed,
        "inputs": {name: {"path": str(Path(p).resolve()), "sha256": sha256(p)}
                   for name, p in (("reports", args.reports), ("studies", args.studies))},
        "outputs": [str(p) for p in paths],
        "rows": {proc: {"below_target_reports": sum(g[2] for g in reports[proc]),
                        "below_target_studies": sum(g[2] for g in studies[proc]),
                        "reaching_target_reports": len(reports[proc]) - sum(g[2] for g in reports[proc]),
                        "reaching_target_studies": len(studies[proc]) - sum(g[2] for g in studies[proc]),
                        "effort_median": statistics.median(g[3] for g in reports[proc])}
                 for proc, _ in PROCEDURES},
    }
    manifest_path = out.parent / f"{out.name}.manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"wrote {', '.join(map(str, paths))} and {manifest_path} "
          f"({n} procedures x {N_REVIEWS} reviews; commit {commit[:8]})")


if __name__ == "__main__":
    main()

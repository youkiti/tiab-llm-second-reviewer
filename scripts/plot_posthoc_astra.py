"""Plot human-error assumptions, threshold curves, and total-cost break-even (post hoc).

Inputs under --root: p1/p1a_summary.csv, p4d/p4d_curve.csv,
p2/p2b_reviews.csv, and p2/p2b_summary.csv. These plots were added after the
external-validation results were seen and are post hoc.
Writes three PNGs, three PDFs, and an input/provenance/count manifest under --out.
"""

import argparse
import csv
import hashlib
import json
import math
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SENSITIVITIES = (0.75, 0.80, 0.87, 0.90, 0.95, 0.98)
THRESHOLDS = tuple(i / 100 for i in range(5, 100, 5))
CHECK_K = (5, 10, 20, 40)
SPECIFICITIES = (0.8, 0.98)
# Pairs from simulation/tiab_sim/posthoc_astra.py:52 (human–Jev, human–human).
CORRELATIONS = (
    ("none", "Independent errors (0 / 0)"),
    ("weak", "Weakly correlated errors (0.25 / 0.25)"),
    ("primary", "Correlated errors (0.5 / 0.25)"),
    ("strong", "Strongly correlated errors (0.75 / 0.5)"),
)
PROCEDURES = (
    ("human_llm_union", "Second-reviewer strategy"),
    ("dual_human", "Two humans"),
)
METHODS = (
    ("jev", "Jev alone"),
    ("qwen", "Qwen alone"),
    ("jev_or_qwen", "LLM-only screening (strategy 4)"),
    ("human1_jev", "Second-reviewer strategy (sensitivity 0.87, specificity 0.80)"),
)
COLORS = ("#2a5d9f", "#c8553d", "#28836c", "#8755a3")
MARKERS = ("o", "s", "^", "D")
N_REVIEWS = 61


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def unique_cells(rows, key, expected, path):
    cells = {}
    for row in rows:
        cell = key(row)
        if cell in cells:
            raise ValueError(f"{path}: duplicated cell {cell}")
        cells[cell] = row
    for cell in expected:
        if cell not in cells:
            raise ValueError(f"{path}: missing cell {cell}")
    return cells


def load_p1a(path):
    rows = [r for r in read_csv(path) if float(r["h_sp"]) == 0.8 and r["level"] == "report"]
    expected = [(corr, se, proc) for corr, _ in CORRELATIONS for se in SENSITIVITIES for proc, _ in PROCEDURES]
    cells = unique_cells(rows, lambda r: (r["corr"], float(r["h_se"]), r["procedure"]), expected, path)
    for cell in expected:
        row = cells[cell]
        if int(row["reps"]) != 200 or not 0 <= float(row["pass_prob"]) <= 1:
            raise ValueError(f"{path}: invalid replication count or pass probability for {cell}")
    return cells


def load_p4d(path):
    expected = [(method, threshold) for method, _ in METHODS for threshold in THRESHOLDS]
    cells = unique_cells(read_csv(path), lambda r: (r["method"], float(r["threshold"])), expected, path)
    for cell in expected:
        row = cells[cell]
        if int(row["reviews"]) != N_REVIEWS:
            raise ValueError(f"{path}: expected {N_REVIEWS} reviews for {cell}")
        if not 0 <= int(row["reviews_below_095"]) <= N_REVIEWS:
            raise ValueError(f"{path}: invalid reviews_below_095 for {cell}")
        if int(row["evaluable"]) != N_REVIEWS or int(row["reviews_ge_095"]) + int(row["reviews_below_095"]) != N_REVIEWS:
            raise ValueError(f"{path}: expected all {N_REVIEWS} reviews evaluable for {cell}")
        if not 0 <= float(row["fulltext_share_pooled"]) <= 1:
            raise ValueError(f"{path}: invalid fulltext_share_pooled for {cell}")
    return cells


def cheaper_count(rows, k):
    weight = Decimal(str(k))
    return sum(j1 + weight * f1 < jd + weight * fd for j1, jd, f1, fd in rows)


def load_p2b(reviews_path, summary_path):
    rows = read_csv(reviews_path)
    unique_cells(rows, lambda r: (float(r["h_sp"]), r["review"]), [], reviews_path)
    groups = {}
    review_sets = []
    fields = ("judgments_s1", "judgments_dual", "fulltext_s1", "fulltext_dual")
    for sp in SPECIFICITIES:
        selected = [r for r in rows if float(r["h_sp"]) == sp]
        if len(selected) != N_REVIEWS:
            raise ValueError(f"{reviews_path}: h_sp={sp} has {len(selected)} reviews, expected {N_REVIEWS}")
        review_sets.append({r["review"] for r in selected})
        groups[sp] = [tuple(Decimal(r[field]) for field in fields) for r in selected]
        if any(not value.is_finite() or value < 0 for row in groups[sp] for value in row):
            raise ValueError(f"{reviews_path}: invalid cost inputs for h_sp={sp}")
    if review_sets[0] != review_sets[1]:
        raise ValueError(f"{reviews_path}: specificity settings cover different reviews")
    expected = [(sp, k) for sp in SPECIFICITIES for k in CHECK_K]
    summary = unique_cells(
        read_csv(summary_path), lambda r: (float(r["h_sp"]), float(r["k"])), expected, summary_path
    )
    checks = {}
    for sp, k in expected:
        row = summary[sp, k]
        count = cheaper_count(groups[sp], k)
        share = count / N_REVIEWS
        if (int(row["reviews"]) != N_REVIEWS or int(row["s1_cheaper"]) != count
                or float(row["share_s1_cheaper"]) != share):
            raise ValueError(
                f"{summary_path}: mismatch at h_sp={sp}, k={k}: computed {count}/{N_REVIEWS} ({share}), "
                f"summary {row['s1_cheaper']}/{row['reviews']} ({row['share_s1_cheaper']})"
            )
        checks[f"h_sp={sp}, k={k}"] = dict(s1_cheaper=count, reviews=N_REVIEWS, share=share)
    return groups, checks


def style_axis(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#999999")
    ax.tick_params(colors="#6b6b6b")
    ax.grid(color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)


def plot_p1a(cells):
    fig, axes = plt.subplots(1, 2, figsize=(11, 6), sharey=True)
    counts = {}
    for ax, (proc, title) in zip(axes, PROCEDURES):
        counts[proc] = {}
        for (corr, label), color, marker in zip(CORRELATIONS, COLORS, MARKERS):
            ys = [float(cells[corr, se, proc]["pass_prob"]) for se in SENSITIVITIES]
            ax.plot(SENSITIVITIES, ys, color=color, marker=marker, label=label, markersize=4)
            counts[proc][corr] = len(ys)
        ax.axvline(0.87, color="#555555", linestyle=":", label="Assumed in the main analysis")
        ax.set_title(title)
        ax.set_xlabel("Human sensitivity")
        ax.set_xticks(SENSITIVITIES)
        ax.set_ylim(0, 1)
        style_axis(ax)
    axes[0].set_ylabel("Proportion of 200 simulation runs\nmeeting the reliability criterion (≥59 reviews reaching 0.95)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.065), ncol=2, frameon=False,
               title="Latent correlation, human–Jev / human–human")
    fig.suptitle("Human error assumptions")
    fig.text(0.5, 0.025, "200 simulation runs per setting; human specificity 0.80; master seed 20260719.", ha="center")
    fig.subplots_adjust(left=0.085, right=0.98, top=0.87, bottom=0.30, wspace=0.15)
    return fig, counts


def plot_p4d(cells):
    fig, axes = plt.subplots(1, 2, figsize=(12, 6))
    panels = (
        ("reviews_reaching_095", "Reviews reaching sensitivity 0.95 (of 61)"),
        ("fulltext_share_pooled", "Share of records sent to full text (pooled)"),
    )
    counts = {}
    for ax, (field, ylabel) in zip(axes, panels):
        counts[field] = {}
        for (method, label), color, marker in zip(METHODS, COLORS, MARKERS):
            if field == "reviews_reaching_095":
                ys = [int(cells[method, threshold]["reviews_ge_095"]) for threshold in THRESHOLDS]
            else:
                ys = [float(cells[method, threshold][field]) for threshold in THRESHOLDS]
            ax.plot(THRESHOLDS, ys, color=color, marker=marker, label=label, markersize=3)
            counts[field][method] = len(ys)
        ax.axvline(0.30, color="#555555", linestyle=":", label="Threshold in the main analysis")
        ax.set_xlabel("Threshold")
        ax.set_ylabel(ylabel)
        ax.set_xlim(0.05, 0.95)
        ax.set_xticks((0.05, 0.15, 0.30, 0.45, 0.60, 0.75, 0.95))
        style_axis(ax)
    axes[0].axhline(59, color="#555555", linestyle="--", label="Reliability criterion requires 59")
    axes[0].set_ylim(0, 62)
    axes[1].set_ylim(0, 1)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.025), ncol=2, frameon=False)
    fig.suptitle("Threshold curves")
    fig.subplots_adjust(left=0.07, right=0.98, top=0.88, bottom=0.30, wspace=0.24)
    return fig, counts


def plot_p2b(groups):
    fig, ax = plt.subplots(figsize=(9, 6))
    ks = sorted({10 ** (i / 200) for i in range(401)} | set(CHECK_K))
    labels = (
        "Human specificity 0.80 (main analysis)",
        "Human specificity 0.98 (close to Vembye 2025, 0.977–0.988)",
    )
    counts = {}
    for sp, label, color, marker in zip(SPECIFICITIES, labels, COLORS, MARKERS):
        shares = [cheaper_count(groups[sp], k) / N_REVIEWS for k in ks]
        ax.plot(ks, shares, color=color, label=label)
        ax.scatter(CHECK_K, [cheaper_count(groups[sp], k) / N_REVIEWS for k in CHECK_K],
                   color=color, marker=marker, s=30, zorder=3)
        counts[str(sp)] = dict(curve=len(ks), marked_points=len(CHECK_K))
    ax.set_xscale("log")
    ax.set_xlim(1, 100)
    ax.set_ylim(0, 1)
    ax.set_xticks((1, 5, 10, 20, 40, 100), labels=("1", "5", "10", "20", "40", "100"))
    ax.set_xlabel("k")
    ax.set_ylabel("Share of 61 reviews where the second-reviewer strategy is cheaper")
    ax.set_title("Total-cost break-even")
    style_axis(ax)
    ax.legend(loc="lower left", frameon=False, fontsize=8)
    fig.text(0.5, 0.035,
             "k = time for one full-text assessment / time for one title-and-abstract decision (assumed, not measured).",
             ha="center", fontsize=8)
    fig.subplots_adjust(left=0.10, right=0.97, top=0.90, bottom=0.17)
    return fig, {"share_s1_cheaper": counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, required=True, help="post hoc result directory")
    parser.add_argument("--out", type=Path, required=True, help="directory for PNG, PDF, and manifest.json")
    parser.add_argument("--docs-copy", type=Path, help="optional directory for copies of the three PNGs")
    args = parser.parse_args()
    paths = {name: args.root / relative for name, relative in (
        ("p1a", "p1/p1a_summary.csv"),
        ("p4d", "p4d/p4d_curve.csv"),
        ("p2b_reviews", "p2/p2b_reviews.csv"),
        ("p2b_summary", "p2/p2b_summary.csv"),
    )}
    inputs = {name: dict(path=str(path.resolve()), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
              for name, path in paths.items()}
    p1a = load_p1a(paths["p1a"])
    p4d = load_p4d(paths["p4d"])
    p2b, checks = load_p2b(paths["p2b_reviews"], paths["p2b_summary"])
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent,
        capture_output=True, text=True, check=True
    ).stdout.strip()
    manifest = dict(commit=commit, post_hoc=True, inputs=inputs, outputs=[], figures={}, p2b_checks=checks)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.docs_copy is not None:
        args.docs_copy.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    for name, plotter, data in (
        ("posthoc_p1a", plot_p1a, p1a),
        ("posthoc_p4d", plot_p4d, p4d),
        ("posthoc_p2b", plot_p2b, p2b),
    ):
        fig, counts = plotter(data)
        manifest["figures"][name] = dict(points_per_line_by_panel=counts)
        for ext in ("png", "pdf"):
            filename = f"{name}.{ext}"
            fig.savefig(args.out / filename, dpi=300)
            manifest["outputs"].append(filename)
        plt.close(fig)
        if args.docs_copy is not None:
            source = args.out / f"{name}.png"
            destination = args.docs_copy / source.name
            if source.resolve() != destination.resolve():
                shutil.copyfile(source, destination)
            manifest["figures"][name]["docs_copy"] = str(destination.resolve())
    manifest["outputs"].append("manifest.json")
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote three PNGs, three PDFs, and manifest.json to {args.out}; all eight P2b checks passed.")


if __name__ == "__main__":
    main()

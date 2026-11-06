"""Plot Vembye reviewer overlap (post hoc).

Input under --root: posthoc-astra-20261021/p3/p3b_patterns.csv.
This descriptive figure was added after the external-validation results were
seen and is post hoc. Writes vembye_overlap.png, .pdf, .csv and manifest.json
under --out; --docs-copy optionally receives the PNG. Votes of 1 mean caught.
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
import shutil
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PATTERNS = (
    ((0, 1, 1), "Human A only missed"),
    ((1, 0, 1), "Human B only missed"),
    ((0, 0, 1), "Both humans missed, Jev caught"),
    ((1, 1, 0), "Jev only missed"),
    ((0, 1, 0), "Human A and Jev missed"),
    ((1, 0, 0), "Human B and Jev missed"),
    ((0, 0, 0), "All three missed"),
    ((1, 1, 1), "All three caught"),
)


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fields = {"review_id", "human_a", "human_b", "jev", "observed", "expected_independent"}
        if not fields.issubset(reader.fieldnames or []):
            raise ValueError(f"{path}: missing required columns")
        return list(reader)


def load_patterns(path):
    reviews = {}
    totals = {pattern: [0, 0.0] for pattern, _ in PATTERNS}
    rows = read_csv(path)
    for number, row in enumerate(rows, 2):
        try:
            review = row["review_id"]
            if not review or not review.strip():
                raise ValueError("empty review_id")
            votes = tuple(row[field] for field in ("human_a", "human_b", "jev"))
            if any(vote not in ("0", "1") for vote in votes):
                raise ValueError("votes must be 0 or 1")
            pattern = tuple(int(vote) for vote in votes)
            observed = int(row["observed"])
            expected = float(row["expected_independent"])
            if observed < 0 or not math.isfinite(expected) or expected < 0:
                raise ValueError("counts must be non-negative and finite")
            seen = reviews.setdefault(review, set())
            if pattern in seen:
                raise ValueError(f"duplicate pattern {pattern} for {review}")
            seen.add(pattern)
            totals[pattern][0] += observed
            totals[pattern][1] += expected
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{path}: row {number}: {exc}") from exc
    if len(reviews) != 10:
        raise ValueError(f"{path}: expected 10 reviews, found {len(reviews)}")
    required = set(itertools.product((0, 1), repeat=3))
    for review, seen in reviews.items():
        if seen != required:
            raise ValueError(f"{path}: {review} does not have all eight patterns")
    return totals, len(rows), len(reviews)


def plot_overlap(totals, reviews):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, ax = plt.subplots(figsize=(11, 5.8))
    positions = list(range(7))
    observed = [totals[pattern][0] for pattern, _ in PATTERNS[:7]]
    expected = [totals[pattern][1] for pattern, _ in PATTERNS[:7]]
    for values, offset, color, hatch, label in (
        (observed, -0.19, "#2a5d9f", "", "Observed"),
        (expected, 0.19, "#c8553d", "///", "Expected under independence"),
    ):
        bars = ax.barh([y + offset for y in positions], values, height=0.34,
                       color=color, edgecolor="#333333", linewidth=0.7, hatch=hatch, label=label)
        for bar, value in zip(bars, values):
            text = f"{value:,}" if label == "Observed" else f"{value:,.1f}"
            ax.text(value + 0.5, bar.get_y() + bar.get_height() / 2, text, va="center", fontsize=9)
    ax.set_yticks(positions, [label for _, label in PATTERNS[:7]])
    ax.invert_yaxis()
    ax.set_xlim(0, max(observed + expected + [1]) * 1.16)
    ax.set_xlabel("Final inclusions (count)")
    ax.xaxis.grid(True, color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    total = sum(values[0] for values in totals.values())
    fig.suptitle(
        "Final inclusions missed by each combination of reviewers\n"
        f"(external validation 2, {reviews} reviews, {total:,} final inclusions with two human decisions);\n"
        "expected counts assume independent errors", fontsize=12
    )
    caught, expected_caught = totals[(1, 1, 1)]
    ax.text(0, -0.18, f"All three caught: observed {caught:,}, expected {expected_caught:,.1f}",
            transform=ax.transAxes, ha="left", va="top")
    fig.subplots_adjust(left=0.30, right=0.97, top=0.85, bottom=0.17)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, required=True, help="simulation/results directory")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--docs-copy", type=Path, help="optional directory for the PNG copy")
    args = parser.parse_args()
    path = args.root / "posthoc-astra-20261021/p3/p3b_patterns.csv"
    totals, rows, reviews = load_patterns(path)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent,
        capture_output=True, text=True, check=True
    ).stdout.strip()
    args.out.mkdir(parents=True, exist_ok=True)
    fig = plot_overlap(totals, reviews)
    for extension in ("png", "pdf"):
        fig.savefig(args.out / f"vembye_overlap.{extension}", dpi=200)
    plt.close(fig)
    with (args.out / "vembye_overlap.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("pattern_label", "human_a", "human_b", "jev", "observed", "expected"))
        for pattern, label in PATTERNS:
            writer.writerow((label, *pattern, *totals[pattern]))
    counts = dict(reviews=reviews, input_rows=rows, patterns=8, plotted_patterns=7,
                  observed=sum(values[0] for values in totals.values()),
                  expected=sum(values[1] for values in totals.values()))
    manifest = dict(commit=commit, post_hoc=True, inputs={
        "patterns": dict(path=str(path.resolve()), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    }, counts=counts, outputs=["vembye_overlap.png", "vembye_overlap.pdf", "vembye_overlap.csv", "manifest.json"])
    if args.docs_copy is not None:
        args.docs_copy.mkdir(parents=True, exist_ok=True)
        destination = args.docs_copy / "vembye_overlap.png"
        if destination.resolve() != (args.out / destination.name).resolve():
            shutil.copyfile(args.out / destination.name, destination)
        manifest["docs_copy"] = str(destination.resolve())
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(counts))
    for pattern, label in PATTERNS:
        observed, expected = totals[pattern]
        print(f"{pattern} {label}: observed {observed}, expected {expected:.1f}")
    print(f"Outputs: {args.out.resolve()}")
    if args.docs_copy is not None:
        print(f"Docs copy: {destination.resolve()}")


if __name__ == "__main__":
    main()

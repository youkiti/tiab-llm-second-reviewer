"""Post hoc count added after the evaluation 2 results were seen.

Defined in docs/posthoc_unpaired_finals_plan.md. Non-ok outputs count as
selected. All validation and computation precede output creation.
"""

import argparse
import math
from pathlib import Path

from ..dataset import json_write
from . import combine


# docs/vembye_data_audit.md section 6: different documents found on 2026-11-02.
EXCLUDED_PAIRS = (("campbell_class_size", "13740475"), ("campbell_class_size", "13742619"))
K_CATEGORIES = ("0", "1", "3+")
# docs/posthoc_unpaired_finals_plan.md: stop unless the cohort is 517 final inclusions, 335 paired, 182 unpaired.
EXPECTED_COUNTS = (517, 335, 182)


def empty_counts():
    return dict(final_inclusions=0, paired=0, unpaired=0,
                unpaired_by_k=dict.fromkeys(K_CATEGORIES, 0))


def empty_selections():
    return dict(paired=0, unpaired=0, unpaired_by_k=dict.fromkeys(K_CATEGORIES, 0),
                paired_non_ok_only=0, unpaired_non_ok_only=0)


def markdown(summary):
    counts = summary["counts"]
    print("Post hoc: added after the evaluation 2 results were seen. Non-ok outputs count as selected.")
    print(f"\nFinal inclusions: {counts['final_inclusions']}; paired: {counts['paired']}; unpaired: {counts['unpaired']}.")
    print("\n| Model | Paired selected | Unpaired selected | k=0 | k=1 | k=3+ | Unpaired non-ok only |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for model, row in summary["models"].items():
        values = [model, row["paired"], row["unpaired"],
                  *[row["unpaired_by_k"][k] for k in K_CATEGORIES], row["unpaired_non_ok_only"]]
        print("| " + " | ".join(map(str, values)) + " |")


def analyze(bench, scores, out, show_markdown=False, threshold=0.3, exclude=EXCLUDED_PAIRS, expect=None):
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be finite and in [0, 1]")
    benchmark, files, provenance, targets, metadata, labels, decided, scores, votes = combine.read_inputs(
        bench, scores, threshold)
    excluded = set(exclude)
    for pair in sorted(excluded):
        if pair[0] in targets and (pair not in labels or labels[pair]["label_final"] != 1):
            raise ValueError(f"excluded record must be a final inclusion: {pair}")
    names = list(scores) + (["any"] if len(scores) > 1 else [])
    counts = empty_counts()
    models = {name: empty_selections() for name in names}
    reviews = {review: dict(counts=empty_counts(), models={name: empty_selections() for name in names})
               for review in targets}
    for record, label in labels.items():
        if label["label_final"] != 1 or record in excluded:
            continue
        review, record_id = record
        k = decided[record]["k"]
        subset = "paired" if k == 2 else "unpaired"
        category = str(k) if k < 2 else "3+"
        for row in (counts, reviews[review]["counts"]):
            row["final_inclusions"] += 1
            row[subset] += 1
            if subset == "unpaired":
                row["unpaired_by_k"][category] += 1
        key = f"{review}:{record_id}"
        selected = {name: rows[key]["decision"] for name, rows in scores.items()}
        non_ok_only = {name: rows[key]["status"] != "ok" for name, rows in scores.items()}
        if len(scores) > 1:
            selected["any"] = int(any(selected.values()))
            non_ok_only["any"] = bool(selected["any"]) and not any(
                selected[name] and not non_ok_only[name] for name in scores)
        for name in names:
            for row in (models[name], reviews[review]["models"][name]):
                row[subset] += selected[name]
                row[subset + "_non_ok_only"] += non_ok_only[name]
                if subset == "unpaired":
                    row["unpaired_by_k"][category] += selected[name]
    if expect is not None:
        found = (counts["final_inclusions"], counts["paired"], counts["unpaired"])
        if found != tuple(expect):
            raise ValueError(f"cohort counts {found} differ from the planned {tuple(expect)}")
    summary = dict(bench=str(bench), benchmark_files=benchmark["files"], verified_files=files,
                   benchmark_created=benchmark["created"], scores=provenance, threshold=threshold,
                   excluded_pairs=[list(pair) for pair in sorted(excluded)], counts=counts,
                   models=models, reviews=reviews, post_hoc=True, plan="docs/posthoc_unpaired_finals_plan.md")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    json_write(out / "summary.json", summary)
    if show_markdown:
        markdown(summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--scores", action="append", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--threshold", type=float, default=0.3)
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--no-expected-counts", action="store_true",
                        help="skip the planned 517/335/182 cohort check (for synthetic data)")
    args = parser.parse_args()
    try:
        analyze(args.bench, args.scores, args.out, args.markdown, args.threshold,
                expect=None if args.no_expected_counts else EXPECTED_COUNTS)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

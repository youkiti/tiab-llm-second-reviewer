"""Descriptive human screening counts against final inclusion, without models.

Target reviews have non-null n_label_final_pos; --reviews restricts these further
(unknown IDs are errors). No qualifying review is an error and writes nothing.
The reference is label_final: null is excluded from sensitivity/specificity and
counted separately as n_final_null, never as zero. A decided vote is include or
exclude; null decisions are counted separately, never as exclude. Only
title_abstract votes are used; any other stage in a target review is an error.
A record/rater pair may occur at most once per stage; duplicates are errors.
For each record, k counts decided votes and i counts their include votes.
two_votes requires k == 2; OR selects i >= 1 and AND selects i == 2.
single counts the two actual votes per record, not records: its proportions are
the expected result of keeping one of the two actual raters at random.
any_votes requires k >= 1; any selects i >= 1 and all selects i == k.
ta_label uses non-null label_ta and selects label_ta == 1. all_records includes
every record and selects only label_ta == 1, including null TA labels as misses:
this is a bound, not an accuracy. Coverage exposes null TA and final labels.
The three input files are checked against benchmark.json; a mismatch is an error.
"""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import mean, median

from ..dataset import json_lines, json_write, sha256


RATER_FIELDS = "review_id group rater_id n_votes n_undetermined n_decided n_final_null n_final_pos tp n_final_neg tn n_include".split()
RULE_FIELDS = "review_id group set rule n r_final selected tp_final n_final_null".split()
COVERAGE_FIELDS = "review_id group label_final final_basis label_ta k i n_records".split()
RULES = [("all_records", "ta_decision_null_as_miss"), ("any_votes", "all"),
         ("any_votes", "any"), ("ta_label", "ta_decision"),
         ("two_votes", "and"), ("two_votes", "or"), ("two_votes", "single")]


def tabulate(bench, reviews=None):
    """Read the benchmark and return aggregate rows, validating before writing."""
    root = Path(bench)
    metadata = {r["review_id"]: r for r in json_lines(root / "reviews.jsonl")}
    requested = set(reviews) if reviews is not None else set(metadata)
    if requested - metadata.keys():
        raise ValueError("unknown review id: " + ", ".join(sorted(requested - metadata.keys())))
    targets = sorted(r for r in requested if metadata[r]["n_label_final_pos"] is not None)
    if not targets:
        raise ValueError("no target reviews with non-null n_label_final_pos")
    labels = {}
    for row in json_lines(root / "labels.jsonl.gz"):
        if row["review_id"] not in targets:
            continue
        key = row["review_id"], row["record_id"]
        if key in labels:
            raise ValueError("duplicate label record")
        labels[key] = row
    return targets, *tabulate_rows(metadata, targets, labels, json_lines(root / "votes.jsonl.gz"))


def tabulate_rows(metadata, targets, labels, votes):
    """Compute aggregate rows from target labels, validating all target votes."""
    raters = {}
    decided = defaultdict(Counter)
    seen = set()
    for vote in votes:
        review = vote["review_id"]
        if review not in targets:
            continue
        if vote["stage"] != "title_abstract":
            raise ValueError("target review has a vote outside title_abstract")
        record = review, vote["record_id"]
        key = (*record, vote["rater_id"], vote["stage"])
        if key in seen:
            raise ValueError("duplicate record/rater/stage vote")
        seen.add(key)
        if record not in labels:
            raise ValueError("vote has no label record")
        decision = vote["decision"]
        if decision not in (None, "include", "exclude"):
            raise ValueError("invalid vote decision")
        rkey = review, vote["rater_id"]
        if rkey not in raters:
            raters[rkey] = dict.fromkeys(RATER_FIELDS[3:], 0)
            raters[rkey].update(review_id=review, group=metadata[review].get("group"),
                                rater_id=vote["rater_id"])
        r = raters[rkey]
        r["n_votes"] += 1
        if decision is None:
            r["n_undetermined"] += 1
            continue
        r["n_decided"] += 1
        r["n_include"] += decision == "include"
        decided[record]["k"] += 1
        decided[record]["i"] += decision == "include"
        final = labels[record]["label_final"]
        if final is None:
            r["n_final_null"] += 1
        elif final == 1:
            r["n_final_pos"] += 1
            r["tp"] += decision == "include"
        else:
            r["n_final_neg"] += 1
            r["tn"] += decision == "exclude"
    rules = {}
    coverage = Counter()
    for review in targets:
        for subset, rule in RULES:
            row = dict.fromkeys(RULE_FIELDS[4:], 0)
            row.update(review_id=review, group=metadata[review].get("group"), set=subset, rule=rule)
            rules[review, subset, rule] = row
    for record, label in labels.items():
        review = record[0]
        k, i = decided[record]["k"], decided[record]["i"]
        final, ta = label["label_final"], label["label_ta"]
        cap = lambda v: str(v) if v < 3 else "3+"
        coverage[review, final, label["raw"].get("final_basis"), ta, cap(k), cap(i)] += 1
        for subset, rule in RULES:
            if subset == "two_votes" and k != 2:
                continue
            if subset == "any_votes" and k < 1:
                continue
            if subset == "ta_label" and ta is None:
                continue
            weight = 2 if rule == "single" else 1
            selected = (i if rule == "single" else int(i >= 1) if rule in ("or", "any")
                        else int(i == k) if rule in ("and", "all") else int(ta == 1))
            row = rules[review, subset, rule]
            if final is None:
                row["n_final_null"] += weight
            else:
                row["n"] += weight
                row["r_final"] += weight * final
                row["selected"] += selected
                row["tp_final"] += selected * final
    coverage_rows = []
    for key in sorted(coverage, key=lambda key: tuple("" if v is None else str(v) for v in key)):
        review, final, basis, ta, k, i = key
        coverage_rows.append(dict(review_id=review, group=metadata[review].get("group"),
                                  label_final=final, final_basis=basis, label_ta=ta,
                                  k=k, i=i, n_records=coverage[key]))
    for review in targets:
        assert sum(r["n_records"] for r in coverage_rows if r["review_id"] == review) == sum(
            key[0] == review for key in labels)
    return [raters[key] for key in sorted(raters)], [rules[key] for key in sorted(rules)], coverage_rows


def ratio(y, m):
    return f"{y}/{m} ({y / m:.3f})" if m else "-"


def markdown(raters, rules, coverage):
    """Render only aggregate rows, with equal-review summaries before pooled values."""
    def table(title, headers, rows):
        print(f"\n### {title}\n")
        def line(values):
            print("| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in values) + " |")
        line(headers)
        line(["---"] * len(headers))
        for row in rows:
            line(row)

    reviews = sorted({r["review_id"] for r in rules})
    rows = []
    for review in reviews:
        cov = [r for r in coverage if r["review_id"] == review]
        pos = [r for r in cov if r["label_final"] == 1]
        rows.append([review, sum(r["n_records"] for r in cov), sum(r["n_records"] for r in pos),
                     *[sum(r["n_records"] for r in pos if r["k"] == k) for k in ("0", "1", "2", "3+")],
                     sum(r["n_records"] for r in pos if r["k"] != "0" and r["i"] == "0")])
    table("Final inclusion coverage", ["review", "records", "final inclusions", "k=0", "k=1", "k=2", "k=3+", "every decided rater excluded"], rows)
    lookup = {(r["review_id"], r["set"], r["rule"]): r for r in rules}
    rows = []
    for review in reviews:
        rr = [lookup[review, "two_votes", rule] for rule in ("or", "single", "and")]
        rows.append([review, rr[0]["n"], rr[0]["r_final"],
                     *[ratio(r["tp_final"], r["r_final"]) for r in rr],
                     *[ratio(r["selected"], r["n"]) for r in rr]])
    table("two_votes (single uses vote counts)", ["review", "n", "r_final", "sens or", "sens single", "sens and", "selected or", "selected single", "selected and"], rows)
    table("any_votes and ta_label", ["review", "set", "rule", "n", "r_final", "sens_final", "selected"],
          [[r["review_id"], r["set"], r["rule"], r["n"], r["r_final"], ratio(r["tp_final"], r["r_final"]), ratio(r["selected"], r["n"])]
           for r in rules if (r["set"], r["rule"]) in (("any_votes", "any"), ("ta_label", "ta_decision"))])
    rows = []
    for subset, rule in RULES:
        for measure, y, m in (("sens_final", "tp_final", "r_final"), ("selected", "selected", "n")):
            rr = [r for r in rules if r["set"] == subset and r["rule"] == rule and r[m] >= 1]
            values = [r[y] / r[m] for r in rr]
            stats = [f"{fn(values):.3f}" for fn in (mean, median, min, max)] if values else ["-"] * 4
            rows.append([subset, rule, measure, len(rr), *stats, ratio(sum(r[y] for r in rr), sum(r[m] for r in rr))])
    table("Across reviews", ["set", "rule", "measure", "reviews", "mean", "median", "min", "max", "pooled"], rows)
    table("Per rater", ["review", "rater", "sensitivity", "specificity", "include share"],
          [[r["review_id"], r["rater_id"], ratio(r["tp"], r["n_final_pos"]), ratio(r["tn"], r["n_final_neg"]), ratio(r["n_include"], r["n_decided"])] for r in raters])


def verify_bench(bench):
    """Verify the benchmark input hashes and return its manifest and file names."""
    benchmark = json.loads((Path(bench) / "benchmark.json").read_text(encoding="utf-8"))
    verified_files = sorted(["reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz"])
    mismatches = [name for name in verified_files
                  if sha256(Path(bench) / name) != benchmark["files"].get(name)]
    if mismatches:
        raise ValueError("benchmark.json does not match: " + ", ".join(mismatches))
    return benchmark, verified_files


def analyze(bench, out, reviews=None, show_markdown=False):
    benchmark, verified_files = verify_bench(bench)
    targets, raters, rules, coverage = tabulate(bench, reviews)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, fields, rows in (("raters.csv", RATER_FIELDS, raters), ("rules.csv", RULE_FIELDS, rules),
                               ("coverage.csv", COVERAGE_FIELDS, coverage)):
        with (out / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        outputs[name] = sha256(out / name)
    summary = dict(bench=str(bench), benchmark_files=benchmark["files"], verified_files=verified_files,
                   benchmark_created=benchmark["created"], reviews=targets,
                   counts=dict(records=sum(r["n_records"] for r in coverage),
                               votes_used=sum(r["n_votes"] for r in raters),
                               decided_votes=sum(r["n_decided"] for r in raters),
                               undetermined_votes=sum(r["n_undetermined"] for r in raters),
                               final_positives=sum(r["n_records"] for r in coverage if r["label_final"] == 1),
                               final_null=sum(r["n_records"] for r in coverage if r["label_final"] is None)),
                   outputs=outputs)
    json_write(out / "summary.json", summary)
    if show_markdown:
        markdown(raters, rules, coverage)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--reviews", help="comma-separated review IDs")
    parser.add_argument("--markdown", action="store_true")
    args = parser.parse_args()
    try:
        analyze(args.bench, args.out, args.reviews.split(",") if args.reviews is not None else None, args.markdown)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

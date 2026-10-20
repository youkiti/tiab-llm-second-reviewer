"""Vembye re-analysis added after seeing results (post hoc), docs/posthoc_astra_plan.md P3.

Every table here was added after the planned analysis of
docs/experiment_plan_humanvotes.md and is not part of it. The main set is
combine's two_votes (final inclusions and non-inclusions with exactly two
decided title/abstract votes). Rules and the positive threshold are combine's:
non-ok model outputs are positive, human_single counts both votes with weight 2.
Sub-items: P3a leave-one-review-out, P3b eight-pattern table, P3c vote
selection, P3d failures and long inputs, P3e review-level bootstrap,
P3f by final_basis. Only review-level intervals are produced; no vote-level
interval is computed anywhere. All validation and computation precede output
creation.
"""

import argparse
from collections import Counter, defaultdict
import csv
from itertools import combinations, product
import json
import math
from pathlib import Path
import subprocess

import numpy as np

from ..dataset import json_lines, json_write, sha256
from . import combine


LONG_INPUT = 10000
RULES = ("human_or", "human_single", "single_or_jev", "single_or_qwen")
MODELS = ("jev", "qwen")
P3A_FIELDS = ("dropped_review rule n r_final selected tp_final sensitivity selected_share "
              "selected_share_ratio_to_human_or").split()
P3B_FIELDS = "review_id human_a human_b jev observed expected_independent".split()
P3C_FIELDS = "scope bound rule records r_final tp_final sensitivity".split()
P3D_STATUS_FIELDS = "review_id label_final model n status_ok status_not_ok n_long n_long_not_ok".split()
P3D_SPLIT_FIELDS = ("review_id model records_one_vote_excluded records_kept_valid_positive "
                    "records_kept_status_not_ok records_not_kept votes_excluded votes_kept_valid_positive "
                    "votes_kept_status_not_ok votes_not_kept").split()
P3E_FIELDS = (["unit"] + combine.PAIRED_FIELDS)
P3F_FIELDS = "final_basis rule r_final tp_final sensitivity overall_sensitivity".split()


def frac(y, m):
    return y / m if m else None


def selected_value(rule, include, decisions):
    """Selected count for a pair with `include` include votes; combine's rule definitions."""
    if rule == "human_or":
        return int(include >= 1)
    if rule == "human_single":
        return include
    return 2 if decisions[rule[len("single_or_"):]] else include


def weight_of(rule):
    return 1 if rule == "human_or" else 2


def read_records(bench):
    lengths = {}
    for row in json_lines(Path(bench) / "records.jsonl.gz"):
        key = row["review_id"], row["record_id"]
        if key in lengths:
            raise ValueError("duplicate record row")
        lengths[key] = len(row.get("title") or "") + len(row.get("abstract") or "")
    return lengths


def decided_votes(votes):
    """Decided include flags per record, ordered by rater_id."""
    found = defaultdict(list)
    for vote in votes:
        if vote["decision"] is not None:
            found[vote["review_id"], vote["record_id"]].append((vote["rater_id"], int(vote["decision"] == "include")))
    return {key: [flag for rater, flag in sorted(items)] for key, items in found.items()}


def record_decisions(scores, review, record_id):
    key = f"{review}:{record_id}"
    return {model: rows[key]["decision"] for model, rows in scores.items()}


def main_rules(rules):
    return [r for r in rules if r["set"] == "two_votes" and r["rule"] in RULES]


def p3a(rules, targets):
    """P3a: pooled values with each review dropped in turn (and none dropped)."""
    rows = []
    two = main_rules(rules)
    for dropped in [""] + list(targets):
        pooled = {rule: Counter() for rule in RULES}
        for row in two:
            if row["review_id"] != dropped:
                for field in ("n", "r_final", "selected", "tp_final"):
                    pooled[row["rule"]][field] += row[field]
        reference = frac(pooled["human_or"]["selected"], pooled["human_or"]["n"])
        for rule in RULES:
            c = pooled[rule]
            share = frac(c["selected"], c["n"])
            rows.append(dict(dropped_review=dropped, rule=rule, n=c["n"], r_final=c["r_final"],
                             selected=c["selected"], tp_final=c["tp_final"],
                             sensitivity=frac(c["tp_final"], c["r_final"]), selected_share=share,
                             selected_share_ratio_to_human_or=frac(share, reference) if share is not None else None))
    return rows


def p3b(targets, labels, votes_by_record, scores):
    """P3b: eight (human A, human B, Jev) patterns among two_votes final inclusions."""
    observed = {review: Counter() for review in targets}
    for (review, record_id), label in labels.items():
        flags = votes_by_record.get((review, record_id), [])
        if label["label_final"] != 1 or len(flags) != 2:
            continue
        observed[review][(*flags, record_decisions(scores, review, record_id)["jev"])] += 1
    rows = []
    for review in targets:
        total = sum(observed[review].values())
        marginals = [frac(sum(n for pattern, n in observed[review].items() if pattern[axis]), total)
                     for axis in range(3)]
        for pattern in product((0, 1), repeat=3):
            expected = (total * math.prod(p if x else 1 - p for p, x in zip(marginals, pattern))
                        if total else 0.0)
            rows.append(dict(review_id=review, human_a=pattern[0], human_b=pattern[1], jev=pattern[2],
                             observed=observed[review][pattern], expected_independent=expected))
    return rows


def p3c(rules, targets, labels, votes_by_record, scores):
    """P3c: add records with 3 or more decided votes (all pairs, equal weights); bound records with fewer."""
    main = {rule: Counter() for rule in RULES}
    for row in main_rules(rules):
        for field in ("r_final", "tp_final"):
            main[row["rule"]][field] += row[field]
    main_records = main["human_or"]["r_final"]
    extra = {rule: Counter() for rule in RULES}
    short = {(bound, rule): Counter() for bound in ("lower", "upper") for rule in RULES}
    n_many = n_short = 0
    for (review, record_id), label in labels.items():
        if label["label_final"] != 1:
            continue
        flags = votes_by_record.get((review, record_id), [])
        decisions = record_decisions(scores, review, record_id)
        if len(flags) >= 3:
            n_many += 1
            pairs = list(combinations(flags, 2))
            for pair in pairs:
                for rule in RULES:
                    extra[rule]["r_final"] += weight_of(rule) / len(pairs)
                    extra[rule]["tp_final"] += selected_value(rule, sum(pair), decisions) / len(pairs)
        elif len(flags) < 2:
            n_short += 1
            for bound, include in (("lower", sum(flags)), ("upper", sum(flags) + 2 - len(flags))):
                for rule in RULES:
                    short[bound, rule]["r_final"] += weight_of(rule)
                    short[bound, rule]["tp_final"] += selected_value(rule, include, decisions)
    rows = []

    def add(scope, bound, rule, records, r_final, tp_final):
        rows.append(dict(scope=scope, bound=bound, rule=rule, records=records, r_final=r_final,
                         tp_final=tp_final, sensitivity=frac(tp_final, r_final)))

    for rule in RULES:
        add("main_two_votes", "point", rule, main_records, main[rule]["r_final"], main[rule]["tp_final"])
        add("main_plus_three_or_more_votes", "point", rule, main_records + n_many,
            main[rule]["r_final"] + extra[rule]["r_final"], main[rule]["tp_final"] + extra[rule]["tp_final"])
        add("three_or_more_votes_only", "point", rule, n_many, extra[rule]["r_final"], extra[rule]["tp_final"])
        for bound in ("lower", "upper"):
            c = short[bound, rule]
            add("fewer_than_two_votes_only", bound, rule, n_short, c["r_final"], c["tp_final"])
            add("main_plus_fewer_than_two_votes", bound, rule, main_records + n_short,
                main[rule]["r_final"] + c["r_final"], main[rule]["tp_final"] + c["tp_final"])
    return rows


def p3d(targets, labels, votes_by_record, scores, lengths):
    """P3d: status counts and long inputs; split of single-vote misses kept by the model."""
    status = {}
    split = {}
    for review in [*targets, "ALL"]:
        for model in MODELS:
            split[review, model] = Counter()
            for final in (0, 1):
                status[review, final, model] = Counter()
    for (review, record_id), label in labels.items():
        long = lengths[review, record_id] > LONG_INPUT
        flags = votes_by_record.get((review, record_id), [])
        for model in MODELS:
            row = scores[model][f"{review}:{record_id}"]
            ok = row["status"] == "ok"
            for target in (review, "ALL"):
                c = status[target, label["label_final"], model]
                c["n"] += 1
                c["status_ok"] += ok
                c["status_not_ok"] += not ok
                c["n_long"] += long
                c["n_long_not_ok"] += long and not ok
                if label["label_final"] == 1 and len(flags) == 2 and sum(flags) < 2:
                    s = split[target, model]
                    votes = 2 - sum(flags)
                    kept = "kept_valid_positive" if ok and row["decision"] else "kept_status_not_ok" if not ok else "not_kept"
                    s["records_one_vote_excluded"] += 1
                    s["records_" + kept] += 1
                    s["votes_excluded"] += votes
                    s["votes_" + kept] += votes
    status_rows = [dict(review_id=review, label_final=final, model=model,
                        **{f: status[review, final, model][f] for f in P3D_STATUS_FIELDS[3:]})
                   for review in [*targets, "ALL"] for final in (0, 1) for model in MODELS]
    split_rows = [dict(review_id=review, model=model, **{f: split[review, model][f] for f in P3D_SPLIT_FIELDS[2:]})
                  for review in [*targets, "ALL"] for model in MODELS]
    return status_rows, split_rows


def p3e(rules, models, targets, bootstrap, master_seed):
    """P3e: combine.paired, which resamples whole reviews with rules paired."""
    rng = np.random.default_rng(np.random.SeedSequence(master_seed))
    rows = combine.paired(rules, models, bootstrap, rng)
    assert all(r["reviews"] == len(targets) for r in rows), "bootstrap must resample the reviews"
    return [dict(unit="review", **r) for r in rows if r["set"] == "two_votes"]


def p3f(basis):
    """P3f: sensitivity of the four rules by final_basis on two_votes, with the overall value."""
    pooled = defaultdict(Counter)
    for row in basis:
        if row["set"] == "two_votes" and row["rule"] in RULES:
            for field in ("r_final", "tp_final"):
                pooled[row["rule"], row["final_basis"]][field] += row[field]
    rows = []
    for rule in RULES:
        bases = sorted(b for r, b in pooled if r == rule)
        total = Counter()
        for b in bases:
            total.update(pooled[rule, b])
        overall = frac(total["tp_final"], total["r_final"])
        for b in bases:
            c = pooled[rule, b]
            rows.append(dict(final_basis=b, rule=rule, r_final=c["r_final"], tp_final=c["tp_final"],
                             sensitivity=frac(c["tp_final"], c["r_final"]), overall_sensitivity=overall))
    return rows


def git_revision():
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[2],
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def markdown(tables):
    for name, (fields, rows) in tables.items():
        print(f"\n### {name}\n")
        for row in [fields, ["---"] * len(fields), *[[r[f] for f in fields] for r in rows]]:
            print("| " + " | ".join("-" if v is None else f"{v:.4f}" if isinstance(v, float) else
                                    str(v).replace("|", "\\|").replace("\n", " ") for v in row) + " |")


def analyze(bench, scores, out, show_markdown=False, threshold=0.3, bootstrap=2000, master_seed=20260719):
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be finite and in [0, 1]")
    if type(bootstrap) is not int or bootstrap < 1:
        raise ValueError("bootstrap must be a positive integer")
    if type(master_seed) is not int or master_seed < 0:
        raise ValueError("master seed must be a nonnegative integer")
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = combine.read_inputs(
        bench, scores, threshold)
    if not set(MODELS) <= models.keys():
        raise ValueError("P3 needs score files named jev and qwen")
    lengths = read_records(bench)
    if set(labels) - set(lengths):
        raise ValueError("labels have no record row in records.jsonl.gz")
    votes_by_record = decided_votes(votes)
    rules, ta, basis, statuses, status_fields, counts, model_names = combine.tabulate(
        targets, metadata, labels, decided, models)
    status_rows, split_rows = p3d(targets, labels, votes_by_record, models, lengths)
    tables = {
        "p3a_leave_one_review_out.csv": (P3A_FIELDS, p3a(rules, targets)),
        "p3b_patterns.csv": (P3B_FIELDS, p3b(targets, labels, votes_by_record, models)),
        "p3c_vote_selection.csv": (P3C_FIELDS, p3c(rules, targets, labels, votes_by_record, models)),
        "p3d_status.csv": (P3D_STATUS_FIELDS, status_rows),
        "p3d_split.csv": (P3D_SPLIT_FIELDS, split_rows),
        "p3e_bootstrap.csv": (P3E_FIELDS, p3e(rules, model_names, targets, bootstrap, master_seed)),
        "p3f_basis.csv": (P3F_FIELDS, p3f(basis)),
    }
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, (fields, rows) in tables.items():
        with (out / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        outputs[name] = sha256(out / name)
    manifest = dict(bench=str(bench), benchmark_files=benchmark["files"], verified_files=files,
                    records_sha256=sha256(Path(bench) / "records.jsonl.gz"), scores=provenance,
                    git_commit=git_revision(), threshold=threshold, bootstrap=bootstrap,
                    master_seed=master_seed, bootstrap_unit="review", reviews=targets, outputs=outputs,
                    note="post hoc; docs/posthoc_astra_plan.md P3; not the planned analysis")
    json_write(out / "manifest.json", manifest)
    if show_markdown:
        print("These tables were added after the plan and are not the planned analysis.")
        markdown(tables)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--scores", action="append", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--threshold", type=float, default=0.3)
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument("--master-seed", type=int, default=20260719)
    args = parser.parse_args()
    try:
        analyze(args.bench, args.scores, args.out, args.markdown, args.threshold, args.bootstrap, args.master_seed)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

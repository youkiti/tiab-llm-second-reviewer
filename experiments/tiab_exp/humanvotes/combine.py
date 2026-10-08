"""Tabulate human votes combined with complete model outputs.

Non-ok outputs are positive (sent on to humans), never negative. Final labels
must be non-null. Weight-2 rows count the two actual votes per record: their
proportions are the expected result of keeping one actual rater at random.
All validation and computation precede output creation.
"""

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import re
from statistics import mean, median

import numpy as np

from ..dataset import json_lines, json_write, sha256
from . import accuracy, audit_overlay


SETS = ("two_votes", "two_votes_ta_pass", "all_records", "all_records_ta_pass")
TA_FIELDS = "review_id model n_ta_pos tp_ta n_ta_null".split()
BASIS_FIELDS = "review_id set rule final_basis r_final tp_final".split()
CHANGE_FIELDS = "version review_id n_records n_final_pos n_ta_pos n_ta_null n_two_votes n_final_pos_two_votes".split()
PAIRED_FIELDS = ("set rule reviews sensitivity_single_or sensitivity_human_or sensitivity_difference "
                 "selected_share_single_or selected_share_human_or selected_share_ratio "
                 "difference_low difference_high difference_dropped ratio_low ratio_high ratio_dropped").split()


def score_spec(value):
    """Parse a named score path, reserving pseudo-model and human rule names."""
    name, separator, path = value.partition("=")
    if not separator or not path or not re.fullmatch(r"[a-z0-9]+", name) or name in ("or", "any"):
        raise ValueError("--scores must be name=path; names use [a-z0-9]+ except or and any")
    return name, Path(path)


def rule_names(subset, models):
    return (["human_or", "human_single", *["single_or_" + m for m in models]]
            if subset.startswith("two_votes") else []) + models


def read_inputs(bench, scores, threshold):
    root = Path(bench)
    benchmark = json.loads((root / "benchmark.json").read_text(encoding="utf-8"))
    files = sorted(["reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz"])
    mismatches = [name for name in files if sha256(root / name) != benchmark["files"].get(name)]
    if mismatches:
        raise ValueError("benchmark.json does not match: " + ", ".join(mismatches))
    specs = [score_spec(value) for value in scores]
    if not specs or len({name for name, path in specs}) != len(specs):
        raise ValueError("at least one score file and unique model names are required")
    models, provenance = {}, []
    targets, ids = None, None
    for name, path in specs:
        rows = {}
        for row in json_lines(path):
            if not {"id", "review", "label", "label_ta", "status", "p"} <= row.keys():
                raise ValueError(f"{name}: missing score fields")
            key, review, status, p = row["id"], row["review"], row["status"], row["p"]
            if (not isinstance(review, str) or not review or not isinstance(key, str)
                    or not key.startswith(review + ":") or not key[len(review) + 1:]):
                raise ValueError(f"{name}: invalid score id/review prefix")
            if key in rows:
                raise ValueError(f"{name}: duplicate score id {key}")
            if not isinstance(status, str) or not status:
                raise ValueError(f"{name}: invalid status")
            if status == "ok":
                if type(p) not in (int, float) or not math.isfinite(p) or not 0 <= p <= 1:
                    raise ValueError(f"{name}: ok score requires finite p in [0, 1]")
            elif p is not None:
                raise ValueError(f"{name}: non-ok score requires null p")
            row["decision"] = int(status != "ok" or p >= threshold)
            rows[key] = row
        present = {r["review"] for r in rows.values()}
        if not present:
            raise ValueError(f"{name}: no target reviews")
        if targets is None:
            targets, ids = present, set(rows)
        elif present != targets or set(rows) != ids:
            raise ValueError(f"{name}: score files have different reviews or record ids")
        models[name] = rows
        provenance.append(dict(name=name, path=str(path), sha256=sha256(path),
                               meta=json.loads(Path(str(path) + ".meta.json").read_text(encoding="utf-8"))))
    metadata = {r["review_id"]: r for r in json_lines(root / "reviews.jsonl")}
    if targets - metadata.keys():
        raise ValueError("unknown review id: " + ", ".join(sorted(targets - metadata.keys())))
    labels = {}
    for row in json_lines(root / "labels.jsonl.gz"):
        if row["review_id"] not in targets:
            continue
        key = row["review_id"], row["record_id"]
        if key in labels:
            raise ValueError("duplicate label record")
        if type(row["label_final"]) is not int or row["label_final"] not in (0, 1):
            raise ValueError(f"review {key[0]}: label_final must be non-null 0/1")
        if row["label_ta"] is not None and (type(row["label_ta"]) is not int or row["label_ta"] not in (0, 1)):
            raise ValueError(f"review {key[0]}: invalid label_ta")
        labels[key] = row
    for review in sorted(targets):
        expected = {f"{rid}:{record}" for rid, record in labels if rid == review}
        for name, rows in models.items():
            actual = {key for key, row in rows.items() if row["review"] == review}
            if expected != actual:
                raise ValueError(f"review {review}: {name}: benchmark={len(expected)}, scores={len(actual)}, "
                                 f"missing={len(expected - actual)}, extra={len(actual - expected)}")
    for name, rows in models.items():
        for key, row in rows.items():
            review = row["review"]
            label = labels[review, key[len(review) + 1:]]
            for field, reference in (("label", "label_final"), ("label_ta", "label_ta")):
                if type(row[field]) is not type(label[reference]) or row[field] != label[reference]:
                    raise ValueError(f"{name}: {key}: {field} mismatch")
    decided, seen, votes = defaultdict(Counter), set(), []
    for vote in json_lines(root / "votes.jsonl.gz"):
        if vote["review_id"] not in targets:
            continue
        if vote["stage"] != "title_abstract":
            raise ValueError("target review has a vote outside title_abstract")
        record = vote["review_id"], vote["record_id"]
        key = (*record, vote["rater_id"], vote["stage"])
        if key in seen:
            raise ValueError("duplicate record/rater/stage vote")
        seen.add(key)
        if record not in labels:
            raise ValueError("vote has no label record")
        if vote["decision"] not in (None, "include", "exclude"):
            raise ValueError("invalid vote decision")
        votes.append(vote)
        if vote["decision"] is not None:
            decided[record]["k"] += 1
            decided[record]["i"] += vote["decision"] == "include"
    return benchmark, files, provenance, sorted(targets), metadata, labels, decided, models, votes


def tabulate(targets, metadata, labels, decided, scores):
    models = list(scores) + (["any"] if len(scores) > 1 else [])
    rules, ta, basis = {}, {}, {}
    status_values = sorted({row["status"] for rows in scores.values() for row in rows.values()})
    status_fields = ["review_id", "model", *["status_" + s for s in status_values], "n_positive", "n_no_output"]
    statuses, counts = {}, Counter({subset: 0 for subset in SETS})
    for review in targets:
        for subset in SETS:
            for rule in rule_names(subset, models):
                row = dict.fromkeys(accuracy.RULE_FIELDS[4:], 0)
                row.update(review_id=review, group=metadata[review].get("group"), set=subset, rule=rule)
                rules[review, subset, rule] = row
        for model in models:
            ta[review, model] = dict(review_id=review, model=model, n_ta_pos=0, tp_ta=0, n_ta_null=0)
        for model in scores:
            statuses[review, model] = dict.fromkeys(status_fields[2:], 0)
            statuses[review, model].update(review_id=review, model=model)
    for record, label in labels.items():
        review, record_id = record
        key = f"{review}:{record_id}"
        decisions = {model: rows[key]["decision"] for model, rows in scores.items()}
        if len(scores) > 1:
            decisions["any"] = int(any(decisions.values()))
        final, ta_label = label["label_final"], label["label_ta"]
        k, i = decided[record]["k"], decided[record]["i"]
        for model, a in decisions.items():
            row = ta[review, model]
            row["n_ta_pos"] += ta_label == 1
            row["tp_ta"] += (ta_label == 1) * a
            row["n_ta_null"] += ta_label is None
            if model in scores:
                status = scores[model][key]["status"]
                row = statuses[review, model]
                row["status_" + status] += 1
                row["n_positive"] += a
                row["n_no_output"] += status != "ok"
        for subset in SETS:
            if subset.startswith("two_votes") and k != 2:
                continue
            if subset.endswith("_ta_pass") and final == 1 and ta_label != 1:
                continue
            counts[subset] += 1
            for rule in rule_names(subset, models):
                weight = 2 if rule == "human_single" or rule.startswith("single_or_") else 1
                selected = (int(i >= 1) if rule == "human_or" else i if rule == "human_single"
                            else (2 if decisions[rule[len("single_or_"):]] else i)
                            if rule.startswith("single_or_") else decisions[rule])
                row = rules[review, subset, rule]
                for field, value in (("n", weight), ("r_final", weight * final),
                                     ("selected", selected), ("tp_final", selected * final)):
                    row[field] += value
                if final == 1 and subset in ("two_votes", "all_records"):
                    final_basis = label["raw"].get("final_basis")
                    if final_basis is None:
                        final_basis = ""
                    bkey = review, subset, rule, final_basis
                    if bkey not in basis:
                        basis[bkey] = dict(review_id=review, set=subset, rule=rule, final_basis=final_basis,
                                           r_final=0, tp_final=0)
                    basis[bkey]["r_final"] += weight
                    basis[bkey]["tp_final"] += selected
    return ([rules[key] for key in sorted(rules)], list(ta.values()),
            [basis[key] for key in sorted(basis)], list(statuses.values()), status_fields, dict(counts), models)


def paired(rules, models, bootstrap, rng):
    """Resample whole reviews, retaining zero-positive reviews and pairing rules.

Undefined differences and ratios are dropped independently; empty intervals
and undefined pooled values are None, serialized as empty CSV cells.
"""
    reviews = sorted({row["review_id"] for row in rules})
    lookup = {(r["review_id"], r["set"], r["rule"]): r for r in rules}
    fields = ("n", "r_final", "selected", "tp_final")

    def measures(a, h):
        sa, sh = (a[3] / a[1] if a[1] else None), (h[3] / h[1] if h[1] else None)
        qa, qh = (a[2] / a[0] if a[0] else None), (h[2] / h[0] if h[0] else None)
        difference = sa - sh if sa is not None and sh is not None else None
        ratio = qa / qh if qa is not None and qh else None
        return sa, sh, difference, qa, qh, ratio

    comparisons = []
    for subset in SETS[:2]:
        for model in models:
            rule = "single_or_" + model
            a = np.array([[lookup[r, subset, rule][f] for f in fields] for r in reviews], dtype=np.int64)
            h = np.array([[lookup[r, subset, "human_or"][f] for f in fields] for r in reviews], dtype=np.int64)
            values = measures(a.sum(axis=0), h.sum(axis=0))
            row = dict(zip(PAIRED_FIELDS[:9], [subset, rule, len(reviews), *values]))
            comparisons.append((row, a, h, [], []))
    for _ in range(bootstrap):
        indices = rng.integers(0, len(reviews), size=len(reviews))
        for row, a, h, differences, ratios in comparisons:
            values = measures(a[indices].sum(axis=0), h[indices].sum(axis=0))
            if values[2] is not None:
                differences.append(values[2])
            if values[5] is not None:
                ratios.append(values[5])
    for row, a, h, differences, ratios in comparisons:
        for name, values in (("difference", differences), ("ratio", ratios)):
            low, high = np.percentile(values, [2.5, 97.5]) if values else (None, None)
            row.update({name + "_low": low, name + "_high": high, name + "_dropped": bootstrap - len(values)})
    return [row for row, *rest in comparisons]


def markdown(rules, models, paired_rows):
    def table(title, headers, rows):
        print(f"\n### {title}\n")
        for row in [headers, ["---"] * len(headers), *rows]:
            print("| " + " | ".join("-" if v is None else str(v).replace("|", "\\|").replace("\n", " ") for v in row) + " |")

    reviews = sorted({r["review_id"] for r in rules})
    lookup = {(r["review_id"], r["set"], r["rule"]): r for r in rules}
    measures = (("sensitivity", "tp_final", "r_final"), ("selected share", "selected", "n"))
    for subset in ("two_votes", "all_records"):
        names = rule_names(subset, models)
        for measure, y, m in measures:
            rows = []
            for review in reviews:
                rr = [lookup[review, subset, rule] for rule in names]
                rows.append([review, rr[0]["n"], rr[0]["r_final"], *[accuracy.ratio(r[y], r[m]) for r in rr]])
            table(f"{subset}: {measure} (single rows count votes)", ["review", "n", "r_final", *names], rows)
    rows = []
    for subset in SETS:
        for rule in rule_names(subset, models):
            for measure, y, m in measures:
                rr = [r for r in rules if r["set"] == subset and r["rule"] == rule and r[m]]
                values = [r[y] / r[m] for r in rr]
                stats = [f"{fn(values):.3f}" for fn in (mean, median, min, max)] if values else ["-"] * 4
                rows.append([subset, rule, measure, len(rr), *stats, accuracy.ratio(sum(r[y] for r in rr), sum(r[m] for r in rr))])
    table("Across reviews", ["set", "rule", "measure", "reviews", "mean", "median", "min", "max", "pooled"], rows)
    table("Paired comparisons", PAIRED_FIELDS, [[r[f] for f in PAIRED_FIELDS] for r in paired_rows])


def overlay_markdown(rules, models, paired_rows, changes):
    """Print pooled overlay tables separately from the planned analysis."""
    print("These overlay tables were added after the plan and are not the planned analysis.")
    def table(headers, rows):
        print()
        for row in [headers, ["---"] * len(headers), *rows]:
            print("| " + " | ".join("-" if v is None else str(v).replace("|", "\\|").replace("\n", " ") for v in row) + " |")
    rows = []
    for version in audit_overlay.VERSIONS:
        for subset in ("two_votes", "all_records"):
            for rule in rule_names(subset, models):
                rr = [r for r in rules if (r["version"], r["set"], r["rule"]) == (version, subset, rule)]
                for measure, y, m in (("sensitivity", "tp_final", "r_final"), ("selected share", "selected", "n")):
                    rows.append([version, subset, rule, measure,
                                 accuracy.ratio(sum(r[y] for r in rr), sum(r[m] for r in rr))])
    table(["version", "set", "rule", "measure", "pooled"], rows)
    fields = ["version"] + PAIRED_FIELDS
    table(fields, [[r[f] for f in fields] for r in paired_rows])
    table(["version"] + CHANGE_FIELDS[2:],
          [[version, *[sum(r[f] for r in changes if r["version"] == version) for f in CHANGE_FIELDS[2:]]]
           for version in audit_overlay.VERSIONS])


def analyze(bench, scores, out, show_markdown=False, threshold=0.3, bootstrap=2000, master_seed=20260719,
            corrections=None):
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be finite and in [0, 1]")
    if type(bootstrap) is not int or bootstrap < 1:
        raise ValueError("bootstrap must be a positive integer")
    if type(master_seed) is not int or master_seed < 0:
        raise ValueError("master seed must be a nonnegative integer")
    benchmark, files, provenance, targets, metadata, labels, decided, scores, votes = read_inputs(bench, scores, threshold)
    if corrections is not None:
        correction_data = json.loads(Path(corrections).read_text(encoding="utf-8"))
        for entry in correction_data.get("links", []) + correction_data.get("set_aside_as_pass", []):
            if entry["review_id"] not in targets:
                raise ValueError(f"corrections entry for non-target review: {entry}")
        audit_overlay.validate_corrections(correction_data, labels, votes)
    rules, ta, basis, statuses, status_fields, counts, models = tabulate(targets, metadata, labels, decided, scores)
    # Accuracy restricts targets by review metadata; compare every eligible review.
    eligible = [r for r in targets if metadata[r]["n_label_final_pos"] is not None]
    if eligible:
        reference = {(r["review_id"], r["rule"]): r for r in accuracy.tabulate(bench, eligible)[2] if r["set"] == "two_votes"}
        for row in rules:
            if row["review_id"] in eligible and row["set"] == "two_votes" and row["rule"] in ("human_or", "human_single"):
                other = reference[row["review_id"], row["rule"][len("human_"):]]
                assert all(row[f] == other[f] for f in ("n", "r_final", "selected", "tp_final"))
    rng = np.random.default_rng(np.random.SeedSequence(master_seed))
    paired_rows = paired(rules, models, bootstrap, rng)
    extra_outputs = []
    if corrections is not None:
        rules_versions, paired_versions, changes_versions = [], [], []
        for version in audit_overlay.VERSIONS:
            ll, vv = audit_overlay.transform(labels, votes, correction_data, version)
            cc = audit_overlay.vote_counts(vv)
            rr = tabulate(targets, metadata, ll, cc, scores)[0]
            pp = paired(rr, models, bootstrap, np.random.default_rng(np.random.SeedSequence(master_seed)))
            if version == "plan":
                assert rr == rules, "plan overlay rules differ from planned rules"
                assert pp == paired_rows, "plan overlay paired rows differ from planned paired rows"
            rules_versions.extend(dict(version=version, **r) for r in rr)
            paired_versions.extend(dict(version=version, **r) for r in pp)
            for review in targets:
                records = [(key, r) for key, r in ll.items() if key[0] == review]
                changes_versions.append(dict(version=version, review_id=review, n_records=len(records),
                    n_final_pos=sum(r["label_final"] == 1 for key, r in records),
                    n_ta_pos=sum(r["label_ta"] == 1 for key, r in records),
                    n_ta_null=sum(r["label_ta"] is None for key, r in records),
                    n_two_votes=sum(cc[key]["k"] == 2 for key, r in records),
                    n_final_pos_two_votes=sum(r["label_final"] == 1 and cc[key]["k"] == 2 for key, r in records)))
        extra_outputs = [("rules_versions.csv", ["version"] + accuracy.RULE_FIELDS, rules_versions),
                         ("paired_versions.csv", ["version"] + PAIRED_FIELDS, paired_versions),
                         ("changes_versions.csv", CHANGE_FIELDS, changes_versions)]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    outputs, overlay_outputs = {}, {}
    for name, fields, rows in (("rules.csv", accuracy.RULE_FIELDS, rules), ("ta_recall.csv", TA_FIELDS, ta),
                               ("basis.csv", BASIS_FIELDS, basis), ("status.csv", status_fields, statuses),
                               ("paired.csv", PAIRED_FIELDS, paired_rows), *extra_outputs):
        with (out / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        (overlay_outputs if name.endswith("_versions.csv") else outputs)[name] = sha256(out / name)
    summary = dict(bench=str(bench), benchmark_files=benchmark["files"], verified_files=files,
                   benchmark_created=benchmark["created"], scores=provenance, threshold=threshold,
                   bootstrap=bootstrap, master_seed=master_seed, reviews=targets,
                   counts=dict(records=len(labels), final_positives=sum(r["label_final"] for r in labels.values()),
                               sets=counts), outputs=outputs)
    if corrections is not None:
        summary["overlay"] = dict(corrections=dict(path=str(corrections), sha256=sha256(corrections)),
                                  versions=list(audit_overlay.VERSIONS), outputs=overlay_outputs,
                                  note="added after docs/experiment_plan_humanvotes.md; not the planned analysis")
    json_write(out / "summary.json", summary)
    if show_markdown:
        markdown(rules, models, paired_rows)
        if corrections is not None:
            overlay_markdown(rules_versions, models, paired_versions, changes_versions)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--scores", action="append", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--corrections")
    parser.add_argument("--threshold", type=float, default=0.3)
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument("--master-seed", type=int, default=20260719)
    args = parser.parse_args()
    try:
        analyze(args.bench, args.scores, args.out, args.markdown, args.threshold, args.bootstrap, args.master_seed,
                corrections=args.corrections)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

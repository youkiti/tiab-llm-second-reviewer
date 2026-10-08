"""Human-vote audit tables added after docs/experiment_plan_humanvotes.md.

Section 9 requires analyses outside that plan to be reported separately as added
after seeing results. This module never writes to the bench and does not replace
accuracy.py's tables. Input hashes and corrections are checked before writing.
Targets have non-null n_label_final_pos. Record counts and vote validation use
accuracy.tabulate_rows: only title_abstract votes are allowed, record/rater/stage
must be unique, and decided votes are include or exclude. Null decisions are
undetermined, not exclusions. k counts decided votes; i counts include votes.
Null final labels are counted separately, not as negatives.

plan is unchanged. set_aside_pass sets label_ta to 1 only when the review matches
and raw.ris_files equals exactly [ris_file]; it changes a null vote to include
only for the matching review and undetermined_reason. links_strict removes only
listed different_item and other_version links; unclear links remain and are
counted. Losing the last report sets label_final to 0 and final_basis to
audit_removed. set_aside_pass+links_strict applies both on fresh copies.

A report is (review_id, report_id) with at least one linked target record in that
version. all_reports includes every such report and catches any label_ta == 1,
counting null TA as a miss. ta_label requires a non-null TA on at least one
record and catches any label_ta == 1. any_votes requires any record with k >= 1
and catches any i >= 1. two_votes requires any record with k == 2; OR catches
any such record with i >= 1 and AND any such record with i == 2. There is no
report-level single rule: duplicate records can have different rater pairs, so
keeping one of the two raters at random is not defined per report. Zero-report
reviews still have rows. Report links list plan links with uncapped integer k/i
and their set-aside counterparts; null values are empty CSV cells.
"""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import json
from pathlib import Path

from ..dataset import json_lines, json_write, sha256
from . import accuracy


DEFAULT_CORRECTIONS = Path(__file__).with_name("vembye_audit_corrections.json")
VERSIONS = ("plan", "set_aside_pass", "links_strict", "set_aside_pass+links_strict")
REPORT_FIELDS = "version review_id group set rule n_reports caught".split()
LINK_FIELDS = "review_id report_id record_id final_basis label_ta k i relation label_ta_set_aside_pass k_set_aside_pass i_set_aside_pass".split()
REPORT_RULES = [("all_reports", "any_record_ta_pass_null_as_miss"),
                ("ta_label", "any_record_ta_pass"), ("any_votes", "any"),
                ("two_votes", "or"), ("two_votes", "and")]


def label_matches(row, entry):
    return row["review_id"] == entry["review_id"] and row["raw"].get("ris_files") == [entry["ris_file"]]


def vote_matches(row, entry):
    return (row["review_id"] == entry["review_id"] and row["decision"] is None
            and row.get("undetermined_reason") == entry["undetermined_reason"])


def validate_corrections(corrections, labels, votes):
    """Reject unsupported or stale corrections before creating outputs."""
    if type(corrections.get("format")) is not int or corrections["format"] != 1:
        raise ValueError(f"invalid corrections format: {corrections.get('format')!r}")
    seen = set()
    for entry in corrections["links"]:
        key = entry["review_id"], entry["record_id"], entry["report_id"]
        if entry["relation"] not in ("different_item", "other_version", "unclear"):
            raise ValueError(f"unknown relation in links entry: {entry}")
        if key in seen:
            raise ValueError(f"duplicate links entry: {entry}")
        seen.add(key)
        if key[:2] not in labels or key[2] not in labels[key[:2]]["raw"].get("final_reports", []):
            raise ValueError(f"stale links entry: {entry}")
    for entry in corrections["set_aside_as_pass"]:
        if not any(label_matches(r, entry) for r in labels.values()) and not any(
                vote_matches(r, entry) for r in votes):
            raise ValueError(f"unmatched set_aside_as_pass entry: {entry}")


def transform(labels, votes, corrections, version):
    """Return independent rows for one overlay version."""
    labels, votes = deepcopy(labels), deepcopy(votes)
    if "set_aside_pass" in version:
        for entry in corrections["set_aside_as_pass"]:
            for row in labels.values():
                if label_matches(row, entry):
                    row["label_ta"] = 1
            for row in votes:
                if vote_matches(row, entry):
                    row["decision"] = "include"
    if "links_strict" in version:
        for entry in corrections["links"]:
            if entry["relation"] == "unclear":
                continue
            row = labels[entry["review_id"], entry["record_id"]]
            row["raw"]["final_reports"] = [r for r in row["raw"]["final_reports"] if r != entry["report_id"]]
            if not row["raw"]["final_reports"]:
                row["label_final"] = 0
                row["raw"]["final_basis"] = "audit_removed"
    return labels, votes


def vote_counts(votes):
    """Count decided and include votes after shared vote validation."""
    counts = defaultdict(Counter)
    for row in votes:
        if row["decision"] in ("include", "exclude"):
            key = row["review_id"], row["record_id"]
            counts[key]["k"] += 1
            counts[key]["i"] += row["decision"] == "include"
    return counts


def report_rows(metadata, targets, labels, counts, version):
    reports = defaultdict(list)
    for key, row in labels.items():
        for report in set(row["raw"].get("final_reports", [])):
            reports[key[0], report].append((row["label_ta"], counts[key]["k"], counts[key]["i"]))
    totals = defaultdict(Counter)
    for (review, report), records in reports.items():
        ta_pass = any(ta == 1 for ta, k, i in records)
        results = [(True, ta_pass), (any(ta is not None for ta, k, i in records), ta_pass),
                   (any(k >= 1 for ta, k, i in records), any(i >= 1 for ta, k, i in records)),
                   (any(k == 2 for ta, k, i in records), any(k == 2 and i >= 1 for ta, k, i in records)),
                   (any(k == 2 for ta, k, i in records), any(k == 2 and i == 2 for ta, k, i in records))]
        for (subset, rule), (eligible, caught) in zip(REPORT_RULES, results):
            totals[review, subset, rule]["n_reports"] += eligible
            totals[review, subset, rule]["caught"] += eligible and caught
    return [dict(version=version, review_id=review, group=metadata[review].get("group"),
                 set=subset, rule=rule, n_reports=totals[review, subset, rule]["n_reports"],
                 caught=totals[review, subset, rule]["caught"])
            for review in targets for subset, rule in REPORT_RULES]


def markdown(rules, reports, changes):
    print("These tables were added after the plan and are not the planned analysis.")
    def table(headers, rows):
        print()
        for row in [headers, ["---"] * len(headers), *rows]:
            print("| " + " | ".join(str(v) for v in row) + " |")
    rows = []
    for version in VERSIONS:
        for subset, rule in [("two_votes", r) for r in ("or", "single", "and")] + [
                ("any_votes", "any"), ("ta_label", "ta_decision")]:
            rr = [r for r in rules if (r["version"], r["set"], r["rule"]) == (version, subset, rule)]
            rows.append([version, subset, rule, accuracy.ratio(sum(r["tp_final"] for r in rr), sum(r["r_final"] for r in rr)),
                         accuracy.ratio(sum(r["selected"] for r in rr), sum(r["n"] for r in rr))])
    table(["version", "set", "rule", "pooled sensitivity", "pooled selected share"], rows)
    rows = []
    for version in VERSIONS:
        for subset, rule in REPORT_RULES:
            rr = [r for r in reports if (r["version"], r["set"], r["rule"]) == (version, subset, rule)]
            rows.append([version, subset, rule, accuracy.ratio(sum(r["caught"] for r in rr), sum(r["n_reports"] for r in rr))])
    table(["version", "set", "rule", "pooled caught reports"], rows)
    table(["change", "count"], [[key + (" " + relation if relation else ""), count]
          for key, value in changes.items() for relation, count in
          (value.items() if isinstance(value, dict) else [("", value)])])


def analyze(bench, out, corrections=DEFAULT_CORRECTIONS, show_markdown=False):
    benchmark, verified_files = accuracy.verify_bench(bench)
    root, out = Path(bench), Path(out)
    if out.resolve().is_relative_to(root.resolve()):
        raise ValueError("output directory must be outside the bench")
    metadata = {r["review_id"]: r for r in json_lines(root / "reviews.jsonl")}
    targets = sorted(r for r in metadata if metadata[r]["n_label_final_pos"] is not None)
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
    votes = [r for r in json_lines(root / "votes.jsonl.gz") if r["review_id"] in targets]
    correction_data = json.loads(Path(corrections).read_text(encoding="utf-8"))
    validate_corrections(correction_data, labels, votes)
    rules, reports, versions, snapshots = [], [], {}, {}
    for version in VERSIONS:
        ll, vv = transform(labels, votes, correction_data, version)
        raters, rr, coverage = accuracy.tabulate_rows(metadata, targets, ll, vv)
        counts = vote_counts(vv)
        pr = report_rows(metadata, targets, ll, counts, version)
        rules.extend(dict(version=version, **r) for r in rr)
        reports.extend(pr)
        versions[version] = dict(records=len(ll), final_positives=sum(r["label_final"] == 1 for r in ll.values()),
                                 final_null=sum(r["label_final"] is None for r in ll.values()),
                                 decided_votes=sum(r["n_decided"] for r in raters),
                                 undetermined_votes=sum(r["n_undetermined"] for r in raters),
                                 linked_reports=sum(r["n_reports"] for r in pr if r["set"] == "all_reports"))
        snapshots[version] = ll, vv, counts
    passed, passed_votes, passed_counts = snapshots["set_aside_pass"]
    strict = snapshots["links_strict"][0]
    relations = {(r["review_id"], r["record_id"], r["report_id"]): r["relation"] for r in correction_data["links"]}
    links = []
    for key, row in sorted(labels.items()):
        for report in sorted(set(row["raw"].get("final_reports", []))):
            counts = snapshots["plan"][2][key]
            links.append(dict(review_id=key[0], report_id=report, record_id=key[1],
                              final_basis=row["raw"].get("final_basis"), label_ta=row["label_ta"],
                              k=counts["k"], i=counts["i"], relation=relations.get((*key, report), ""),
                              label_ta_set_aside_pass=passed[key]["label_ta"],
                              k_set_aside_pass=passed_counts[key]["k"], i_set_aside_pass=passed_counts[key]["i"]))
    links.sort(key=lambda r: (r["review_id"], r["report_id"], r["record_id"]))
    changes = dict(labels_set_aside_to_pass=sum(r["label_ta"] != passed[k]["label_ta"] for k, r in labels.items()),
                   votes_set_aside_to_include=sum(a["decision"] != b["decision"] for a, b in zip(votes, passed_votes)),
                   links_removed={relation: sum(r == relation for r in relations.values())
                                  for relation in ("different_item", "other_version")},
                   links_unclear=sum(r == "unclear" for r in relations.values()),
                   records_turned_negative=sum(r["label_final"] != 0 and strict[k]["label_final"] == 0
                                               for k, r in labels.items()))
    out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, fields, rows in (("rules_versions.csv", ["version"] + accuracy.RULE_FIELDS, rules),
                               ("report_rules.csv", REPORT_FIELDS, reports), ("report_links.csv", LINK_FIELDS, links)):
        with (out / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        outputs[name] = sha256(out / name)
    summary = dict(bench=str(bench), benchmark_files=benchmark["files"], verified_files=verified_files,
                   benchmark_created=benchmark["created"], corrections=dict(path=str(corrections), sha256=sha256(corrections)),
                   reviews=targets, versions=versions, changes=changes, outputs=outputs)
    json_write(out / "summary.json", summary)
    if show_markdown:
        markdown(rules, reports, changes)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--corrections", default=DEFAULT_CORRECTIONS)
    parser.add_argument("--markdown", action="store_true")
    args = parser.parse_args()
    try:
        analyze(args.bench, args.out, args.corrections, args.markdown)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

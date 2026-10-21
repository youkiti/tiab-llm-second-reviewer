"""Vembye cost sensitivity and subgroup-type definitions, added after seeing results (post hoc).

docs/posthoc_astra_plan.md P2c (re-read sensitivity) and P4g (strict and broad subgroup-type
definition on the Vembye reviews). Neither is part of the planned analysis of
docs/experiment_plan_humanvotes.md.

The set is combine's ``two_votes``: records with exactly two decided title/abstract votes. Each
vote is one single rater; a record counts twice (weight 2), as ``human_single`` and
``single_or_jev`` do in combine. A model is positive when its status is not ok or p >= the
threshold, as in combine.

P2c: a single vote that excluded a record Jev calls positive is re-read; the re-read passes the
record with probability ``p_final`` when it is a final inclusion and ``p_other`` otherwise. All
values are exact expectations from the counts of (final label, include votes, Jev decision)
cells; nothing is simulated. Votes pass independently, so the final inclusions a review gains
back are Binomial(re-read final-inclusion votes, p_final); the probability that a review reaches
sensitivity 0.95 is computed per single-human workflow: the two votes of a record are split into
workflow A (the rater whose ``rater_id`` sorts first, as ``posthoc_astra.decided_votes`` orders
them) and workflow B, and each workflow reaches 0.95 when the binomial count of its own re-read
final inclusions is large enough (records, not votes: R is the final-inclusion record count). The
review's probability is the mean of the two workflows. The expected counts, selection and effort
are linear and stay in vote units (R = 2 x final inclusions) as combine does. Effort is 0.5 + re-reads / (2 n) with n
the vote-weighted record count, i.e. one judgment per re-read against the 2N judgments of two
raters on every record. ``p_other`` affects the full-text share and the effort, not the
sensitivity. With ``p_final = 1`` and ``p_other = 1`` every Jev-positive excluded vote passes,
which is combine's ``single_or_jev``; with both 0 the rule is ``human_single``.

P4g: strict = records Claude read as ``count``; broad = records the principal investigator
confirmed as ``count`` (``confirmed`` field). Strict is a subset of broad. The tally columns are
those of the tally script of the subgroup-20261020 analysis (human votes that include, pairs with
at least one include, Jev positive, single human or model per vote, Qwen).

Every command writes CSV files and ``manifest.json`` (input hashes, commit, parameters) into
``--out``; ``--markdown`` prints the tables.
"""

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path

from scipy.stats import binom

from ..dataset import json_write, sha256
from . import combine
from .posthoc_astra import decided_votes, git_revision

PLAN = "docs/posthoc_astra_plan.md"
P_FINAL = (0.75, 0.85, 0.95, 1.0)
P_OTHER = (0.05, 0.10, 0.25, 0.50)
LEVEL = (19, 20)
MODEL = "jev"
P2C_REVIEW_FIELDS = ("review_id p_final p_other n r_final expected_tp_final expected_missed expected_sensitivity "
                     "prob_sensitivity_ge_095 prob_ge_095_a prob_ge_095_b expected_selected selected_share effort "
                     "reread_votes_final reread_votes_other").split()
P2C_POOLED_FIELDS = ("p_final p_other reviews n r_final expected_tp_final expected_missed expected_sensitivity "
                     "expected_reviews_ge_095 selected_share effort").split()
P2C_REFERENCE_FIELDS = ("scope rule n r_final tp_final missed sensitivity reviews_ge_095 selected_share "
                        "effort").split()
P4G_FIELDS = ("definition group records reviews human_votes human_vote_include human_pair_union "
              "jev_positive human_single_or_jev qwen_positive human_single_or_qwen").split()
P4G_CHECK_FIELDS = "group field computed stored".split()


def frac(y, m):
    return y / m if m else None


def need_gain(r_final, base_tp):
    """Smallest number of regained final-inclusion votes with 20 (base + gain) >= 19 R (0 if none needed)."""
    num, den = LEVEL
    return max(0, -((num * r_final - den * base_tp) // -den))


def two_vote_cells(targets, labels, votes_by_record, scores, model=MODEL):
    """Counts per review of two-vote records by (final label, vote A, vote B, model decision).

    ``votes_by_record`` is ``posthoc_astra.decided_votes``: include flags ordered by rater_id, so
    A is the rater whose id sorts first.
    """
    cells = {review: Counter() for review in targets}
    for (review, record_id), label in labels.items():
        flags = votes_by_record.get((review, record_id), [])
        if len(flags) != 2:
            continue
        decision = scores[model][f"{review}:{record_id}"]["decision"]
        cells[review][label["label_final"], flags[0], flags[1], decision] += 1
    return cells


def review_totals(cells):
    """Vote-weighted totals of one review's cells, and the same counts per single-human workflow."""
    n = 2 * sum(cells.values())
    r_final = 2 * sum(c for (final, _, _, _), c in cells.items() if final == 1)
    base_selected = sum(c * (a + b) for (_, a, b, _), c in cells.items())
    base_tp = sum(c * (a + b) for (final, a, b, _), c in cells.items() if final == 1)
    reread_final = sum(c * (2 - a - b) for (final, a, b, d), c in cells.items() if final == 1 and d == 1)
    reread_other = sum(c * (2 - a - b) for (final, a, b, d), c in cells.items() if final == 0 and d == 1)
    workflows = []
    for position in (1, 2):
        workflows.append(dict(
            r_final=sum(c for key, c in cells.items() if key[0] == 1),
            base_tp=sum(c * key[position] for key, c in cells.items() if key[0] == 1),
            reread_final=sum(c for key, c in cells.items()
                             if key[0] == 1 and key[position] == 0 and key[3] == 1)))
    return dict(n=n, r_final=r_final, base_selected=base_selected, base_tp=base_tp,
                reread_final=reread_final, reread_other=reread_other, workflows=workflows)


def reach_probability(r_final, base_tp, reread_final, p_final):
    """Probability that one workflow reaches sensitivity 0.95: binomial tail on its re-read final inclusions."""
    need = need_gain(r_final, base_tp)
    if need <= 0:
        return 1.0
    if need > reread_final:
        return 0.0
    return float(binom.sf(need - 1, reread_final, p_final))


def reread_row(review, totals, p_final, p_other):
    """P2c values of one review for one (p_final, p_other)."""
    t = totals
    expected_tp = t["base_tp"] + p_final * t["reread_final"]
    selected = t["base_selected"] + p_final * t["reread_final"] + p_other * t["reread_other"]
    reach_a, reach_b = (reach_probability(w["r_final"], w["base_tp"], w["reread_final"], p_final)
                        for w in t["workflows"])
    return dict(review_id=review, p_final=p_final, p_other=p_other, n=t["n"], r_final=t["r_final"],
                expected_tp_final=expected_tp, expected_missed=t["r_final"] - expected_tp,
                expected_sensitivity=frac(expected_tp, t["r_final"]), prob_sensitivity_ge_095=(reach_a + reach_b) / 2,
                prob_ge_095_a=reach_a, prob_ge_095_b=reach_b,
                expected_selected=selected, selected_share=frac(selected, t["n"]),
                effort=0.5 + (t["reread_final"] + t["reread_other"]) / (2 * t["n"]) if t["n"] else None,
                reread_votes_final=t["reread_final"], reread_votes_other=t["reread_other"])


def p2c_tables(cells_by_review, p_final=P_FINAL, p_other=P_OTHER):
    """P2c per review and pooled, for every (p_final, p_other)."""
    totals = {review: review_totals(cells) for review, cells in cells_by_review.items()}
    reviews, pooled = [], []
    for pf in p_final:
        for po in p_other:
            rows = [reread_row(review, t, pf, po) for review, t in totals.items()]
            reviews.extend(rows)
            n = sum(r["n"] for r in rows)
            r_final = sum(r["r_final"] for r in rows)
            tp = sum(r["expected_tp_final"] for r in rows)
            reads = sum(r["reread_votes_final"] + r["reread_votes_other"] for r in rows)
            pooled.append(dict(p_final=pf, p_other=po, reviews=len(rows), n=n, r_final=r_final,
                               expected_tp_final=tp, expected_missed=r_final - tp,
                               expected_sensitivity=frac(tp, r_final),
                               expected_reviews_ge_095=sum(r["prob_sensitivity_ge_095"] for r in rows if r["r_final"]),
                               selected_share=frac(sum(r["expected_selected"] for r in rows), n),
                               effort=0.5 + reads / (2 * n) if n else None))
    return reviews, pooled


def reference_rows(rules, cells_by_review):
    """combine's human_or, human_single and single_or_jev on two_votes, pooled, with their effort."""
    totals = {review: review_totals(cells) for review, cells in cells_by_review.items()}
    reads = sum(t["reread_final"] + t["reread_other"] for t in totals.values())
    n_all = sum(t["n"] for t in totals.values())
    efforts = {"human_or": 1.0, "human_single": 0.5, "single_or_" + MODEL: 0.5 + reads / (2 * n_all)}
    result = []
    for rule, effort in efforts.items():
        group = [r for r in rules if r["set"] == "two_votes" and r["rule"] == rule]
        n = sum(r["n"] for r in group)
        r_final = sum(r["r_final"] for r in group)
        tp = sum(r["tp_final"] for r in group)
        reached = sum(1 for r in group if r["r_final"] and 20 * r["tp_final"] >= 19 * r["r_final"])
        result.append(dict(scope="pooled", rule=rule, n=n, r_final=r_final, tp_final=tp, missed=r_final - tp,
                           sensitivity=frac(tp, r_final), reviews_ge_095=reached,
                           selected_share=frac(sum(r["selected"] for r in group), n), effort=effort))
    return result


def subgroup_records(targets, metadata, labels, decided, scores):
    """Final inclusions with two decided votes in the reviews that have a final-inclusion count."""
    eligible = {r for r in targets if metadata[r]["n_label_final_pos"] is not None}
    result = {}
    for (review, record_id), label in labels.items():
        counts = decided[review, record_id]
        if review in eligible and label["label_final"] == 1 and counts["k"] == 2:
            key = f"{review}:{record_id}"
            result[key] = dict(review=review, include=counts["i"],
                               **{name: rows[key]["decision"] for name, rows in scores.items()})
    return result


def definition_sets(readings, confirmed, target_ids):
    """P4g: record ids of the strict and the broad definition, checked against the target set."""
    ids = [r["record_id"] for r in confirmed]
    if len(ids) != len(set(ids)) or set(ids) != set(target_ids):
        raise ValueError(f"confirmed set differs from the two-vote final inclusions: {len(set(ids))} vs {len(target_ids)}")
    if {r["record_id"] for r in readings} != set(ids):
        raise ValueError("readings and confirmed files list different records")
    if any(c.get("confirmed") not in ("count", "not") for c in confirmed):
        raise ValueError("record without a confirmed count/not decision")
    labels = {r["record_id"]: r["label"] for r in readings}
    strict = {i for i, label in labels.items() if label == "count"}
    broad = {c["record_id"] for c in confirmed if c["confirmed"] == "count"}
    if not strict <= broad:
        raise ValueError("strict set is not inside the broad set")
    return strict, broad


def tally(records, subgroup):
    """P4g tally rows for one definition: the subgroup and the rest of the final inclusions."""
    rows = []
    for group in ("subgroup", "other"):
        keys = sorted(k for k in records if (k in subgroup) == (group == "subgroup"))
        row = dict(group=group, records=len(keys), human_votes=2 * len(keys),
                   human_vote_include=sum(records[k]["include"] for k in keys),
                   human_pair_union=sum(records[k]["include"] >= 1 for k in keys),
                   reviews=len({records[k]["review"] for k in keys}))
        for name in ("jev", "qwen"):
            row[f"{name}_positive"] = sum(records[k][name] for k in keys)
            row[f"human_single_or_{name}"] = sum(2 if records[k][name] else records[k]["include"] for k in keys)
        rows.append(row)
    return rows


def p4g_rows(records, strict, broad):
    rows = []
    for name, subgroup in (("strict_claude_count", strict), ("broad_confirmed_count", broad)):
        rows.extend(dict(definition=name, **row) for row in tally(records, subgroup))
    return rows


def check_against_tally(rows, stored):
    """Compare the broad rows with the stored tally of the subgroup analysis; one row per mismatch."""
    mismatches = []
    for row in stored["rows"]:
        mine = next(r for r in rows if r["definition"] == "broad_confirmed_count" and r["group"] == row["group"])
        for field, value in row.items():
            if field != "group" and mine[field] != value:
                mismatches.append(dict(group=row["group"], field=field, computed=mine[field], stored=value))
    return mismatches


def write_csv(path, fields, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def markdown(tables):
    for name, (fields, rows) in tables.items():
        print(f"\n### {name}\n")
        for row in [fields, ["---"] * len(fields), *[[r[f] for f in fields] for r in rows]]:
            print("| " + " | ".join("-" if v is None else f"{v:.4f}" if isinstance(v, float) else
                                    str(v).replace("|", "\\|").replace("\n", " ") for v in row) + " |")


def finish(out, tables, manifest, show_markdown):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, (fields, rows) in tables.items():
        write_csv(out / name, fields, rows)
        outputs[name] = sha256(out / name)
    json_write(out / "manifest.json", dict(manifest, git_commit=git_revision(), outputs=outputs,
                                           note=f"post hoc; {PLAN}; not the planned analysis"))
    if show_markdown:
        print("These tables were added after the plan and are not the planned analysis.")
        markdown(tables)


def load(bench, scores, threshold):
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be finite and in [0, 1]")
    return combine.read_inputs(bench, scores, threshold)


def analyze_p2c(bench, scores, out, show_markdown=False, threshold=0.3):
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = load(bench, scores, threshold)
    if MODEL not in models:
        raise ValueError("P2c needs a score file named jev")
    cells = two_vote_cells(targets, labels, decided_votes(votes), models)
    rules = combine.tabulate(targets, metadata, labels, decided, models)[0]
    reviews, pooled = p2c_tables(cells)
    reference = reference_rows(rules, cells)
    tables = {"p2c_reviews.csv": (P2C_REVIEW_FIELDS, reviews), "p2c_pooled.csv": (P2C_POOLED_FIELDS, pooled),
              "p2c_reference.csv": (P2C_REFERENCE_FIELDS, reference)}
    manifest = dict(command="p2c", bench=str(bench), benchmark_files=benchmark["files"], scores=provenance,
                    threshold=threshold, p_final=list(P_FINAL), p_other=list(P_OTHER), reviews=targets)
    finish(out, tables, manifest, show_markdown)


def analyze_p4g(bench, scores, readings, confirmed, out, show_markdown=False, threshold=0.3, stored_tally=None):
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = load(bench, scores, threshold)
    if not {"jev", "qwen"} <= models.keys():
        raise ValueError("P4g needs score files named jev and qwen")
    records = subgroup_records(targets, metadata, labels, decided, models)
    reading_rows = json.loads(Path(readings).read_text(encoding="utf-8"))
    confirmed_rows = json.loads(Path(confirmed).read_text(encoding="utf-8"))
    strict, broad = definition_sets(reading_rows, confirmed_rows, records)
    rows = p4g_rows(records, strict, broad)
    tables = {"p4g_vembye.csv": (P4G_FIELDS, rows)}
    mismatches = []
    manifest = dict(command="p4g", bench=str(bench), benchmark_files=benchmark["files"], scores=provenance,
                    threshold=threshold, readings=dict(path=str(readings), sha256=sha256(readings)),
                    confirmed=dict(path=str(confirmed), sha256=sha256(confirmed)), strict_records=len(strict),
                    broad_records=len(broad), target_records=len(records))
    if stored_tally is not None:
        stored = json.loads(Path(stored_tally).read_text(encoding="utf-8"))
        mismatches = check_against_tally(rows, stored)
        tables["p4g_check.csv"] = (P4G_CHECK_FIELDS, mismatches)
        manifest["stored_tally"] = dict(path=str(stored_tally), sha256=sha256(stored_tally),
                                        mismatches=len(mismatches))
    finish(out, tables, manifest, show_markdown)
    if mismatches:
        raise ValueError(f"the broad definition does not reproduce the stored tally: {len(mismatches)} fields")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("p2c", "p4g"):
        p = commands.add_parser(name)
        p.add_argument("--bench", required=True)
        p.add_argument("--scores", action="append", required=True)
        p.add_argument("--out", required=True)
        p.add_argument("--markdown", action="store_true")
        p.add_argument("--threshold", type=float, default=0.3)
        if name == "p4g":
            p.add_argument("--readings", required=True)
            p.add_argument("--confirmed", required=True)
            p.add_argument("--stored-tally", help="tally.json of the subgroup analysis; the broad rows must match")
    args = parser.parse_args()
    try:
        if args.command == "p2c":
            analyze_p2c(args.bench, args.scores, args.out, args.markdown, args.threshold)
        else:
            analyze_p4g(args.bench, args.scores, args.readings, args.confirmed, args.out, args.markdown,
                        args.threshold, args.stored_tally)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

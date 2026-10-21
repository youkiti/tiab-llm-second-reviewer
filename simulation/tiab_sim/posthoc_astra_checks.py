"""Post hoc checks of the achievement thresholds, the stopping-test sample, the positive
threshold, the subgroup-type definition and the full-text cost (docs/posthoc_astra_plan.md
P4a, P4b, P4c, P4d, P4e, P4g and P2a, P2b).

Post hoc: added after the external-validation results were seen. Reference scoring outside
PROTOCOL.md 12.1. No output here decides pass or fail and nothing rewrites the stored replay or
the stored judgement table. Random numbers come from master seed 20260719 through the replay
streams of ``posthoc_astra`` (rep 0).

Commands
--------
p4a  P4a  reviews reaching sensitivity 0.90, 0.95, 0.99 and zero misses, per procedure of the
          stored table, and the reviews below 0.95 (reads ``table/reviews.csv``).
p4b  P4b  stop-test sample: approximate fraction 1 - 0.05^(1/K0) with K0 = floor(R_TA/19) + 1
          (docs/manuscript_outline.md 4.2) and the exact hypergeometric sample
          ``stopping.m_min`` on the records left once all R_TA positives are found. R_TA is the
          number of title/abstract positives, not the number found when the test starts.
p4c  P4c  review overlap from review lists, development IDs, benchmark labels and XML titles;
          writes related pairs, per-review counts, summaries and an exclusion list.
p4e-extract  P4e  protocol sections checked against frozen reviews.jsonl and XML subsection titles;
                 writes section counts, outside-section text and XML criteria text for quote checks.
p4e-verify   P4e  quotes checked against outside-section text and optional XML criteria text;
                 writes problems, checked judgments and review counts per eligibility kind.
p4d  P4d  threshold curve 0.05 to 0.95 (step 0.05) for Jev, Qwen, Jev-or-Qwen and one human +
          Jev (rep 0, sensitivity 0.87, specificity 0.80, no correlation), and the pass/fail of
          the rows s1 (no and primary-dependent correlation), s4_either and ref_a_alone at
          0.25, 0.30 and 0.35. At 0.30 the per-review counts are checked against
          ``table/reviews.csv``. Strategies 2 and 3 are not recomputed: their checked sets come
          from event-log replays at the frozen threshold 0.3.
p4g  P4g  61-review subgroup-type counts under the strict (Claude's ``count``) and the broad
          (confirmed ``final == count``) definitions.
p2   P2a  records sent to full text under one definition for every procedure (rep 0, human
          sensitivity 0.87, specificity 0.80 and 0.98, no correlation) and P2b break-even k.

P2a definition: a record is sent to full text when any route of the procedure passes it on.
s1 = human 1 or Jev positive; dual = human 1 or human 2; s4 = Jev or Qwen positive; ref_a = Jev
positive; s2a, s2b and s3 = records the event-log replay checked that the perfect human (the
recorded title/abstract label) judged positive, as the stored runs count ``advanced``. The
strategy 2 and 3 sets therefore do not depend on the human specificity and carry no human false
positives, unlike s1 and dual.
P2b: cost T = judgments + k * full-text records, judgments = effort * 2N with the effort of the
stored table; k is an assumed ratio of the time for one full-text record to one abstract judgment.

Every command writes CSV files and ``manifest.json`` (input hashes, commit, parameters) into
``--out``; ``--markdown`` prints the tables.
"""

import argparse
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import compare, readdepth, runner, stopping, validation
from .human_arms import run_human_arm
from .posthoc_astra import (EVENT_ARMS, EVENT_NAMES, Context, draw_base, dataset_for, human_params,
                            strategy_inputs, substitute)
from .questions import _write
from .readdepth import _csv, _hash, _json, _print_table
from .replay import load_scores
from .runner import MASTER_SEED, git_revision

PLAN = "docs/posthoc_astra_plan.md"
THRESHOLD = 0.3
H_SE = 0.87
H_SP_PRIMARY = 0.80
H_SP_CHECK = (0.80, 0.98)
LEVELS = (("0.90", 9, 10), ("0.95", 19, 20), ("0.99", 99, 100))
CURVE_THRESHOLDS = tuple(round(0.05 * i, 2) for i in range(1, 20))
JUDGEMENT_THRESHOLDS = (0.25, 0.30, 0.35)
COST_K = (5, 10, 20, 40)
CURVE_METHODS = ("jev", "qwen", "jev_or_qwen", "human1_jev")
JUDGEMENT_ROWS = {"s1_union_independent": 0.5, "s1_union_dependent": 0.5, "s4_either": 0.0,
                  "ref_a_alone": 0.0}
P2_PROCEDURES = ("s1", "dual", "s2a_hybrid", "s2b_adaptive", "s3_readdepth_round1",
                 "s3_readdepth_round2", "s3_readdepth_round3", "s4_either", "ref_a_alone")
STRATEGY_PROCEDURES = ("s2a_hybrid", "s2b_adaptive", "s3_readdepth_round1", "s3_readdepth_round2",
                       "s3_readdepth_round3")

P4A_COUNT_COLUMNS = ["procedure", "reviews", "evaluable", "ge_090", "ge_095", "ge_099", "zero_miss"]
P4A_BELOW_COLUMNS = ["procedure", "review", "n", "r_final", "tp_final", "fn_final", "sens_final",
                     "miss_share"]
P4B_COLUMNS = ["review", "n", "r_final", "r_ta", "r_found_basis", "k0", "records_left",
               "approx_fraction", "approx_sample", "h0_possible", "exact_sample", "exact_fraction",
               "r_ta_at_most_18"]
P4B_SUMMARY_COLUMNS = ["group", "reviews", "r_ta_min", "r_ta_max", "approx_fraction_median",
                       "exact_fraction_median", "exact_fraction_min", "exact_fraction_max",
                       "exact_sample_median"]
P4D_CURVE_COLUMNS = ["threshold", "method", "reviews", "evaluable", "r_final_total", "fn_final",
                     "pooled_sens", "reviews_ge_095", "reviews_below_095", "fulltext_share_pooled",
                     "fulltext_share_median"]
P4D_JUDGEMENT_COLUMNS = ["threshold", "procedure", "reviews", "evaluable", "failures", "successes",
                         "lower95", "pass", "lower95_above_090", "pass_changed_vs_030", "fn_final",
                         "r_final_total", "pooled_sens", "advanced_pooled"]
P4D_CHECK_COLUMNS = ["procedure", "reviews", "mismatched_tp_final", "mismatched_advanced_share"]
P4G_COLUMNS = ["definition", "records", "reviews"]
P4G_CROSS_COLUMNS = ["claude_label", "confirmed_final", "records"]
P2A_COLUMNS = ["review", "h_sp", "procedure", "n", "fulltext", "dual_fulltext", "ratio_to_dual"]
P2A_SUMMARY_COLUMNS = ["h_sp", "procedure", "reviews", "ratio_median", "ratio_q1", "ratio_q3",
                       "fulltext_pooled", "dual_pooled", "ratio_pooled", "fulltext_share_pooled"]
P2B_COLUMNS = ["review", "h_sp", "n", "judgments_s1", "judgments_dual", "fulltext_s1",
               "fulltext_dual", "k_star", "k_star_infinite"]
P2B_COST_COLUMNS = ["review", "h_sp", "k", "cost_s1", "cost_dual", "s1_cheaper"]
P2B_SUMMARY_COLUMNS = ["h_sp", "k", "reviews", "s1_cheaper", "share_s1_cheaper"]
P2B_KSTAR_COLUMNS = ["h_sp", "reviews", "k_star_infinite", "k_star_finite", "k_star_min",
                     "k_star_q1", "k_star_median", "k_star_q3", "k_star_max"]


def fraction_or_none(numerator, denominator):
    return numerator / denominator if denominator else None


def quartiles(values):
    """(q1, median, q3) with linear interpolation; Nones for an empty list."""
    if not len(values):
        return None, None, None
    q1, median, q3 = np.percentile(values, [25, 50, 75]).tolist()
    return q1, median, q3


def reaches(tp, r, numerator, denominator):
    """Exact integer test of tp / r >= numerator / denominator."""
    return denominator * tp >= numerator * r


def table_rows(path):
    """Rows of the stored judgement table (``table/reviews.csv``) with numbers converted."""
    rows = []
    for row in _csv(path):
        rows.append(dict(procedure=row["procedure"], review=row["review"], n=int(row["n"]),
                         r_final=int(row["r_final"]), tp_final=int(row["tp_final"]),
                         fn_final=int(row["fn_final"]),
                         sens_final=float(row["sens_final"]) if row["sens_final"] != "" else None,
                         effort=float(row["effort"]),
                         advanced_share=float(row["advanced_share"]) if row["advanced_share"] != "" else None))
    return rows


def procedure_order(rows):
    seen = []
    for row in rows:
        if row["procedure"] not in seen:
            seen.append(row["procedure"])
    return seen


def p4a_counts(rows):
    """P4a: reviews per achievement level; only reviews with a final inclusion are evaluable."""
    result = []
    for procedure in procedure_order(rows):
        group = [r for r in rows if r["procedure"] == procedure]
        evaluable = [r for r in group if r["r_final"] >= 1]
        counts = {f"ge_{name.replace('.', '')}": sum(reaches(r["tp_final"], r["r_final"], num, den)
                                                       for r in evaluable)
                  for name, num, den in LEVELS}
        result.append(dict(procedure=procedure, reviews=len(group), evaluable=len(evaluable),
                           zero_miss=sum(r["fn_final"] == 0 for r in evaluable), **counts))
    return result


def p4a_below(rows, numerator=19, denominator=20):
    """P4a: evaluable reviews below the level (default 0.95), with misses and the denominator."""
    result = []
    for procedure in procedure_order(rows):
        for r in rows:
            if r["procedure"] != procedure or r["r_final"] < 1:
                continue
            if reaches(r["tp_final"], r["r_final"], numerator, denominator):
                continue
            result.append(dict(procedure=procedure, review=r["review"], n=r["n"], r_final=r["r_final"],
                               tp_final=r["tp_final"], fn_final=r["fn_final"], sens_final=r["sens_final"],
                               miss_share=r["fn_final"] / r["r_final"]))
    return result


def stop_test_sample(n, r_ta, alpha=stopping.ALPHA, target_recall=stopping.TARGET_RECALL):
    """P4b for one review.

    ``k0`` is ``stopping.k0``, the smallest K with R/(R+K) below the target recall, which is
    floor(R/19) + 1 for the 95 percent target. The approximation treats the sample as drawn with
    replacement. The exact value is ``stopping.m_min`` on the ``n - r_ta`` records left once all
    title/abstract positives are found, with the same level alpha; it is 0 when K0 exceeds
    those records (the null is then impossible and an empty sample passes).
    """
    k = stopping.k0(r_ta, target_recall)
    left = n - r_ta
    approx_fraction = 1 - float(alpha) ** (1 / k)
    exact = stopping.m_min(left, k, alpha)
    return dict(k0=k, records_left=left, approx_fraction=approx_fraction,
                approx_sample=math.ceil(approx_fraction * left), h0_possible=int(k <= left),
                exact_sample=exact, exact_fraction=fraction_or_none(exact, left))


def p4b_rows(counts):
    """P4b per review from (review, n, r_final, r_ta)."""
    rows = []
    for review, n, r_final, r_ta in counts:
        rows.append(dict(review=review, n=n, r_final=r_final, r_ta=r_ta, r_found_basis="r_ta_all_found",
                         r_ta_at_most_18=int(r_ta <= 18), **stop_test_sample(n, r_ta)))
    return rows


def p4b_summary(rows):
    """P4b: one line per K0 value and an overall line."""
    groups = [("all", rows)]
    for k in sorted({r["k0"] for r in rows}):
        groups.append((f"k0={k}", [r for r in rows if r["k0"] == k]))
    result = []
    for name, group in groups:
        exact = [r["exact_fraction"] for r in group if r["exact_fraction"] is not None]
        result.append(dict(group=name, reviews=len(group), r_ta_min=min(r["r_ta"] for r in group),
                           r_ta_max=max(r["r_ta"] for r in group),
                           approx_fraction_median=float(np.median([r["approx_fraction"] for r in group])),
                           exact_fraction_median=float(np.median(exact)) if exact else None,
                           exact_fraction_min=min(exact) if exact else None,
                           exact_fraction_max=max(exact) if exact else None,
                           exact_sample_median=float(np.median([r["exact_sample"] for r in group]))))
    return result


def load_pair(scores_a, scores_b):
    """Both score files with model B reordered to the record order of model A."""
    a, b = load_scores(scores_a), load_scores(scores_b)
    if a.keys() != b.keys():
        raise ValueError("score review sets differ")
    pairs = {}
    for review, sa in a.items():
        sb = b[review]
        if set(sa.ids) != set(sb.ids):
            raise ValueError(f"score record ids differ: {review}")
        lookup = {rid: i for i, rid in enumerate(sb.ids)}
        order = [lookup[rid] for rid in sa.ids]
        if not np.array_equal(sa.label, sb.label[order]):
            raise ValueError(f"score final labels differ: {review}")
        pairs[review] = sb.p[order]
    return a, pairs


def model_positive(p, threshold):
    """A model is positive when its output is missing or at least the threshold."""
    return np.isnan(p) | (p >= threshold)


def curve_item(final, included):
    return dict(n=len(final), r_final=int(final.sum()), tp_final=int((included & final).sum()),
                advanced=int(included.sum()))


def curve_row(threshold, method, items):
    evaluable = [i for i in items if i["r_final"] >= 1]
    r_total = sum(i["r_final"] for i in items)
    fn = sum(i["r_final"] - i["tp_final"] for i in items)
    ge = sum(reaches(i["tp_final"], i["r_final"], 19, 20) for i in evaluable)
    return dict(threshold=threshold, method=method, reviews=len(items), evaluable=len(evaluable),
                r_final_total=r_total, fn_final=fn, pooled_sens=fraction_or_none(r_total - fn, r_total),
                reviews_ge_095=ge, reviews_below_095=len(evaluable) - ge,
                fulltext_share_pooled=sum(i["advanced"] for i in items) / sum(i["n"] for i in items),
                fulltext_share_median=float(np.median([i["advanced"] / i["n"] for i in items])))


def human_decisions(scores, corr, master_seed=MASTER_SEED, threshold=THRESHOLD):
    """Human 1's decisions per review, from the replay streams of ``posthoc_astra`` at rep 0."""
    params = human_params(H_SE, H_SP_PRIMARY, corr)
    result = {}
    for review, s in scores.items():
        rng = runner.replay_dataset_rng(f"replay_{review}", 0, master_seed)
        result[review] = dataset_for(draw_base(s, threshold, rng), params).human1
    return result


def procedure_masks(name, pa, pb, human, threshold):
    """Included mask of one row of the judgement table at this threshold."""
    positive_a = model_positive(pa, threshold)
    if name == "s1_union_independent":
        return human["none"] | positive_a
    if name == "s1_union_dependent":
        return human["primary"] | positive_a
    if name == "s4_either":
        return positive_a | model_positive(pb, threshold)
    if name == "ref_a_alone":
        return positive_a
    raise ValueError(f"unknown row: {name}")


def p4d_curve(scores, p_b, humans, thresholds=CURVE_THRESHOLDS):
    """P4d: pooled sensitivity, reviews at 0.95 and full-text share per threshold and method."""
    rows = []
    for threshold in thresholds:
        items = {method: [] for method in CURVE_METHODS}
        for review, s in scores.items():
            positive_a = model_positive(s.p, threshold)
            positive_b = model_positive(p_b[review], threshold)
            masks = dict(jev=positive_a, qwen=positive_b, jev_or_qwen=positive_a | positive_b,
                         human1_jev=humans["none"][review] | positive_a)
            for method, mask in masks.items():
                items[method].append(curve_item(s.label, mask))
        for method in CURVE_METHODS:
            rows.append(curve_row(threshold, method, items[method]))
    return rows


def p4d_rows_at(scores, p_b, humans, threshold):
    """Review rows (as in the stored table) for the four judged procedures at one threshold."""
    rows = []
    for name, effort in JUDGEMENT_ROWS.items():
        for review, s in scores.items():
            mask = procedure_masks(name, s.p, p_b[review], {k: v[review] for k, v in humans.items()}, threshold)
            item = curve_item(s.label, mask)
            rows.append(validation.review_row(name, review, item["n"], item["r_final"], item["tp_final"],
                                              effort, item["advanced"] / item["n"]))
    return rows


def p4d_judgement(scores, p_b, humans, thresholds=JUDGEMENT_THRESHOLDS):
    """P4d: judgement of the four rows at each threshold, and the review rows of every threshold."""
    result, by_threshold = [], {}
    for threshold in thresholds:
        rows = p4d_rows_at(scores, p_b, humans, threshold)
        by_threshold[threshold] = rows
        for name in JUDGEMENT_ROWS:
            group = [r for r in rows if r["procedure"] == name]
            judged = validation.judgement(group, name, "all")
            judged["threshold"] = threshold
            judged["lower95_above_090"] = bool(judged["lower95"] > 0.9) if judged["lower95"] is not None else None
            result.append(judged)
    reference = {r["procedure"]: r["lower95_above_090"] for r in result if r["threshold"] == THRESHOLD}
    for row in result:
        row["pass_changed_vs_030"] = (int(row["lower95_above_090"] != reference[row["procedure"]])
                                      if THRESHOLD in thresholds else None)
    return result, by_threshold


def check_against_table(rows_at_main, stored):
    """Compare the 0.30 review rows with the stored table; one summary row per procedure."""
    lookup = {(r["procedure"], r["review"]): r for r in stored}
    summary = []
    for name in JUDGEMENT_ROWS:
        group = [r for r in rows_at_main if r["procedure"] == name]
        bad_tp = bad_share = 0
        for r in group:
            old = lookup.get((name, r["review"]))
            if old is None or old["tp_final"] != r["tp_final"] or old["r_final"] != r["r_final"]:
                bad_tp += 1
            if old is None or old["advanced_share"] is None or not math.isclose(
                    old["advanced_share"], r["advanced_share"], rel_tol=1e-12, abs_tol=1e-15):
                bad_share += 1
        summary.append(dict(procedure=name, reviews=len(group), mismatched_tp_final=bad_tp,
                            mismatched_advanced_share=bad_share))
    return summary


def p4g_61(readings, confirmed):
    """P4g (61 reviews): strict = Claude's ``count`` readings, broad = confirmed ``final == count``.

    Returns the definition table, the label by confirmed-decision cross table, and the
    reviews/records lists that the strict set is checked against.
    """
    ids = [r["record_id"] for r in readings]
    if ids != [c["record_id"] for c in confirmed] or len(set(ids)) != len(ids):
        raise ValueError("readings and confirmed files list different records")
    if any(r["label"] != c["label"] for r, c in zip(readings, confirmed)):
        raise ValueError("confirmed labels differ from the readings")
    if any(c["final"] not in ("count", "not") for c in confirmed):
        raise ValueError("confirmed record without a count/not decision")
    strict = [c for c in confirmed if c["label"] == "count"]
    broad = [c for c in confirmed if c["final"] == "count"]
    if not {c["record_id"] for c in strict} <= {c["record_id"] for c in broad}:
        raise ValueError("strict set is not inside the broad set")
    subtypes = sorted({c["subtype"] for c in broad if c["subtype"]})
    rows = []
    for name, group in (("strict_claude_count", strict), ("broad_confirmed_count", broad)):
        row = dict(definition=name, records=len(group), reviews=len({c["review"] for c in group}))
        for subtype in subtypes:
            row["subtype_" + subtype] = sum(c["subtype"] == subtype for c in group)
        rows.append(row)
    cross = []
    for label in sorted({c["label"] for c in confirmed}):
        for final in ("count", "not"):
            cross.append(dict(claude_label=label, confirmed_final=final,
                              records=sum(c["label"] == label and c["final"] == final for c in confirmed)))
    return rows, cross, ["subtype_" + s for s in subtypes]


def fulltext_masks(ds, positive_b=None):
    """P2a: records sent to full text by the human-driven rows and the model-only rows."""
    masks = dict(s1=ds.human1 | ds.llm_positive, dual=ds.human1 | ds.human2, ref_a_alone=ds.llm_positive.copy())
    if positive_b is not None:
        masks["s4_either"] = ds.llm_positive | positive_b
    return masks


def strategy_fulltext(ctx, review):
    """P2a: full-text sets of strategies 2a, 2b and 3 with the perfect human, rep 0.

    The event-log replay is the one ``posthoc_astra.unit_strategies`` runs for its ``perfect``
    configuration; the checked counts are compared with the stored runs.
    """
    scenario_id = f"replay_{review}"
    params = human_params(H_SE, H_SP_PRIMARY, "none")
    scenarios, datasets = compare.build_replay_set({review: ctx.scores[review]}, ctx.threshold,
                                                   ctx.master_seed, rep=0, human=params, missing="as_is")
    scenario, ds = scenarios[0], datasets[scenario_id]
    sub = substitute(ds, ds.labels)
    batch = ctx.extra["calib_batch"][review]
    recorded = {}
    runs = runner.run_one(replace(scenario, calib_batch=batch, **compare.CONFIGS["protocol_v115"]), 0,
                          ctx.master_seed, EVENT_ARMS, dataset=sub, checked_callback=recorded.__setitem__)
    checked = {}
    for run in runs:
        mask = np.zeros(ds.n, dtype=bool)
        mask[recorded[run["arm"]]] = True
        checked[EVENT_NAMES[run["arm"]]] = mask
    outcomes = readdepth.Outcomes({scenario_id: sub})
    for rule, read_n in ctx.extra["read_n"][review].items():
        checked["s3_readdepth_" + rule] = outcomes.outcome(review, read_n, 0, keep_mask=True)["revealed_mask"]
    result = {}
    for name in STRATEGY_PROCEDURES:
        mask = checked[name]
        stored = ctx.extra["stored"][review, name]
        tp = int((mask & ds.labels & ds.final).sum())
        if (stored["tp_final"], stored["unique_human"]) != (tp, int(mask.sum())):
            raise ValueError(f"perfect-human replay differs from the stored run: {name} {review}")
        result[name] = mask & ds.labels
    return result


def p2a_rows(review, n, h_sp, counts):
    """P2a long rows for one review and specificity from {procedure: full-text count}."""
    dual = counts["dual"]
    return [dict(review=review, h_sp=h_sp, procedure=name, n=n, fulltext=counts[name], dual_fulltext=dual,
                 ratio_to_dual=fraction_or_none(counts[name], dual)) for name in P2_PROCEDURES]


def p2a_summary(rows):
    result = []
    for h_sp in sorted({r["h_sp"] for r in rows}):
        for name in P2_PROCEDURES:
            group = [r for r in rows if r["h_sp"] == h_sp and r["procedure"] == name]
            ratios = [r["ratio_to_dual"] for r in group if r["ratio_to_dual"] is not None]
            q1, median, q3 = quartiles(ratios)
            total, dual = sum(r["fulltext"] for r in group), sum(r["dual_fulltext"] for r in group)
            result.append(dict(h_sp=h_sp, procedure=name, reviews=len(group), ratio_median=median,
                               ratio_q1=q1, ratio_q3=q3, fulltext_pooled=total, dual_pooled=dual,
                               ratio_pooled=fraction_or_none(total, dual),
                               fulltext_share_pooled=total / sum(r["n"] for r in group)))
    return result


def break_even(judgments_s1, judgments_dual, fulltext_s1, fulltext_dual):
    """P2b: the k at which T_s1 = T_dual, or None (infinite) when s1 sends no more to full text.

    T = judgments + k * fulltext, so equality is at k* = (J_dual - J_s1) / (F_s1 - F_dual).
    s1 is cheaper for k < k*; with F_s1 <= F_dual and J_s1 < J_dual it is cheaper at every k.
    """
    gap = fulltext_s1 - fulltext_dual
    if gap <= 0:
        return None
    return (judgments_dual - judgments_s1) / gap


def p2b_rows(p2a, efforts, ks=COST_K):
    """P2b per review and specificity: break-even k and the cost at each assumed k."""
    wide, costs = [], []
    by_key = {}
    for r in p2a:
        by_key.setdefault((r["review"], r["h_sp"]), {})[r["procedure"]] = r
    for (review, h_sp), group in sorted(by_key.items()):
        n = group["s1"]["n"]
        e1, e2 = efforts[review]
        j1, j2 = e1 * 2 * n, e2 * 2 * n
        f1, f2 = group["s1"]["fulltext"], group["dual"]["fulltext"]
        k_star = break_even(j1, j2, f1, f2)
        wide.append(dict(review=review, h_sp=h_sp, n=n, judgments_s1=j1, judgments_dual=j2, fulltext_s1=f1,
                         fulltext_dual=f2, k_star=k_star, k_star_infinite=int(k_star is None)))
        for k in ks:
            costs.append(dict(review=review, h_sp=h_sp, k=k, cost_s1=j1 + k * f1, cost_dual=j2 + k * f2,
                              s1_cheaper=int(j1 + k * f1 < j2 + k * f2)))
    return wide, costs


def p2b_summary(wide, costs):
    cheaper, kstar = [], []
    for h_sp in sorted({r["h_sp"] for r in wide}):
        for k in sorted({r["k"] for r in costs}):
            group = [r for r in costs if r["h_sp"] == h_sp and r["k"] == k]
            count = sum(r["s1_cheaper"] for r in group)
            cheaper.append(dict(h_sp=h_sp, k=k, reviews=len(group), s1_cheaper=count,
                                share_s1_cheaper=fraction_or_none(count, len(group))))
        group = [r for r in wide if r["h_sp"] == h_sp]
        finite = [r["k_star"] for r in group if r["k_star"] is not None]
        q1, median, q3 = quartiles(finite)
        kstar.append(dict(h_sp=h_sp, reviews=len(group), k_star_infinite=sum(r["k_star_infinite"] for r in group),
                          k_star_finite=len(finite), k_star_min=min(finite) if finite else None, k_star_q1=q1,
                          k_star_median=median, k_star_q3=q3, k_star_max=max(finite) if finite else None))
    return cheaper, kstar


def write_manifest(out, command, inputs, parameters, outputs, input_digests=None):
    manifest = dict(analysis=f"post hoc: added after the external-validation results were seen ({PLAN})",
                    command=command, input_sha256={k: _hash(v) for k, v in inputs.items()},
                    git_revision=git_revision(), parameters=parameters,
                    outputs={name: _hash(Path(out) / name) for name in outputs})
    manifest["input_sha256"].update(input_digests or {})
    _json(Path(out) / "manifest.json", manifest)


def emit(out, tables, markdown):
    """Write each (file, rows, columns) and optionally print it."""
    Path(out).mkdir(parents=True, exist_ok=True)
    for name, rows, columns in tables:
        rows = [{k: row[k] for k in columns} for row in rows]
        _write(Path(out) / name, rows, columns=columns)
        if markdown:
            print(f"\n## {name}\n")
            _print_table([compare_blank(r) for r in rows], columns)


def compare_blank(row):
    """Printable copy of a row: None shows as an empty cell, floats to 4 decimals."""
    return {k: ("" if v is None else f"{v:.4f}" if isinstance(v, float) else v) for k, v in row.items()}


def json_lines(path):
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def review_entries(path):
    rows = _csv(path)
    result = {r["cochrane_id"]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f"duplicate review in {path}")
    return result


def xml_path(root, entry):
    return Path(root) / "data" / "raw" / entry["tier"] / "pmc_xml" / (entry["pmcid"] + ".xml")


def review_article(path):
    article = ET.parse(path).getroot()
    if article.tag != "article":
        article = article.find("article")  # PMC files wrap the article in pmc-articleset
    return article


def combined_hash(root, paths):
    """SHA-256 of sorted relative-path and file-hash lines, with a final newline."""
    lines = sorted(f"{path.relative_to(root).as_posix()} {_hash(path)}\n" for path in set(paths))
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def normalized_title(text):
    return " ".join("".join(c if c.isalnum() else " " for c in text.casefold()).split())


def command_p4c(args):
    """P4c: related review pairs and external reviews related to development reviews."""
    external = review_entries(args.review_list)
    development = review_entries(args.dev_review_list)
    ids = {line.strip() for line in Path(args.dev_ids).read_text(encoding="utf-8").splitlines() if line.strip()}
    if ids - development.keys():
        raise ValueError(f"unknown development IDs: {sorted(ids - development.keys())}")
    if ids & external.keys():
        raise ValueError(f"review IDs in both sets: {sorted(ids & external.keys())}")
    root = Path(args.bench_root)
    entries = {**external, **{rid: development[rid] for rid in ids}}
    included, titles, labels, xmls = {}, {}, [], []
    for rid, entry in entries.items():
        path = (root / "data" / "processed" / entry["tier"] / "search_screen_benchmark"
                / "labels" / (entry["pmcid"] + ".jsonl"))
        included[rid] = {r["pmid"] for r in json_lines(path) if r["label"] == "included"}
        labels.append(path)
        path = xml_path(root, entry)
        article = review_article(path)
        title = None if article is None else article.find("./front/article-meta/title-group/article-title")
        if title is None or not "".join(title.itertext()).strip():
            raise ValueError(f"missing review title: {rid}")
        titles[rid] = normalized_title("".join(title.itertext()))
        xmls.append(path)
    pairs = []
    reviews = {rid: dict(review=rid, included=len(included[rid]), related_dev_reviews=0,
                         shared_pmids_dev=set(), related_61_reviews=0) for rid in sorted(external)}
    ordered = sorted(external) + sorted(ids)
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            shared = included[a] & included[b]
            same_id = re.sub(r"\.pub\d+$", "", a, flags=re.I) == re.sub(r"\.pub\d+$", "", b, flags=re.I)
            same_title = bool(titles[a] and titles[a] == titles[b])
            if not (shared or same_id or same_title):
                continue
            set_pair = "61-189" if a in external and b in ids else "61-61" if a in external else "189-189"
            pairs.append(dict(set_pair=set_pair, review_a=a, review_b=b, shared_pmids=len(shared),
                              included_a=len(included[a]), included_b=len(included[b]),
                              same_cochrane_id=same_id, same_title=same_title))
            if set_pair == "61-189":
                reviews[a]["related_dev_reviews"] += 1
                reviews[a]["shared_pmids_dev"].update(shared)
            elif set_pair == "61-61":
                reviews[a]["related_61_reviews"] += 1
                reviews[b]["related_61_reviews"] += 1
    pairs.sort(key=lambda r: (r["set_pair"], r["review_a"], r["review_b"]))
    summary = []
    for name in ("61-189", "61-61", "189-189"):
        group = [r for r in pairs if r["set_pair"] == name]
        summary.append(dict(set_pair=name, related_pairs=len(group),
                            shared_pmids=sum(r["shared_pmids"] > 0 for r in group),
                            same_cochrane_id=sum(r["same_cochrane_id"] for r in group),
                            same_title=sum(r["same_title"] for r in group),
                            reviews=len({r[k] for r in group for k in ("review_a", "review_b")})))
    for row in reviews.values():
        row["shared_pmids_dev"] = len(row["shared_pmids_dev"])
        row["excluded"] = row["related_dev_reviews"] > 0
    tables = [("p4c_pairs.csv", pairs, ["set_pair", "review_a", "review_b", "shared_pmids", "included_a",
                                       "included_b", "same_cochrane_id", "same_title"]),
              ("p4c_reviews.csv", list(reviews.values()), ["review", "included", "related_dev_reviews",
                                                         "shared_pmids_dev", "related_61_reviews", "excluded"]),
              ("p4c_summary.csv", summary, ["set_pair", "related_pairs", "shared_pmids", "same_cochrane_id",
                                           "same_title", "reviews"])]
    emit(args.out, tables, args.markdown)
    excluded = [rid for rid, row in reviews.items() if row["excluded"]]
    filename = "p4c_excluded_reviews.txt"
    (Path(args.out) / filename).write_text(
        "# External reviews related to development reviews by included PMID, ID or title.\n"
        + "".join(rid + "\n" for rid in excluded), encoding="utf-8")
    write_manifest(args.out, "p4c", dict(review_list=args.review_list, dev_review_list=args.dev_review_list,
                                        dev_ids=args.dev_ids),
                   dict(related="shared included PMID, ID without .pubN suffix, or equal normalized title",
                        title="casefold; Unicode non-alphanumeric runs become one space; strip"),
                   [t[0] for t in tables] + [filename],
                   dict(labels=combined_hash(root, labels), xml=combined_hash(root, xmls)))
    counts = ", ".join(f"{r['set_pair']}={r['related_pairs']}" for r in summary)
    print(f"p4c: {len(excluded)} external reviews excluded; related pairs: {counts}", flush=True)


PASSED_CRITERIA = (("Types of studies", "types_of_studies"),
                   ("Types of participants", "types_of_participants"),
                   ("Types of interventions", "types_of_interventions"))
CRITERIA_KINDS = ("comparator", "outcome", "setting", "other")


def command_p4e_extract(args):
    """P4e: reproduce frozen criteria and expose the remaining eligibility sections."""
    entries = review_entries(args.review_list)
    root = Path(args.bench_root)
    inputs = dict(review_list=args.review_list, reviews_jsonl=args.reviews_jsonl)
    protocols = {}
    for tier in ("cc-by", "cc-by-nc"):
        path = root / "data" / "processed" / tier / "gold" / "task1_protocol.jsonl"
        inputs[tier] = path
        for row in json_lines(path):
            protocols.setdefault((row["tier"], row["pmcid"]), []).append(row)
    frozen = {}
    for row in json_lines(args.reviews_jsonl):
        frozen.setdefault(row["review"], []).append(row)
    rows, outside, mismatches, xmls, xml_criteria = [], [], [], [], []
    missing_criteria = 0
    for rid, entry in entries.items():
        matches = protocols.get((entry["tier"], entry["pmcid"]), [])
        if len(matches) != 1 or matches[0]["cochrane_id"] != rid:
            raise ValueError(f"missing, duplicate or mismatched protocol: {rid}")
        protocol = matches[0]
        eligibility = protocol.get("eligibility", {})
        parts = [("Objectives", protocol.get("objectives", ""))] + [
            (heading, eligibility.get(key, "")) for heading, key in PASSED_CRITERIA]
        long = "\n\n".join(f"{heading}: {text.strip()}" for heading, text in parts if text.strip())
        stored = frozen.get(rid, [])
        if len(stored) != 1 or stored[0]["criteria"]["long"] != long:
            mismatches.append(rid)
        sections = {key: text.strip() for key, text in eligibility.items()
                    if key not in {k for _, k in PASSED_CRITERIA} and text.strip()}
        path = xml_path(root, entry)
        xmls.append(path)
        titles, criteria_text = [], []
        article = review_article(path)
        parents = {child: parent for parent in article.iter() for child in parent} if article is not None else {}
        for sec in article.iter("sec") if article is not None else ():
            title = sec.find("title")
            if title is not None and "criteria for considering studies" in "".join(title.itertext()).casefold():
                criteria_text.append(" ".join(sec.itertext()))
                for child in sec.findall("sec"):
                    child_title = child.find("title")
                    if child_title is not None:
                        titles.append("".join(child_title.itertext()).strip())
                # Newer reviews put the outcome section beside the criteria section, not inside it.
                for sibling in parents[sec].findall("sec") if sec in parents else ():
                    sibling_title = sibling.find("title")
                    if (sibling is not sec and sibling_title is not None
                            and "outcome" in "".join(sibling_title.itertext()).casefold()):
                        criteria_text.append(" ".join(sibling.itertext()))
                        titles.append("".join(sibling_title.itertext()).strip())
        rows.append(dict(review=rid, passed_sections=";".join(h for h, t in parts if t.strip()),
                         criteria_chars=len(long), outside_sections=";".join(sections),
                         outside_chars=sum(map(len, sections.values())), xml_criteria_subsections=";".join(titles)))
        outside.append(dict(review=rid, sections=sections))
        xml_criteria.append(dict(review=rid, text=" ".join(criteria_text)))
        missing_criteria += not criteria_text
    if mismatches:
        raise ValueError(f"rebuilt long criteria differ: {', '.join(mismatches)}")
    tables = [("p4e_sections.csv", rows, ["review", "passed_sections", "criteria_chars", "outside_sections",
                                        "outside_chars", "xml_criteria_subsections"])]
    emit(args.out, tables, args.markdown)
    filename = "p4e_outside.jsonl"
    (Path(args.out) / filename).write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in outside), encoding="utf-8")
    xml_filename = "p4e_xml_criteria.jsonl"
    (Path(args.out) / xml_filename).write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in xml_criteria), encoding="utf-8")
    print(f"p4e-extract: reviews without XML criteria section: {missing_criteria}", flush=True)
    write_manifest(args.out, "p4e-extract", inputs,
                   dict(passed="Objectives and non-empty study, participant and intervention sections",
                        outside="all other non-empty eligibility sections; stripped text"),
                   [t[0] for t in tables] + [filename, xml_filename], dict(xml=combined_hash(root, xmls)))


def command_p4e_verify(args):
    """P4e: collect judgment problems before tabulating validated reader decisions."""
    outside = {}
    problems = []

    def problem(review, message):
        problems.append(dict(review=review, problem=message))

    for row in json_lines(args.outside):
        rid = row["review"]
        if rid in outside:
            problem(rid, "duplicate outside review")
        outside[rid] = row["sections"]
    xml_text = None
    if args.xml_text is not None:
        xml_text = {row["review"]: "".join(row["text"].split()) for row in json_lines(args.xml_text)}
        for rid in sorted(outside.keys() - xml_text.keys()):
            problem(rid, "missing XML text")
    judgments = json_lines(args.judgments)
    seen = set()
    for row in judgments:
        rid = row.get("review", "")
        if rid in seen:
            problem(rid, "duplicate judgment")
        seen.add(rid)
        if rid not in outside:
            problem(rid, "unknown review")
        if xml_text is not None and rid not in xml_text and rid not in outside:
            problem(rid, "missing XML text")
        applies, kinds, quotes = row.get("applies"), row.get("kinds"), row.get("quotes")
        if not isinstance(applies, bool):
            problem(rid, "applies must be a bool")
        if not isinstance(kinds, list):
            problem(rid, "kinds must be a list")
            kinds = []
        if any(kind not in CRITERIA_KINDS for kind in kinds):
            problem(rid, "invalid kind")
        if any(kind in kinds[:i] for i, kind in enumerate(kinds)):
            problem(rid, "duplicate kinds")
        if applies is True and not kinds:
            problem(rid, "applies true requires kinds")
        if applies is False and kinds:
            problem(rid, "applies false requires empty kinds")
        if not isinstance(quotes, list):
            problem(rid, "quotes must be a list")
            quotes = []
        if applies is True and not quotes:
            problem(rid, "applies true requires quotes")
        for quote in quotes:
            if not isinstance(quote, dict) or not isinstance(quote.get("section"), str):
                problem(rid, "invalid quote section")
                continue
            section, text = quote["section"], quote.get("text")
            if section not in outside.get(rid, {}):
                problem(rid, f"unknown section: {section}")
            elif not isinstance(text, str) or not " ".join(text.split()):
                problem(rid, "quote not found: empty or invalid text")
            elif " ".join(text.split()) not in " ".join(outside[rid][section].split()):
                problem(rid, f"quote not found: {section}")
            if (xml_text is not None and rid in xml_text and isinstance(text, str)
                    and "".join(text.split()) not in xml_text[rid]):
                problem(rid, f"quote not in XML: {section}")
    for rid in sorted(outside.keys() - seen):
        problem(rid, "missing review")
    tables = [("p4e_problems.csv", problems, ["review", "problem"])]
    emit(args.out, tables, args.markdown)
    if problems:
        raise ValueError(f"{len(problems)} judgment problems: see p4e_problems.csv")
    rows = [dict(review=r["review"], applies=r["applies"], kinds=";".join(r["kinds"]),
                 n_quotes=len(r["quotes"]), note=r.get("note", "")) for r in judgments]
    summary = [dict(group="total reviews", reviews=len(rows)),
               dict(group="applies", reviews=sum(r["applies"] for r in judgments))]
    summary.extend(dict(group=kind, reviews=sum(kind in r["kinds"] for r in judgments)) for kind in CRITERIA_KINDS)
    tables.extend([("p4e_judgments.csv", rows, ["review", "applies", "kinds", "n_quotes", "note"]),
                   ("p4e_summary.csv", summary, ["group", "reviews"])])
    emit(args.out, tables[1:], args.markdown)
    inputs = dict(outside=args.outside, judgments=args.judgments)
    if args.xml_text is not None:
        inputs["xml_text"] = args.xml_text
    write_manifest(args.out, "p4e-verify", inputs,
                   dict(kinds=list(CRITERIA_KINDS), quotes="case-sensitive substring after whitespace collapse",
                        xml_check=args.xml_text is not None),
                   [t[0] for t in tables])


def command_p4a(args):
    rows = table_rows(args.table)
    tables = [("p4a_counts.csv", p4a_counts(rows), P4A_COUNT_COLUMNS),
              ("p4a_below_095.csv", p4a_below(rows), P4A_BELOW_COLUMNS)]
    emit(args.out, tables, args.markdown)
    write_manifest(args.out, "p4a", dict(table=args.table), dict(levels=[name for name, _, _ in LEVELS]),
                   [t[0] for t in tables])


def command_p4b(args):
    ctx = Context(args.scores_a, args.review_list, THRESHOLD, MASTER_SEED, None)
    counts = [(review, len(s.ids), int(s.label.sum()), int(s.label_ta.sum()))
              for review, s in ((r, ctx.scores[r]) for r in ctx.reviews)]
    rows = p4b_rows(counts)
    tables = [("p4b_reviews.csv", rows, P4B_COLUMNS),
              ("p4b_summary.csv", p4b_summary(rows), P4B_SUMMARY_COLUMNS)]
    emit(args.out, tables, args.markdown)
    print(f"p4b: reviews with R_TA <= 18: {sum(r['r_ta_at_most_18'] for r in rows)} of {len(rows)}", flush=True)
    write_manifest(args.out, "p4b", dict(scores_a=args.scores_a, review_list=args.review_list),
                   dict(alpha="1/20", target_recall="19/20", exact_function="tiab_sim.stopping.m_min"),
                   [t[0] for t in tables])


def command_p4d(args):
    scores, p_b = load_pair(args.scores_a, args.scores_b)
    expected = validation.review_list(args.review_list)
    if scores.keys() != expected.keys():
        raise ValueError("score review set differs from review list")
    humans = {corr: human_decisions(scores, corr) for corr in ("none", "primary")}
    curve = p4d_curve(scores, p_b, humans)
    judged, by_threshold = p4d_judgement(scores, p_b, humans)
    check = check_against_table(by_threshold[THRESHOLD], table_rows(args.table))
    tables = [("p4d_curve.csv", curve, P4D_CURVE_COLUMNS),
              ("p4d_judgement.csv", judged, P4D_JUDGEMENT_COLUMNS),
              ("p4d_check.csv", check, P4D_CHECK_COLUMNS)]
    emit(args.out, tables, args.markdown)
    write_manifest(args.out, "p4d", dict(scores_a=args.scores_a, scores_b=args.scores_b,
                                         review_list=args.review_list, table=args.table),
                   dict(thresholds=list(CURVE_THRESHOLDS), judgement_thresholds=list(JUDGEMENT_THRESHOLDS),
                        human=dict(rep=0, h_se=H_SE, h_sp=H_SP_PRIMARY), master_seed=MASTER_SEED),
                   [t[0] for t in tables])
    if any(r["mismatched_tp_final"] or r["mismatched_advanced_share"] for r in check):
        raise ValueError("threshold 0.30 does not reproduce the stored table: see p4d_check.csv")


def command_p4g(args):
    readings = json.loads(Path(args.readings).read_text(encoding="utf-8"))
    confirmed = json.loads(Path(args.confirmed).read_text(encoding="utf-8"))
    rows, cross, subtype_columns = p4g_61(readings, confirmed)
    tables = [("p4g_61.csv", rows, P4G_COLUMNS + subtype_columns), ("p4g_61_crosstab.csv", cross, P4G_CROSS_COLUMNS)]
    emit(args.out, tables, args.markdown)
    write_manifest(args.out, "p4g", dict(readings=args.readings, confirmed=args.confirmed),
                   dict(strict="Claude label == count", broad="confirmed final == count"), [t[0] for t in tables])


def command_p2(args):
    ctx = Context(args.scores_a, args.review_list, THRESHOLD, MASTER_SEED, None)
    batch, read_n, stored = strategy_inputs(args.runs_independent, args.readdepth, ctx.reviews)
    ctx.extra = dict(calib_batch=batch, read_n=read_n, stored=stored)
    _, p_b = load_pair(args.scores_a, args.scores_b)
    table = table_rows(args.table)
    efforts = {}
    for review in ctx.reviews:
        efforts[review] = tuple(next(r["effort"] for r in table if r["procedure"] == name and r["review"] == review)
                                for name in ("s1_union_independent", "ref_dual_independent"))
    bases = ctx.bases(0)
    rows = []
    for review in ctx.reviews:
        strategy = strategy_fulltext(ctx, review)
        positive_b = model_positive(p_b[review], THRESHOLD)
        for h_sp in H_SP_CHECK:
            ds = dataset_for(bases[review], human_params(H_SE, h_sp, "none"))
            masks = fulltext_masks(ds, positive_b)
            if int(masks["s1"].sum()) != run_human_arm("human_llm_union", ds)["advanced"]:
                raise ValueError(f"s1 full-text set differs from run_human_arm: {review}")
            masks.update(strategy)
            counts = {name: int(masks[name].sum()) for name in P2_PROCEDURES}
            rows.extend(p2a_rows(review, ds.n, h_sp, counts))
        print(f"p2: {review} done", flush=True)
    wide, costs = p2b_rows(rows, efforts)
    cheaper, kstar = p2b_summary(wide, costs)
    tables = [("p2a_reviews.csv", rows, P2A_COLUMNS), ("p2a_summary.csv", p2a_summary(rows), P2A_SUMMARY_COLUMNS),
              ("p2b_reviews.csv", wide, P2B_COLUMNS), ("p2b_costs.csv", costs, P2B_COST_COLUMNS),
              ("p2b_summary.csv", cheaper, P2B_SUMMARY_COLUMNS), ("p2b_kstar.csv", kstar, P2B_KSTAR_COLUMNS)]
    emit(args.out, tables, args.markdown)
    inputs = dict(scores_a=args.scores_a, scores_b=args.scores_b, review_list=args.review_list, table=args.table,
                  readdepth=args.readdepth, runs_independent=Path(args.runs_independent) / "runs.csv")
    write_manifest(args.out, "p2", inputs, dict(rep=0, h_se=H_SE, h_sp=list(H_SP_CHECK), k=list(COST_K),
                                                master_seed=MASTER_SEED, threshold=THRESHOLD),
                   [t[0] for t in tables])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def common(name, **required):
        p = commands.add_parser(name)
        p.add_argument("--out", required=True)
        p.add_argument("--markdown", action="store_true")
        for option in required:
            p.add_argument("--" + option.replace("_", "-"), required=True)
        return p

    common("p4a", table=True)
    common("p4b", scores_a=True, review_list=True)
    common("p4c", review_list=True, dev_review_list=True, dev_ids=True, bench_root=True)
    common("p4e-extract", review_list=True, reviews_jsonl=True, bench_root=True)
    common("p4e-verify", outside=True, judgments=True).add_argument("--xml-text")
    common("p4d", scores_a=True, scores_b=True, review_list=True, table=True)
    common("p4g", readings=True, confirmed=True)
    common("p2", scores_a=True, scores_b=True, review_list=True, table=True, runs_independent=True, readdepth=True)
    args = parser.parse_args(argv)
    {"p4a": command_p4a, "p4b": command_p4b, "p4c": command_p4c, "p4d": command_p4d,
     "p4e-extract": command_p4e_extract, "p4e-verify": command_p4e_verify,
     "p4g": command_p4g, "p2": command_p2}[args.command](args)


if __name__ == "__main__":
    main()

"""Remaining analyses of the external validation (docs/experiment_plan_external61.md 7, 8, 9).

None of these outputs decides pass or fail (plan 6). They read the judgement table written by
``python -m tiab_sim.validation table`` (plan 5) and the replay outputs, and never rewrite them.

Commands
--------
prepare        plan 7 and 8: descriptive summaries, per-review input of the random-effects
               model (``R/re_glmm.R``, the method of docs/pre_registration_exploration.md 3.9),
               strata by review type and last search date, and hybrid paths (plan 3.2, 7).
report         plan 7: join the random-effects fits to the descriptive rows and withhold the
               estimate where plan 7 says the fit is not usable.
d31-list       plan 8 and 9 step 7: Jev-negative final inclusions for the principal
               investigator's reading under docs/abstract_undecidable_sop.md. No judgement here.
d31-sensitivity plan 8: the 8 rows without the reviews the principal investigator marked, beside
               the values with every review. The main judgement is not changed.
"""

import argparse
import csv
import gzip
import json
import math
import subprocess
from pathlib import Path

import numpy as np

from . import compare
from .questions import _write
from .readdepth import _csv, _hash, _json, _print_table
from .runner import MASTER_SEED, git_revision
from .validation import judgement

# plan 6.2, rows 1 to 8, in the plan's order
PRIMARY = ("s1_union_independent", "s1_union_dependent", "s2a_hybrid", "s2b_adaptive",
           "s3_readdepth_round1", "s3_readdepth_round2", "s3_readdepth_round3", "s4_either")
# plan 4, comparators (no pass or fail)
REFERENCE = ("ref_dual_independent", "ref_dual_dependent", "ref_a_alone", "ref_b_alone")
PROCEDURES = PRIMARY + REFERENCE
# plan 7: the share sent to full-text review is not summarised for strategy 3
FULLTEXT = tuple(p for p in PROCEDURES if not p.startswith("s3_"))
LABELS = {
    "s1_union_independent": "1. 人 1 人と Jev の和集合（誤りの相関なし）",
    "s1_union_dependent": "2. 人 1 人と Jev の和集合（誤りの相関あり）",
    "s2a_hybrid": "3. 2a：hybrid",
    "s2b_adaptive": "4. 2b：安全層つきの適応型",
    "s3_readdepth_round1": "5. 3：決めた範囲まで読む（式 1、余裕 0.0）",
    "s3_readdepth_round2": "6. 3：同（式 2、余裕 1.0）",
    "s3_readdepth_round3": "7. 3：同（式 3、余裕 0.75）",
    "s4_either": "8. 4：Jev か Qwen が陽性",
    "ref_dual_independent": "比較：2 人で全件（相関なし）",
    "ref_dual_dependent": "比較：2 人で全件（相関あり）",
    "ref_a_alone": "比較：Jev 単独",
    "ref_b_alone": "比較：Qwen 単独",
}
# procedures of table/reviews.csv that come from runs.csv, with the arm and the replay folder
RUN_SOURCES = {"s1_union_independent": ("independent", "human_llm_union"),
               "s2a_hybrid": ("independent", "hybrid_fixed"),
               "s2b_adaptive": ("independent", "adaptive_stratified"),
               "ref_dual_independent": ("independent", "dual_human"),
               "s1_union_dependent": ("dependent", "human_llm_union"),
               "ref_dual_dependent": ("dependent", "dual_human")}
HYBRID_PATHS = ("hybrid_all_checked", "hybrid_cut_test", "hybrid_spot_test", "hybrid_spot_stop")
MIN_STRATUM = 10  # PROTOCOL.md 15.6, plan 8: smaller strata are described only
TYPES = ("intervention", "diagnostic", "qualitative")


def _int(value, what):
    number = float(value)
    if abs(number - round(number)) > 1e-6:
        raise ValueError(f"not an integer count: {what}")
    return int(round(number))


def load_table(table_dir, review_list, expect):
    """Rows of table/reviews.csv, checked against the review list and the expected totals."""
    from .validation import review_list as read_list
    expected = read_list(review_list)
    if (len(expected), sum(v[0] for v in expected.values()),
            sum(v[1] for v in expected.values())) != expect:
        raise ValueError(f"review list totals differ from the expected {expect}")
    rows = {}
    for row in _csv(Path(table_dir) / "reviews.csv"):
        if row["procedure"] not in PROCEDURES:
            raise ValueError(f"unknown procedure: {row['procedure']}")
        key = (row["procedure"], row["review"])
        if key in rows:
            raise ValueError(f"duplicate row: {key}")
        n, r, tp = (int(row[k]) for k in ("n", "r_final", "tp_final"))
        if (n, r) != expected.get(row["review"], (None, None, None))[:2]:
            raise ValueError(f"review counts differ from review list: {key}")
        if int(row["fn_final"]) != r - tp:
            raise ValueError(f"fn_final differs: {key}")
        share = row["advanced_share"]
        rows[key] = dict(procedure=row["procedure"], review=row["review"], n=n, r_final=r,
                         tp_final=tp, fn_final=r - tp, effort=float(row["effort"]),
                         advanced=_int(float(share) * n, key) if share != "" else None,
                         advanced_share=float(share) if share != "" else None,
                         sens_final=tp / r if r else None,
                         fail=20 * tp < 19 * r if r else None)
    for procedure in PROCEDURES:
        if {rid for p, rid in rows if p == procedure} != expected.keys():
            raise ValueError(f"missing or extra review: {procedure}")
        if procedure in FULLTEXT and any(rows[procedure, rid]["advanced"] is None for rid in expected):
            raise ValueError(f"missing advanced share: {procedure}")
    return rows, expected


def check_runs(rows, runs_dirs, config="protocol_v115"):
    """Cross-check the full-text counts with runs.csv (plan 5); return the hybrid runs."""
    hybrid = []
    loaded = {mode: _csv(Path(path) / "runs.csv") for mode, path in runs_dirs.items()}
    for procedure, (mode, arm) in RUN_SOURCES.items():
        seen = set()
        for run in loaded[mode]:
            if run["config"] != config or int(run["rep"]) != 0 or run["arm"] != arm:
                continue
            review = run["scenario_id"].removeprefix("replay_")
            row = rows[procedure, review]
            if review in seen:
                raise ValueError(f"duplicate run: {procedure} {review}")
            seen.add(review)
            if (int(run["advanced"]), int(run["tp_final"]), int(run["n"])) != (
                    row["advanced"], row["tp_final"], row["n"]):
                raise ValueError(f"runs.csv differs from the table: {procedure} {review}")
            if procedure == "s2a_hybrid":
                hybrid.append(run)
        if len(seen) != len({rid for p, rid in rows if p == procedure}):
            raise ValueError(f"runs.csv review set differs: {procedure}")
    return hybrid


def describe(procedure, measure, rows):
    """Pooled value, per-review range, second smallest, median and quartiles (plan 7)."""
    if measure == "sens_final":
        pairs = [(r["tp_final"], r["r_final"]) for r in rows if r["r_final"] >= 1]
    elif measure == "fulltext":
        pairs = [(r["advanced"], r["n"]) for r in rows]
    else:
        raise ValueError(measure)
    values = sorted(y / m for y, m in pairs)
    q1, median, q3 = np.percentile(values, [25, 50, 75]).tolist()
    return dict(procedure=procedure, label=LABELS[procedure], measure=measure, reviews=len(pairs),
                events=sum(y for y, _ in pairs), total=sum(m for _, m in pairs),
                pooled=sum(y for y, _ in pairs) / sum(m for _, m in pairs),
                min_review=values[0], min2_review=values[1], max_review=values[-1],
                median_review=median, q1_review=q1, q3_review=q3,
                at_one=sum(y == m for y, m in pairs), at_zero=sum(y == 0 for y, _ in pairs),
                fn_final=sum(m - y for y, m in pairs) if measure == "sens_final" else None,
                reviews_with_fn=sum(y < m for y, m in pairs) if measure == "sens_final" else None)


def effort_row(procedure, rows):
    """Human effort, dual screening of every record = 1.0 (plan 7): median and quartiles only."""
    values = [r["effort"] for r in rows]
    q1, median, q3 = np.percentile(values, [25, 50, 75]).tolist()
    return dict(procedure=procedure, label=LABELS[procedure], reviews=len(values),
                effort_median=median, effort_q1=q1, effort_q3=q3,
                effort_min=min(values), effort_max=max(values))


def strata_rows(rows, types):
    """Plan 8: failures and denominators by stratum. Strata under 10 reviews: counts only."""
    strata = [("r_final", "r_final<20", lambda rid, r: r["r_final"] < 20),
              ("r_final", "r_final>=20", lambda rid, r: r["r_final"] >= 20)]
    strata += [("review_type", t, lambda rid, r, t=t: types[rid]["type"] == t) for t in TYPES]
    strata += [("search_cutoff", "before_2023", lambda rid, r: types[rid]["cutoff_2023_or_later"] == "0"),
               ("search_cutoff", "2023_or_later", lambda rid, r: types[rid]["cutoff_2023_or_later"] == "1")]
    result = []
    for procedure in PROCEDURES:
        group = {rid: r for (p, rid), r in rows.items() if p == procedure}
        for stratifier, stratum, member in strata:
            subset = [r for rid, r in group.items() if member(rid, r)]
            j = judgement(subset, procedure, stratum)
            small = len(subset) < MIN_STRATUM
            result.append(dict(procedure=procedure, label=LABELS[procedure], stratifier=stratifier,
                               stratum=stratum, reviews=j["reviews"], evaluable=j["evaluable"],
                               failures=j["failures"], successes=j["successes"],
                               lower95=None if small else j["lower95"], described_only=small,
                               fn_final=j["fn_final"], reviews_with_fn=j["reviews_with_fn"]))
    return result


def hybrid_rows(runs):
    """Plan 3.2 and 7: hybrid paths. Descriptive (PROTOCOL.md 11 arm b); uses compare.paths_rows."""
    base = {r["procedure"]: r for r in compare.paths_rows(runs)}
    result = []
    for path in HYBRID_PATHS:
        group = [r for r in runs if r["procedure"] == path]
        rows = [dict(r_final=int(r["r_final"]), tp_final=int(r["tp_final"]),
                     fn_final=int(r["r_final"]) - int(r["tp_final"]),
                     fail=20 * int(r["tp_final"]) < 19 * int(r["r_final"]) if int(r["r_final"]) else None,
                     sens_final=int(r["tp_final"]) / int(r["r_final"]) if int(r["r_final"]) else None,
                     effort=float(r["workload_fraction"]), advanced_share=None, n=int(r["n"]))
                for r in group]
        j = judgement(rows, path, "path") if rows else None
        result.append(dict(path=path, reviews=len(group),
                           review_share=base[path]["run_share"] if path in base else 0.,
                           failures=j["failures"] if j else 0, fn_final=j["fn_final"] if j else 0,
                           reviews_with_fn=j["reviews_with_fn"] if j else 0,
                           r_final_total=j["r_final_total"] if j else 0,
                           pooled_sens=j["pooled_sens"] if j else None,
                           sens_min=j["sens_min"] if j else None,
                           effort_median=j["effort_median"] if j else None,
                           effort_q1=j["effort_q1"] if j else None,
                           effort_q3=j["effort_q3"] if j else None))
    if sum(r["reviews"] for r in result) != len({r["scenario_id"] for r in runs}):
        raise ValueError("hybrid runs with an unknown path")
    return result


def prepare(args):
    expect = (args.expect_reviews, args.expect_records, args.expect_r)
    rows, expected = load_table(args.table, args.review_list, expect)
    hybrid = check_runs(rows, {"independent": args.runs_independent, "dependent": args.runs_dependent})
    types = {r["review"]: r for r in _csv(args.review_types)}
    if types.keys() != expected.keys() or any(t["type"] not in TYPES or t["cutoff_2023_or_later"]
                                              not in ("0", "1") for t in types.values()):
        raise ValueError("review types differ from the review list")
    # cross-check with the judgement table written by validation.table
    saved = {(r["procedure"], r["stratum"]): r for r in _csv(Path(args.table) / "judgement.csv")}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    descriptive, effort, re_input = [], [], []
    for procedure in PROCEDURES:
        group = [rows[procedure, rid] for rid in sorted(expected)]
        j, s = judgement(group, procedure, "all"), saved[procedure, "all"]
        for field in ("failures", "fn_final", "reviews_with_fn", "r_final_total"):
            if int(s[field]) != j[field]:
                raise ValueError(f"judgement.csv differs: {procedure} {field}")
        for field in ("pooled_sens", "effort_median", "effort_q1", "effort_q3"):
            if not math.isclose(float(s[field]), j[field], abs_tol=1e-12):
                raise ValueError(f"judgement.csv differs: {procedure} {field}")
        effort.append(effort_row(procedure, group))
        for measure in ("sens_final",) + (("fulltext",) if procedure in FULLTEXT else ()):
            descriptive.append(describe(procedure, measure, group))
            for r in group:
                if measure == "sens_final" and r["r_final"] < 1:
                    continue
                y, m = ((r["tp_final"], r["r_final"]) if measure == "sens_final"
                        else (r["advanced"], r["n"]))
                re_input.append(dict(procedure=procedure, measure=measure, review=r["review"], y=y, m=m))
    _write(out / "descriptive.csv", descriptive)
    _write(out / "effort.csv", effort)
    _write(out / "re_input.csv", re_input)
    _write(out / "strata.csv", strata_rows(rows, types))
    _write(out / "hybrid_paths.csv", hybrid_rows(hybrid))
    inputs = dict(table_reviews=Path(args.table) / "reviews.csv",
                  table_judgement=Path(args.table) / "judgement.csv",
                  table_manifest=Path(args.table) / "manifest.json",
                  runs_independent=Path(args.runs_independent) / "runs.csv",
                  runs_dependent=Path(args.runs_dependent) / "runs.csv",
                  review_types=Path(args.review_types), review_list=Path(args.review_list))
    table_manifest = json.loads(inputs["table_manifest"].read_text(encoding="utf-8"))
    _json(out / "manifest.json", dict(
        command="prepare", input_sha256={k: _hash(v) for k, v in inputs.items()},
        table_input_sha256=table_manifest["input_sha256"],
        table_git_revision=table_manifest["git_revision"], git_revision=git_revision(),
        master_seed=table_manifest["master_seed"], replay_reps=1,
        reviews=len(expected), records=expect[1], r_final=expect[2]))
    print(f"prepare: {len(expected)} reviews, {expect[1]} records, R {expect[2]}; "
          f"{len(descriptive)} descriptive rows, {len(re_input)} model input rows", flush=True)
    if args.rscript:
        fit = out / "re_fit.csv"
        script = Path(__file__).resolve().parents[1] / "R" / "re_glmm.R"
        subprocess.run([args.rscript, str(script), str(out / "re_input.csv"), str(fit)], check=False)
        if not fit.is_file():
            raise RuntimeError("re_glmm.R wrote no output")
        print(f"wrote {fit}", flush=True)


WITHHOLD = (("sparse", "sparse"), ("boundary_mass", "boundary_mass"), ("tau_zero", "分散 0"))


def withheld(fit):
    """Plan 7: reasons not to show the estimate (sparse, boundary_mass, variance 0, warnings)."""
    reasons = [name for flag, name in WITHHOLD if fit.get(flag) == "TRUE"]
    # lme4's singular-fit message is the variance-0 flag itself, not a separate warning
    # (variance 0 is decided by the tau_zero flag only)
    notes = [n for n in fit.get("note", "").split(" | ")
             if n and not n.startswith("boundary (singular) fit")]
    if fit.get("fitted") != "TRUE":
        reasons.append("当てはめなし")
    elif notes:
        reasons.append("警告")
    return reasons


def report(args):
    out = Path(args.analysis)
    descriptive = {(r["procedure"], r["measure"]): r for r in _csv(out / "descriptive.csv")}
    fits = {(r["procedure"], r["measure"]): r for r in _csv(out / "re_fit.csv")}
    if fits.keys() != descriptive.keys():
        raise ValueError("model fits differ from the descriptive rows")
    result = []
    for key, row in descriptive.items():
        fit = fits[key]
        for field in ("reviews", "events", "total"):
            if int(fit[field]) != int(row[field]):
                raise ValueError(f"fit input differs: {key} {field}")
        reasons = withheld(fit)
        shown = not reasons
        result.append(dict(row, re=fit["re"] if shown else None, re_lo=fit["re_lo"] if shown else None,
                           re_hi=fit["re_hi"] if shown else None, withheld="; ".join(reasons),
                           sd_logit=fit["sd_logit"], unstable=fit["unstable"], note=fit["note"]))
    _write(out / "section7.csv", result)
    print(f"wrote {out / 'section7.csv'} ({len(result)} rows)", flush=True)
    if args.markdown:
        _print_table(result, ("label", "measure", "reviews", "pooled", "re", "re_lo", "re_hi",
                              "withheld", "min_review", "min2_review"))


def d31_list(args):
    """Jev-negative final inclusions, input to docs/abstract_undecidable_sop.md 3 (plan 8)."""
    from .replay import load_scores
    a, b = load_scores(args.scores_a), load_scores(args.scores_b)
    if a.keys() != b.keys():
        raise ValueError("score review sets differ")
    reviews = {}
    with Path(args.dataset, "reviews.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            review = json.loads(line)
            reviews[review["review"]] = review
    if reviews.keys() != a.keys():
        raise ValueError("dataset reviews differ from the scores")
    wanted = {}
    for rid, s in a.items():
        criteria = reviews[rid].get("criteria", {}).get(args.criteria)
        if not criteria:
            raise ValueError(f"missing {args.criteria} criteria: {rid}")
        if set(s.ids) != set(b[rid].ids):
            raise ValueError(f"score record ids differ: {rid}")
        lookup = dict(zip(b[rid].ids, b[rid].p))
        # SOP 3.2 and 3.3: final inclusions with a valid output below the threshold; missing
        # outputs went to the human check and are not read.
        for rid_record, label, p in zip(s.ids, s.label, s.p):
            if label and not np.isnan(p) and p < args.threshold:
                wanted[rid_record] = dict(review=rid, record_id=rid_record, jev_p=float(p),
                                          qwen_p=None if np.isnan(lookup[rid_record]) else float(lookup[rid_record]),
                                          r_final=int(s.label.sum()))
    rows = []
    with gzip.open(Path(args.dataset, "records.jsonl.gz"), "rt", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            if record["id"] in wanted:
                if not record["label"]:
                    raise ValueError(f"dataset label differs: {record['id']}")
                w = wanted[record["id"]]
                rows.append(dict(review=w["review"], record_id=w["record_id"], title=record["title"],
                                 abstract=record["abstract"], has_abstract=record["has_abstract"],
                                 jev_p=w["jev_p"], qwen_p=w["qwen_p"],
                                 criteria_ref=f"{Path(args.dataset).name}/reviews.jsonl"
                                              f"#{w['review']}.criteria.{args.criteria}",
                                 r_final=w["r_final"]))
    if len(rows) != len(wanted):
        raise ValueError("records missing from the dataset")
    rows.sort(key=lambda r: (r["review"], r["record_id"]))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    columns = ["review", "record_id", "title", "abstract", "has_abstract", "jev_p", "qwen_p",
               "criteria_ref", "r_final"]
    _write(out, rows, columns=columns)
    print(f"d31-list: {len({r['review'] for r in rows})} reviews, {len(rows)} records "
          f"(Jev p < {args.threshold}, final inclusions)", flush=True)


def read_excluded(path, known):
    """One review id per line; blank lines and lines starting with # are ignored."""
    ids = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            ids.append(line)
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate review in the excluded list")
    unknown = set(ids) - known
    if unknown:
        raise ValueError(f"unknown reviews in the excluded list: {sorted(unknown)}")
    return set(ids)


def d31_sensitivity(args):
    """Plan 8: the 8 rows with every review and without the D-31 reviews. No pass column."""
    rows, expected = load_table(args.table, args.review_list,
                                (args.expect_reviews, args.expect_records, args.expect_r))
    excluded = read_excluded(args.excluded, set(expected))
    result = []
    for procedure in PRIMARY:
        for name, keep in (("all", set(expected)), ("without_d31", set(expected) - excluded)):
            j = judgement([rows[procedure, rid] for rid in sorted(keep)], procedure, name)
            result.append(dict(procedure=procedure, label=LABELS[procedure], set=name,
                               reviews=j["reviews"], evaluable=j["evaluable"], successes=j["successes"],
                               failures=j["failures"], lower95=j["lower95"],
                               effort_median=j["effort_median"], effort_q1=j["effort_q1"],
                               effort_q3=j["effort_q3"], excluded=len(excluded)))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    _write(out, result, markdown=args.markdown)
    _json(out.with_suffix(".json"), dict(excluded=sorted(excluded), excluded_sha256=_hash(args.excluded),
                                         table_reviews_sha256=_hash(Path(args.table) / "reviews.csv"),
                                         git_revision=git_revision(), master_seed=MASTER_SEED))
    print(f"d31-sensitivity: {len(excluded)} reviews excluded", flush=True)


def _expect(parser):
    # plan 2.1: 61 reviews, 383,511 records, R = 2,629
    parser.add_argument("--expect-reviews", type=int, default=61)
    parser.add_argument("--expect-records", type=int, default=383511)
    parser.add_argument("--expect-r", type=int, default=2629)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("prepare")
    for name in ("table", "runs-independent", "runs-dependent", "review-types", "review-list", "out"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--rscript", help="path to Rscript; runs R/re_glmm.R on re_input.csv")
    _expect(p)
    r = commands.add_parser("report")
    r.add_argument("--analysis", required=True)
    r.add_argument("--markdown", action="store_true")
    d = commands.add_parser("d31-list")
    for name in ("scores-a", "scores-b", "dataset", "out"):
        d.add_argument("--" + name, required=True)
    d.add_argument("--threshold", type=float, default=.3)
    d.add_argument("--criteria", default="long")
    s = commands.add_parser("d31-sensitivity")
    for name in ("table", "review-list", "excluded", "out"):
        s.add_argument("--" + name, required=True)
    s.add_argument("--markdown", action="store_true")
    _expect(s)
    args = parser.parse_args(argv)
    {"prepare": prepare, "report": report, "d31-list": d31_list,
     "d31-sensitivity": d31_sensitivity}[args.command](args)


if __name__ == "__main__":
    main()

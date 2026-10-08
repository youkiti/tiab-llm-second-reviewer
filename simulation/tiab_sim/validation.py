"""External validation judgement table (docs/experiment_plan_external61.md).

Reference scoring; not the PROTOCOL.md 12.1 analysis.
Reference rule outside PROTOCOL.md 10.2; external validation judgement table.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import beta

from .readdepth import _csv, _hash, _json, _print_table
from .questions import _write
from .replay import load_scores
from .runner import MASTER_SEED, git_revision


RUN_PROCEDURES = {
    "independent": {"human_llm_union": "s1_union_independent", "hybrid_fixed": "s2a_hybrid",
                    "adaptive_stratified": "s2b_adaptive", "dual_human": "ref_dual_independent"},
    "dependent": {"human_llm_union": "s1_union_dependent", "dual_human": "ref_dual_dependent"},
}
H_SE = .87
H_SE_TA = .87
H_SP = .8
RHO_HL = {"independent": 0., "dependent": .5}
RHO_HH = {"independent": 0., "dependent": .25}
PRIMARY_PREFIXES = ("s1_", "s2a_", "s2b_", "s3_", "s4_")


def review_list(path):
    expected = {}
    for row in _csv(path):
        if not {"cochrane_id", "n_records", "r_final", "r_ta"} <= row.keys():
            raise ValueError("review list missing required columns")
        review = row["cochrane_id"]
        if review in expected:
            raise ValueError(f"duplicate review list id: {review}")
        expected[review] = tuple(int(row[k]) for k in ("n_records", "r_final", "r_ta"))
    if not expected:
        raise ValueError("empty review list")
    return expected


def run_manifest(path, mode, scores_hash, threshold, master_seed):
    if not path.is_file():
        raise ValueError(f"missing manifest: {path}")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    expected = dict(source="replay", scores_sha256=scores_hash, threshold=threshold,
                    master_seed=master_seed, label_ta=True, rep=0,
                    data=dict(missing="as_is", h_se=H_SE, h_se_ta=H_SE_TA, h_sp=H_SP,
                              rho_hl=RHO_HL[mode], rho_hh=RHO_HH[mode]))

    def check(actual, wanted, prefix=""):
        if not isinstance(actual, dict):
            raise ValueError(f"invalid manifest {mode}: {prefix}")
        for key, value in wanted.items():
            field = prefix + key
            if key not in actual:
                raise ValueError(f"missing manifest {mode}: {field}")
            found = actual[key]
            if isinstance(value, dict):
                check(found, value, field + ".")
            elif isinstance(value, float):
                if (type(found) not in (int, float) or not math.isclose(found, value)):
                    raise ValueError(f"invalid manifest {mode}: {field}")
            elif type(found) is not type(value) or found != value:
                raise ValueError(f"invalid manifest {mode}: {field}")

    check(manifest, expected)
    return {k: ({field: manifest[k][field] for field in value} if isinstance(value, dict)
                else manifest[k]) for k, value in expected.items()}


def review_row(procedure, review, n, r, tp, effort, advanced=None):
    if n < 1 or not 0 <= tp <= r <= n or not 0 <= effort <= 1:
        raise ValueError(f"invalid counts or effort: {procedure}, {review}")
    if advanced is not None and not 0 <= advanced <= 1:
        raise ValueError("invalid advanced share")
    return dict(procedure=procedure, review=review, n=n, r_final=r, tp_final=tp,
                fn_final=r - tp, sens_final=tp / r if r else None,
                fail=20 * tp < 19 * r if r else None, effort=effort, advanced_share=advanced)


def score_rows(path_a, path_b, threshold, expected):
    a, b = load_scores(path_a), load_scores(path_b)
    if a.keys() != b.keys():
        raise ValueError("score review sets differ")
    if a.keys() != expected.keys():
        raise ValueError("score review set differs from review list")
    rows, missing = [], {"a": 0, "b": 0}
    for review in sorted(a):
        sa, sb = a[review], b[review]
        if set(sa.ids) != set(sb.ids):
            raise ValueError(f"score record ids differ: {review}")
        lookup = {rid: i for i, rid in enumerate(sb.ids)}
        order = [lookup[rid] for rid in sa.ids]
        if not np.array_equal(sa.label, sb.label[order]):
            raise ValueError(f"score final labels differ: {review}")
        if sa.label_ta is None or sb.label_ta is None:
            raise ValueError(f"missing score label_ta: {review}")
        if not np.array_equal(sa.label_ta, sb.label_ta[order]):
            raise ValueError(f"score label_ta arrays differ: {review}")
        counts = (len(sa.ids), int(sa.label.sum()), int(sa.label_ta.sum()))
        for field, actual, wanted in zip(("n_records", "r_final", "r_ta"), counts, expected[review]):
            if actual != wanted:
                raise ValueError(f"review list {field} differs: {review}")
        pa, pb = sa.p, sb.p[order]
        missing["a"] += int(np.isnan(pa).sum())
        missing["b"] += int(np.isnan(pb).sum())
        positive_a, positive_b = np.isnan(pa) | (pa >= threshold), np.isnan(pb) | (pb >= threshold)
        for procedure, positive in (("s4_either", positive_a | positive_b),
                                    ("ref_a_alone", positive_a), ("ref_b_alone", positive_b)):
            rows.append(review_row(procedure, review, len(pa), int(sa.label.sum()),
                                   int((positive & sa.label).sum()), 0, float(positive.mean())))
    return rows, missing


def judgement(rows, procedure, stratum):
    eligible = [r for r in rows if r["r_final"] >= 1]
    failures = sum(r["fail"] for r in eligible)
    successes = len(eligible) - failures
    lower = (float(beta.ppf(.05, successes, failures + 1)) if successes else 0.) if eligible else None
    r_total = sum(r["r_final"] for r in rows)
    fn = sum(r["fn_final"] for r in rows)
    sens = sorted(r["sens_final"] for r in eligible)
    q1, median, q3 = np.percentile([r["effort"] for r in rows], [25, 50, 75]).tolist() if rows else [None] * 3
    advanced = (sum(r["advanced_share"] * r["n"] for r in rows) / sum(r["n"] for r in rows)
                if rows and all(r["advanced_share"] is not None for r in rows) else None)
    return dict(procedure=procedure, stratum=stratum, reviews=len(rows), evaluable=len(eligible),
                failures=failures, successes=successes, lower95=lower,
                **{"pass": lower > .90 if stratum == "all" and lower is not None
                   and procedure.startswith(PRIMARY_PREFIXES) else None},
                reviews_with_fn=sum(r["fn_final"] >= 1 for r in rows),
                fn_final=fn, r_final_total=r_total, pooled_sens=1 - fn / r_total if r_total else None,
                sens_min=sens[0] if sens else None, sens_second_min=sens[1] if len(sens) > 1 else None,
                effort_median=median, effort_q1=q1, effort_q3=q3, advanced_pooled=advanced)


def table(args):
    if not 0 <= args.threshold <= 1:
        raise ValueError("threshold must lie in [0, 1]")
    expected = review_list(args.review_list)
    rows, missing = score_rows(args.scores_a, args.scores_b, args.threshold, expected)
    paths = dict(scores_a=Path(args.scores_a), scores_b=Path(args.scores_b),
                 readdepth=Path(args.readdepth), review_list=Path(args.review_list))
    manifests = {}
    for mode, arms in RUN_PROCEDURES.items():
        path = Path(getattr(args, "runs_" + mode)) / "runs.csv"
        manifests[mode] = run_manifest(path.with_name("manifest.json"), mode,
                                       _hash(paths["scores_a"]), args.threshold, args.master_seed)
        paths["runs_" + mode] = path
        seen = set()
        for row in _csv(path):
            if not {"config", "rep", "arm"} <= row.keys():
                raise ValueError("runs.csv missing selection columns: config, rep, arm")
            if row["config"] != args.config or int(row["rep"]) != 0:
                continue
            if row["arm"] not in arms:
                continue
            required = {"scenario_id", "n", "r_final", "tp_final", "workload_fraction",
                        "advanced", "master_seed"}
            if row["arm"] in ("hybrid_fixed", "adaptive_stratified"):
                required.update(("retest", "hybrid_cut"))
            if not required <= row.keys():
                raise ValueError(f"runs.csv missing columns: {sorted(required - row.keys())}")
            if float(row["master_seed"]) != args.master_seed:
                raise ValueError("invalid run master_seed")
            if row["arm"] in ("hybrid_fixed", "adaptive_stratified"):
                if row["retest"] != "spend":
                    raise ValueError("invalid run retest")
                if float(row["hybrid_cut"]) != 19:
                    raise ValueError("invalid run hybrid_cut")
            key = (row["config"], row["arm"], row["scenario_id"])
            if key in seen:
                raise ValueError("duplicate run review")
            seen.add(key)
            if not row["scenario_id"].startswith("replay_"):
                raise ValueError("expected replay scenario id")
            n = int(row["n"])
            advanced = int(row["advanced"]) / n if n else None
            rows.append(review_row(arms[row["arm"]], row["scenario_id"][7:], n,
                                   int(row["r_final"]), int(row["tp_final"]),
                                   float(row["workload_fraction"]), advanced))
    for row in _csv(args.readdepth):
        if row["rule"] not in ("round1", "round2", "round3"):
            raise ValueError("unknown read-depth rule")
        rows.append(review_row("s3_readdepth_" + row["rule"], row["review"], int(row["n"]),
                               int(row["r_final"]), int(row["tp_final"]), float(row["workload"])))
    procedures = [p for arms in RUN_PROCEDURES.values() for p in arms.values()] + [
        "s3_readdepth_round1", "s3_readdepth_round2", "s3_readdepth_round3",
        "s4_either", "ref_a_alone", "ref_b_alone"]
    procedures.sort(key=lambda p: not p.startswith(PRIMARY_PREFIXES))
    summary = []
    for procedure in procedures:
        group = [r for r in rows if r["procedure"] == procedure]
        if len({r["review"] for r in group}) != len(group):
            raise ValueError(f"duplicate review: {procedure}")
        if {r["review"] for r in group} != expected.keys():
            raise ValueError(f"missing or extra review: {procedure}")
        if any((r["n"], r["r_final"]) != expected[r["review"]][:2] for r in group):
            raise ValueError(f"inconsistent review counts: {procedure}")
        for stratum, subset in (("all", group), ("r_final<20", [r for r in group if r["r_final"] < 20]),
                                ("r_final>=20", [r for r in group if r["r_final"] >= 20])):
            summary.append(judgement(subset, procedure, stratum))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    _write(out / "reviews.csv", rows)
    _write(out / "judgement.csv", summary)
    _json(out / "manifest.json", dict(input_sha256={k: _hash(v) for k, v in paths.items()},
          config=args.config, threshold=args.threshold, label_a=args.label_a, label_b=args.label_b,
          master_seed=args.master_seed, run_manifests=manifests,
          git_revision=git_revision(), missing_score_records=missing, review_count=len(expected),
          record_count=sum(n for n, _, _ in expected.values())))
    if args.markdown:
        _print_table([r for r in summary if r["stratum"] == "all"], tuple(summary[0]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest="command", required=True).add_parser("table")
    for name in ("runs-independent", "runs-dependent", "readdepth", "scores-a", "scores-b", "review-list", "out"):
        command.add_argument("--" + name, required=True)
    command.add_argument("--config", default="protocol_v115")
    command.add_argument("--label-a", default="jev")
    command.add_argument("--label-b", default="qwen")
    command.add_argument("--threshold", type=float, default=.3)
    command.add_argument("--master-seed", type=int, default=MASTER_SEED)
    command.add_argument("--markdown", action="store_true")
    table(parser.parse_args(argv))


if __name__ == "__main__":
    main()

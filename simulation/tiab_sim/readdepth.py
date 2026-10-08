"""Frozen read-depth experiments (docs/experiment_plan_read_depth.md 3, 4.1, 7, 10)."""

import argparse
import csv
import hashlib
import json
import math
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import brentq, linprog
from scipy.special import expit, logit
from scipy.sparse import csr_matrix, eye, hstack
from scipy.stats import beta, norm

from .compare import build_replay_set
from .oracle import Oracle
from .questions import _scores, _write
from .replay import load_scores
from .runner import MASTER_SEED, git_revision
from .strategies import Context, read_order, run_read_depth


FEATURES = ("log_n", "share_pos", "share_mid", "top1_mean", "share_noabs", "log_criteria")
GRIDS = {"A0": tuple(i / 20 for i in range(20, 3, -1)),
         "A1": (0, 0.001, 0.005, 0.01, 0.02, 0.05, 0.10, 0.20, 0.30),
         "A2": tuple(i / 4 for i in range(12, -5, -1))}
ROUNDS = ((1, 2, 3), (2, 3, 1), (3, 1, 2))


def make_split(review_ids, master_seed, index):
    """Fixed review allocation before depth calculation (read-depth plan 3.4)."""
    ids = sorted(review_ids)
    if len(ids) != len(set(ids)):
        raise ValueError("review ids must be unique")
    rng = np.random.default_rng(np.random.SeedSequence(
        master_seed, spawn_key=(zlib.crc32(b"read_depth_split"), index)))
    perm = rng.permutation(len(ids))
    k = len(ids) // 3
    return [[ids[i] for i in part] for part in (perm[:k], perm[k:2 * k], perm[2 * k:])]


def split_document(review_ids, master_seed):
    ids = sorted(review_ids)
    return dict(review_ids=ids, master_seed=master_seed,
                splits={str(i): make_split(ids, master_seed, i) for i in range(21)})


def required_depth(final, order):
    """Smallest prefix reaching the exact 95% count (read-depth plan 3.1)."""
    r = int(np.count_nonzero(final))
    return int(np.searchsorted(np.cumsum(final[order]), -(-19 * r // 20))) + 1 if r else None


def _context(ds):
    return Context(ds.n, ds.llm_positive, ds.score, ds.forced)


def depth_rows(scores, datasets, criteria):
    """Label-free features and retrospective target (read-depth plan 3.2)."""
    rows = []
    for review in sorted(scores):
        s, ds = scores[review], datasets[f"replay_{review}"]
        if review not in criteria or criteria[review] < 1:
            raise ValueError(f"missing or invalid criteria length: {review}")
        valid = s.p[~np.isnan(s.p)]
        top_n = min(len(valid), -(-ds.n // 100))
        d = required_depth(ds.final, read_order(_context(ds)))
        rows.append(dict(review=review, n=ds.n,
                         n_forced=0 if ds.forced is None else int(ds.forced.sum()),
                         n_valid=len(valid), r_final=ds.r_final, r_ta=ds.r,
                         d=d, d_frac=d / ds.n if d is not None else None,
                         log_n=math.log(ds.n), share_pos=float(np.sum(s.p >= .3) / ds.n),
                         share_mid=float(np.sum((s.p >= .05) & (s.p < .3)) / ds.n),
                         top1_mean=float(np.sort(valid)[-top_n:].mean())
                         if len(valid) else None,
                         share_noabs=float((~s.has_abstract).mean()),
                         log_criteria=math.log(criteria[review])))
    return rows


class Outcomes:
    """Cache fresh-view scoring, retaining masks only on request (plan 3.3)."""

    def __init__(self, datasets):
        self.datasets = datasets
        self.cache = {}
        self.masks = {}

    def outcome(self, review, read_n, window, keep_mask=False):
        key = (review, read_n, window)
        if key not in self.cache or (keep_mask and key not in self.masks):
            ds = self.datasets[f"replay_{review}"]
            oracle = Oracle(ds.labels, ds.final)
            view = oracle.view()
            run_read_depth(_context(ds), view, read_n, window)
            ev = oracle.evaluate(view)
            self.cache[key] = dict(unique_human=ev["unique_human"],
                                   workload=ev["workload_fraction"], tp_final=ev["tp_final"],
                                   fn_final=ds.r_final - ev["tp_final"],
                                   sens_final=ev["sensitivity_final"] if ds.r_final else None,
                                   fail=bool(20 * ev["tp_final"] < 19 * ds.r_final))
            if keep_mask:
                self.masks[key] = view.revealed_mask
        result = self.cache[key].copy()
        if keep_mask:
            result["revealed_mask"] = self.masks[key].copy()
        return result


@dataclass(frozen=True)
class QuantileFit:
    mean: np.ndarray
    scale: np.ndarray
    coef: np.ndarray


def fit_quantile(rows):
    """Unpenalised 0.9 quantile LP with train-only scaling (plan 3.2)."""
    valid = [r for r in rows if r["n_valid"] >= 1]
    eligible = [r for r in valid if r["r_final"] >= 1]
    if not eligible:
        return None, "no eligible train reviews"
    features = np.array([[r[f] for f in FEATURES] for r in valid])
    mean, scale = features.mean(axis=0), features.std(axis=0)
    scale[scale == 0] = 1
    x = np.array([[r[f] for f in FEATURES] for r in eligible])
    x = np.column_stack((np.ones(len(x)), (x - mean) / scale))
    y = logit(np.array([(r["d"] + .5) / (r["n"] + 1) for r in eligible]))
    m, p = x.shape
    result = linprog(np.r_[np.zeros(p), np.full(m, .9), np.full(m, .1)],
                     A_eq=hstack((csr_matrix(x), eye(m), -eye(m)), format="csr"),
                     b_eq=y, bounds=[(None, None)] * p + [(0, None)] * (2 * m),
                     method="highs")
    if not result.success:
        return None, result.message
    if not np.isfinite(result.x[:p]).all():
        return None, "non-finite coefficients"
    return QuantileFit(mean, scale, result.x[:p]), ""


def candidate_depth(candidate, value, row, scores, model=None):
    """Translate the fixed grids to inclusive depths (read-depth plan 3.2)."""
    n, forced = row["n"], row["n_forced"]
    if value == "all_read" or not row["n_valid"]:
        return n
    if candidate == "A0":
        i = 20 - GRIDS["A0"].index(value)
        return max(forced, -(-i * n // 20))
    if candidate == "A1":
        return forced + int(np.sum(~np.isnan(scores.p) & (scores.p >= value)))
    if candidate != "A2" or model is None:
        raise ValueError("unavailable candidate")
    x = (np.array([row[f] for f in FEATURES]) - model.mean) / model.scale
    frac = expit(model.coef[0] + x @ model.coef[1:] + value)
    return min(n, max(forced, math.ceil(float(frac) * n)))


def select_candidate(train, candidates, evaluate):
    """Stop each train walk at its first failure; stable ties (plan 3.4)."""
    kept = {}
    train = [r for r in train if r["r_final"] >= 1]
    for candidate in candidates:
        value, workload = "all_read", 1.0
        for trial in GRIDS[candidate]:
            outcomes = [evaluate(candidate, trial, r) for r in train]
            if any(o["fail"] for o in outcomes):
                break
            value = trial
            workload = float(np.mean([o["workload"] for o in outcomes])) if outcomes else 1.0
        kept[candidate] = dict(value=value, workload=workload)
    return min(kept, key=lambda c: kept[c]["workload"]), kept


def calibration_walk(grid, failures, m):
    """Fixed-order one-sided Clopper-Pearson calibration (plan 3.5)."""
    adopted, walk = "all_read", []
    for value in grid:
        k = int(failures(value))
        upper = 1.0 if k == m else float(beta.ppf(.95, k + 1, m - k))
        passed = upper < .10
        walk.append(dict(value=value, k=k, m=m, upper=upper, **{"pass": passed}))
        if not passed:
            break
        adopted = value
    return adopted, walk


def tango_upper(b, c, n, level=.95):
    """One-sided Tango (1998) score limit without correction (plan 7.2)."""
    if any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer))
           for v in (b, c, n)) or min(b, c) < 0 or n < 1 or b + c > n:
        raise ValueError("require integer b, c >= 0, n >= 1, b + c <= n")
    if not .5 < level < 1:
        raise ValueError("level must lie in (0.5, 1)")
    z = float(norm.ppf(level))
    if b == n:
        return 1.0
    if b == c == 0:
        return z * z / (n + z * z)
    estimate = (b - c) / n

    def score(d):
        if d == estimate:
            return z
        if d == 1:
            return -math.inf
        a = 2 * n
        bb = -b - c + (2 * n - b + c) * d
        cc = -c * d * (1 - d)
        p21 = (math.sqrt(max(0, bb * bb - 4 * a * cc)) - bb) / (2 * a)
        variance = n * (2 * p21 + d * (1 - d))
        return (b - c - n * d) / math.sqrt(variance) + z if variance > 0 else -math.inf

    return float(brentq(score, estimate, 1))


def gate_summary(rows, baseline, allowed_failures):
    """Optimistic work floor with a fixed failure allowance (plan 10)."""
    fractions = sorted(r["d_frac"] for r in rows if r["r_final"] >= 1)
    total = len(rows)
    floor = sum(fractions[:max(0, len(fractions) - allowed_failures)]) / total
    base = float(np.mean([baseline[r["review"]]["base_workload"] for r in rows]))
    return dict(baseline_mean_workload=base, evaluable=len(fractions),
                allowed_failures=allowed_failures, optimistic_floor=floor,
                mean_d_frac_all=sum(fractions) / total, proceed=floor < base,
                d_frac_quartiles=np.percentile(fractions, [25, 50, 75]).tolist()
                if fractions else [None] * 3)


def _csv(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                          encoding="utf-8")


def _hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _baseline(args, rows):
    selected = {r["review"]: r for r in rows}
    result = {}
    for row in _csv(args.baseline_runs):
        if (row["config"] != args.baseline_config or row["arm"] != args.baseline_arm
                or int(row["rep"]) != 0):
            continue
        sid = row["scenario_id"]
        review = sid[len("replay_"):] if sid.startswith("replay_") else None
        if review not in selected:
            continue
        if review in result:
            raise ValueError(f"duplicate baseline review: {review}")
        r, tp = int(row["r_final"]), int(row["tp_final"])
        work = float(row["workload_fraction"])
        if r != selected[review]["r_final"] or not 0 <= tp <= r or not 0 <= work <= 1:
            raise ValueError(f"inconsistent baseline review: {review}")
        result[review] = dict(base_workload=work, base_tp_final=tp,
                              base_fn_final=r - tp, base_fail=20 * tp < 19 * r)
    if result.keys() != selected.keys():
        raise ValueError("missing baseline reviews")
    return result


def _datasets(scores, args):
    return build_replay_set(scores, threshold=args.threshold, master_seed=args.master_seed,
                            rep=0, missing="as_is")[1]


def depth(args):
    scores = _scores(args.scores, args.reviews_file)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    document = split_document(scores, args.master_seed)
    path = out / "split.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != document:
            raise ValueError("split.json differs from the frozen split")
    else:
        _json(path, document)
    criteria = {}
    for row in _csv(args.criteria_lengths):
        if row["review"] in criteria:
            raise ValueError("duplicate criteria review")
        criteria[row["review"]] = int(row["chars"])
    rows = depth_rows(scores, _datasets(scores, args), criteria)
    _write(out / "depths.csv", rows, args.markdown)
    gate = gate_summary(rows, _baseline(args, rows), args.allowed_failures)
    gate.update(scores_sha256=_hash(args.scores), threshold=args.threshold,
                criteria_lengths_sha256=_hash(args.criteria_lengths))
    _json(out / "gate.json", gate)


def _frozen_rows(path, scores, datasets):
    rows = _csv(path)
    if len(rows) != len(scores) or {r["review"] for r in rows} != set(scores):
        raise ValueError("depths.csv reviews differ from score reviews")
    integers = ("n", "n_forced", "n_valid", "r_final", "r_ta", "d")
    for row in rows:
        for key in integers:
            row[key] = int(row[key]) if row[key] != "" else None
        for key in (*FEATURES, "d_frac"):
            row[key] = float(row[key]) if row[key] != "" else None
        ds, s = datasets[f"replay_{row['review']}"], scores[row["review"]]
        expected = (ds.n, ds.r_final, ds.r, int((~np.isnan(s.p)).sum()),
                    0 if ds.forced is None else int(ds.forced.sum()))
        if tuple(row[k] for k in ("n", "r_final", "r_ta", "n_valid", "n_forced")) != expected:
            raise ValueError("depths.csv counts differ from score data")
    return rows


def _counts(rows):
    evaluable = [r for r in rows if r["r_final"] >= 1]
    b = sum(r["fail"] and not r["base_fail"] for r in evaluable)
    c = sum(r["base_fail"] and not r["fail"] for r in evaluable)
    return dict(reviews=len(rows), evaluable=len(evaluable),
                mean_workload=float(np.mean([r["workload"] for r in rows])) if rows else None,
                base_mean_workload=float(np.mean([r["base_workload"] for r in rows])) if rows else None,
                failures=sum(r["fail"] for r in evaluable),
                base_failures=sum(r["base_fail"] for r in evaluable), b=b, c=c,
                diff_fail=(b - c) / len(evaluable) if evaluable else None,
                fn_final=sum(r["fn_final"] for r in rows),
                base_fn_final=sum(r["base_fn_final"] for r in rows))


def paired_bootstrap(differences, boot, rng, percentiles=(2.5, 97.5)):
    """Resample whole paired reviews (read-depth plan 7)."""
    values = np.asarray(differences, dtype=float)
    if not len(values):
        return [None] * len(percentiles)
    means = np.empty(boot)
    for i in range(boot):
        means[i] = values[rng.integers(len(values), size=len(values))].mean()
    return np.percentile(means, percentiles).tolist()


def summary_rows(rows, args, window):
    result = _counts(rows)
    result["role"] = "primary" if window == 0 else "supplementary"
    rng = np.random.default_rng(np.random.SeedSequence(
        args.master_seed, spawn_key=(zlib.crc32(b"read_depth_bootstrap"), window)))
    result["diff_workload"] = result["mean_workload"] - result["base_mean_workload"]
    result["diff_workload_interval"] = paired_bootstrap(
        [r["workload"] - r["base_workload"] for r in rows], args.boot, rng)
    result["bootstrap_fail_upper"] = paired_bootstrap(
        [int(r["fail"]) - int(r["base_fail"]) for r in rows if r["r_final"] >= 1],
        args.boot, rng, (95,))[0]
    result["tango_upper"] = tango_upper(result["b"], result["c"], result["evaluable"]) \
        if result["evaluable"] else None
    result["guide_absolute"] = result["failures"] <= args.allowed_failures
    result["guide_noninferior"] = result["tango_upper"] is not None and result["tango_upper"] <= args.margin
    result["guide_workload"] = result["diff_workload_interval"][1] < 0
    result["all_guides"] = all(result[k] for k in
                               ("guide_absolute", "guide_noninferior", "guide_workload"))
    strata = {"r_final>=20": [r for r in rows if r["r_final"] >= 20],
              "1<=r_final<20": [r for r in rows if 1 <= r["r_final"] < 20]}
    for name, lo, hi in (("1-18", 1, 19), ("19-49", 19, 50),
                         ("50-99", 50, 100), (">=100", 100, math.inf)):
        strata["r_ta:" + name] = [r for r in rows if lo <= r["r_ta"] < hi]
    result["strata"] = {name: _counts(group) for name, group in strata.items()}
    return result


def _fit_inputs(args):
    out = Path(args.out)
    if not (out / "split.json").exists() or not (out / "depths.csv").exists():
        raise ValueError("fit requires existing split.json and depths.csv")
    scores = _scores(args.scores, args.reviews_file)
    document = split_document(scores, args.master_seed)
    if json.loads((out / "split.json").read_text(encoding="utf-8")) != document:
        raise ValueError("split.json differs from the frozen split")
    if len(scores) < 3:
        raise ValueError("fit requires at least three reviews")
    gate_path = out / "gate.json"
    gate = json.loads(gate_path.read_text(encoding="utf-8")) if gate_path.exists() else {}
    if gate and (gate.get("scores_sha256") != _hash(args.scores) or
                 gate.get("threshold") != args.threshold):
        raise ValueError("score file or threshold differs from depth stage")
    criteria_hash = _hash(args.criteria_lengths) if args.criteria_lengths else gate.get("criteria_lengths_sha256")
    if criteria_hash is None:
        raise ValueError("fit needs --criteria-lengths when gate.json has no criteria hash")
    if gate and criteria_hash != gate.get("criteria_lengths_sha256"):
        raise ValueError("criteria lengths differ from depth stage")
    datasets = _datasets(scores, args)
    rows = _frozen_rows(out / "depths.csv", scores, datasets)
    table = {r["review"]: r for r in rows}
    return scores, document, datasets, rows, table, criteria_hash


def fit_round(train, calib, scores, outcomes, window, fitted=None):
    """Freeze existing rules; reference rule outside PROTOCOL.md 10.2.

    docs/experiment_plan_external62.md, frozen read-depth rules.
    """
    model, reason = fit_quantile(train) if fitted is None else fitted

    def evaluate(candidate, value, row):
        read_n = candidate_depth(candidate, value, row, scores[row["review"]], model)
        return outcomes.outcome(row["review"], read_n, window)

    chosen, kept = select_candidate(train, ("A0", "A1", "A2") if model else ("A0", "A1"), evaluate)
    eligible = [r for r in calib if r["r_final"] >= 1]
    adopted, walk = calibration_walk(GRIDS[chosen], lambda value: sum(
        evaluate(chosen, value, r)["fail"] for r in eligible), len(eligible))
    return model, reason, chosen, kept, adopted, walk


def fit(args):
    out = Path(args.out)
    scores, document, datasets, rows, table, criteria_hash = _fit_inputs(args)
    baseline = _baseline(args, rows)
    outcomes = Outcomes(datasets)
    ids = None
    if args.ids:
        ids = json.loads(Path(args.ids).read_text(encoding="utf-8"))
        if not isinstance(ids, list) or any(not isinstance(i, str) for i in ids):
            raise ValueError("ids must be a JSON list of strings")
        ids = set(ids)
        if ids - {i for s in scores.values() for i in s.ids}:
            raise ValueError("unknown record ids")
    round_rows, primary, splits = [], [], []
    missed = {w: {} for w in (0, 100)}
    for index in range(21):
        groups = document["splits"][str(index)]
        models = {}
        for window in (0, 100):
            evaluated = []
            for number, (train_g, calib_g, eval_g) in enumerate(ROUNDS, 1):
                train, calib, evaluation = [[table[r] for r in groups[g - 1]]
                                             for g in (train_g, calib_g, eval_g)]

                model, reason, chosen, kept, adopted, walk = fit_round(
                    train, calib, scores, outcomes, window, models.get(number))
                models[number] = model, reason
                rr = dict(split=index, window=window, round=number, train_group=train_g,
                          calib_group=calib_g, eval_group=eval_g,
                          A2_available=model is not None, A2_reason=reason,
                          candidate=chosen, value=adopted, calibration_walk=json.dumps(walk))
                for candidate in GRIDS:
                    entry = kept.get(candidate, {})
                    rr[candidate + "_train_value"] = entry.get("value")
                    rr[candidate + "_train_workload"] = entry.get("workload")
                round_rows.append(rr)
                for row in evaluation:
                    review = row["review"]
                    read_n = candidate_depth(chosen, adopted, row, scores[review], model)
                    ev = outcomes.outcome(review, read_n, window, keep_mask=ids is not None and index == 0)
                    if "revealed_mask" in ev:
                        mask = ev.pop("revealed_mask")
                        missed[window][review] = sum(i in ids and not seen for i, seen in zip(scores[review].ids, mask))
                    evaluated.append(dict(review=review, window=window, round=number, group=eval_g,
                                          candidate=chosen, value=adopted, read_n=read_n,
                                          **{k: row[k] for k in ("n", "r_final", "r_ta")},
                                          **ev, **baseline[review]))
            counts = _counts(evaluated)
            splits.append(dict(split=index, window=window,
                               **{k: counts[k] for k in ("mean_workload", "failures", "evaluable", "fn_final")}))
            if index == 0:
                primary.extend(evaluated)
        print(f"Completed split {index}/20", flush=True)
    _write(out / "rounds.csv", round_rows)
    _write(out / "reviews.csv", primary)
    _write(out / "splits.csv", splits)
    summary = {}
    for window in (0, 100):
        summary[str(window)] = summary_rows([r for r in primary if r["window"] == window], args, window)
        if ids is not None:
            summary[str(window)]["ids_not_revealed"] = sum(missed[window].values())
            summary[str(window)]["ids_not_revealed_reviews"] = sum(v > 0 for v in missed[window].values())
    _json(out / "summary.json", summary)
    _json(out / "manifest.json", dict(scores_file=Path(args.scores).name,
          scores_sha256=_hash(args.scores), criteria_lengths_sha256=criteria_hash,
          baseline_sha256=_hash(args.baseline_runs), baseline_config=args.baseline_config,
          baseline_arm=args.baseline_arm, threshold=args.threshold, master_seed=args.master_seed,
          margin=args.margin, allowed_failures=args.allowed_failures, boot=args.boot,
          grids=GRIDS, git_revision=git_revision(), numpy=np.__version__, scipy=scipy.__version__,
          review_count=len(rows), record_count=sum(r["n"] for r in rows)))
    if args.markdown:
        columns = ("window", "role", "mean_workload", "failures", "tango_upper", "all_guides")
        _print_table([dict(window=w, **s) for w, s in summary.items()], columns)


def freeze(args):
    """Save fixed rules; reference rule outside PROTOCOL.md 10.2.

    docs/experiment_plan_external62.md, frozen read-depth rules.
    """
    scores, split, datasets, rows, table, criteria_hash = _fit_inputs(args)
    out, rules = Path(args.out), []
    groups, outcomes = split["splits"]["0"], Outcomes(datasets)
    for number, (train_g, calib_g, _) in enumerate(ROUNDS, 1):
        train, calib = [[table[r] for r in groups[g - 1]] for g in (train_g, calib_g)]
        model, _, candidate, _, value, _ = fit_round(train, calib, scores, outcomes, 0)
        rules.append(dict(round=number, train_group=train_g, calib_group=calib_g,
                          candidate=candidate, value=value, features=list(FEATURES),
                          model={k: getattr(model, k).tolist() for k in ("mean", "scale", "coef")}
                          if model is not None else None))
    checked = None
    if (out / "rounds.csv").exists():
        recorded = [r for r in _csv(out / "rounds.csv")
                    if int(r["split"]) == 0 and int(r["window"]) == 0]
        if len(recorded) != 3 or {int(r["round"]) for r in recorded} != {1, 2, 3}:
            raise ValueError("rounds.csv differs from frozen rules")
        for rule in rules:
            row = next(r for r in recorded if int(r["round"]) == rule["round"])
            try:
                same = float(row["value"]) == float(rule["value"])
            except (ValueError, TypeError):
                same = str(row["value"]) == str(rule["value"])
            if row["candidate"] != rule["candidate"] or not same:
                raise ValueError("rounds.csv differs from frozen rules")
        checked = True
    document = dict(rules=rules, scores_sha256=_hash(args.scores),
                    criteria_lengths_sha256=criteria_hash, depths_sha256=_hash(out / "depths.csv"),
                    split_sha256=_hash(out / "split.json"), threshold=args.threshold,
                    master_seed=args.master_seed, window=0, grids=GRIDS,
                    git_revision=git_revision(), numpy=np.__version__, scipy=scipy.__version__,
                    review_count=len(rows), review_ids=sorted(scores), matches_rounds_csv=checked)
    document = json.loads(json.dumps(document))
    path = Path(args.rules)
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != document:
            raise ValueError("rules file differs from frozen rules")
    else:
        _json(path, document)


def apply(args):
    """Apply without selection; reference rule outside PROTOCOL.md 10.2.

    docs/experiment_plan_external62.md, external read-depth application.
    """
    document = json.loads(Path(args.rules).read_text(encoding="utf-8"))
    if args.threshold != document["threshold"] or args.master_seed != document["master_seed"]:
        raise ValueError("threshold or master seed differs from frozen rules")
    scores = _scores(args.scores, args.reviews_file)
    if set(scores) & set(document["review_ids"]):
        raise ValueError("applied reviews overlap frozen review ids")
    if document["window"] != 0 or [r["round"] for r in document["rules"]] != [1, 2, 3]:
        raise ValueError("expected three frozen rules with window 0")
    criteria = {}
    for row in _csv(args.criteria_lengths):
        if row["review"] in criteria:
            raise ValueError("duplicate criteria review")
        criteria[row["review"]] = int(row["chars"])
    datasets = _datasets(scores, args)
    features = depth_rows(scores, datasets, criteria)
    outcomes, rows, summary = Outcomes(datasets), [], {}
    for rule in document["rules"]:
        if rule["features"] != list(FEATURES):
            raise ValueError("frozen features differ")
        model = QuantileFit(**{k: np.asarray(v) for k, v in rule["model"].items()}) if rule["model"] else None
        name, group = "round" + str(rule["round"]), []
        for row in features:
            review = row["review"]
            read_n = candidate_depth(rule["candidate"], rule["value"], row, scores[review], model)
            group.append(dict(rule=name, review=review, candidate=rule["candidate"], value=rule["value"],
                              **{k: row[k] for k in ("n", "r_final", "r_ta")}, read_n=read_n,
                              **outcomes.outcome(review, read_n, 0)))
        rows.extend(group)
        work = [r["workload"] for r in group]
        q1, median, q3 = np.percentile(work, [25, 50, 75]).tolist()
        summary[name] = dict(reviews=len(group), evaluable=sum(r["r_final"] >= 1 for r in group),
                             failures=sum(r["fail"] for r in group if r["r_final"] >= 1),
                             fn_final=sum(r["fn_final"] for r in group),
                             r_final_total=sum(r["r_final"] for r in group),
                             mean_workload=float(np.mean(work)), workload_median=median,
                             workload_q1=q1, workload_q3=q3)
    summary["manifest"] = dict(rules_sha256=_hash(args.rules), scores_sha256=_hash(args.scores),
                               criteria_lengths_sha256=_hash(args.criteria_lengths),
                               threshold=args.threshold, master_seed=args.master_seed,
                               git_revision=git_revision(), review_count=len(scores),
                               record_count=sum(r["n"] for r in features))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    _write(out / "reviews.csv", rows)
    _json(out / "summary.json", summary)
    if args.markdown:
        _print_table([dict(rule=k, **v) for k, v in summary.items() if k != "manifest"],
                     ("rule", "reviews", "evaluable", "failures", "mean_workload"))


def _print_table(rows, columns):
    print("| " + " | ".join(columns) + " |")
    print("| " + " | ".join("---" for _ in columns) + " |")
    for row in rows:
        print("| " + " | ".join(str(row[k]) for k in columns) + " |")


def rerank_orders(jev_order, probabilities):
    """Three-model maximum and rescue with Jev tie order (plan 4.1)."""
    p = np.asarray(probabilities)
    maximum = np.max(np.where(np.isnan(p), -np.inf, p), axis=0)
    maximum[np.all(np.isnan(p), axis=0)] = np.inf
    max_order = jev_order[np.argsort(-maximum[jev_order], kind="stable")]
    positive = np.isnan(p[0]) | (p[0] >= .3)
    other = np.max(np.where(np.isnan(p[1:]), 1, p[1:]), axis=0)
    rescue = (p[0] < .3) & (other >= .3)
    return max_order, np.concatenate((jev_order[positive[jev_order]], jev_order[rescue[jev_order]],
                                      jev_order[~(positive | rescue)[jev_order]]))


def rerank(args):
    jev = _scores(args.scores, args.reviews_file)
    if len(args.other) != 2:
        raise ValueError("rerank requires two --other name=path arguments")
    others, names = [], set()
    for spec in args.other:
        name, separator, path = spec.partition("=")
        if not separator or not name or not path or name in names:
            raise ValueError("other models require unique name=path arguments")
        names.add(name)
        others.append(load_scores(path))
    common = jev.keys() & others[0].keys() & others[1].keys()
    if not common:
        raise ValueError("no common reviews")
    jev = {r: jev[r] for r in sorted(common)}
    datasets = _datasets(jev, args)
    rows = []
    for review, s in jev.items():
        arrays = [s.p]
        for other in others:
            rs = other[review]
            if set(s.ids) != set(rs.ids):
                raise ValueError(f"record id sets differ: {review}")
            lookup = dict(zip(rs.ids, rs.p))
            arrays.append(np.array([lookup[i] for i in s.ids]))
        p = np.array(arrays)
        ds = datasets[f"replay_{review}"]
        order = read_order(_context(ds))
        max_order, rescue = rerank_orders(order, p)
        row = dict(review=review, n=ds.n, r_final=ds.r_final)
        for name, ranking in (("jev", order), ("max", max_order), ("rescue", rescue)):
            d = required_depth(s.label, ranking)
            row[name + "_d_frac"] = d / ds.n if d is not None else None
        row["jev_below"] = int(np.sum(s.label & (p[0] < .3)))
        row["all_three_below"] = int(np.sum(s.label & np.all(p < .3, axis=0)))
        rows.append(row)
    rng = np.random.default_rng(np.random.SeedSequence(
        args.master_seed, spawn_key=(zlib.crc32(b"read_depth_rerank"),)))
    summary = dict(reviews=len(rows), evaluable=sum(r["r_final"] >= 1 for r in rows),
                   jev_below=sum(r["jev_below"] for r in rows),
                   all_three_below=sum(r["all_three_below"] for r in rows))
    for name in ("max", "rescue"):
        differences = [r[name + "_d_frac"] - r["jev_d_frac"] for r in rows if r["r_final"] >= 1]
        summary[name + "_minus_jev"] = dict(mean=float(np.mean(differences)) if differences else None,
                                            interval=paired_bootstrap(differences, 2000, rng))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    _write(out / "rerank.csv", rows, args.markdown)
    _json(out / "rerank_summary.json", summary)


def tango(args):
    rows = []
    for b in range(args.max_b + 1):
        for c in range(args.max_c + 1):
            upper = tango_upper(b, c, args.n)
            rows.append(dict(b=b, c=c, n=args.n, upper=upper, **{"pass": upper <= args.margin}))
    _print_table(rows, ("b", "c", "n", "upper", "pass"))
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True)
        _write(Path(args.out) / "tango_table.csv", rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("depth", "fit", "freeze", "apply", "rerank", "tango"):
        command = commands.add_parser(name)
        command.add_argument("--scores", required=name != "tango")
        command.add_argument("--reviews-file")
        command.add_argument("--threshold", type=float, default=.3)
        command.add_argument("--master-seed", type=int, default=MASTER_SEED)
        command.add_argument("--out", required=name != "tango")
        command.add_argument("--markdown", action="store_true")
        if name in ("depth", "fit", "freeze", "apply"):
            command.add_argument("--criteria-lengths", required=name in ("depth", "apply"))
        if name in ("freeze", "apply"):
            command.add_argument("--rules", required=True)
        if name in ("depth", "fit"):
            command.add_argument("--baseline-runs", required=True)
            command.add_argument("--baseline-config", required=True)
            command.add_argument("--baseline-arm", required=True)
            command.add_argument("--allowed-failures", type=int, default=11)
        if name == "fit":
            command.add_argument("--margin", type=float, default=.05)
            command.add_argument("--boot", type=int, default=2000)
            command.add_argument("--ids")
        if name == "rerank":
            command.add_argument("--other", action="append", required=True)
        if name == "tango":
            command.add_argument("--n", type=int, required=True)
            command.add_argument("--max-b", type=int, required=True)
            command.add_argument("--max-c", type=int, required=True)
            command.add_argument("--margin", type=float, required=True)
    args = parser.parse_args(argv)
    if args.threshold != .3:
        parser.error("read-depth experiments require --threshold 0.3")
    if getattr(args, "allowed_failures", 0) < 0 or getattr(args, "boot", 1) < 1:
        parser.error("allowed-failures must be nonnegative and boot must be positive")
    if args.command == "tango" and (min(args.max_b, args.max_c) < 0 or args.max_b + args.max_c > args.n):
        parser.error("tango grid requires max-b + max-c <= n and nonnegative bounds")
    {"depth": depth, "fit": fit, "freeze": freeze, "apply": apply, "rerank": rerank, "tango": tango}[args.command](args)


if __name__ == "__main__":
    main()

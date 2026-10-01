"""Multi-objective search on frozen synthetic reviews (PROTOCOL.md 14.2).

An Optuna sampler (a seeded shuffled grid without replacement by default, or
multi-objective TPE, which re-proposed two thirds of its 200 trials in this
1350-cell space on 2026-10-01) is the inner search of the constrained selection
in 10.3, minimizing workload and premature stopping before held-out and
re-drawn checks. The search uses only
the pre-registered grids (10.1) plus v0 placeholders. On synthetic reviews this
is a pre-study of the rules' shape, not the protocol's selection on development
data (10.4) and not the nested-CV evaluation of the selection procedure (10.3):
training feasibility is a selection filter, not a post-selection guarantee.
"""

import argparse
import csv
import hashlib
import json
import math
import os
import pickle
import platform
import subprocess
import zlib
from dataclasses import asdict, fields, replace
from pathlib import Path
from statistics import mean

import numpy as np
import optuna
import scipy

from . import runner, summarize
from .estimate import ALL_HUMAN, HIGH, LOW, MID
from .runner import ARMS, BASE, Scenario, run_one

MASTER_SEED = runner.MASTER_SEED
DEV_SET_KEY = zlib.crc32(b"dev_set")

# PROTOCOL.md 14.2 ranges; log-uniform n/p, otherwise uniform: v0 placeholder prior.
DEV_PRIOR = {"n": (500, 50000), "p": (0.001, 0.30), "se": (0.80, 0.99),
             "sp": (0.80, 0.99), "auc": (0.75, 0.95)}

# v0 placeholder safety orders (PROTOCOL.md 10.2 item 3).
SAFETY_ORDERS = {"low_first": (ALL_HUMAN, LOW, MID, HIGH),
                 "mid_first": (ALL_HUMAN, MID, LOW, HIGH)}
SPACE = {
    # v0 placeholder audit grid (PROTOCOL.md 9.2 step 4).
    "n_pos": (50, 100, 200, 300, 500), "n_neg": (50, 100, 200, 300, 500),
    "c1": (0.002, 0.005, 0.01),  # 10.1 grid
    # v0 placeholder checkpoints (PROTOCOL.md 10.2 item 1).
    "checkpoint_step": (0.02, 0.05, 0.10), "plateau_steps": (1, 2, 3),
    "safety_order": tuple(SAFETY_ORDERS),
}
GUARANTEE = 0.90  # PROTOCOL.md 12.1
# Smallest number of reviews whose one-sided 95% lower limit can exceed GUARANTEE
# even with zero failures: ceil(ln 0.05 / ln GUARANTEE) = 29 (docs/statistical_appendix.md 2).
MIN_REVIEWS_FOR_GUARANTEE = math.ceil(math.log(0.05) / math.log(GUARANTEE))
TRIAL_COLUMNS = ("number", "state", *SPACE, "c2", "train_feasible", "mean_workload", "premature_rate",
                 "pi_hat", "lcl95", "mean_sensitivity", "n_reviews", "is_pareto",
                 "duplicate_of")


def build_dev_set(k: int, master_seed: int = MASTER_SEED, prior: dict = DEV_PRIOR,
                  draws: int = 10000) -> list[Scenario]:
    """Freeze one draw of review characteristics (PROTOCOL.md 10.4, 14.2, 19)."""
    rng = np.random.default_rng(np.random.SeedSequence(master_seed,
                                                     spawn_key=(DEV_SET_KEY,)))
    dev = []
    for i in range(k):
        n = int(round(np.exp(rng.uniform(*np.log(prior["n"])))))
        p = float(np.exp(rng.uniform(*np.log(prior["p"]))))
        se = float(rng.uniform(*prior["se"]))
        sp = float(rng.uniform(*prior["sp"]))
        auc = float(rng.uniform(*prior["auc"]))
        dev.append(replace(BASE, scenario_id=f"dev_{i:04d}", n=n, p=p,
                           se=se, sp=sp, auc=auc, draws=draws))
    return dev


def _write_csv(path, columns, records):
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)


def write_dev_set(dev: list[Scenario], path) -> None:
    """Export the frozen review characteristics (PROTOCOL.md 10.4, 19)."""
    records = []
    for scenario in dev:
        record = asdict(scenario)
        record["safety_order"] = "|".join(map(str, scenario.safety_order))
        records.append(record)
    _write_csv(path, [field.name for field in fields(Scenario)], records)


def suggest_params(trial) -> dict:
    """Suggest only grid candidates (PROTOCOL.md 10.1, 10.2)."""
    return {name: trial.suggest_categorical(name, list(choices))
            for name, choices in SPACE.items()}


def apply_params(scenario: Scenario, params: dict) -> Scenario:
    """Apply candidate v0 placeholder rules (PROTOCOL.md 9.2, 10.1, 10.2).

    c2 stays at the scenario boundary: MID and HIGH use the same v0 procedure,
    so it changes labels but no objective. It returns to SPACE once they differ.
    """
    return replace(scenario, n_pos=params["n_pos"], n_neg=params["n_neg"],
                   c1=params["c1"],
                   checkpoint_step=params["checkpoint_step"],
                   plateau_steps=params["plateau_steps"],
                   safety_order=SAFETY_ORDERS[params["safety_order"]])


def evaluate(dev: list[Scenario], params: dict, rep: int,
             master_seed: int = MASTER_SEED, data_rep: int | None = None) -> dict:
    """Evaluate paired candidates with common random numbers (PROTOCOL.md 15.5).

    run_one seeds depend on scenario_id and rep, not candidate parameters:
    trials share reviews, dataset realizations and the purpose-specific
    audit/interval/stopping streams (19). Different rules can still consume
    different draws from those streams. rep=0 is the study stream; rep=1 with
    data_rep=0 re-draws the algorithm streams on the same datasets, and rep=1
    alone also regenerates the datasets.
    """
    rows = [run_one(apply_params(review, params), rep, master_seed,
                    arms=("adaptive_stratified",), data_rep=data_rep)[0] for review in dev]
    return _evaluation(rows)


def _evaluation(rows):
    n_reviews = len(rows)
    if not n_reviews:
        raise ValueError("evaluation requires at least one review")
    successes = sum(int(row["y"]) for row in rows)
    pi_hat = successes / n_reviews
    lcl95 = summarize.lower_limit(successes, n_reviews)
    return {"n_reviews": n_reviews, "successes": successes,
            "failures": n_reviews - successes, "feasible": lcl95 > GUARANTEE,
            "rows": rows,
            "mean_workload": float(mean(row["workload_fraction"] for row in rows)),
            "pi_hat": pi_hat, "premature_rate": 1 - pi_hat,
            "lcl95": lcl95,
            "mean_sensitivity": float(mean(row["sensitivity"] for row in rows))}


def trial_record(trial) -> dict:
    """Flatten an Optuna trial for the selection audit (PROTOCOL.md 10.3)."""
    complete = trial.state == optuna.trial.TrialState.COMPLETE
    return {"number": trial.number, "state": trial.state.name, **trial.params,
            "mean_workload": float(trial.values[0]) if complete else "",
            "premature_rate": float(trial.values[1]) if complete else "",
            **trial.user_attrs, "c2": BASE.c2,
            "train_feasible": int(complete and trial.user_attrs.get("lcl95", 0) > GUARANTEE)}


def select(records: list[dict], guarantee: float = GUARANTEE) -> dict:
    """Apply PROTOCOL.md 10.3's strict constraint with the v0 tie rule.

    The v0 placeholder fallback minimizes observed premature stopping; it
    reports infeasibility in the spirit of PROTOCOL.md 10.4 step 6, whose
    development-data fallback instead uses maximum workload.
    """
    complete = _unique([r for r in records if r["state"] == "COMPLETE"])
    feasible = [r for r in complete if r["lcl95"] > guarantee]
    order = ("mean_workload", "premature_rate", "number") if feasible else (
        "premature_rate", "mean_workload", "number")
    chosen = min(feasible or complete, key=lambda r: tuple(r[k] for k in order),
                 default=None)
    return {"feasible": bool(feasible), "n_feasible": len(feasible), "record": chosen}


REVIEW_COLUMNS = tuple((
    "phase trial arm scenario_id rep data_rep n p r se sp auc true_cat sel_cat "
    "sel_single est_lo est_med est_hi audit_n tp fn sensitivity y unique_human "
    "workload_fraction n_tests stopped_by_test exhausted").split())
SELECTION_RULE = (
    "v0: feasible = lcl95 > guarantee on the training reviews; smallest mean_workload among "
    "feasible; ties by premature_rate then trial number; if none feasible, smallest "
    "premature_rate (reported as infeasible)")


def _config(record):
    return tuple(record[name] for name in SPACE)


def _unique(records):
    unique = {}
    for record in sorted(records, key=lambda r: r["number"]):
        unique.setdefault(_config(record), record)
    return list(unique.values())


def experiment_fingerprint(dev, holdout, master_seed, sampler_name, draws) -> str:
    """Identify the frozen experiment before resuming (PROTOCOL.md 19)."""
    payload = {"dev": [{**asdict(s), "safety_order": list(s.safety_order)} for s in dev],
               "holdout": holdout, "master_seed": master_seed,
               "sampler_name": sampler_name, "draws": draws,
               "SPACE": {k: list(v) for k, v in SPACE.items()},
               "SAFETY_ORDERS": {k: list(v) for k, v in SAFETY_ORDERS.items()},
               "GUARANTEE": GUARANTEE}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _git_revision():
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                                text=True, cwd=Path(__file__).resolve().parents[2])
        return result.stdout.strip() if result.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def _append_reviews(path, rows, phase, trial):
    has_header = path.exists() and path.stat().st_size > 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REVIEW_COLUMNS)
        if not has_header:
            writer.writeheader()
        for row in rows:
            record = {**row, "phase": phase, "trial": trial}
            writer.writerow({key: record[key] for key in REVIEW_COLUMNS})
        handle.flush()


def run_study(dev, n_trials: int, holdout: float, out_dir, master_seed=MASTER_SEED,
              study_name: str = "v0", sampler_seed: int = MASTER_SEED,
              sampler: str = "grid", fresh_sampler: bool = False) -> dict:
    """Resume fingerprinted SQLite trials (PROTOCOL.md 10.3, 19).

    n_trials adds proposals; duplicate completed configurations reuse evaluations.
    A matching checkpoint preserves the sampler sequence across interruptions.
    fresh_sampler restarts sampling with a seed offset by the stored trial count.
    """
    return _run_study(dev, n_trials, holdout, out_dir, master_seed, study_name,
                      sampler_seed, sampler=sampler, fresh_sampler=fresh_sampler)


def _run_study(dev, n_trials, holdout, out_dir, master_seed, study_name,
               sampler_seed, callbacks=(), sampler="grid", fresh_sampler=False):
    draws = sorted({s.draws for s in dev})
    draws = draws[0] if len(draws) == 1 else draws
    fp = experiment_fingerprint(dev, holdout, master_seed, sampler, draws)
    if sampler not in ("tpe", "grid"):
        raise ValueError("sampler must be tpe or grid")
    if not 0 <= holdout < 1:
        raise ValueError("holdout must lie in [0, 1)")
    n_train = round(len(dev) * (1 - holdout))
    if not 1 <= n_train <= len(dev) or (holdout > 0 and n_train == len(dev)):
        raise ValueError("split must contain training and any requested holdout reviews")
    train, hold = dev[:n_train], dev[n_train:]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    storage = "sqlite:///" + str(out_dir / "study.db").replace(os.sep, "/")
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    exists = study_name in optuna.get_all_study_names(storage)
    study = optuna.load_study(study_name=study_name, storage=storage) if exists else None
    if exists and study.user_attrs.get("fingerprint") != fp:
        raise ValueError(f"fingerprint mismatch in {out_dir}: "
                         f"stored={study.user_attrs.get('fingerprint')}, requested={fp}")
    initial_trials = len(study.trials) if exists else 0
    sampler_name = sampler
    sampler_path = out_dir / f"sampler-{study_name}.pkl"
    if sampler_path.exists() and not fresh_sampler:
        with sampler_path.open("rb") as handle:
            saved = pickle.load(handle)
        expected = {"optuna_version": optuna.__version__, "n_trials": initial_trials,
                    "sampler_name": sampler_name}
        if any(saved.get(k) != v for k, v in expected.items()):
            actual = {k: saved.get(k) for k in expected}
            raise ValueError(f"sampler checkpoint mismatch in {sampler_path}: "
                             f"stored={actual}, expected={expected}; use fresh_sampler=True")
        sampler = saved["sampler"]
    else:
        seed = sampler_seed + initial_trials if fresh_sampler else sampler_seed
        sampler = (optuna.samplers.TPESampler(seed=seed) if sampler_name == "tpe" else
                   optuna.samplers.GridSampler({k: list(v) for k, v in SPACE.items()}, seed=seed))
    if exists:
        study = optuna.load_study(study_name=study_name, storage=storage, sampler=sampler)
    else:
        study = optuna.create_study(study_name=study_name, storage=storage,
                                    directions=["minimize", "minimize"], sampler=sampler)
        study.set_user_attr("fingerprint", fp)
    provenance = {"fingerprint": fp, "sampler_name": sampler_name,
                  "sampler_seed": sampler_seed, "fresh_sampler": fresh_sampler,
                  "k": len(dev), "holdout": holdout, "n_train": n_train,
                  "n_holdout": len(hold), "master_seed": master_seed, "draws": draws,
                  "space": {k: list(v) for k, v in SPACE.items()},
                  "safety_orders": {k: list(v) for k, v in SAFETY_ORDERS.items()},
                  "guarantee": GUARANTEE, "min_train_for_guarantee": MIN_REVIEWS_FOR_GUARANTEE,
                  "selection_rule": SELECTION_RULE,
                  "versions": {"python": platform.python_version(), "numpy": np.__version__,
                               "scipy": scipy.__version__, "optuna": optuna.__version__},
                  "git_revision": _git_revision()}
    write_dev_set(dev, out_dir / "dev_set.csv")
    (out_dir / "manifest.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    reviews_path = out_dir / "reviews.csv"

    def checkpoint(study, trial=None):
        temporary = Path(str(sampler_path) + ".tmp")
        with temporary.open("wb") as handle:
            pickle.dump({"optuna_version": optuna.__version__, "n_trials": len(study.trials),
                         "sampler_name": sampler_name, "sampler": sampler}, handle)
        os.replace(temporary, sampler_path)

    def objective(trial):
        params = suggest_params(trial)
        for previous in study.trials:
            if (previous.state == optuna.trial.TrialState.COMPLETE
                    and previous.params == params):
                for name, value in previous.user_attrs.items():
                    trial.set_user_attr(name, value)
                trial.set_user_attr("duplicate_of", previous.number)
                return previous.values
        ev = evaluate(train, params, rep=0, master_seed=master_seed)
        _append_reviews(reviews_path, ev.pop("rows"), "train", trial.number)
        for name in ("pi_hat", "lcl95", "mean_sensitivity", "n_reviews"):
            trial.set_user_attr(name, ev[name])
        return ev["mean_workload"], ev["premature_rate"]

    try:
        study.optimize(objective, n_trials=n_trials, callbacks=[checkpoint, *callbacks])
    finally:
        checkpoint(study)
    records = [trial_record(t) for t in study.trials]
    pareto_numbers = {t.number for t in study.best_trials}
    for record in records:
        record["is_pareto"] = int(record["number"] in pareto_numbers)
    pareto_records = [r for r in records if r["is_pareto"]]
    pareto = sorted([{**r, "multiplicity": sum(_config(p) == _config(r) for p in pareto_records)}
                     for r in _unique(pareto_records)], key=lambda r: r["mean_workload"])
    _write_csv(out_dir / "trials.csv", TRIAL_COLUMNS, records)
    _write_csv(out_dir / "pareto.csv", (*TRIAL_COLUMNS, "multiplicity"), pareto)
    sel = select(records)
    evaluations = dict.fromkeys(("holdout", "train_recheck_streams", "train_recheck_data"))
    holdout_arms = []
    if sel["record"] is not None:
        number = sel["record"]["number"]
        params = {name: sel["record"][name] for name in SPACE}
        for phase, reviews, rep, data_rep in (("holdout", hold, 0, None),
                ("train_recheck_streams", train, 1, 0), ("train_recheck_data", train, 1, None)):
            if reviews:
                ev = evaluate(reviews, params, rep, master_seed, data_rep=data_rep)
                _append_reviews(reviews_path, ev.pop("rows"), phase, number)
                evaluations[phase] = ev
        rows = [row for review in hold for row in run_one(
            apply_params(review, params), 0, master_seed, arms=ARMS)]
        _append_reviews(reviews_path, rows, "holdout_arms", number)
        for arm in ARMS if hold else ():
            ev = _evaluation([r for r in rows if r["arm"] == arm])
            holdout_arms.append({"arm": arm, **{k: ev[k] for k in (
                "n_reviews", "successes", "failures", "pi_hat", "lcl95",
                "mean_workload", "mean_sensitivity")}})
    complete = [r for r in records if r["state"] == "COMPLETE"]
    duplicates = sum("duplicate_of" in r for r in complete)
    result = {"guarantee": GUARANTEE, "n_train": n_train,
              "min_train_for_guarantee": MIN_REVIEWS_FOR_GUARANTEE, "n_holdout": len(hold),
              "n_requested": n_trials, "n_new_trials": len(records) - initial_trials,
              "n_trials_total": len(records), "n_complete": len(complete),
              "n_evaluated": len(complete) - duplicates, "n_duplicates": duplicates,
              "n_unique_configs": len(_unique(complete)), "n_feasible_unique": sel["n_feasible"],
              "selection": sel, **evaluations, "holdout_arms": holdout_arms,
              "provenance": provenance, "master_seed": master_seed, "study_name": study_name}
    with (out_dir / "selected.json").open("w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
    return {**result, "pareto": pareto}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=200)
    parser.add_argument("--trials", type=int, default=200, help="new trials this call")
    parser.add_argument("--holdout", type=float, default=0.3)
    parser.add_argument("--out", default="results/optuna")
    parser.add_argument("--master-seed", type=int, default=MASTER_SEED)
    parser.add_argument("--sampler-seed", type=int, default=MASTER_SEED)
    parser.add_argument("--study-name", default="v0")
    parser.add_argument("--sampler", choices=("tpe", "grid"), default="grid",
                        help="grid: seeded shuffled enumeration without replacement (default); "
                             "tpe: multi-objective TPE, which re-proposes configurations in a "
                             "small discrete space")
    parser.add_argument("--fresh-sampler", action="store_true")
    parser.add_argument("--n-min", type=int, default=500)
    parser.add_argument("--n-max", type=int, default=50000)
    parser.add_argument("--draws", type=int, default=10000)
    args = parser.parse_args(argv)

    def progress(study, trial):
        if trial.state == optuna.trial.TrialState.COMPLETE:
            duplicate = (f" (duplicate of {trial.user_attrs['duplicate_of']})"
                         if "duplicate_of" in trial.user_attrs else "")
            print(f"trial {trial.number}: mean_workload={trial.values[0]:.6f}, "
                  f"premature_rate={trial.values[1]:.6f}, "
                  f"lcl95={trial.user_attrs['lcl95']:.6f}{duplicate}", flush=True)

    dev = build_dev_set(args.k, args.master_seed,
                        {**DEV_PRIOR, "n": (args.n_min, args.n_max)}, args.draws)
    n_train = round(args.k * (1 - args.holdout))
    if n_train < MIN_REVIEWS_FOR_GUARANTEE:
        print(f"warning: {n_train} training reviews cannot satisfy lcl95 > {GUARANTEE} "
              f"even with zero failures; at least {MIN_REVIEWS_FOR_GUARANTEE} are needed "
              f"(0.05 ** (1/n) > {GUARANTEE}). Every trial will be infeasible.", flush=True)
    result = _run_study(dev, args.trials, args.holdout, args.out, args.master_seed,
                        args.study_name, args.sampler_seed, callbacks=(progress,),
                        sampler=args.sampler, fresh_sampler=args.fresh_sampler)
    columns = ("number", *SPACE, "mean_workload", "premature_rate", "lcl95")
    print("| " + " | ".join(columns) + " |")
    print("| " + " | ".join("---" for _ in columns) + " |")
    for record in result["pareto"]:
        print("| " + " | ".join(str(record[key]) for key in columns) + " |")
    selection = result["selection"]
    if selection["record"] is None:
        print("No selected configuration: no COMPLETE trial.")
    else:
        print(f"selected adaptive configuration (feasible={selection['feasible']}, "
              f"n_feasible={selection['n_feasible']}): "
              + json.dumps(selection["record"]))
        print("train_recheck_streams: " + json.dumps(result["train_recheck_streams"]))
        print("train_recheck_data: " + json.dumps(result["train_recheck_data"]))
        print("holdout: " + json.dumps(result["holdout"]))
    counters = ("n_requested", "n_new_trials", "n_trials_total", "n_complete", "n_evaluated",
                "n_duplicates", "n_unique_configs", "n_feasible_unique")
    print("counters: " + json.dumps({key: result[key] for key in counters}))
    columns = ("arm", "n_reviews", "successes", "failures", "pi_hat", "lcl95",
               "mean_workload", "mean_sensitivity")
    print("holdout_arms:")
    print("| " + " | ".join(columns) + " |")
    print("| " + " | ".join("---" for _ in columns) + " |")
    for record in result["holdout_arms"]:
        print("| " + " | ".join(str(record[key]) for key in columns) + " |")
    print(f"Output directory: {args.out}", flush=True)


if __name__ == "__main__":
    main()

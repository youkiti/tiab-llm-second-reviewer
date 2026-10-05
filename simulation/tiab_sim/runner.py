"""Paired synthetic runs, reproducible streams, and CSV (PROTOCOL.md 14.2, 19)."""

import argparse
import csv
import subprocess
import zlib
from dataclasses import asdict, dataclass, replace
from fractions import Fraction
from pathlib import Path
from time import perf_counter

import numpy as np

from .arms import ARMS, EstimateParams, run_arm
from .calibrated_arms import CALIB_ARMS, run_calibrated_arm
from .estimate import ALL_HUMAN, HIGH, LOW, MID, category_of
from .human_arms import HUMAN_ARMS, run_human_arm
from .oracle import Oracle
from .strategies import Context, StrategyParams
from .synth import Dataset, HumanParams, make_dataset

ALL_ARMS = (*ARMS, *HUMAN_ARMS, *CALIB_ARMS)

MASTER_SEED = 20260719  # PROTOCOL.md 19

# PROTOCOL.md 14.2 ranges; log-uniform n/p, otherwise uniform: v0 placeholder prior.
DEV_PRIOR = {"n": (500, 50000), "p": (0.001, 0.30), "se": (0.80, 0.99),
             "sp": (0.80, 0.99), "auc": (0.75, 0.95)}


def git_revision() -> str:
    """Commit of this checkout for run manifests (PROTOCOL.md 19, 21)."""
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                                text=True, cwd=Path(__file__).resolve().parents[2])
        return result.stdout.strip() if result.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    n: int
    p: float
    se: float
    sp: float
    auc: float
    n_pos: int
    n_neg: int
    c1: float
    c2: float
    draws: int = 10000
    checkpoint_step: float = 0.05
    plateau_steps: int = 1
    safety_order: tuple[int, ...] = (ALL_HUMAN, LOW, MID, HIGH)
    stop_rule: str = "random"
    target_recall: str = "0.95"
    alpha: str = "0.05"
    trigger: str = "plateau"
    retest: str = "spend"
    low_procedure: str = "llm_positive"
    spot_n: int = 100
    rank_shape: str = "binormal"
    hybrid_cut: int = 19
    inc_share: float = 1.0
    se_final: float | None = None
    h_se: float = 0.87
    h_se_ta: float = 0.87
    h_sp: float = 0.80
    rho_hl: float = 0.0
    rho_hh: float = 0.0
    calib_batch: int = 500


# Historical grids and exploration sets retain their pre-v1.15 settings.
BASE = Scenario("base", 10000, 0.01, 0.95, 0.90, 0.90, 200, 200, 0.005, 0.05,
                retest="redraw", hybrid_cut=50)

COLUMNS = (
    "scenario_id", "n", "p", "se", "sp", "auc", "n_pos", "n_neg", "c1", "c2",
    "draws", "checkpoint_step", "plateau_steps", "safety_order",
    "stop_rule", "target_recall", "alpha", "trigger", "retest", "low_procedure",
    "spot_n", "rank_shape", "hybrid_cut", "inc_share", "se_final", "h_se", "h_se_ta", "h_sp",
    "rho_hl", "rho_hh", "calib_batch", "master_seed", "rep", "data_rep", "arm", "r",
    "true_cat", "est_lo", "est_med", "est_hi", "sel_cat", "sel_single",
    "sel_spanned", "audit_n", "audit_census", "tp", "fn", "sensitivity", "y", "y90",
    "r_final", "tp_final", "sensitivity_final", "y_final", "y90_final", "advanced", "unique_human",
    "workload_fraction", "procedure", "n_tests", "stopped_by_test", "exhausted",
    "calib_n", "calib_pos", "calib_threshold", "filtered_share",
    "filter_sensitivity_final", "elapsed_ms",
)


def build_grid(kind: str) -> list[Scenario]:
    """Build PROTOCOL.md 14.2 one-factor scenarios.

    BASE is a v0 placeholder for the median development-data scenario
    (14.2). Equal stratum audit sizes are a v0 placeholder audit-rule grid
    (9.2 step 4). The smaller smoke grid is a computational check only.
    """
    if kind == "smoke":
        return [replace(BASE, scenario_id=f"smoke_p{p:.2f}", n=2000, p=p,
                        n_pos=100, n_neg=100, draws=2000) for p in (0.01, 0.10, 0.30)]
    if kind == "base":
        return [BASE]
    if kind != "one_factor":
        raise ValueError(f"unknown grid: {kind}")
    scenarios = [BASE]
    factors = {
        "n": (500, 2000, 10000, 50000),
        "p": (0.001, 0.005, 0.01, 0.02, 0.05, 0.10, 0.30),
        "se": (0.80, 0.85, 0.90, 0.95, 0.99),
        "sp": (0.80, 0.90, 0.95, 0.99),
        "auc": (0.75, 0.90, 0.95),
    }
    for field, values in factors.items():
        for value in values:
            if value != getattr(BASE, field):
                label = f"{value:.2f}" if field in ("se", "sp", "auc") else str(value)
                scenarios.append(replace(BASE, scenario_id=f"{field}={label}",
                                         **{field: value}))
    for size in (100, 200, 300, 500):
        if size != BASE.n_pos:
            scenarios.append(replace(BASE, scenario_id=f"audit={size}",
                                     n_pos=size, n_neg=size))
    for c1 in (0.002, 0.005, 0.01):
        for c2 in (0.02, 0.05, 0.10):
            if (c1, c2) != (BASE.c1, BASE.c2):
                scenarios.append(replace(BASE, scenario_id=f"c={c1!r}-{c2!r}",
                                         c1=c1, c2=c2))
    return scenarios


def dataset_for(scenario: Scenario, rep: int, master_seed: int = MASTER_SEED,
                data_rep: int | None = None) -> Dataset:
    """Construct the dataset for a reproducible replication.

    rep replicates the whole run (dataset and algorithm streams, PROTOCOL.md 14.1).
    data_rep pins the dataset to another replication so algorithm streams alone
    are re-drawn (used by the optimizer's re-check, PROTOCOL.md 10.3).
    """
    scenario_seed = zlib.crc32(scenario.scenario_id.encode("utf-8"))
    ss = np.random.SeedSequence(master_seed, spawn_key=(
        scenario_seed, rep if data_rep is None else data_rep))
    children = ss.spawn(1 + len(ARMS))
    return make_dataset(scenario.n, scenario.p, scenario.se, scenario.sp,
                        scenario.auc, np.random.default_rng(children[0]), scenario.rank_shape,
                        scenario.inc_share, scenario.se_final,
                        HumanParams(scenario.h_se, scenario.h_se_ta, scenario.h_sp,
                                    scenario.rho_hl, scenario.rho_hh))


def replay_dataset_rng(scenario_id, rep, master_seed):
    """Use the dataset stream for replay ranking ties (PROTOCOL.md 19)."""
    scenario_seed = zlib.crc32(scenario_id.encode("utf-8"))
    ss = np.random.SeedSequence(master_seed, spawn_key=(scenario_seed, rep))
    children = ss.spawn(1 + len(ARMS))
    return np.random.default_rng(children[0])


def run_one(scenario: Scenario, rep: int,
            master_seed: int = MASTER_SEED, arms: tuple[str, ...] = ARMS,
            *, data_rep: int | None = None, dataset: Dataset | None = None,
            checked_callback=None) -> list[dict]:
    """Share one dataset across arms (15.5), with fixed arm streams (19).

    This orchestration entry point constructs explicit local generators;
    all stochastic procedures receive their generator as rng.
    Seeds depend only on master_seed, scenario_id, and rep, so scenario
    ordering and --scenario filtering do not change any run (19).
    checked_callback receives (arm, revealed positions) after event-log arms
    finish. Human-error and calibrated arms bypass LabelView and are omitted.
    """
    return list(_iter_run(scenario, rep, master_seed, arms, data_rep=data_rep, dataset=dataset,
                          checked_callback=checked_callback))


def _iter_run(scenario: Scenario, rep: int,
              master_seed: int, arms: tuple[str, ...], *, data_rep: int | None = None,
              dataset: Dataset | None = None, checked_callback=None):
    """Yield completed arms while holding one shared dataset (15.5, 19)."""
    if any(arm not in ALL_ARMS for arm in arms):
        raise ValueError("unknown arm")
    if dataset is not None and data_rep is not None:
        raise ValueError("dataset and data_rep cannot be used together")
    scenario_seed = zlib.crc32(scenario.scenario_id.encode("utf-8"))
    ss = np.random.SeedSequence(master_seed, spawn_key=(scenario_seed, rep))
    children = ss.spawn(1 + len(ARMS))
    ds = dataset_for(scenario, rep, master_seed, data_rep) if dataset is None else dataset
    oracle = Oracle(ds.labels, ds.final)
    ctx = Context(ds.n, ds.llm_positive, ds.score, ds.forced, ds.filter_score)
    true_cat = category_of(ds.r / ds.n, scenario.c1, scenario.c2)
    est = EstimateParams(scenario.n_pos, scenario.n_neg, scenario.c1,
                         scenario.c2, scenario.draws, safety_order=scenario.safety_order)
    strat = StrategyParams(checkpoint_step=scenario.checkpoint_step,
                           plateau_steps=scenario.plateau_steps,
                           alpha=Fraction(scenario.alpha),
                           target_recall=Fraction(scenario.target_recall),
                           stop_rule=scenario.stop_rule, trigger=scenario.trigger,
                           retest=scenario.retest, low_procedure=scenario.low_procedure,
                           spot_n=scenario.spot_n, hybrid_cut=scenario.hybrid_cut,
                           sample_batch=scenario.calib_batch)
    calib_seed = np.random.SeedSequence(master_seed, spawn_key=(
        scenario_seed, rep, zlib.crc32(b"calibrated_filter")))
    for arm in arms:
        start = perf_counter()
        if arm in (*HUMAN_ARMS, *CALIB_ARMS):
            ev = (run_human_arm(arm, ds) if arm in HUMAN_ARMS else
                  run_calibrated_arm(arm, ds, np.random.default_rng(calib_seed),
                                     scenario.calib_batch))
            values = dict(asdict(scenario), master_seed=master_seed, rep=rep, arm=arm,
                          data_rep=rep if data_rep is None else data_rep, **ev,
                          true_cat=true_cat, est_lo="", est_med="", est_hi="",
                          sel_cat="", sel_single="", sel_spanned="", audit_n=0,
                          audit_census=0, n_tests=0, stopped_by_test=0, exhausted=1,
                          y=int(ev["sensitivity"] >= 0.95), y90=int(ev["sensitivity"] >= 0.90),
                          elapsed_ms=round((perf_counter() - start) * 1000, 1))
        else:
            rng = np.random.default_rng(children[1 + ARMS.index(arm)])
            view = oracle.view()
            result = run_arm(arm, ctx, view, est, strat, rng, true_cat)
            elapsed_ms = round((perf_counter() - start) * 1000, 1)
            ev = oracle.evaluate(view)
            # Evaluation cutoffs (y: PROTOCOL.md 12.1; y90: reference comparison)
            # are fixed independently of the stopping rule's target_recall.
            values = dict(asdict(scenario), master_seed=master_seed, rep=rep, arm=arm,
                          data_rep=rep if data_rep is None else data_rep,
                          **ev, true_cat=true_cat, est_lo=result.est_lo,
                          est_med=result.est_med, est_hi=result.est_hi,
                          sel_cat=result.sel_category, sel_single=result.sel_single,
                          sel_spanned="|".join(map(str, result.sel_spanned or ())),
                          audit_n=result.audit_n, y=int(ev["sensitivity"] >= 0.95),
                          audit_census=result.audit_census, y90=int(ev["sensitivity"] >= 0.90),
                          procedure=result.strategy.name, n_tests=result.strategy.n_tests,
                          stopped_by_test=result.strategy.stopped_by_test,
                          exhausted=result.strategy.exhausted, elapsed_ms=elapsed_ms)
            if arm == "sample_threshold_fixed":
                values.update(calib_n=result.strategy.calib_n,
                              calib_pos=result.strategy.calib_pos,
                              calib_threshold=result.strategy.calib_threshold,
                              filtered_share=(ds.n - view.n_revealed) / ds.n)
            if checked_callback is not None:
                checked_callback(arm, np.flatnonzero(view.revealed_mask))
        for key in ("calib_n", "calib_pos", "calib_threshold", "filtered_share",
                    "filter_sensitivity_final"):
            values.setdefault(key, "")
        values["y_final"] = int(ev["sensitivity_final"] >= 0.95)
        values["y90_final"] = int(ev["sensitivity_final"] >= 0.90)
        if ds.r == 0:
            values.update(sensitivity="", y="", y90="")
        if ds.r_final == 0:
            values.update(sensitivity_final="", y_final="", y90_final="",
                          filter_sensitivity_final="")
        values["safety_order"] = "|".join(map(str, scenario.safety_order))
        values["n"] = ds.n
        yield {key: ("" if values[key] is None else
                     int(values[key]) if isinstance(values[key], bool) else values[key])
               for key in COLUMNS}


def run_grid(scenarios, reps: int, out_path, master_seed=MASTER_SEED, arms=ARMS,
             progress=None) -> int:
    """Append and flush each row; resume by scenario/rep/arm triple.

    Seeds depend only on master_seed, scenario_id, and rep: scenario order
    and --scenario filtering do not change any run (PROTOCOL.md 15.5, 19).
    Existing triples are authoritative: callers must keep the scenario
    definitions behind each id and master seed unchanged when resuming (19).
    CSVs predating the safety_order column are rejected by the resume header check.
    """
    if reps < 0 or len(set(arms)) != len(arms) or any(arm not in ALL_ARMS for arm in arms):
        raise ValueError("reps must be nonnegative and arms must be a unique subset")
    path = Path(out_path)
    seen = set()
    has_header = path.exists() and path.stat().st_size > 0
    if has_header:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != list(COLUMNS):
                raise ValueError("existing CSV header does not match run columns")
            seen = {(row["scenario_id"], int(row["rep"]), row["arm"]) for row in reader}
    path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        if not has_header:
            writer.writeheader()
            handle.flush()
        for scenario in scenarios:
            for rep in range(reps):
                missing = tuple(arm for arm in arms
                                if (scenario.scenario_id, rep, arm) not in seen)
                if missing:
                    for row in _iter_run(scenario, rep, master_seed, missing):
                        writer.writerow(row)
                        handle.flush()
                        seen.add((scenario.scenario_id, rep, row["arm"]))
                        written += 1
                if progress is not None:
                    progress(scenario.scenario_id, rep)
    return written


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid", choices=("smoke", "base", "one_factor"), default="smoke")
    parser.add_argument("--reps", type=int, default=20)
    parser.add_argument("--out", default="results/runs.csv")
    parser.add_argument("--master-seed", type=int, default=MASTER_SEED)
    parser.add_argument("--arms", default=",".join(ARMS))
    parser.add_argument("--scenario")
    args = parser.parse_args(argv)
    arms = tuple(arm.strip() for arm in args.arms.split(","))
    if args.reps < 1 or len(set(arms)) != len(arms) or any(arm not in ALL_ARMS for arm in arms):
        parser.error("reps must be >= 1 and arms must be a unique comma-separated subset")
    scenarios = build_grid(args.grid)
    if args.scenario:
        scenarios = [s for s in scenarios if args.scenario in s.scenario_id]
    start = perf_counter()

    def progress(scenario_id, rep):
        if rep == args.reps - 1:
            # Count appended rows for reporting without changing the callback API.
            with Path(args.out).open(newline="", encoding="utf-8") as handle:
                total = sum(1 for _ in csv.DictReader(handle))
            print(f"{scenario_id}: {rep + 1} reps done, {total - initial} rows written so far, "
                  f"{perf_counter() - start:.2f}s elapsed", flush=True)

    initial = 0
    if Path(args.out).exists():
        with Path(args.out).open(newline="", encoding="utf-8") as handle:
            initial = sum(1 for _ in csv.DictReader(handle))
    written = run_grid(scenarios, args.reps, args.out, args.master_seed, arms, progress)
    if written == 0:
        print("Zero rows written: all requested runs already present or no scenarios matched.")
    print(f"Wrote {written} rows to {args.out} in {perf_counter() - start:.2f}s", flush=True)


if __name__ == "__main__":
    main()

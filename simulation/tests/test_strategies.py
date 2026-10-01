"""Screening and event-access checks (PROTOCOL.md 10.2, 14.1)."""

import inspect
import zlib
from dataclasses import replace

import numpy as np
import pytest

from tiab_sim import arms, strategies
from tiab_sim.oracle import Oracle
from tiab_sim.runner import ARMS, MASTER_SEED, build_grid, dataset_for
from tiab_sim.stopping import window_test
from tiab_sim.strategies import (
    Context, StrategyParams, run_all_human, run_by_category, run_low, run_prioritized,
)
from tiab_sim.synth import make_dataset


def setup(n=5000, p=0.1, se=0.95, auc=0.95):
    ds = make_dataset(n, p, se, 0.9, auc, np.random.default_rng(20260719))
    oracle = Oracle(ds.labels)
    return ds, Context(ds.n, ds.llm_positive, ds.score), oracle


def test_all_human():
    _, ctx, oracle = setup(n=500)
    view = oracle.view()
    result = run_all_human(ctx, view, np.random.default_rng(7))
    ev = oracle.evaluate(view)
    assert ev["sensitivity"] == ev["workload_fraction"] == 1.0
    assert result.exhausted and result.n_tests == 0


def test_low_perfect_llm():
    ds, ctx, oracle = setup(p=0.02, se=1.0)
    view = oracle.view()
    result = run_low(ctx, view, StrategyParams(), np.random.default_rng(7))
    ev = oracle.evaluate(view)
    assert ev["sensitivity"] == 1.0
    assert result.n_tests >= 1
    tests = [ids for tag, ids in view.events if tag == "stop_test"]
    positive = [ids for tag, ids in view.events if tag == "llm_positive"]
    ids = np.concatenate(positive + tests)
    assert ev["unique_human"] == int(ds.llm_positive.sum()) + sum(map(len, tests))
    assert ev["unique_human"] == len(np.unique(ids)) == int(view.revealed_mask.sum())
    assert ev["workload_fraction"] < 1.0


@pytest.mark.parametrize("auc", [0.95, 0.5])
def test_priority(auc):
    _, ctx, oracle = setup(auc=auc)
    view = oracle.view()
    result = run_prioritized(ctx, view, StrategyParams(), np.random.default_rng(7))
    ev = oracle.evaluate(view)
    assert result.stopped_by_test or result.exhausted
    assert ev["unique_human"] == view.n_revealed
    if auc == 0.95:
        assert ev["sensitivity"] >= 0.95
        assert result.stopped_by_test
        assert ev["workload_fraction"] < 1.0


def test_deterministic_priority():
    _, ctx, oracle = setup()
    views = [oracle.view(), oracle.view()]
    for view in views:
        run_prioritized(ctx, view, StrategyParams(), np.random.default_rng(7))
    np.testing.assert_array_equal(views[0].revealed_mask, views[1].revealed_mask)


def test_invalid_category():
    _, ctx, oracle = setup(n=500)
    with pytest.raises(ValueError):
        run_by_category(ctx, oracle.view(), 9, StrategyParams(), np.random.default_rng(7))


@pytest.mark.parametrize("module", [strategies, arms])
def test_event_log_guard(module):
    source = inspect.getsource(module)
    for forbidden in ("labels", "Oracle", "evaluate("):
        assert forbidden not in source


def test_priority_skips_audit_and_test_records():
    _, ctx, oracle = setup(auc=0.5)
    view = oracle.view()
    view.reveal(np.arange(100), tag="audit")
    run_prioritized(ctx, view, StrategyParams(), np.random.default_rng(7))
    ids = np.concatenate([ids for _, ids in view.events])
    assert len(ids) == len(np.unique(ids)) == view.n_revealed


def test_window_trigger_replays_checkpoints():
    scenario = build_grid("smoke")[2]
    ds = dataset_for(scenario, 0)
    ctx = Context(ds.n, ds.llm_positive, ds.score)
    view = Oracle(ds.labels).view()
    children = np.random.SeedSequence(MASTER_SEED, spawn_key=(
        zlib.crc32(scenario.scenario_id.encode("utf-8")), 0)).spawn(1 + len(ARMS))
    params = StrategyParams(stop_rule="random", trigger="window")
    result = run_prioritized(ctx, view, params,
                             np.random.default_rng(children[1 + ARMS.index("priority_fixed")]))
    replay = Oracle(ds.labels).view()
    batches, signals = [], []
    tests = 0
    for tag, ids in view.events:
        if tag == "priority":
            before = replay.positives_found
            remaining = ds.n - replay.n_revealed
            replay.reveal(ids, tag=tag)
            batches.append((remaining, len(ids), replay.positives_found - before))
            signals.append(window_test(batches, replay.positives_found,
                                       params.alpha, params.target_recall))
        else:
            assert tag == "stop_test" and batches and signals[-1]
            tests += 1
            replay.reveal(ids, tag=tag)
    assert tests == result.n_tests >= 1
    assert False in signals


def test_ranked_window_trigger_matches_every():
    ds = dataset_for(build_grid("smoke")[2], 0)
    ctx = Context(ds.n, ds.llm_positive, ds.score)
    outputs = []
    for trigger in ("every", "window"):
        view = Oracle(ds.labels).view()
        result = run_prioritized(ctx, view, StrategyParams(stop_rule="ranked_window", trigger=trigger),
                                 np.random.default_rng(7))
        outputs.append((result, [(tag, ids.tolist()) for tag, ids in view.events]))
    assert outputs[0] == outputs[1]


@pytest.mark.parametrize("changes,match", [
    ({"trigger": "windows"}, "trigger"),
    ({"trigger": "window", "checkpoint_step": 0}, "checkpoint_step"),
    ({"trigger": "window", "plateau_steps": 0}, "plateau_steps"),
    ({"trigger": "window", "retest": "bad"}, "retest"),
    ({"trigger": "window", "stop_rule": "bad"}, "stop_rule"),
])
def test_window_invalid_params(changes, match):
    _, ctx, oracle = setup(n=100)
    with pytest.raises(ValueError, match=match):
        run_prioritized(ctx, oracle.view(), replace(StrategyParams(), **changes),
                        np.random.default_rng(7))

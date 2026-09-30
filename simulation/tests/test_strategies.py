"""Screening and event-access checks (PROTOCOL.md 10.2, 14.1)."""

import inspect

import numpy as np
import pytest

from tiab_sim import arms, strategies
from tiab_sim.oracle import Oracle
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

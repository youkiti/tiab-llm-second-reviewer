"""Arm composition checks (PROTOCOL.md 11)."""

import numpy as np
import pytest

from tiab_sim.arms import ARMS, ArmResult, EstimateParams, run_arm
from tiab_sim.estimate import category_of
from tiab_sim.oracle import Oracle
from tiab_sim.strategies import Context, StrategyParams
from tiab_sim.synth import make_dataset


@pytest.mark.parametrize("arm", ARMS)
def test_arm(arm):
    ds = make_dataset(1000, 0.05, 0.9, 0.9, 0.9, np.random.default_rng(7))
    view = Oracle(ds.labels).view()
    est = EstimateParams(n_pos=50, n_neg=50, draws=2000)
    true_cat = category_of(ds.r / ds.n, est.c1, est.c2)
    result = run_arm(arm, Context(ds.n, ds.llm_positive, ds.score), view,
                     est, StrategyParams(), np.random.default_rng(8), true_cat)
    assert isinstance(result, ArmResult) and result.arm == arm
    if arm.startswith("adaptive"):
        assert result.sel_category in (0, 1, 2, 3)
        if arm == "adaptive_oracle":
            assert result.est_lo is result.est_med is result.est_hi is None
            assert result.sel_category == true_cat and result.audit_n == 0
        else:
            assert result.est_lo <= result.est_med <= result.est_hi
            assert view.events[0][0] == "audit"
    else:
        assert result.sel_category is None
        assert result.est_lo is result.est_med is result.est_hi is None
    if arm == "adaptive_srs":
        n_llm_positive = int(ds.llm_positive.sum())
        assert n_llm_positive > est.n_pos
        assert ds.n - n_llm_positive > est.n_neg
        assert result.audit_n == est.n_pos + est.n_neg


def test_adaptive_audit_totals_match_with_census_cap():
    ds = make_dataset(500, 0.01, 0.95, 0.90, 0.90, np.random.default_rng(3))
    n_llm_positive = int(ds.llm_positive.sum())
    n_llm_negative = ds.n - n_llm_positive
    assert n_llm_positive < 200
    est = EstimateParams(n_pos=200, n_neg=200, draws=2000)
    ctx = Context(ds.n, ds.llm_positive, ds.score)
    oracle = Oracle(ds.labels)
    expected = min(200, n_llm_positive) + min(200, n_llm_negative)
    for arm in ("adaptive_stratified", "adaptive_srs"):
        result = run_arm(arm, ctx, oracle.view(), est, StrategyParams(),
                         np.random.default_rng(8))
        assert result.audit_n == expected


@pytest.mark.parametrize("arm", ["adaptive_oracle", "unknown"])
def test_invalid_arm(arm):
    ctx = Context(10, np.zeros(10, dtype=bool), np.zeros(10))
    with pytest.raises(ValueError):
        run_arm(arm, ctx, Oracle(np.zeros(10, dtype=bool)).view(),
                EstimateParams(), StrategyParams(), np.random.default_rng(7))


def test_audit_size_strategy_streams():
    ds = make_dataset(2000, 0.05, 0.9, 0.9, 0.9, np.random.default_rng(7))
    ctx = Context(ds.n, ds.llm_positive, ds.score)

    def run(size):
        view = Oracle(ds.labels).view()
        result = run_arm("adaptive_stratified", ctx, view,
                         EstimateParams(n_pos=size, n_neg=50, draws=2000),
                         StrategyParams(), np.random.default_rng(8))
        return result, [(tag, ids.tolist()) for tag, ids in view.events]

    small, large = run(50), run(100)
    assert small == run(50)
    assert large == run(100)
    assert any(tag == "stop_test" for tag, ids in small[1])
    assert any(tag == "stop_test" for tag, ids in large[1])
    # Different unchecked candidate sets need not yield identical sampled ids.
    def first_test(events):
        checked = set()
        for tag, ids in events:
            if tag == "stop_test":
                return checked, ids
            checked.update(ids)
    small_checked, small_ids = first_test(small[1])
    large_checked, large_ids = first_test(large[1])
    assert small_checked != large_checked
    common_checked = small_checked | large_checked
    assert [i for i in small_ids if i not in common_checked] != [
        i for i in large_ids if i not in common_checked]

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
        assert result.audit_n == est.n_pos + est.n_neg


@pytest.mark.parametrize("arm", ["adaptive_oracle", "unknown"])
def test_invalid_arm(arm):
    ctx = Context(10, np.zeros(10, dtype=bool), np.zeros(10))
    with pytest.raises(ValueError):
        run_arm(arm, ctx, Oracle(np.zeros(10, dtype=bool)).view(),
                EstimateParams(), StrategyParams(), np.random.default_rng(7))

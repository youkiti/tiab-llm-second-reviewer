"""LLM diagnostic benchmark without a safety layer."""

from dataclasses import replace

import numpy as np
import pytest

from tiab_sim import runner
from tiab_sim.arms import EstimateParams, run_arm
from tiab_sim.oracle import Oracle
from tiab_sim.strategies import Context, StrategyParams, run_llm_only


@pytest.mark.parametrize("scenario", runner.build_grid("smoke"))
@pytest.mark.parametrize("se", [0.8, 1.0])
def test_llm_only_arm(scenario, se):
    scenario = replace(scenario, se=se, spot_n=0)
    ds = runner.dataset_for(scenario, 0)
    view = Oracle(ds.labels).view()
    result = run_arm("llm_only_fixed", Context(ds.n, ds.llm_positive, ds.score),
                     view, EstimateParams(), StrategyParams(),
                     np.random.default_rng(runner.MASTER_SEED))
    assert len(view.events) == 1 and view.events[0][0] == "llm_positive"
    assert np.array_equal(view.events[0][1], np.flatnonzero(ds.llm_positive))
    assert np.array_equal(view.revealed_mask, ds.llm_positive)
    assert result.audit_n == result.audit_census == 0
    assert result.sel_category is None and result.est_med is None
    only, spot = runner.run_one(scenario, 0, arms=("llm_only_fixed", "llm_spot_fixed"))
    assert only["tp"] == int((ds.labels & ds.llm_positive).sum())
    assert only["n_tests"] == only["stopped_by_test"] == 0
    assert only["procedure"] == "llm_only"
    if se == 1.0:
        assert only["sensitivity"] == 1
    excluded = {"arm", "procedure", "n_tests", "stopped_by_test", "elapsed_ms"}
    assert {k: v for k, v in only.items() if k not in excluded} == {
        k: v for k, v in spot.items() if k not in excluded}


@pytest.mark.parametrize("positive", [[False] * 4, [True] * 4, [True, False, True, False]])
def test_llm_only_unchecked_and_unused_rng(positive):
    ctx = Context(4, np.array(positive), np.zeros(4))
    view = Oracle(np.array([True, False, True, False])).view()
    view.reveal([0], tag="initial")
    result = run_llm_only(ctx, view, StrategyParams(), None)
    assert view.events[-1][0] == "llm_positive"
    assert view.events[-1][1].tolist() == [i for i in range(1, 4) if positive[i]]
    assert result.exhausted == (view.n_revealed == 4)

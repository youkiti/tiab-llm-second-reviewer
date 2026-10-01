"""Selectable stopping rules and paired default regression checks."""

import csv
from dataclasses import replace
from fractions import Fraction

import numpy as np
import pytest
from scipy.stats import hypergeom, rankdata

from tiab_sim.arms import ARMS
from tiab_sim.estimate import LOW
from tiab_sim.oracle import Oracle
from tiab_sim.runner import COLUMNS, build_grid, dataset_for, run_grid, run_one
from tiab_sim.stopping import (
    ALPHA, TARGET_RECALL, cumulative_test, k0, k_target, m_min, p_at_most,
    p_zero, window_test,
)
from tiab_sim.strategies import (
    Context, StrategyParams, run_by_category, run_llm_spot, run_low,
    run_low_then_prioritized, run_prioritized,
)
from tiab_sim.synth import make_dataset


GOLDEN = (
    ((20, 20, 2000, 0, 0, 1), (20, 20, 1606, 1, 1, 0),
     (20, 20, 2000, 1, 0, 1), (20, 19, 1665, 1, 1, 0),
     (20, 20, 1646, 1, 1, 0), (20, 20, 2000, 1, 0, 1),
     (20, 20, 1629, 1, 1, 0), (20, 20, 339, 0, 0, 0)),
    ((200, 200, 2000, 0, 0, 1), (200, 199, 1459, 4, 1, 0),
     (200, 198, 1390, 1, 1, 0), (200, 199, 1542, 1, 1, 0),
     (200, 200, 1727, 2, 1, 0), (200, 198, 1390, 1, 1, 0),
     (200, 200, 1160, 1, 1, 0), (200, 194, 855, 1, 1, 0)),
    ((600, 600, 2000, 0, 0, 1), (600, 597, 1616, 13, 1, 0),
     (600, 600, 2000, 0, 0, 1), (600, 600, 2000, 0, 0, 1),
     (600, 600, 2000, 0, 0, 1), (600, 600, 2000, 0, 0, 1),
     (600, 597, 1628, 1, 1, 0), (600, 590, 1485, 9, 1, 0)),
)


@pytest.mark.parametrize("scenario,expected", zip(build_grid("smoke"), GOLDEN))
def test_default_golden(scenario, expected):
    rows = run_one(scenario, 0)
    assert tuple(row["arm"] for row in rows[:8]) == (
        "all_human", "low_fixed", "priority_fixed", "adaptive_stratified",
        "adaptive_srs", "adaptive_oracle", "low_priority_fixed", "llm_spot_fixed")
    keys = ("r", "tp", "unique_human", "n_tests", "stopped_by_test", "exhausted")
    assert tuple(tuple(row[k] for k in keys) for row in rows[:8]) == expected
    hybrid = {
        "smoke_p0.01": (20, 20, 339, 0, 0, 0, "hybrid_spot_stop"),
        "smoke_p0.10": (200, 200, 1236, 1, 1, 0, "hybrid_cut_test"),
        "smoke_p0.30": (600, 594, 1263, 1, 1, 0, "hybrid_cut_test"),
    }
    assert rows[8]["arm"] == "hybrid_fixed"
    assert tuple(rows[8][k] for k in (*keys, "procedure")) == hybrid[scenario.scenario_id]


@pytest.mark.parametrize("target", [TARGET_RECALL, Fraction(9, 10)])
def test_k_target_identity(target):
    for r in range(1001):
        assert k_target(r, r, target) == k0(r, target)


def test_lower_tail():
    for u, k in [(20, 1), (20, 7), (100, 30)]:
        for m in range(u + 1):
            assert p_at_most(u, k, m, 0) == float(p_zero(u, k, m))
            for x in (1, 3, 7):
                assert p_at_most(u, k, m, x) == hypergeom.cdf(x, u, k, m)
    assert p_at_most(5, 6, 2, 1) == 0


def test_windows():
    # K=1: zero hits in 19 of 20 has probability 1/20.
    assert window_test([(20, 19, 0)], 0, ALPHA, TARGET_RECALL)
    assert not window_test([(20, 18, 0)], 0, ALPHA, TARGET_RECALL)
    # Full window: K=2, P(X<=1)=2/21>0.05.
    # Last window: K=1, P(X=0)=1/20.
    batches = [(21, 1, 1), (20, 19, 0)]
    assert not window_test([(21, 20, 1)], 1, ALPHA, TARGET_RECALL)
    assert window_test(batches, 1, ALPHA, TARGET_RECALL)
    assert not window_test([], 0, ALPHA, TARGET_RECALL)


@pytest.mark.parametrize("positive", [False, True])
def test_cumulative_extensions(positive):
    known, u = 100, 1000
    truth = np.r_[np.ones(known, dtype=bool), np.full(u, positive, dtype=bool)]
    view = Oracle(truth).view()
    view.reveal(np.arange(known), tag="initial")
    passed, looks = cumulative_test(view, np.arange(known, known + u),
                                    np.random.default_rng(7), ALPHA, TARGET_RECALL)
    events = [ids for tag, ids in view.events if tag == "stop_test"]
    ids = np.concatenate(events)
    initial = m_min(u, k0(known), ALPHA)
    assert len(ids) == len(np.unique(ids)) <= u
    assert looks == len(events) >= 1
    assert passed or view.n_revealed == view.n
    if positive:
        assert len(ids) > initial
    else:
        assert passed and looks == 1 and len(ids) == initial


def test_cumulative_empty_and_invalid_candidates():
    view = Oracle(np.zeros(10, dtype=bool)).view()
    rng = np.random.default_rng(1)
    assert cumulative_test(view, [], rng, ALPHA, TARGET_RECALL) == (True, 1)
    with pytest.raises(ValueError, match="unique"):
        cumulative_test(view, [0, 0], rng, ALPHA, TARGET_RECALL)
    view.reveal([0])
    with pytest.raises(ValueError, match="unchecked"):
        cumulative_test(view, [0], rng, ALPHA, TARGET_RECALL)


@pytest.mark.parametrize("trigger", ["every", "plateau_or_cheap"])
def test_trigger_smoke(trigger):
    scenario = replace(build_grid("smoke")[2], trigger=trigger)
    assert run_one(scenario, 0, arms=("priority_fixed",))[0]["n_tests"] >= 1


@pytest.mark.parametrize("trigger", ["plateau", "every", "plateau_or_cheap"])
def test_ranked_events(trigger):
    ds = dataset_for(build_grid("smoke")[1], 0)
    ctx = Context(ds.n, ds.llm_positive, ds.score)
    view = Oracle(ds.labels).view()
    result = run_prioritized(ctx, view, StrategyParams(stop_rule="ranked_window",
                             trigger=trigger), np.random.default_rng(7))
    assert result.n_tests > 0
    assert all(tag == "priority" for tag, _ in view.events)
    assert result.stopped_by_test or result.exhausted


@pytest.mark.parametrize("retest", ["redraw", "cumulative"])
def test_spot_perfect_llm(retest):
    ds = make_dataset(1000, 0.1, 1.0, 0.9, 0.9, np.random.default_rng(7))
    view = Oracle(ds.labels).view()
    result = run_llm_spot(Context(ds.n, ds.llm_positive, ds.score), view,
                          StrategyParams(spot_n=37, retest=retest), np.random.default_rng(8))
    assert result.name == "llm_spot" and not result.stopped_by_test
    assert result.n_tests == 0 and view.n_revealed == ds.llm_positive.sum() + 37


@pytest.mark.parametrize("retest,tests,passed", [("redraw", 0, False), ("cumulative", 1, True)])
def test_spot_census_false_negative(retest, tests, passed):
    ctx = Context(10, np.zeros(10, dtype=bool), np.zeros(10))
    view = Oracle(np.ones(10, dtype=bool)).view()
    result = run_llm_spot(ctx, view, StrategyParams(spot_n=10, retest=retest),
                          np.random.default_rng(7))
    assert result.exhausted and result.n_tests == tests
    assert result.stopped_by_test is passed


@pytest.mark.parametrize("procedure", [run_low, run_prioritized])
def test_cumulative_procedure(procedure):
    ds = dataset_for(build_grid("smoke")[1], 0)
    view = Oracle(ds.labels).view()
    result = procedure(Context(ds.n, ds.llm_positive, ds.score), view,
                       StrategyParams(retest="cumulative", trigger="every"),
                       np.random.default_rng(7))
    tags = [tag for tag, _ in view.events]
    first = tags.index("stop_test")
    assert set(tags[first:]) == {"stop_test"}
    assert result.n_tests == tags.count("stop_test")
    assert result.stopped_by_test or result.exhausted


def test_low_dispatch():
    ds = dataset_for(build_grid("smoke")[1], 0)
    ctx = Context(ds.n, ds.llm_positive, ds.score)
    params = StrategyParams(stop_rule="ranked_window", trigger="every",
                            low_procedure="llm_positive_then_priority")
    outputs = []
    for procedure in (run_low, run_low_then_prioritized,
                      lambda c, v, p, r: run_by_category(c, v, LOW, p, r)):
        view = Oracle(ds.labels).view()
        result = procedure(ctx, view, params, np.random.default_rng(7))
        outputs.append((result, [(tag, ids.tolist()) for tag, ids in view.events]))
    assert outputs[0] == outputs[1] == outputs[2]
    assert outputs[0][0].name == "low_then_prioritized"


@pytest.mark.parametrize("field,value,procedure", [
    ("stop_rule", "bad", run_low), ("retest", "bad", run_low),
    ("trigger", "bad", run_prioritized), ("spot_n", -1, run_llm_spot),
    ("spot_n", 1.5, run_llm_spot),
    ("low_procedure", "bad", lambda c, v, p, r: run_by_category(c, v, LOW, p, r)),
])
def test_invalid_params(field, value, procedure):
    ctx = Context(10, np.zeros(10, dtype=bool), np.zeros(10))
    with pytest.raises(ValueError, match=field):
        procedure(ctx, Oracle(np.zeros(10, dtype=bool)).view(),
                  replace(StrategyParams(), **{field: value}), np.random.default_rng(7))


@pytest.mark.parametrize("auc", [0.5, 0.75, 0.9, 0.995])
def test_front_loaded_auc(auc):
    ds = make_dataset(100000, 0.3, 0.95, 0.9, auc, np.random.default_rng(7),
                      rank_shape="front_loaded")
    ranks = rankdata(ds.score)
    empirical = (ranks[ds.labels].sum() - ds.r * (ds.r + 1) / 2) / (ds.r * (ds.n - ds.r))
    assert abs(empirical - auc) < 0.02


def test_binormal_identical():
    rng1, rng2 = np.random.default_rng(7), np.random.default_rng(7)
    a = make_dataset(2000, 0.1, 0.95, 0.9, 0.9, rng1)
    b = make_dataset(2000, 0.1, 0.95, 0.9, 0.9, rng2, rank_shape="binormal")
    for field in ("labels", "llm_positive", "score"):
        np.testing.assert_array_equal(getattr(a, field), getattr(b, field))
    assert rng1.random() == rng2.random()
    with pytest.raises(ValueError, match="rank_shape"):
        make_dataset(10, 0.1, 0.95, 0.9, 0.9, rng1, rank_shape="bad")


def test_new_columns_and_arms(tmp_path):
    scenario = replace(build_grid("smoke")[0], stop_rule="ranked_window",
                       trigger="every", retest="cumulative", target_recall="0.90",
                       alpha="0.10", low_procedure="llm_positive_then_priority",
                       spot_n=17, rank_shape="front_loaded", n_pos=2000, n_neg=2000)
    rows = run_one(scenario, 0)
    assert tuple(row["arm"] for row in rows) == ARMS
    for row in rows:
        assert tuple(row) == COLUMNS
        for field in ("stop_rule", "target_recall", "alpha", "trigger", "retest",
                      "low_procedure", "spot_n", "rank_shape"):
            assert row[field] == getattr(scenario, field)
        assert row["y"] == int(row["sensitivity"] >= 0.95)
        assert row["y90"] == int(row["sensitivity"] >= 0.90)
        assert row["audit_census"] == {"adaptive_stratified": 2, "adaptive_srs": 1}.get(row["arm"], 0)
    path = tmp_path / "variants.csv"
    assert run_grid([scenario], 1, path) == len(ARMS)
    with path.open(encoding="utf-8", newline="") as handle:
        saved = list(csv.DictReader(handle))
    assert [{k: str(v) for k, v in row.items() if k != "elapsed_ms"} for row in rows] == [
        {k: v for k, v in row.items() if k != "elapsed_ms"} for row in saved]

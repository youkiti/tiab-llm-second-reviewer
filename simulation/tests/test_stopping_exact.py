"""Reference stopping rules (experiment_plan_read_depth.md 5, 6, appendix B)."""

import gzip
import json
from fractions import Fraction
from time import perf_counter

import numpy as np
import pytest
from scipy.special import gammaln
from scipy.stats import betabinom, hypergeom

from tiab_sim import compare, questions as q, strategies as s
from tiab_sim.oracle import Oracle
from tiab_sim.stopping import (
    ALPHA, TARGET_RECALL, _confseq_upper, confseq_test, k0, k_upper, m_min,
    p_zero, stopping_test, stopping_test_exact,
)


def rng(child=0):
    return np.random.default_rng(np.random.SeedSequence(20260719, spawn_key=(child,)))


def test_worked_example():
    alpha = Fraction(1, 40)
    m = m_min(10000, k0(37), alpha)
    assert m == 8419
    assert k_upper(10000, m, 1, alpha) == 3
    assert hypergeom.cdf(1, 10000, 4, m) == pytest.approx(.013914, abs=1e-6)
    assert hypergeom.cdf(1, 10000, 3, m) == pytest.approx(.067056, abs=1e-6)
    assert k_upper(10000, m, 2, alpha) == 5
    sample = rng().choice(np.arange(37, 10037), m, replace=False)
    for x, passed in ((1, True), (2, False)):
        values = np.zeros(10037, dtype=bool)
        values[:37] = True
        values[sample[:x]] = True
        view = Oracle(values).view()
        view.reveal(np.arange(37))
        result = stopping_test_exact(view, np.arange(37, 10037), 37, rng(), alpha, TARGET_RECALL)
        assert result.passed == passed
        assert result.positives_in_sample == x
        np.testing.assert_array_equal(result.sampled_ids, sample)


def test_upper_bounds_monotonicity_and_zero_design():
    gen = rng()
    for _ in range(300):
        u = int(gen.integers(0, 65))
        m = int(gen.integers(u + 1))
        alpha = Fraction(1, int(gen.integers(2, 100)))
        limits = [k_upper(u, m, x, alpha) for x in range(m + 1)]
        assert limits == sorted(limits)
        for x, upper in enumerate(limits):
            assert x <= upper <= u - m + x
            tail = p_zero(u, upper, m) if x == 0 else hypergeom.cdf(x, u, upper, m)
            assert tail > alpha
            if upper < u - m + x:
                tail = p_zero(u, upper + 1, m) if x == 0 else hypergeom.cdf(x, u, upper + 1, m)
                assert tail <= alpha
        found = int(gen.integers(100))
        size = m_min(u, k0(found), alpha)
        assert k_upper(u, size, 0, alpha) < k0(found)
    assert k_upper(10, 3, 1, Fraction(1)) == 1


def test_matching_draws_and_zero_positive_results():
    gen = rng()
    empty = zero = positive = 0
    for i in range(400):
        u, found = int(gen.integers(1, 80)), int(gen.integers(0, 150))
        values = np.r_[np.ones(found, dtype=bool), gen.random(u) < (.0 if i % 2 else .08)]
        a, b = Oracle(values).view(), Oracle(values).view()
        for view in (a, b):
            view.reveal(np.arange(found))
        ga, gb = rng(i), rng(i)
        alpha = Fraction(1, int(gen.integers(2, 100)))
        target = Fraction(int(gen.integers(1, 20)), 20)
        args = (np.arange(found, found + u), found)
        old = stopping_test(a, *args, ga, alpha, target)
        new = stopping_test_exact(b, *args, gb, alpha, target)
        assert (old.m, old.k0, old.u, old.positives_in_sample) == (
            new.m, new.k0, new.u, new.positives_in_sample)
        np.testing.assert_array_equal(old.sampled_ids, new.sampled_ids)
        np.testing.assert_array_equal(a.revealed_mask, b.revealed_mask)
        assert ga.bit_generator.state == gb.bit_generator.state
        if old.positives_in_sample == 0:
            assert new.passed == old.passed
            zero += 1
        else:
            positive += 1
        empty += old.m == 0
    assert zero >= 200 and positive > 0 and empty > 0


@pytest.mark.parametrize("procedure", [s.run_low, s.run_prioritized])
def test_spend_equivalence_without_sample_positives(procedure):
    values = np.arange(1000) < 100
    ctx = s.Context(1000, values, -np.arange(1000))
    a, b = Oracle(values).view(), Oracle(values).view()
    ga, gb = rng(), rng()
    old = procedure(ctx, a, s.StrategyParams(retest="spend"), ga)
    new = procedure(ctx, b, s.StrategyParams(retest="spend_exact"), gb)
    assert old == new
    np.testing.assert_array_equal(a.revealed_mask, b.revealed_mask)
    assert ga.bit_generator.state == gb.bit_generator.state
    for tag, ids in a.events:
        if tag == "stop_test":
            assert not values[ids].any()


@pytest.mark.parametrize("procedure", [s.run_low, s.run_prioritized])
@pytest.mark.parametrize("rule", ["redraw", "single", "spend", "spend_exact"])
def test_levels_and_failed_test_flow(monkeypatch, procedure, rule):
    values = np.ones(1000, dtype=bool)
    ctx = s.Context(1000, np.zeros(1000, dtype=bool), -np.arange(1000))
    view = Oracle(values).view()
    levels = []
    real = stopping_test_exact if rule == "spend_exact" else stopping_test
    def record(view, ids, found, gen, alpha, target):
        levels.append(alpha)
        result = real(view, ids, found, gen, alpha, target)
        assert result.m == m_min(len(ids), k0(found, target), alpha)
        return result
    monkeypatch.setattr(s, "stopping_test_exact" if rule == "spend_exact" else "stopping_test", record)
    view.reveal(np.arange(400))
    result = procedure(ctx, view, s.StrategyParams(retest=rule, trigger="every"), rng())
    assert result.n_tests == len(levels)
    assert levels == [ALPHA / 2**j if rule in ("spend", "spend_exact") else ALPHA
                      for j in range(1, len(levels) + 1)]
    assert len(levels) == 1 if rule == "single" else len(levels) >= 2


def test_confseq_bounds_against_direct_likelihood():
    m0 = 30
    k = np.arange(m0 + 1)
    prior = betabinom.logpmf(k, m0, 1, m0)
    factorial = gammaln(k + 1)
    for t in (0, 5, 20, 30):
        for x in range(t + 1):
            likelihood = hypergeom.pmf(x, m0, k, t)
            expected = k[likelihood > float(ALPHA) * np.sum(np.exp(prior) * likelihood)][-1]
            upper = _confseq_upper(m0, t, x, prior, factorial, ALPHA)
            assert upper == expected
            if t == m0:
                assert upper == x


def test_confseq_negative_candidates_and_exhaustion():
    view = Oracle(np.zeros(10000, dtype=bool)).view()
    passed, looks = confseq_test(view, np.arange(view.n), 37, rng())
    assert passed and 0 < view.n_revealed < view.n
    assert looks == 1 + len(view.events)
    m0 = view.n
    k = np.arange(m0 + 1)
    prior, factorial = betabinom.logpmf(k, m0, 1, m0), gammaln(k + 1)
    for t in range(0, view.n_revealed, 100):
        upper = _confseq_upper(m0, t, 0, prior, factorial, ALPHA)
        assert 37 < TARGET_RECALL * (37 + upper)
    assert all(tag == "stop_test" for tag, ids in view.events)
    ids = np.concatenate([ids for tag, ids in view.events])
    assert len(np.unique(ids)) == view.n_revealed == len(ids)
    view = Oracle(np.ones(53, dtype=bool)).view()
    assert confseq_test(view, np.arange(53), 0, rng()) == (False, 3)
    assert view.n_revealed == 53
    assert sum(len(ids) for tag, ids in view.events) == 53
    assert confseq_test(view, np.array([], dtype=int), 53, rng()) == (False, 0)
    values = np.ones(10, dtype=bool)
    full = s.run_low(s.Context(10, values, -np.arange(10)), Oracle(values).view(),
                     s.StrategyParams(retest="confseq"), rng())
    assert (full.n_tests, full.stopped_by_test, full.exhausted) == (0, False, True)
    view = Oracle(np.zeros(10, dtype=bool)).view()
    assert confseq_test(view, np.arange(10), 200, rng()) == (True, 1)
    assert not view.events


@pytest.mark.parametrize("test", [confseq_test, stopping_test_exact])
def test_candidate_validation(test):
    view = Oracle(np.zeros(5, dtype=bool)).view()
    for ids in ([0, 0], [-1], [5], [1.5], [[1]]):
        with pytest.raises(ValueError):
            test(view, np.array(ids), 0, rng())
    view.reveal([1])
    with pytest.raises(ValueError, match="unchecked"):
        test(view, np.array([1]), 0, rng())


def test_confseq_monte_carlo():
    values = np.arange(300) < 3
    premature = 0
    for i in range(2000):
        view = Oracle(values).view()
        passed, _ = confseq_test(view, np.arange(300), 40, rng(i))
        premature += passed and Fraction(40 + view.positives_found, 43) < TARGET_RECALL
    frequency = premature / 2000
    print(f"Monte Carlo: {premature}/2000 = {frequency:.6f}; slack=0.015", flush=True)
    assert frequency <= .05 + .015


def test_confseq_performance():
    view = Oracle(np.zeros(50000, dtype=bool)).view()
    begun = perf_counter()
    confseq_test(view, np.arange(50000), 0, rng())
    elapsed = perf_counter() - begun
    print(f"confseq M0=50000: {elapsed:.6f}s", flush=True)
    assert elapsed < 5


@pytest.mark.parametrize("procedure", [s.run_low, s.run_prioritized])
def test_confseq_started_once(monkeypatch, procedure):
    view = Oracle(np.zeros(200, dtype=bool)).view()
    ctx = s.Context(200, np.zeros(200, dtype=bool), -np.arange(200))
    calls = []
    def sequence(view, cand, found, gen, alpha, target):
        calls.append((alpha, target))
        return False, 7
    monkeypatch.setattr(s, "confseq_test", sequence)
    result = procedure(ctx, view, s.StrategyParams(retest="confseq"), rng())
    assert calls == [(ALPHA, TARGET_RECALL)]
    assert result.n_tests == 7 and not result.stopped_by_test


@pytest.mark.parametrize("workers", [1, 2])
def test_selected_rules_cli(tmp_path, workers):
    path = tmp_path / "scores.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for i in range(30):
            handle.write(json.dumps(dict(id=str(i), review="a", label=int(i < 3),
                                         p=.9 if i < 2 else .1, has_abstract=True)) + "\n")
    def args(out):
        return ["stoprule", "run", "--scores", str(path), "--out", str(out),
                "--reps", "2", "--chunk", "1", "--draws", "20", "--missing", "as_is",
                "--workers", str(workers)]
    out = tmp_path / "selected"
    command = args(out) + ["--rules", "spend,spend_exact,confseq"]
    q.main(command)
    before = (out / "cells.csv").read_bytes()
    q.main(command)
    assert (out / "cells.csv").read_bytes() == before
    q.main(["stoprule", "summarize", str(out)])
    manifest = json.loads((out / "manifest.json").read_text())
    assert list(manifest["rules"]) == ["spend", "spend_exact", "confseq"]
    assert list(manifest["configs"]) == list(manifest["rules"])
    assert len(q.read_cells(out / "cells.csv")) == 18
    assert [row["rule"] for row in compare._read_csv(out / "rules.csv")] == list(manifest["rules"])
    assert json.loads((out / "recommendation.json").read_text())["cells"] == 3
    default = tmp_path / "default"
    q.main(args(default))
    original = json.loads((default / "manifest.json").read_text())
    assert original.keys() == manifest.keys()
    assert original["rules"] == dict(redraw="protocol_v0", cumulative="protocol_cumulative",
                                      single="protocol_single", spend="protocol_spend")
    assert list(original["rules"]) == ["redraw", "cumulative", "single", "spend"]
    assert original["configs"] == {key: compare.CONFIGS[value] for key, value in original["rules"].items()}
    with pytest.raises(ValueError, match="unknown rule"):
        q.main(args(tmp_path / "invalid") + ["--rules", "unknown"])

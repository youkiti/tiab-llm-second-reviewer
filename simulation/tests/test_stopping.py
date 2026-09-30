"""Exact safety-layer checks for PROTOCOL.md 10.2."""

from fractions import Fraction

import numpy as np
import pytest
from scipy.stats import hypergeom

import srs_prevalence_toy as toy
from tiab_sim.oracle import Oracle
from tiab_sim.stopping import k0, m_min, p_zero, stopping_test


def test_k0():
    for r in range(201):
        assert k0(r) == r // 19 + 1 == toy.k0(r)


@pytest.mark.parametrize("u,k", [(1000, 1), (1000, 2), (1000, 6),
                                  (10000, 53), (400, 1), (5, 7)])
def test_toy_agreement(u, k):
    assert m_min(u, k) == toy.m_min(u, k)
    for m in (0, u // 2, u):
        assert p_zero(u, k, m) == toy.p_zero(u, k, m)


@pytest.mark.parametrize("u,k", [(400, 1), (400, 2), (1600, 3), (8000, 6)])
def test_brute_force(u, k):
    probabilities = hypergeom(u, k, np.arange(u + 1)).pmf(0)
    expected = int(np.flatnonzero(probabilities <= 0.05 + 1e-12)[0])
    assert m_min(u, k) == expected


def test_exact_boundary_and_custom_parameters():
    assert p_zero(1000, 1, 950) == Fraction(1, 20)
    assert m_min(1000, 1) == 950
    assert m_min(1000, 1, Fraction(1, 10)) == 900
    assert k0(100, Fraction(9, 10)) == 12
    view = Oracle(np.zeros(1000, dtype=bool)).view()
    result = stopping_test(view, np.arange(1000), 100, np.random.default_rng(20260719),
                           alpha=Fraction(1, 10), target_recall=Fraction(9, 10))
    assert result.k0 == 12
    assert result.m == m_min(1000, 12, Fraction(1, 10))


@pytest.mark.parametrize("positive", [False, True])
def test_sample_reveal(positive):
    view = Oracle(np.full(1000, positive, dtype=bool)).view()
    candidates = np.arange(1000)
    result = stopping_test(view, candidates, 100, np.random.default_rng(20260719))
    assert result.passed is (not positive)
    assert result.m == m_min(1000, k0(100))
    assert result.u == 1000
    assert result.positives_in_sample == (result.m if positive else 0)
    assert len(np.unique(result.sampled_ids)) == result.m
    assert np.isin(result.sampled_ids, candidates).all()
    assert view.revealed_mask[result.sampled_ids].all()
    assert view.events[0][0] == "stop_test"
    np.testing.assert_array_equal(view.events[0][1], result.sampled_ids)


def test_previously_revealed_candidate():
    view = Oracle(np.zeros(10, dtype=bool)).view()
    view.reveal([0])
    with pytest.raises(ValueError):
        stopping_test(view, np.arange(10), 0, np.random.default_rng(20260719))


def test_empty_candidates():
    view = Oracle(np.zeros(10, dtype=bool)).view()
    result = stopping_test(view, np.array([], dtype=int), 0,
                           np.random.default_rng(20260719))
    assert result.m == 0 and result.passed
    assert result.sampled_ids.size == result.positives_in_sample == 0

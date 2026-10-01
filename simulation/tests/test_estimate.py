"""Audit and prevalence-selection checks for PROTOCOL.md 9.2 and 10.1."""

import numpy as np
import pytest

import srs_prevalence_toy as toy
from tiab_sim.estimate import (
    ALL_HUMAN, HIGH, LOW, MID, AuditResult, beta_binomial_interval,
    category_of, select_category, stratified_audit, whole_set_audit,
)
from tiab_sim.oracle import Oracle


@pytest.mark.parametrize("p,expected", [(0.0049, LOW), (0.005, MID),
                                        (0.0499, MID), (0.05, HIGH), (1.0, HIGH)])
def test_category_boundaries(p, expected):
    assert category_of(p, 0.005, 0.05) == expected


def test_invalid_cutoffs():
    with pytest.raises(ValueError):
        category_of(0.1, 0.05, 0.005)


@pytest.mark.parametrize("lo,hi,expected,spanned", [
    (0, 0.004, LOW, (LOW,)), (0.005, 0.04, MID, (MID,)),
    (0.05, 1.0, HIGH, (HIGH,)), (0.001, 0.005, LOW, (LOW, MID)),
    (0.01, 0.05, MID, (MID, HIGH)), (0.001, 0.1, LOW, (LOW, MID, HIGH)),
])
def test_selection(lo, hi, expected, spanned):
    result = select_category(lo, hi, 0.005, 0.05)
    assert result.category == expected
    assert result.spanned == spanned
    assert result.single is (len(spanned) == 1)


def test_custom_order_and_fallback():
    assert select_category(0.01, 0.1, 0.005, 0.05,
                           (HIGH, MID, LOW, ALL_HUMAN)).category == HIGH
    result = select_category(0.001, 0.01, 0.005, 0.05, (ALL_HUMAN,))
    assert result.category == ALL_HUMAN
    assert result.spanned == (LOW, MID)
    assert not result.single


def test_interval_against_exact_quantiles():
    audit = AuditResult((3,), (300,), (2000,), np.arange(300))
    lo, median, hi = beta_binomial_interval(audit, 2000, np.random.default_rng(1),
                                          draws=10000)
    exact_lo, exact_hi = toy.interval_bounds(2000, 300)
    assert abs(lo - exact_lo[3]) <= 3 / 2000
    assert abs(hi - exact_hi[3]) <= 3 / 2000
    assert lo <= median <= hi


def test_exhaustive_strata_without_random_draws():
    audit = AuditResult((3, 7), (50, 100), (50, 100), np.arange(150))
    rng = np.random.default_rng(20260719)
    state = rng.bit_generator.state
    assert beta_binomial_interval(audit, 150, rng) == (10 / 150,) * 3
    assert rng.bit_generator.state == state
    assert beta_binomial_interval(audit, 160, rng, r_forced=2) == (12 / 160,) * 3


def test_stratified_small_stratum_census():
    labels = np.arange(1000) % 7 == 0
    positive = np.arange(1000) < 50
    view = Oracle(labels).view()
    audit = stratified_audit(view, positive, 200, 200, np.random.default_rng(20260719))
    assert audit.n == (50, 200)
    assert audit.stratum_size == (50, 950)
    assert len(audit.audited_ids) == len(np.unique(audit.audited_ids)) == 250
    assert view.revealed_mask[audit.audited_ids].all()
    assert view.n_revealed == 250
    assert view.events[0][0] == "audit"
    assert audit.x[0] == labels[positive].sum()
    assert sum(audit.x) == labels[audit.audited_ids].sum()


def test_whole_set_audit():
    view = Oracle(np.zeros(1000, dtype=bool)).view()
    audit = whole_set_audit(view, 100, np.random.default_rng(20260719))
    assert audit.n == (100,)
    assert audit.stratum_size == (1000,)
    assert len(np.unique(audit.audited_ids)) == 100
    assert view.n_revealed == 100


@pytest.mark.parametrize("stratified", [True, False])
def test_audit_rejects_revealed_view(stratified):
    view = Oracle(np.zeros(1000, dtype=bool)).view()
    view.reveal([1])
    with pytest.raises(ValueError):
        if stratified:
            stratified_audit(view, np.zeros(1000, dtype=bool), 200, 200,
                             np.random.default_rng(20260719))
        else:
            whole_set_audit(view, 100, np.random.default_rng(20260719))


def test_nested_audit_samples():
    positive = np.arange(1000) < 500
    oracle = Oracle(np.arange(1000) % 7 == 0)
    small = stratified_audit(oracle.view(), positive, 100, 100, np.random.default_rng(5))
    large = stratified_audit(oracle.view(), positive, 200, 100, np.random.default_rng(5))
    assert set(small.audited_ids[:100]) <= set(large.audited_ids[:200])
    assert np.array_equal(small.audited_ids[:100], large.audited_ids[:100])
    assert np.array_equal(small.audited_ids[100:], large.audited_ids[200:])

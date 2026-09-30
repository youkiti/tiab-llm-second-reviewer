"""Synthetic data checks for PROTOCOL.md 14.2."""

import numpy as np
import pytest
from scipy.stats import mannwhitneyu

from tiab_sim.synth import make_dataset, round_half_up


@pytest.mark.parametrize("n,p", [(500, 0.005), (500, 0.001), (10000, 0.3)])
def test_eligible_count(n, p):
    data = make_dataset(n, p, 0.9, 0.8, 0.8, np.random.default_rng(20260719))
    assert data.r == max(1, round_half_up(p * n))
    assert data.labels.sum() == data.r
    assert round_half_up(500 * 0.005) == 3
    assert data.labels.dtype == data.llm_positive.dtype == np.dtype(bool)
    assert data.labels.shape == data.llm_positive.shape == data.score.shape == (n,)


def test_perfect_llm():
    data = make_dataset(1000, 0.1, 1.0, 1.0, 0.8, np.random.default_rng(20260719))
    np.testing.assert_array_equal(data.llm_positive, data.labels)


@pytest.mark.parametrize("auc", [0.5, 0.95])
def test_ranking(auc):
    data = make_dataset(20000, 0.1, 0.9, 0.8, auc, np.random.default_rng(20260719))
    pos, neg = data.score[data.labels], data.score[~data.labels]
    if auc == 0.5:
        assert abs(pos.mean() - neg.mean()) < 0.1
    else:
        empirical = mannwhitneyu(pos, neg).statistic / (len(pos) * len(neg))
        assert abs(empirical - auc) < 0.02


@pytest.mark.parametrize("override", [
    {"auc": 1.0}, {"auc": 0.4}, {"p": 0}, {"se": 0}, {"n": 0},
    {"sp": 0}, {"p": 1.1},
])
def test_invalid_parameters(override):
    params = dict(n=100, p=0.1, se=0.9, sp=0.8, auc=0.8)
    params.update(override)
    with pytest.raises(ValueError):
        make_dataset(**params, rng=np.random.default_rng(20260719))

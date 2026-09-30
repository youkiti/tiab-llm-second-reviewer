"""Exact hypergeometric safety-layer stopping under PROTOCOL.md 10.2."""

import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from .oracle import LabelView, _record_ids

ALPHA = Fraction(1, 20)
TARGET_RECALL = Fraction(19, 20)


def k0(r_found: int, target_recall: Fraction = TARGET_RECALL) -> int:
    """Smallest K with r_found/(r_found+K) < target_recall (10.2)."""
    return math.floor(r_found * (1 - target_recall) / target_recall) + 1


def p_zero(u: int, k: int, m: int) -> Fraction:
    """P(no eligible in an SRS of m) = C(U-m,K)/C(U,K) (10.2).

    Exact rational on purpose: K0 = 1 rows land exactly on P = 0.05,
    so the <= comparison must not depend on floating-point rounding.
    """
    p = Fraction(1)
    for i in range(k):
        if u - m - i <= 0:
            return Fraction(0)
        p *= Fraction(u - m - i, u - i)
    return p


def m_min(u: int, k: int, alpha: Fraction = ALPHA) -> int:
    """Smallest m with P(X=0) <= alpha; 0 if H0 is impossible (k > u)."""
    if k > u:
        return 0
    lo, hi = 0, u - k + 1
    while lo < hi:
        mid = (lo + hi) // 2
        if p_zero(u, k, mid) <= alpha:
            hi = mid
        else:
            lo = mid + 1
    return lo


@dataclass(frozen=True)
class StopTestResult:
    passed: bool
    m: int
    sampled_ids: np.ndarray
    positives_in_sample: int
    k0: int
    u: int


def stopping_test(view: LabelView, candidate_ids: np.ndarray, r_found: int,
                  rng: np.random.Generator, alpha: Fraction = ALPHA,
                  target_recall: Fraction = TARGET_RECALL) -> StopTestResult:
    """Sample unchecked candidates and reject H0 only on zero positives.

    m_min is the smallest sample for which zero eligible records rejects H0
    'recall < target' (at least k0 eligible remain unchecked) at level alpha.
    Any eligible record means H0 is not rejected. If k0 > u, H0 is impossible
    and an empty sample passes. The minimal-sample-size rule is a v0
    placeholder: PROTOCOL.md 10.2 leaves checkpoint timing, sample size,
    and re-draw rules as a candidate grid to fix during development.
    """
    candidates = _record_ids(candidate_ids, view.n)
    if len(np.unique(candidates)) != len(candidates):
        raise ValueError("candidate_ids must be a set of unique ids")
    if np.any(view.revealed_mask[candidates]):
        raise ValueError("candidate_ids must contain only unchecked records")
    u = len(candidates)
    k = k0(r_found, target_recall)
    m = m_min(u, k, alpha)
    sample = rng.choice(candidates, m, replace=False) if m else np.empty(0, dtype=int)
    positives = int(view.reveal(sample, tag="stop_test").sum())
    return StopTestResult(positives == 0, m, sample, positives, k, u)

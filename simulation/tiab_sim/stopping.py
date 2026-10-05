"""Exact hypergeometric safety-layer stopping under PROTOCOL.md 10.2."""

import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.special import gammaln, logsumexp
from scipy.stats import betabinom, hypergeom

from .oracle import LabelView, _record_ids

ALPHA = Fraction(1, 20)
TARGET_RECALL = Fraction(19, 20)


def k_target(r_seen: int, r_before: int, target_recall: Fraction) -> int:
    """Urn null threshold for recall < target (PROTOCOL.md 10.2 item 1)."""
    return math.floor(Fraction(r_seen) / Fraction(target_recall) - r_before) + 1


def p_at_most(u: int, k: int, m: int, x: int) -> float:
    """Hypergeometric lower tail for PROTOCOL.md 10.2 item 1 sampling."""
    if k > u:
        return 0.0
    if x == 0:
        return float(p_zero(u, k, m))
    return float(hypergeom.cdf(x, u, k, m))


def window_test(batches, r_seen: int, alpha: Fraction,
                target_recall: Fraction) -> bool:
    """Callaghan & Müller-Hansen (2020) ranked-order criterion.

    A reference rule outside PROTOCOL.md 10.2: 10.2 item 1 unifies the
    safety layer on random sampling. Validity rests on ranking no worse
    than random. Batch-boundary starts and no multiplicity adjustment
    across windows or checkpoints are both v0 placeholders.
    """
    m = x = 0
    for u, size, positives in reversed(batches):
        m += size
        x += positives
        k = k_target(r_seen, r_seen - x, target_recall)
        if p_at_most(u, k, m, x) <= float(alpha):
            return True
    return False


def cumulative_test(view: LabelView, candidate_ids: np.ndarray,
                    rng: np.random.Generator, alpha: Fraction,
                    target_recall: Fraction) -> tuple[bool, int]:
    """v0 placeholder additional sampling rule (PROTOCOL.md 10.2 item 1).

    Repeated looks are not adjusted for multiplicity. One permutation
    fixes the urn; extensions never recheck a record.
    """
    candidates = _record_ids(candidate_ids, view.n)
    if len(np.unique(candidates)) != len(candidates):
        raise ValueError("candidate_ids must be a set of unique ids")
    if np.any(view.revealed_mask[candidates]):
        raise ValueError("candidate_ids must contain only unchecked records")
    order = rng.permutation(candidates)
    u0 = len(order)
    r_before = view.positives_found
    n = x = looks = 0
    while True:
        k = k_target(r_before + x, r_before, target_recall)
        if k > u0:
            return True, max(1, looks)
        if n == u0:
            return False, max(1, looks)
        if x == 0:
            n2 = max(n, m_min(u0, k, alpha))
        else:
            lo, hi = n, u0
            while lo < hi:
                mid = (lo + hi) // 2
                if p_at_most(u0, k, mid, x) <= float(alpha):
                    hi = mid
                else:
                    lo = mid + 1
            n2 = lo
        found = int(view.reveal(order[n:n2], tag="stop_test").sum())
        looks += 1
        if found == 0:
            return True, looks
        n, x = n2, x + found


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


def k_upper(u: int, m: int, x: int, alpha: Fraction) -> int:
    """Upper hypergeometric limit (experiment_plan_read_depth.md 5)."""
    def accepted(k):
        return (p_zero(u, k, m) > alpha if x == 0 else
                hypergeom.cdf(x, u, k, m) > float(alpha))
    lo, hi = x, u - (m - x)
    if not accepted(lo):
        return x
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if accepted(mid):
            lo = mid
        else:
            hi = mid - 1
    return lo


def stopping_test_exact(view: LabelView, candidate_ids: np.ndarray, r_found: int,
                        rng: np.random.Generator, alpha: Fraction = ALPHA,
                        target_recall: Fraction = TARGET_RECALL) -> StopTestResult:
    """A reference rule outside PROTOCOL.md 10.2.

    experiment_plan_read_depth.md 5: retain the zero-positive sample design;
    positives found in the sample count as found.
    """
    result = stopping_test(view, candidate_ids, r_found, rng, alpha, target_recall)
    x = result.positives_in_sample
    upper = k_upper(result.u, result.m, x, alpha)
    passed = Fraction(r_found + x) >= Fraction(target_recall) * (r_found + upper)
    return StopTestResult(passed, result.m, result.sampled_ids, x, result.k0, result.u)


def _confseq_upper(m0, t, x, log_prior, log_factorial, alpha):
    """Prior-posterior-ratio bound (experiment_plan_read_depth.md appendix B)."""
    k = np.arange(x, m0 - (t - x) + 1)
    log_likelihood = (log_factorial[k] - log_factorial[x] - log_factorial[k - x]
                      + log_factorial[m0 - k] - log_factorial[t - x]
                      - log_factorial[m0 - k - (t - x)]
                      - log_factorial[m0] + log_factorial[t] + log_factorial[m0 - t])
    log_marginal = logsumexp(log_prior[k] + log_likelihood)
    accepted = k[log_likelihood > math.log(float(alpha)) + log_marginal]
    return int(accepted[-1]) if accepted.size else m0 - (t - x)


def confseq_test(view: LabelView, candidate_ids: np.ndarray, r_found: int,
                 rng: np.random.Generator, alpha: Fraction = ALPHA,
                 target_recall: Fraction = TARGET_RECALL) -> tuple[bool, int]:
    """A reference rule outside PROTOCOL.md 10.2.

    experiment_plan_read_depth.md 6 and appendix B: Waudby-Smith & Ramdas
    (2020) prior-posterior-ratio confidence sequence for sampling without
    replacement, with beta-binomial(1, M0) prior and level alpha. Started
    once and never restarted; K_U bounds the starting candidates' positives,
    including those found during the sequence. The look schedule thins the
    sequence without affecting its level. Full checking is exhaustion.
    """
    candidates = _record_ids(candidate_ids, view.n)
    if len(np.unique(candidates)) != len(candidates):
        raise ValueError("candidate_ids must be a set of unique ids")
    if np.any(view.revealed_mask[candidates]):
        raise ValueError("candidate_ids must contain only unchecked records")
    m0 = len(candidates)
    order = rng.permutation(candidates)
    if m0 == 0:
        return False, 0
    log_prior = betabinom.logpmf(np.arange(m0 + 1), m0, 1, m0)
    log_factorial = gammaln(np.arange(m0 + 1) + 1)
    step = max(50, math.ceil(m0 / 100))
    t = x = looks = 0
    while True:
        upper = _confseq_upper(m0, t, x, log_prior, log_factorial, alpha)
        looks += 1
        if t == m0:
            return False, looks
        if Fraction(r_found + x) >= Fraction(target_recall) * (r_found + upper):
            return True, looks
        next_t = min(t + step, m0)
        x += int(view.reveal(order[t:next_t], tag="stop_test").sum())
        t = next_t

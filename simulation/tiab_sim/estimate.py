"""Prevalence audits and interval-based selection (PROTOCOL.md 9.2, 10.1)."""

from dataclasses import dataclass

import numpy as np

from .oracle import LabelView

LOW, MID, HIGH, ALL_HUMAN = 0, 1, 2, 3


@dataclass(frozen=True)
class AuditResult:
    x: tuple[int, ...]
    n: tuple[int, ...]
    stratum_size: tuple[int, ...]
    audited_ids: np.ndarray


def _audit(view: LabelView, strata: tuple[np.ndarray, ...],
           sizes: tuple[int, ...], rng: np.random.Generator) -> AuditResult:
    """Use nested permutation prefixes for paired comparisons (PROTOCOL.md 15.5)."""
    if any(view.revealed_mask[ids].any() for ids in strata):
        raise ValueError("audit must be the first label-access event for every stratum record")
    if any(not isinstance(n, (int, np.integer)) or n < 0 for n in sizes):
        raise ValueError("sample sizes must be nonnegative integers")
    samples = [ids.copy() if len(ids) <= n else rng.permutation(ids)[:n]
               for ids, n in zip(strata, sizes)]
    audited_ids = np.concatenate(samples)
    labels = view.reveal(audited_ids, tag="audit")
    counts = []
    start = 0
    for sample in samples:
        counts.append(int(labels[start:start + len(sample)].sum()))
        start += len(sample)
    return AuditResult(tuple(counts), tuple(map(len, samples)),
                       tuple(map(len, strata)), audited_ids)


def stratified_audit(view: LabelView, llm_positive: np.ndarray, n_pos: int,
                     n_neg: int, rng: np.random.Generator) -> AuditResult:
    """Audit positive then negative strata with small-stratum census (9.2).

    Auditing comes first under PROTOCOL.md 9.2 step 2: audited records carry
    over to prioritisation as already checked. Previously revealed views
    are rejected rather than excluded from draws.
    """
    positive = np.asarray(llm_positive, dtype=bool)
    if positive.shape != (view.n,):
        raise ValueError("llm_positive must have shape (view.n,)")
    return _audit(view, (np.flatnonzero(positive), np.flatnonzero(~positive)),
                  (n_pos, n_neg), rng)


def whole_set_audit(view: LabelView, n0: int,
                    rng: np.random.Generator) -> AuditResult:
    """Audit a whole-set simple random sample without LLM stratification.

    This comparison of the estimation step is a v0 design choice, not a
    PROTOCOL.md item. Auditing comes first, as in 9.2 step 2.
    Small sets are exhaustively checked under PROTOCOL.md 9.2 step 4.
    """
    return _audit(view, (np.arange(view.n),), (n0,), rng)


def beta_binomial_interval(audit: AuditResult, n_total: int,
                           rng: np.random.Generator, draws: int = 10000,
                           r_forced: int = 0) -> tuple[float, float, float]:
    """Return 2.5/50/97.5 percentiles under PROTOCOL.md 9.2 step 3.

    Exhaustive strata contribute observed counts without random draws.
    r_forced adds eligible records from the exhaustive forced-human stratum.
    """
    totals = np.full(draws, r_forced, dtype=np.int64)
    for x, n, size in zip(audit.x, audit.n, audit.stratum_size, strict=True):
        totals += x
        if size != n:
            theta = rng.beta(x + 0.5, n - x + 0.5, size=draws)
            totals += rng.binomial(size - n, theta)
    lo, median, hi = np.percentile(totals / n_total, [2.5, 50, 97.5])
    return float(lo), float(median), float(hi)


def category_of(p: float, c1: float, c2: float) -> int:
    """Half-open prevalence categories under PROTOCOL.md 9.2 and 10.1."""
    if not 0 < c1 < c2 < 1:
        raise ValueError("cutoffs must satisfy 0 < c1 < c2 < 1")
    if not 0 <= p <= 1:
        raise ValueError("prevalence must lie in [0, 1]")
    return LOW if p < c1 else (MID if p < c2 else HIGH)


@dataclass(frozen=True)
class Selection:
    category: int
    spanned: tuple[int, ...]
    single: bool


def select_category(lo: float, hi: float, c1: float, c2: float,
                    safety_order: tuple[int, ...] = (ALL_HUMAN, LOW, MID, HIGH)
                    ) -> Selection:
    """Select the safest spanned category, with fallback (9.2 rules 1-3).

    ALL_HUMAN > LOW > MID > HIGH is a v0 placeholder for the global
    safety order to be fixed during development (PROTOCOL.md 10.2 item 3).
    ALL_HUMAN is never spanned; it is only a fallback if no ordering applies.
    """
    if lo > hi:
        raise ValueError("interval endpoints must satisfy lo <= hi")
    first, last = category_of(lo, c1, c2), category_of(hi, c1, c2)
    spanned = tuple(range(first, last + 1))
    category = next((c for c in safety_order if c in spanned), ALL_HUMAN)
    return Selection(category, spanned, first == last)

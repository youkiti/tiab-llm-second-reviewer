"""Synthetic eligibility, LLM decisions, and ranking for PROTOCOL.md 14.2."""

import math
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm


@dataclass(frozen=True)
class Dataset:
    """Eligibility means proceed to full text (PROTOCOL.md 7).

    LLM positive means Include or Unclear (PROTOCOL.md 8.3).
    Higher scores indicate greater predicted eligibility.
    """

    n: int
    labels: np.ndarray
    llm_positive: np.ndarray
    score: np.ndarray
    r: int


def round_half_up(v: float) -> int:
    """Round using floor(v + 0.5), a v0 placeholder tie convention.

    PROTOCOL.md 14.2 specifies round(pN) without a tie rule; Python's
    built-in round uses banker's rounding instead.
    """
    return math.floor(v + 0.5)


def make_dataset(n: int, p: float, se: float, sp: float, auc: float,
                 rng: np.random.Generator, rank_shape: str = "binormal") -> Dataset:
    """Generate a synthetic review under PROTOCOL.md 14.2.

    v0 placeholders (14.2): one LLM only, without unions or majority votes
    (8.3), false-negative correlation between models, or dependence between
    LLM errors and ranking errors. Ranking is binormal without learning by
    default; front_loaded is a v0 placeholder early-recall shape (14.2).
    LLM decisions are independent Bernoulli draws.
    """
    if not isinstance(n, (int, np.integer)) or n < 1:
        raise ValueError("n must be an integer >= 1")
    if not (0 < p <= 1 and 0 < se <= 1 and 0 < sp <= 1):
        raise ValueError("p, se, and sp must lie in (0, 1]")
    if not 0.5 <= auc < 1:
        raise ValueError("auc must lie in [0.5, 1)")
    if rank_shape not in ("binormal", "front_loaded"):
        raise ValueError(f"unknown rank_shape: {rank_shape}")
    r = max(1, round_half_up(p * n))
    labels = np.zeros(n, dtype=bool)
    labels[rng.choice(n, r, replace=False)] = True
    llm_positive = rng.random(n) < np.where(labels, se, 1 - sp)
    if rank_shape == "binormal":
        d = math.sqrt(2) * norm.ppf(auc)
        score = rng.normal(np.where(labels, d, 0.0), 1.0)
    else:
        t = np.clip((0.995 - auc) / (0.995 - 0.5), 0, 1)
        hard = rng.random(n) < t
        d_easy = math.sqrt(2) * norm.ppf(0.995)
        score = rng.normal(np.where(labels & ~hard, d_easy, 0.0), 1.0)
    return Dataset(n, labels, llm_positive, score, r)

"""Synthetic eligibility, LLM decisions, and ranking for PROTOCOL.md 14.2."""

import math
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm


@dataclass(frozen=True)
class Dataset:
    """Eligibility means proceed to full text (PROTOCOL.md 7).

    LLM positive means Include or Unclear (PROTOCOL.md 8.3).
    final denotes inclusion after full-text assessment (PROTOCOL.md 7, 12.1).
    Higher scores indicate greater predicted eligibility.
    filter_score is the score a threshold filter cuts on; None means score
    (synthetic data has no ties to break).
    forced marks human-check targets (PROTOCOL.md 18); None means none.
    """

    n: int
    labels: np.ndarray
    llm_positive: np.ndarray
    score: np.ndarray
    r: int
    final: np.ndarray
    r_final: int
    human1: np.ndarray
    human2: np.ndarray
    filter_score: np.ndarray | None = None
    forced: np.ndarray | None = None



@dataclass(frozen=True)
class HumanParams:
    """Reviewer probabilities for the three groups in PROTOCOL.md 14.2.

    Final positives advance with h_se, screening-only positives with h_se_ta
    (equal to h_se in the protocol), and negatives with 1 - h_sp.
    Sensitivity 0.87 and specificity 0.80 are from Gartlehner et al. 2020,
    J Clin Epidemiol 121:20-28. Correlation values are assumptions;
    the Gaussian copula follows PROTOCOL.md 14.2.
    """

    h_se: float = 0.87
    h_se_ta: float = 0.87
    h_sp: float = 0.80
    rho_hl: float = 0.0
    rho_hh: float = 0.0

    def __post_init__(self):
        if not all(0 <= v <= 1 for v in (self.h_se, self.h_se_ta, self.h_sp)):
            raise ValueError("human probabilities must lie in [0, 1]")
        if not -1 < self.rho_hl < 1:
            raise ValueError("rho_hl must lie in (-1, 1)")
        r = (self.rho_hh - self.rho_hl**2) / (1 - self.rho_hl**2)
        if not -1 <= r <= 1:
            raise ValueError("infeasible reviewer correlations")


def draw_humans(labels, final, u_llm, params, rng) -> tuple[np.ndarray, np.ndarray]:
    """Draw correlated judgments with a Gaussian copula (PROTOCOL.md 14.2).

    u_llm must be uniform on (0, 1) within each class: reference positive,
    screening-only positive, and negative, to preserve marginal probabilities.
    Small u_llm means the LLM leans positive.
    """
    q = np.where(final, params.h_se, np.where(labels, params.h_se_ta, 1 - params.h_sp))
    z_llm = norm.ppf(np.clip(u_llm, 1e-12, 1 - 1e-12))
    e1 = rng.standard_normal(len(labels))
    e2 = rng.standard_normal(len(labels))
    scale = math.sqrt(1 - params.rho_hl**2)
    r = (params.rho_hh - params.rho_hl**2) / (1 - params.rho_hl**2)
    z1 = params.rho_hl * z_llm + scale * e1
    z2 = params.rho_hl * z_llm + scale * (r * e1 + math.sqrt(1 - r**2) * e2)
    return norm.cdf(z1) < q, norm.cdf(z2) < q


def round_half_up(v: float) -> int:
    """Round using floor(v + 0.5), a v0 placeholder tie convention.

    PROTOCOL.md 14.2 specifies round(pN) without a tie rule; Python's
    built-in round uses banker's rounding instead.
    """
    return math.floor(v + 0.5)


def make_dataset(n: int, p: float, se: float, sp: float, auc: float,
                 rng: np.random.Generator, rank_shape: str = "binormal",
                 inc_share: float = 1.0, se_final: float | None = None,
                 human: HumanParams = HumanParams()) -> Dataset:
    """Generate a synthetic review under PROTOCOL.md 14.2.

    v0 placeholders (14.2): one LLM only, without unions or majority votes
    (8.3), false-negative correlation between models, or dependence between
    LLM errors and ranking errors. Ranking is binormal without learning by
    default; front_loaded is a v0 placeholder early-recall shape (14.2).
    inc_share and se_final are v0 placeholder data parameters (14.2).
    Reference positives are a subset of screening positives (7, 12.1).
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
    if not 0 < inc_share <= 1:
        raise ValueError("inc_share must lie in (0, 1]")
    if se_final is not None and not 0 <= se_final <= 1:
        raise ValueError("se_final must lie in [0, 1]")
    r = max(1, round_half_up(p * n))
    labels = np.zeros(n, dtype=bool)
    labels[rng.choice(n, r, replace=False)] = True
    final = labels.copy()
    if inc_share < 1:
        final[:] = False
        r_final = max(1, round_half_up(inc_share * r))
        final[rng.choice(np.flatnonzero(labels), r_final, replace=False)] = True
    u_llm = rng.random(n)
    llm_positive = u_llm < np.where(final, se if se_final is None else se_final,
                                    np.where(labels, se, 1 - sp))
    if rank_shape == "binormal":
        d = math.sqrt(2) * norm.ppf(auc)
        score = rng.normal(np.where(labels, d, 0.0), 1.0)
    else:
        t = np.clip((0.995 - auc) / (0.995 - 0.5), 0, 1)
        hard = rng.random(n) < t
        d_easy = math.sqrt(2) * norm.ppf(0.995)
        score = rng.normal(np.where(labels & ~hard, d_easy, 0.0), 1.0)
    human1, human2 = draw_humans(labels, final, u_llm, human, rng)
    return Dataset(n, labels, llm_positive, score, r, final, int(final.sum()), human1, human2)

"""Screening procedures using event-log access (PROTOCOL.md 10.2, 11)."""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from .estimate import ALL_HUMAN, HIGH, LOW, MID
from .oracle import LabelView
from .stopping import ALPHA, TARGET_RECALL, stopping_test
from .synth import round_half_up


@dataclass(frozen=True)
class Context:
    """Public information available to screening procedures (14.1)."""

    n: int
    llm_positive: np.ndarray
    score: np.ndarray


@dataclass(frozen=True)
class StrategyParams:
    """v0 placeholder checkpoint and plateau rules (PROTOCOL.md 10.2 item 1)."""

    alpha: Fraction = ALPHA
    target_recall: Fraction = TARGET_RECALL
    checkpoint_step: float = 0.05
    plateau_steps: int = 1


@dataclass(frozen=True)
class StrategyResult:
    name: str
    n_tests: int
    stopped_by_test: bool
    exhausted: bool


def unrevealed_ids(view: LabelView) -> np.ndarray:
    return np.flatnonzero(~view.revealed_mask)


def run_all_human(ctx: Context, view: LabelView,
                  rng: np.random.Generator) -> StrategyResult:
    """Check all remaining records (PROTOCOL.md 11 main comparison 1)."""
    view.reveal(unrevealed_ids(view), tag="all_human")
    return StrategyResult("all_human", 0, False, True)


def run_low(ctx: Context, view: LabelView, params: StrategyParams,
            rng: np.random.Generator) -> StrategyResult:
    """Check LLM positives, then test remaining records (10.2, 11).

    Re-drawing after each failed test is a v0 placeholder (PROTOCOL.md
    10.2 item 1). This terminates: each test with m >= 1 reveals records;
    m == 0 occurs only when H0 is impossible and the test passes.
    """
    mask = view.revealed_mask
    view.reveal(np.flatnonzero(ctx.llm_positive & ~mask), tag="llm_positive")
    n_tests = 0
    passed = False
    while True:
        cand = unrevealed_ids(view)
        if not cand.size:
            break
        result = stopping_test(view, cand, view.positives_found, rng,
                               params.alpha, params.target_recall)
        n_tests += 1
        if result.passed:
            passed = True
            break
    return StrategyResult("low", n_tests, passed, view.n_revealed == ctx.n)


def run_prioritized(ctx: Context, view: LabelView, params: StrategyParams,
                    rng: np.random.Generator) -> StrategyResult:
    """Screen a fixed descending score ranking without learning.

    This is a v0 placeholder for ASReview (PROTOCOL.md 10 item 4).
    Mid and high share this procedure: their distinct candidate sets in
    10.2 are not yet modeled. Stable input order resolves score ties, a
    v0 placeholder (10 item 4). Checkpoints, plateau timing, and resetting
    after failed tests are v0 placeholders (10.2 item 1).
    """
    if not np.isfinite(params.checkpoint_step) or params.checkpoint_step <= 0:
        raise ValueError("checkpoint_step must be positive and finite")
    if not isinstance(params.plateau_steps, (int, np.integer)) or params.plateau_steps < 1:
        raise ValueError("plateau_steps must be an integer >= 1")
    order = np.argsort(-ctx.score, kind="stable")
    step = max(1, round_half_up(params.checkpoint_step * ctx.n))
    since_new = n_tests = 0
    passed = False
    while True:
        mask = view.revealed_mask
        ids = order[~mask[order]][:step]
        if not ids.size:
            break
        before = view.positives_found
        view.reveal(ids, tag="priority")
        since_new = 0 if view.positives_found > before else since_new + 1
        if since_new >= params.plateau_steps:
            cand = unrevealed_ids(view)
            if not cand.size:
                break
            result = stopping_test(view, cand, view.positives_found, rng,
                                   params.alpha, params.target_recall)
            n_tests += 1
            if result.passed:
                passed = True
                break
            since_new = 0
    return StrategyResult("prioritized", n_tests, passed, view.n_revealed == ctx.n)


def run_by_category(ctx: Context, view: LabelView, category: int,
                    params: StrategyParams, rng: np.random.Generator) -> StrategyResult:
    """Dispatch the category's v0 procedure (PROTOCOL.md 10.2)."""
    if category == LOW:
        return run_low(ctx, view, params, rng)
    if category in (MID, HIGH):
        return run_prioritized(ctx, view, params, rng)
    if category == ALL_HUMAN:
        return run_all_human(ctx, view, rng)
    raise ValueError(f"unknown category: {category}")

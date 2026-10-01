"""Screening procedures using event-log access (PROTOCOL.md 10.2, 11)."""

from dataclasses import dataclass, replace
from fractions import Fraction

import numpy as np

from .estimate import ALL_HUMAN, HIGH, LOW, MID
from .oracle import LabelView
from .stopping import (
    ALPHA, TARGET_RECALL, cumulative_test, k0, m_min, stopping_test, window_test,
)
from .synth import round_half_up


@dataclass(frozen=True)
class Context:
    """Public information available to screening procedures (14.1)."""

    n: int
    llm_positive: np.ndarray
    score: np.ndarray


@dataclass(frozen=True)
class StrategyParams:
    """v0 placeholder checkpoint and plateau rules (PROTOCOL.md 10.2 item 1).

    Relaxed target/alpha pairs such as 0.90/0.10 are a reference rule
    outside PROTOCOL.md 10.2.
    """

    alpha: Fraction = ALPHA
    target_recall: Fraction = TARGET_RECALL
    checkpoint_step: float = 0.05
    plateau_steps: int = 1
    stop_rule: str = "random"
    trigger: str = "plateau"
    retest: str = "redraw"
    low_procedure: str = "llm_positive"
    spot_n: int = 100
    hybrid_cut: int = 50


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
    ranked_window delegates to run_low_then_prioritized because this
    procedure has no ranked sequence.
    """
    _validate_test_params(params)
    if params.stop_rule == "ranked_window":
        return run_low_then_prioritized(ctx, view, params, rng)
    mask = view.revealed_mask
    view.reveal(np.flatnonzero(ctx.llm_positive & ~mask), tag="llm_positive")
    return _run_random_tests(ctx, view, params, rng)


def _validate_test_params(params: StrategyParams) -> None:
    if params.stop_rule not in ("random", "ranked_window"):
        raise ValueError(f"unknown stop_rule: {params.stop_rule}")
    if params.retest not in ("redraw", "cumulative"):
        raise ValueError(f"unknown retest: {params.retest}")


def _run_random_tests(ctx: Context, view: LabelView, params: StrategyParams,
                      rng: np.random.Generator) -> StrategyResult:
    """Shared v0 placeholder re-test loop (PROTOCOL.md 10.2 item 1)."""
    if params.retest == "cumulative":
        passed, n_tests = cumulative_test(view, unrevealed_ids(view), rng,
                                          params.alpha, params.target_recall)
        return StrategyResult("low", n_tests, passed, view.n_revealed == ctx.n)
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


def run_low_then_prioritized(ctx: Context, view: LabelView, params: StrategyParams,
                            rng: np.random.Generator) -> StrategyResult:
    """Low-prevalence candidate with auxiliary prioritisation (PROTOCOL.md 10.2).

    This low-category procedure is a v0 placeholder.
    """
    _validate_test_params(params)
    view.reveal(np.flatnonzero(ctx.llm_positive & ~view.revealed_mask),
                tag="llm_positive")
    return replace(run_prioritized(ctx, view, params, rng), name="low_then_prioritized")


def run_llm_only(ctx: Context, view: LabelView, params: StrategyParams,
                 rng: np.random.Generator) -> StrategyResult:
    """A reference rule outside PROTOCOL.md 10.2 with no safety layer.

    Sensitivity equals the LLM's sensitivity. This is the "LLM alone"
    diagnostic benchmark of PROTOCOL.md 11 with LLM positives checked
    by a human.
    """
    view.reveal(np.flatnonzero(ctx.llm_positive & ~view.revealed_mask),
                tag="llm_positive")
    return StrategyResult("llm_only", 0, False, view.n_revealed == ctx.n)


def run_llm_spot(ctx: Context, view: LabelView, params: StrategyParams,
                 rng: np.random.Generator) -> StrategyResult:
    """A reference rule outside PROTOCOL.md 10.2 relying on LLM sensitivity.

    Item 2 and the role separation in item 1 rule out this stopping basis
    for the protocol's own strategies.
    """
    found = _reveal_llm_spot(ctx, view, params, rng)
    return _finish_llm_spot(ctx, view, params, rng, found, "llm_spot")


def _reveal_llm_spot(ctx, view, params, rng):
    """Shared initial checks for a reference rule outside PROTOCOL.md 10.2."""
    _validate_test_params(params)
    if not isinstance(params.spot_n, (int, np.integer)) or params.spot_n < 0:
        raise ValueError("spot_n must be a nonnegative integer")
    view.reveal(np.flatnonzero(ctx.llm_positive & ~view.revealed_mask),
                tag="llm_positive")
    cand = unrevealed_ids(view)
    sample = rng.choice(cand, min(params.spot_n, len(cand)), replace=False)
    return bool(view.reveal(sample, tag="spot_check").any())


def _finish_llm_spot(ctx, view, params, rng, found, name):
    """Shared LLM stop: a reference rule outside PROTOCOL.md 10.2."""
    if not found:
        return StrategyResult(name, 1, True, view.n_revealed == ctx.n)
    result = _run_random_tests(ctx, view, params, rng)
    return replace(result, name=name, n_tests=result.n_tests + 1)


def run_hybrid(ctx: Context, view: LabelView, params: StrategyParams,
               rng: np.random.Generator) -> StrategyResult:
    """Use guaranteed mode inside PROTOCOL.md 10.2: LLM positives,
    then prioritisation, then the item 1 test.

    LLM mode is a reference rule outside PROTOCOL.md 10.2 because stopping
    rests on LLM sensitivity. hybrid_cut is a v0 placeholder with no protocol
    counterpart: 10.1 assigns strategies by estimated prevalence category.
    """
    if (isinstance(params.hybrid_cut, (bool, np.bool_)) or
            not isinstance(params.hybrid_cut, (int, np.integer)) or params.hybrid_cut < 0):
        raise ValueError("hybrid_cut must be a nonnegative integer")
    found = _reveal_llm_spot(ctx, view, params, rng)
    if view.positives_found >= params.hybrid_cut:
        result = run_prioritized(ctx, view, params, rng)
        return replace(result, name="hybrid_guaranteed", n_tests=result.n_tests + 1)
    return _finish_llm_spot(ctx, view, params, rng, found, "hybrid_llm")


def run_prioritized(ctx: Context, view: LabelView, params: StrategyParams,
                    rng: np.random.Generator) -> StrategyResult:
    """Screen a fixed descending score ranking without learning.

    This is a v0 placeholder for ASReview (PROTOCOL.md 10 item 4).
    Mid and high share this procedure: their distinct candidate sets in
    10.2 are not yet modeled. Stable input order resolves score ties, a
    v0 placeholder (10 item 4). Checkpoints, plateau timing, and resetting
    after failed tests are v0 placeholders (10.2 item 1).
    ranked_window is a reference rule outside PROTOCOL.md 10.2; it draws
    no extra sample. Every-checkpoint and cheap-sample triggers are v0
    placeholders for checkpoint timing (PROTOCOL.md 10.2 item 1).
    The window trigger is v0 placeholder checkpoint timing (PROTOCOL.md 10.2 item 1).
    """
    _validate_test_params(params)
    if params.trigger not in ("plateau", "every", "plateau_or_cheap", "window"):
        raise ValueError(f"unknown trigger: {params.trigger}")
    if not np.isfinite(params.checkpoint_step) or params.checkpoint_step <= 0:
        raise ValueError("checkpoint_step must be positive and finite")
    if not isinstance(params.plateau_steps, (int, np.integer)) or params.plateau_steps < 1:
        raise ValueError("plateau_steps must be an integer >= 1")
    order = np.argsort(-ctx.score, kind="stable")
    step = max(1, round_half_up(params.checkpoint_step * ctx.n))
    since_new = n_tests = 0
    passed = False
    batches = []
    while True:
        mask = view.revealed_mask
        ids = order[~mask[order]][:step]
        if not ids.size:
            break
        before = view.positives_found
        u_before = ctx.n - view.n_revealed
        view.reveal(ids, tag="priority")
        batches.append((u_before, len(ids), view.positives_found - before))
        since_new = 0 if view.positives_found > before else since_new + 1
        test_now = params.trigger == "every" or since_new >= params.plateau_steps
        cand = unrevealed_ids(view)
        if params.trigger == "window":
            test_now = params.stop_rule == "ranked_window" or window_test(
                batches, view.positives_found, params.alpha, params.target_recall)
        if params.trigger == "plateau_or_cheap":
            test_now = test_now or params.stop_rule == "ranked_window" or m_min(
                len(cand), k0(view.positives_found, params.target_recall), params.alpha) <= step
        if test_now:
            if params.stop_rule == "ranked_window":
                passed = window_test(batches, view.positives_found,
                                     params.alpha, params.target_recall)
                n_tests += 1
                if passed:
                    break
                continue
            if not cand.size:
                break
            if params.retest == "cumulative":
                passed, looks = cumulative_test(view, cand, rng,
                                                params.alpha, params.target_recall)
                n_tests += looks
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
        if params.low_procedure == "llm_positive":
            return run_low(ctx, view, params, rng)
        if params.low_procedure == "llm_positive_then_priority":
            return run_low_then_prioritized(ctx, view, params, rng)
        raise ValueError(f"unknown low_procedure: {params.low_procedure}")
    if category in (MID, HIGH):
        return run_prioritized(ctx, view, params, rng)
    if category == ALL_HUMAN:
        return run_all_human(ctx, view, rng)
    raise ValueError(f"unknown category: {category}")

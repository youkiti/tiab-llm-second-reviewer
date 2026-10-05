"""Screening procedures using event-log access (PROTOCOL.md 10.2, 11)."""

from dataclasses import dataclass, replace
from fractions import Fraction

import numpy as np

from .estimate import ALL_HUMAN, HIGH, LOW, MID
from .oracle import LabelView
from .stopping import (
    ALPHA, TARGET_RECALL, confseq_test, cumulative_test, k0, m_min, stopping_test,
    stopping_test_exact, window_test,
)
from .synth import round_half_up


@dataclass(frozen=True)
class Context:
    """Public information available to screening procedures (14.1)."""

    n: int
    llm_positive: np.ndarray
    score: np.ndarray
    forced: np.ndarray | None = None
    filter_score: np.ndarray | None = None


@dataclass(frozen=True)
class StrategyParams:
    """v0 placeholder checkpoint and plateau rules (PROTOCOL.md 10.2 item 1).

    spend is fixed by PROTOCOL.md 10.2 item 1 (v1.15).
    redraw, cumulative and single reproduce earlier explorations.
    single exhausts after failure; spend uses alpha / 2**j at test j >= 1.
    spend_exact is a reference rule outside PROTOCOL.md 10.2: the same
    spending with an exact upper limit allowing positives in the sample.
    confseq is a reference rule outside PROTOCOL.md 10.2: one confidence
    sequence at alpha, never restarted (experiment_plan_read_depth.md 5, 6).
    With ranked_window these behave as redraw, without level spending.
    Relaxed target/alpha pairs such as 0.90/0.10 are a reference rule
    outside PROTOCOL.md 10.2.
    """

    alpha: Fraction = ALPHA
    target_recall: Fraction = TARGET_RECALL
    checkpoint_step: float = 0.05
    plateau_steps: int = 1
    stop_rule: str = "random"
    trigger: str = "plateau"
    retest: str = "spend"
    low_procedure: str = "llm_positive"
    spot_n: int = 100
    hybrid_cut: int = 19
    sample_batch: int = 500

    def __post_init__(self):
        if (isinstance(self.sample_batch, (bool, np.bool_)) or
                not isinstance(self.sample_batch, (int, np.integer)) or self.sample_batch < 1):
            raise ValueError("sample_batch must be an integer >= 1")


@dataclass(frozen=True)
class StrategyResult:
    name: str
    n_tests: int
    stopped_by_test: bool
    exhausted: bool
    calib_n: int | None = None
    calib_pos: int | None = None
    calib_threshold: float | None = None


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

    Fresh samples use halving levels by default (PROTOCOL.md 10.2 item 1).
    This terminates: each test with m >= 1 reveals records;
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
    if params.retest not in ("redraw", "cumulative", "single", "spend", "spend_exact", "confseq"):
        raise ValueError(f"unknown retest: {params.retest}")


def _test_level(params: StrategyParams, n_tests: int) -> Fraction:
    """Halving levels for spend and its reference variant (PROTOCOL.md 10.2)."""
    return (params.alpha / 2**(n_tests + 1)
            if params.retest in ("spend", "spend_exact") else params.alpha)


def _run_random_tests(ctx: Context, view: LabelView, params: StrategyParams,
                      rng: np.random.Generator) -> StrategyResult:
    """Re-test loop with historical alternatives (PROTOCOL.md 10.2 item 1)."""
    if params.retest == "cumulative":
        passed, n_tests = cumulative_test(view, unrevealed_ids(view), rng,
                                          params.alpha, params.target_recall)
        return StrategyResult("low", n_tests, passed, view.n_revealed == ctx.n)
    if params.retest == "confseq":
        passed, n_tests = confseq_test(view, unrevealed_ids(view), view.positives_found,
                                       rng, params.alpha, params.target_recall)
        return StrategyResult("low", n_tests, passed, view.n_revealed == ctx.n)
    n_tests = 0
    passed = False
    while True:
        cand = unrevealed_ids(view)
        if not cand.size:
            break
        level = _test_level(params, n_tests)
        test = stopping_test_exact if params.retest == "spend_exact" else stopping_test
        result = test(view, cand, view.positives_found, rng,
                               level, params.target_recall)
        n_tests += 1
        if result.passed:
            passed = True
            break
        if params.retest == "single":
            view.reveal(unrevealed_ids(view), tag="single_full_check")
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
    """Initial checks shared by hybrid (PROTOCOL.md 10.2, 11 b) and llm_spot."""
    _validate_test_params(params)
    if not isinstance(params.spot_n, (int, np.integer)) or params.spot_n < 0:
        raise ValueError("spot_n must be a nonnegative integer")
    view.reveal(np.flatnonzero(ctx.llm_positive & ~view.revealed_mask),
                tag="llm_positive")
    cand = unrevealed_ids(view)
    sample = rng.choice(cand, min(params.spot_n, len(cand)), replace=False)
    return bool(view.reveal(sample, tag="spot_check").any())


def _finish_llm_spot(ctx, view, params, rng, found, name):
    """Shared stop without an individual statistical guarantee (PROTOCOL.md 10.2)."""
    if not found:
        return StrategyResult(name, 0, False, view.n_revealed == ctx.n)
    result = _run_random_tests(ctx, view, params, rng)
    return replace(result, name=name)


def run_hybrid(ctx: Context, view: LabelView, params: StrategyParams,
               rng: np.random.Generator) -> StrategyResult:
    """Candidate under PROTOCOL.md 10.2, with the steps of PROTOCOL.md 11 arm b.

    The defaults are cut 19 and spot sample 100. The stop-without-test path
    has no individual statistical guarantee. Other cuts reproduce explorations.
    """
    if (isinstance(params.hybrid_cut, (bool, np.bool_)) or
            not isinstance(params.hybrid_cut, (int, np.integer)) or params.hybrid_cut < 0):
        raise ValueError("hybrid_cut must be a nonnegative integer")
    found = _reveal_llm_spot(ctx, view, params, rng)
    if view.positives_found >= params.hybrid_cut:
        result = run_prioritized(ctx, view, params, rng)
        result = replace(result, name="hybrid_cut_test")
    else:
        result = _finish_llm_spot(ctx, view, params, rng, found,
                                  "hybrid_spot_test" if found else "hybrid_spot_stop")
    return replace(result, name="hybrid_all_checked") if result.exhausted else result


def run_score_rank(ctx: Context, view: LabelView, params: StrategyParams,
                   rng: np.random.Generator) -> StrategyResult:
    """PROTOCOL.md 11 arm c; in replay the score is the Jev output value"""
    if ctx.forced is not None:
        view.reveal(np.flatnonzero(ctx.forced & ~view.revealed_mask), tag="forced")
    return run_prioritized(ctx, view, params, rng)


def read_order(ctx: Context) -> np.ndarray:
    """Forced records first, then stable score order (read-depth plan 3)."""
    forced = np.zeros(ctx.n, dtype=bool) if ctx.forced is None else ctx.forced
    ranked = np.argsort(-ctx.score, kind="stable")
    return np.concatenate((np.flatnonzero(forced), ranked[~forced[ranked]]))


def run_read_depth(ctx: Context, view: LabelView, read_n: int,
                   extend_window: int = 0) -> StrategyResult:
    """A reference rule outside PROTOCOL.md 10.2 with no safety layer.

    Depth is supplied from past reviews (docs/experiment_plan_read_depth.md 3).
    """
    for value in (read_n, extend_window):
        if (isinstance(value, (bool, np.bool_)) or
                not isinstance(value, (int, np.integer)) or value < 0):
            raise ValueError("read_n and extend_window must be nonnegative integers")
    order = read_order(ctx)
    n_forced = 0 if ctx.forced is None else int(ctx.forced.sum())
    read_n = min(ctx.n, max(n_forced, read_n))
    found = np.concatenate((view.reveal(order[:n_forced], tag="forced"),
                            view.reveal(order[n_forced:read_n], tag="read_depth")))
    if extend_window and read_n:
        positive = np.flatnonzero(found)
        last = int(positive[-1]) if positive.size else -1
        if last >= read_n - min(extend_window, read_n):
            while read_n < ctx.n and read_n - last <= extend_window:
                if view.reveal(order[read_n:read_n + 1], tag="read_depth_extend")[0]:
                    last = read_n
                read_n += 1
    return StrategyResult("read_depth", 0, False, view.n_revealed == ctx.n)


def run_sample_threshold(ctx: Context, view: LabelView, params: StrategyParams,
                         rng: np.random.Generator) -> StrategyResult:
    """Sample and filter inclusively (PROTOCOL.md 11 arm d, 18).

    sample_batch is a v0 placeholder sample size (PROTOCOL.md 11 arm d).
    """
    order = rng.permutation(ctx.n)
    forced = np.zeros(ctx.n, dtype=bool) if ctx.forced is None else ctx.forced
    cut = ctx.score if ctx.filter_score is None else ctx.filter_score
    sampled_n = positives = 0
    threshold = None
    for start in range(0, ctx.n, params.sample_batch):
        ids = order[start:start + params.sample_batch]
        usable = view.reveal(ids, tag="threshold_sample") & ~forced[ids]
        sampled_n += len(ids)
        positives += int(usable.sum())
        if usable.any():
            threshold = float(cut[ids[usable]].min())
            break
    if view.n_revealed < ctx.n:
        view.reveal(np.flatnonzero(forced & ~view.revealed_mask), tag="forced")
        if threshold is not None:
            view.reveal(np.flatnonzero(~forced & ~view.revealed_mask & (cut >= threshold)),
                        tag="above_threshold")
    return StrategyResult("sample_threshold", 0, False, view.n_revealed == ctx.n,
                          sampled_n, positives, threshold)


def run_prioritized(ctx: Context, view: LabelView, params: StrategyParams,
                    rng: np.random.Generator) -> StrategyResult:
    """Screen a fixed descending score ranking without learning.

    This is a v0 placeholder for ASReview (PROTOCOL.md 10 item 4).
    Mid and high share this procedure: their distinct candidate sets in
    10.2 are not yet modeled. Stable input order resolves score ties, a
    v0 placeholder (10 item 4). Checkpoints and plateau timing are v0
    placeholders (10.2 item 1); re-tests use spend by default (v1.15).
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
            if params.retest == "confseq":
                passed, looks = confseq_test(view, cand, view.positives_found, rng,
                                             params.alpha, params.target_recall)
                n_tests += looks
                break
            level = _test_level(params, n_tests)
            test = stopping_test_exact if params.retest == "spend_exact" else stopping_test
            result = test(view, cand, view.positives_found, rng,
                                   level, params.target_recall)
            n_tests += 1
            if result.passed:
                passed = True
                break
            if params.retest == "single":
                view.reveal(order[~view.revealed_mask[order]], tag="priority")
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
        return run_score_rank(ctx, view, params, rng)
    if category == ALL_HUMAN:
        return run_all_human(ctx, view, rng)
    raise ValueError(f"unknown category: {category}")

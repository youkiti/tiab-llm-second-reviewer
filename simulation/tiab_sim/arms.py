"""Comparison arms with independent event logs (PROTOCOL.md 11, 15.5)."""

from dataclasses import dataclass

import numpy as np

from .estimate import (
    ALL_HUMAN, HIGH, LOW, MID, beta_binomial_interval, select_category,
    _audit, stratified_audit, whole_set_audit,
)
from .oracle import LabelView
from .strategies import (
    Context, StrategyParams, StrategyResult, run_all_human, run_by_category,
    run_hybrid, run_llm_only, run_llm_spot, run_low, run_low_then_prioritized, run_prioritized,
    run_sample_threshold, run_score_rank,
)


@dataclass(frozen=True)
class EstimateParams:
    """v0 placeholder audit sizes (9.2 step 4), cutoffs (10.1), order (10.2).

    The default cutoffs are the middle of the PROTOCOL.md 10.1 grid;
    10,000 Monte Carlo draws are fixed by 9.2.
    """

    n_pos: int = 200
    n_neg: int = 200
    c1: float = 0.005
    c2: float = 0.05
    draws: int = 10000
    safety_order: tuple[int, ...] = (ALL_HUMAN, LOW, MID, HIGH)


@dataclass(frozen=True)
class ArmResult:
    arm: str
    est_lo: float | None
    est_med: float | None
    est_hi: float | None
    sel_category: int | None
    sel_single: bool | None
    sel_spanned: tuple[int, ...] | None
    audit_n: int
    audit_census: int
    strategy: StrategyResult


ARMS = ("all_human", "low_fixed", "priority_fixed", "adaptive_stratified",
        "adaptive_srs", "adaptive_oracle", "low_priority_fixed", "llm_spot_fixed",
        "hybrid_fixed", "llm_only_fixed", "score_rank_fixed", "sample_threshold_fixed")


def run_arm(arm: str, ctx: Context, view: LabelView, est: EstimateParams,
            strat: StrategyParams, rng: np.random.Generator,
            true_category: int | None = None) -> ArmResult:
    """Run a comparison arm (PROTOCOL.md 11).

    Forced records are checked in full before the separate audit strata
    (PROTOCOL.md 9.2 steps 1-3).

    With one shared generator a different audit size shifted every later draw.
    Separate streams let candidates differing only in audit size share their
    stopping draws (PROTOCOL.md 19).

    priority_fixed is the comparison without LLM (11 main comparison 2),
    so section 18's LLM-related forced-check rule does not apply.
    priority_fixed omits initial-learning cost (14.1): fixed ranking is a
    v0 placeholder (10 item 4). adaptive_srs is a v0 placeholder comparison
    design for the estimation step, not a PROTOCOL.md item. It takes the
    same total as the stratified audit after its census caps (9.2 step 4),
    using only public LLM judgement counts to set the budget. The supplied
    true category is represented as a single selection without an estimate
    for adaptive_oracle (11 secondary comparison).
    """
    audit_rng, interval_rng, strategy_rng = rng.spawn(3)
    if arm not in ARMS:
        raise ValueError(f"unknown arm: {arm}")
    lo = med = hi = category = single = spanned = None
    audit_n = audit_census = 0
    if arm == "all_human":
        strategy = run_all_human(ctx, view, strategy_rng)
    elif arm == "low_fixed":
        strategy = run_low(ctx, view, strat, strategy_rng)
    elif arm == "priority_fixed":
        strategy = run_prioritized(ctx, view, strat, strategy_rng)
    elif arm == "score_rank_fixed":
        strategy = run_score_rank(ctx, view, strat, strategy_rng)
    elif arm == "sample_threshold_fixed":
        strategy = run_sample_threshold(ctx, view, strat, strategy_rng)
    elif arm == "low_priority_fixed":
        strategy = run_low_then_prioritized(ctx, view, strat, strategy_rng)
    elif arm == "llm_spot_fixed":
        strategy = run_llm_spot(ctx, view, strat, strategy_rng)
    elif arm == "hybrid_fixed":
        strategy = run_hybrid(ctx, view, strat, strategy_rng)
    elif arm == "llm_only_fixed":
        strategy = run_llm_only(ctx, view, strat, strategy_rng)
    elif arm == "adaptive_oracle":
        if true_category is None:
            raise ValueError("adaptive_oracle requires true_category")
        category, single, spanned = true_category, True, (true_category,)
        strategy = run_by_category(ctx, view, category, strat, strategy_rng)
    else:
        # PROTOCOL.md 9.2 steps 1-3: the forced stratum contributes a census.
        r_forced = 0
        if ctx.forced is not None and ctx.forced.any():
            r_forced = int(view.reveal(np.flatnonzero(ctx.forced), tag="forced").sum())
            pos = np.flatnonzero(ctx.llm_positive & ~ctx.forced)
            neg = np.flatnonzero(~ctx.llm_positive & ~ctx.forced)
            if arm == "adaptive_stratified":
                audit = _audit(view, (pos, neg), (est.n_pos, est.n_neg), audit_rng)
            else:
                budget = min(est.n_pos, len(pos)) + min(est.n_neg, len(neg))
                audit = _audit(view, (np.flatnonzero(~ctx.forced),), (budget,), audit_rng)
        elif arm == "adaptive_stratified":
            audit = stratified_audit(view, ctx.llm_positive, est.n_pos, est.n_neg, audit_rng)
        else:
            n_llm_positive = int(ctx.llm_positive.sum())
            n_llm_negative = ctx.n - n_llm_positive
            budget = min(est.n_pos, n_llm_positive) + min(est.n_neg, n_llm_negative)
            audit = whole_set_audit(view, budget, audit_rng)
        audit_n = len(audit.audited_ids)
        audit_census = sum(size == n for size, n in zip(audit.stratum_size, audit.n))
        lo, med, hi = beta_binomial_interval(audit, ctx.n, interval_rng, est.draws,
                                             r_forced=r_forced)
        selection = select_category(lo, hi, est.c1, est.c2, est.safety_order)
        category, single, spanned = selection.category, selection.single, selection.spanned
        strategy = run_by_category(ctx, view, category, strat, strategy_rng)
    return ArmResult(arm, lo, med, hi, category, single, spanned, audit_n,
                     audit_census, strategy)

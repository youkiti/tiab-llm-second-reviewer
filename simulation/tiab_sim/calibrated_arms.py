"""Calibrated filters: each is a reference rule outside PROTOCOL.md 10.2.

The sample size, extension rule, minimum-score threshold, and use of the
reviewer-error model are v0 placeholders with no protocol counterpart.
In synthetic data ds.score and ds.llm_positive are generated independently
given the label; in replay both come from the same model output.
The filter cuts on ds.filter_score when present (replay: the unjittered
model probability, inclusive), otherwise on ds.score.
"""

import numpy as np


CALIB_ARMS = (
    "calib_dual_exact_adj", "calib_dual_exact_union",
    "calib_dual_noisy_adj", "calib_dual_noisy_union",
    "calib_llm_exact_adj", "calib_llm_exact_union",
    "calib_llm_noisy_adj", "calib_llm_noisy_union",
)


def _validate_batch(batch):
    if (isinstance(batch, (bool, np.bool_)) or
            not isinstance(batch, (int, np.integer)) or batch < 1):
        raise ValueError("batch must be an integer >= 1")


def calibrate(order, s, score, batch):
    """Extend by whole batches until a sample positive appears."""
    _validate_batch(batch)
    order = np.asarray(order)
    for end in range(batch, len(order) + batch, batch):
        sampled = order[:end]
        positives = sampled[s[sampled]]
        if len(positives):
            return len(sampled), float(score[positives].min())
    return len(order), None


def run_calibrated_arm(arm, ds, rng, batch=500) -> dict:
    """Count person-judgments; reference rule outside PROTOCOL.md 10.2.

    Forced checks bypass filtering and threshold fitting (PROTOCOL.md 18).
    """
    _validate_batch(batch)
    if arm not in CALIB_ARMS:
        raise ValueError(f"unknown calibrated arm: {arm}")
    _, method, mode, downstream = arm.split("_")
    h1, h2 = (ds.labels, ds.labels) if mode == "exact" else (ds.human1, ds.human2)
    disputed = ds.llm_positive & ~h1
    s = h1 | h2 if method == "dual" else h1 | (disputed & h2)
    order = rng.permutation(ds.n)
    cut = ds.score if ds.filter_score is None else ds.filter_score
    usable = s if ds.forced is None else s & ~ds.forced
    calib_n, threshold = calibrate(order, usable, cut, batch)
    sampled = np.zeros(ds.n, dtype=bool)
    sampled[order[:calib_n]] = True
    passing = ~sampled & (cut >= threshold) if threshold is not None else ~sampled
    if ds.forced is not None:
        passing |= ~sampled & ds.forced
    judgments = 2 * calib_n if method == "dual" else calib_n + int((sampled & disputed).sum())
    judgments += int(passing.sum())
    if downstream == "adj":
        disputed = ds.llm_positive & ~ds.human1
        included = ds.human1 | (disputed & ds.human2)
        judgments += int((passing & disputed).sum())
    else:
        included = ds.human1 | ds.llm_positive
    included = (sampled & s) | (passing & included)
    tp = int((included & ds.labels).sum())
    tp_final = int((included & ds.final).sum())
    return dict(r=ds.r, tp=tp, fn=ds.r - tp,
                sensitivity=tp / ds.r if ds.r else float("nan"),
                r_final=ds.r_final, tp_final=tp_final,
                sensitivity_final=tp_final / ds.r_final if ds.r_final else float("nan"),
                advanced=int(included.sum()), unique_human=calib_n + int(passing.sum()),
                workload_fraction=judgments / (2 * ds.n), procedure=arm,
                calib_n=calib_n, calib_pos=int((sampled & s).sum()),
                calib_threshold="" if threshold is None else threshold,
                filtered_share=int((~sampled & ~passing).sum()) / ds.n,
                filter_sensitivity_final=int(((sampled | passing) & ds.final).sum()) /
                ds.r_final if ds.r_final else float("nan"))

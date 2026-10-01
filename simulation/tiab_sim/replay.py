"""Replay real model output and final inclusion labels (PROTOCOL.md 14.1 in spirit).

Records, reference labels and model output are real; human checks return the
reference label. Title/abstract-stage decisions are unavailable, so the human
check label and reference label both mean final inclusion. Records without an
abstract are human-check targets treated as Include (PROTOCOL.md 18).
"""

import gzip
import json
from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

from .synth import Dataset, HumanParams, draw_humans


@dataclass(frozen=True)
class ReviewScores:
    review: str
    label: np.ndarray
    p: np.ndarray
    has_abstract: np.ndarray


def load_scores(path) -> dict[str, ReviewScores]:
    """Read reference data in first-appearance order (PROTOCOL.md 14.1)."""
    groups, ids = {}, set()
    required = {"id", "review", "label", "p", "has_abstract"}
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            try:
                record = json.loads(line)
                if not isinstance(record, dict) or not required <= record.keys():
                    raise ValueError("missing required keys")
                if not isinstance(record["id"], str) or not isinstance(record["review"], str):
                    raise ValueError("id and review must be strings")
                if record["label"] not in (0, 1):
                    raise ValueError("label must be 0 or 1")
                if (not isinstance(record["p"], (int, float)) or
                        not 0 <= record["p"] <= 1):
                    raise ValueError("p must lie in [0, 1]")
                if not isinstance(record["has_abstract"], bool):
                    raise ValueError("has_abstract must be boolean")
                if record["id"] in ids:
                    raise ValueError("duplicate id")
                ids.add(record["id"])
                groups.setdefault(record["review"], []).append(record)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"line {line_no}: {exc}") from exc
    if not groups:
        raise ValueError("line 1: empty score file")
    return {review: ReviewScores(
        review, np.array([r["label"] for r in records], dtype=bool),
        np.array([r["p"] for r in records], dtype=float),
        np.array([r["has_abstract"] for r in records], dtype=bool))
        for review, records in groups.items()}


def dataset_from_scores(scores: ReviewScores, threshold: float, rng,
                        human: HumanParams = HumanParams(), missing="forced") -> Dataset:
    """Replay decisions with random ranking ties (PROTOCOL.md 14.1 in spirit).

    The within-class rank transform is randomized within slices so reviewer
    marginals match HumanParams in classes of any size.
    Missing abstracts force Include (PROTOCOL.md 18); as_is is the
    sensitivity analysis in PROTOCOL.md 15.7 item 7.
    """
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must lie in [0, 1]")
    if missing not in ("forced", "as_is"):
        raise ValueError("missing must be forced or as_is")
    labels = scores.label
    n, r = len(labels), int(labels.sum())
    if not r:
        raise ValueError(f"review {scores.review}: at least one positive label required")
    score = scores.p + rng.random(n) * 1e-9
    u_llm = np.empty(n)
    for mask in (labels, ~labels):
        size = int(mask.sum())
        if size:
            u_llm[mask] = 1 - (rankdata(score[mask], method="ordinal") - rng.random(size)) / size
    human1, human2 = draw_humans(labels, labels, u_llm, human, rng)
    forced = ~scores.has_abstract if missing == "forced" else None
    positive = scores.p >= threshold
    if forced is not None:
        positive = positive | forced
    return Dataset(n, labels, positive, score, r, labels, r, human1, human2,
                   filter_score=scores.p, forced=forced)


def observed(scores: ReviewScores, threshold: float) -> dict:
    """Describe threshold performance and tied-rank AUC (PROTOCOL.md 14.1)."""
    positive = scores.p >= threshold
    r = int(scores.label.sum())
    negatives = len(scores.label) - r
    auc = ((rankdata(scores.p)[scores.label].sum() - r * (r + 1) / 2) /
           (r * negatives)) if r and negatives else float("nan")
    return dict(se=float(positive[scores.label].mean()) if r else float("nan"),
                sp=float((~positive[~scores.label]).mean()) if negatives else float("nan"),
                auc=float(auc))

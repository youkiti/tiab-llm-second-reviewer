"""Replay real model output and final inclusion labels (PROTOCOL.md 14.1 in spirit).

Human checks return screening decisions when supplied; final inclusion is
reserved for scoring (PROTOCOL.md 7, 12.1). Missing model outputs force human
checks; missing abstracts retain title-only decisions (PROTOCOL.md 18 item 1).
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
    label_ta: np.ndarray | None = None
    ids: tuple[str, ...] = ()


def load_scores(path) -> dict[str, ReviewScores]:
    """Read reference data in first-appearance order (PROTOCOL.md 14.1)."""
    groups, ids = {}, set()
    has_ta = None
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
                present = "label_ta" in record
                if has_ta is not None and present != has_ta:
                    raise ValueError("mixed label_ta presence")
                has_ta = present
                if present and record["label_ta"] not in (0, 1):
                    raise ValueError("label_ta must be 0 or 1")
                if record["label"] and not record.get("label_ta", record["label"]):
                    raise ValueError("label must be a subset of label_ta")
                if record["p"] is not None and (not isinstance(record["p"], (int, float)) or
                        isinstance(record["p"], bool) or not 0 <= record["p"] <= 1):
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
        np.array([r["has_abstract"] for r in records], dtype=bool),
        np.array([r["label_ta"] for r in records], dtype=bool) if has_ta else None,
        tuple(r["id"] for r in records))
        for review, records in groups.items()}


def dataset_from_scores(scores: ReviewScores, threshold: float, rng,
                        human: HumanParams = HumanParams(), missing="as_is") -> Dataset:
    """Replay decisions with random ranking ties (PROTOCOL.md 14.1 in spirit).

    The within-class rank transform is randomized within slices so reviewer
    marginals match HumanParams in classes of any size.
    Missing abstracts retain title-only decisions (PROTOCOL.md 18 item 1);
    forced is the sensitivity analysis in PROTOCOL.md 15.7 item 7.
    """
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must lie in [0, 1]")
    if missing not in ("forced", "as_is"):
        raise ValueError("missing must be forced or as_is")
    labels = scores.label if scores.label_ta is None else scores.label_ta
    n, r = len(labels), int(labels.sum())
    output = np.where(np.isnan(scores.p), 1.0, scores.p)
    score = output + rng.random(n) * 1e-9
    u_llm = np.empty(n)
    for mask in (scores.label, labels & ~scores.label, ~labels):
        size = int(mask.sum())
        if size:
            u_llm[mask] = 1 - (rankdata(score[mask], method="ordinal") - rng.random(size)) / size
    human1, human2 = draw_humans(labels, scores.label, u_llm, human, rng)
    forced = (np.isnan(scores.p) | ~scores.has_abstract if missing == "forced" else
              np.isnan(scores.p) if np.isnan(scores.p).any() else None)
    positive = scores.p >= threshold
    if forced is not None:
        positive = positive | forced
    return Dataset(n, labels, positive, score, r, scores.label, int(scores.label.sum()), human1, human2,
                   filter_score=output, forced=forced)


def observed(scores: ReviewScores, threshold: float) -> dict:
    """Describe threshold performance and tied-rank AUC (PROTOCOL.md 14.1)."""
    valid = ~np.isnan(scores.p)
    output, final = scores.p[valid], scores.label[valid]
    screening = (scores.label if scores.label_ta is None else scores.label_ta)[valid]
    positive = output >= threshold
    r, negatives = int(final.sum()), int((~final).sum())
    auc = ((rankdata(output)[final].sum() - r * (r + 1) / 2) /
           (r * negatives)) if r and negatives else float("nan")
    return dict(se=float(positive[screening].mean()) if screening.any() else float("nan"),
                sp=float((~positive[~screening]).mean()) if (~screening).any() else float("nan"),
                se_final=float(positive[final].mean()) if r else float("nan"),
                auc=float(auc))

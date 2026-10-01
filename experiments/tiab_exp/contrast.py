"""Estimate paired differences between two exported score files."""

import argparse
import csv
import gzip
import json
import math
import platform
import subprocess
import zlib
from pathlib import Path

import numpy as np
import scipy
from scipy.stats import beta, rankdata

from . import dataset


VIEWS = ("model", "forced_no_output", "forced_all")
TARGETS = {"final": "label", "ta": "label_ta"}
METRICS = ("n", "r", "tp", "fn", "sensitivity", "positives", "positive_share", "y95")
PER_REVIEW_FIELDS = ["review", "view", "target", "group", "n_records", "r_final", "r_ta"]
for _side in ("a", "b"):
    PER_REVIEW_FIELDS += [f"{name}_{_side}" for name in METRICS]
    PER_REVIEW_FIELDS += [f"paired_{name}_{_side}" for name in METRICS]
    PER_REVIEW_FIELDS += [f"{name}_{_side}" for name in (
        "excluded", "paired_lost", "auc", "auc_ta", "paired_auc", "paired_auc_ta")]
PER_REVIEW_FIELDS += [f"{name}_diff" for name in ("sensitivity", "positive_share", "fn", "positives")]
PER_REVIEW_FIELDS += ["kappa", "discordant", "paired_n"]


def read_scores(path):
    reviews, ids, number = {}, set(), 0
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for number, line in enumerate(handle, 1):
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("expected an object")
                for field in ("id", "review", "status"):
                    if not isinstance(row[field], str) or not row[field]:
                        raise ValueError(f"{field} must be a nonempty string")
                for field in ("label", "label_ta"):
                    if type(row[field]) is not int or row[field] not in (0, 1):
                        raise ValueError(f"{field} must be 0 or 1")
                if row["label"] > row["label_ta"]:
                    raise ValueError("label exceeds label_ta")
                if type(row["has_abstract"]) is not bool:
                    raise ValueError("has_abstract must be boolean")
                p = row["p"]
                if p is not None and (type(p) not in (int, float) or not 0 <= p <= 1 or not math.isfinite(p)):
                    raise ValueError("p must be null or a finite number in [0, 1]")
                if row["id"] in ids:
                    raise ValueError(f"duplicate id {row['id']}")
                ids.add(row["id"])
                reviews.setdefault(row["review"], {})[row["id"]] = row
    except (ValueError, KeyError, TypeError, OSError, EOFError, UnicodeError) as exc:
        raise ValueError(f"{path} line {max(1, number)}: {exc}") from exc
    return reviews


def read_groups(path, reviews):
    if path is None:
        return {}
    groups = {}
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["review", "group"]:
            raise ValueError(f"{path} line 1: expected review,group header")
        for row in reader:
            if (None in row or not row["review"] or not row["group"] or row["review"] in groups):
                raise ValueError(f"{path} line {reader.line_num}: invalid or duplicate group row")
            groups[row["review"]] = row["group"]
    missing = sorted(set(reviews) - groups.keys())
    if missing:
        raise ValueError(f"{path}: missing groups for reviews {missing}")
    return groups


def divide(num, den):
    return num / den if den else None


def difference(a, b):
    return b - a if a is not None and b is not None else None


def aggregate(values, function=np.mean):
    values = [value for value in values if value is not None]
    return float(function(values)) if values else None


def auc(records, target):
    records = [row for row in records if row["p"] is not None]
    n = len(records)
    r = sum(row[target] for row in records)
    if not r or r == n:
        return None
    ranks = rankdata([row["p"] for row in records])
    rank_sum = sum(rank for rank, row in zip(ranks, records) if row[target])
    return float((rank_sum - r * (r + 1) / 2) / (r * (n - r)))


def decision(row, view, threshold):
    return (row["p"] is None or row["p"] >= threshold
            or (view == "forced_all" and not row["has_abstract"]))


def metrics(records, view, target, threshold):
    records = [row for row in records if view != "model" or row["p"] is not None]
    decisions = [decision(row, view, threshold) for row in records]
    n, r = len(records), sum(row[target] for row in records)
    tp = sum(row[target] * positive for row, positive in zip(records, decisions))
    positives = sum(decisions)
    sensitivity = divide(tp, r)
    return dict(n=n, r=r, tp=tp, fn=r - tp, sensitivity=sensitivity, positives=positives,
                positive_share=divide(positives, n), y95=None if sensitivity is None else int(sensitivity >= .95))


def kappa(table):
    nn, np_, pn, pp = map(int, table)
    n = nn + np_ + pn + pp
    expected = (nn + np_) * (nn + pn) + (pn + pp) * (np_ + pp)
    return divide(n * (nn + pp) - expected, n * n - expected)


def review_rows(review, a, b, group, threshold):
    rows, tables = [], {}
    full = {"a": list(a.values()), "b": [b[key] for key in a]}
    common = [key for key in a if a[key]["p"] is not None and b[key]["p"] is not None]
    own_auc = {side: {name: auc(records, target) for name, target in
                     (("auc", "label"), ("auc_ta", "label_ta"))} for side, records in full.items()}
    for view in VIEWS:
        paired = {"a": [a[key] for key in common], "b": [b[key] for key in common]} if view == "model" else full
        paired_auc = {side: {name: auc(records, target) for name, target in
                            (("auc", "label"), ("auc_ta", "label_ta"))} for side, records in paired.items()}
        table = [0, 0, 0, 0]
        for ra, rb in zip(paired["a"], paired["b"]):
            table[2 * int(decision(ra, view, threshold)) + int(decision(rb, view, threshold))] += 1
        tables[view] = table
        for target, field in TARGETS.items():
            row = dict(review=review, view=view, target=target, group=group, n_records=len(a),
                       r_final=sum(r["label"] for r in full["a"]), r_ta=sum(r["label_ta"] for r in full["a"]))
            for side in ("a", "b"):
                own = metrics(full[side], view, field, threshold)
                pair = metrics(paired[side], view, field, threshold)
                row.update({f"{name}_{side}": value for name, value in own.items()})
                row.update({f"paired_{name}_{side}": value for name, value in pair.items()})
                row[f"excluded_{side}"] = len(a) - own["n"]
                row[f"paired_lost_{side}"] = own["n"] - pair["n"]
                row.update({f"{name}_{side}": value for name, value in own_auc[side].items()})
                row.update({f"paired_{name}_{side}": value for name, value in paired_auc[side].items()})
            for name in ("sensitivity", "positive_share", "fn", "positives"):
                row[f"{name}_diff"] = difference(row[f"paired_{name}_a"], row[f"paired_{name}_b"])
            row.update(kappa=kappa(table), discordant=table[1] + table[2], paired_n=sum(table))
            rows.append(row)
    return rows, tables


def bootstrap(rows, indices, statistic):
    if not rows:
        return None, None
    r = np.array([row["paired_r_a"] for row in rows], dtype=float)
    delta = np.array([row["paired_tp_b"] - row["paired_tp_a"] for row in rows], dtype=float)
    if statistic == "mean":
        delta = np.divide(delta, r, out=np.zeros_like(delta), where=r > 0)
        r = (r > 0).astype(float)
    denominators = r[indices].sum(axis=1)
    numerators = delta[indices].sum(axis=1)
    valid = denominators > 0
    if not valid.any():
        return None, None
    return tuple(float(x) for x in np.percentile(numerators[valid] / denominators[valid], [2.5, 97.5]))


def summarize(rows, stratum, view, target, indices, tables):
    result = dict(stratum=stratum, view=view, target=target, n_reviews=len(rows),
                  n_evaluable=sum(row["paired_r_a"] > 0 for row in rows))
    for side in ("a", "b"):
        total = {name: sum(row[f"paired_{name}_{side}"] for row in rows)
                 for name in ("n", "r", "tp", "fn", "positives")}
        y95 = [row[f"paired_y95_{side}"] for row in rows if row[f"paired_y95_{side}"] is not None]
        n, k = len(y95), sum(y95)
        result.update({
            f"pooled_sensitivity_{side}": divide(total["tp"], total["r"]),
            f"mean_sensitivity_{side}": aggregate(row[f"paired_sensitivity_{side}"] for row in rows),
            f"pi95_{side}": divide(k, n),
            f"pi95_lower_{side}": None if not n else (float(beta.ppf(.05, k, n - k + 1)) if k else 0.0),
            f"fn_{side}": total["fn"],
            f"pooled_positive_share_{side}": divide(total["positives"], total["n"]),
            f"mean_positive_share_{side}": aggregate(row[f"paired_positive_share_{side}"] for row in rows),
            f"positives_{side}": total["positives"],
            f"median_auc_{side}": aggregate((row[f"paired_auc_{side}"] for row in rows), np.median),
        })
    for name in ("pooled_sensitivity", "mean_sensitivity", "fn", "pooled_positive_share", "mean_positive_share"):
        result[f"{name}_diff"] = difference(result[f"{name}_a"], result[f"{name}_b"])
    for name in ("pooled_positive_share", "mean_positive_share"):
        a, b = result[f"{name}_a"], result[f"{name}_b"]
        result[f"{name}_ratio"] = divide(b, a) if a is not None and b is not None else None
    for statistic in ("pooled", "mean"):
        low, high = bootstrap(rows, indices, statistic)
        result[f"{statistic}_sensitivity_diff_low"] = low
        result[f"{statistic}_sensitivity_diff_high"] = high
    result["flips_a95_below_b"] = sum(row["paired_y95_a"] == 1 and row["paired_y95_b"] == 0 for row in rows)
    result["flips_b95_below_a"] = sum(row["paired_y95_b"] == 1 and row["paired_y95_a"] == 0 for row in rows)
    result["median_auc_diff"] = aggregate((difference(row["paired_auc_a"], row["paired_auc_b"]) for row in rows), np.median)
    pooled_table = [sum(tables[row["review"]][view][i] for row in rows) for i in range(4)]
    result["pooled_kappa"] = kappa(pooled_table)
    result["median_kappa"] = aggregate((row["kappa"] for row in rows), np.median)
    return result


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def markdown(rows):
    def cell(value):
        if value is None:
            return ""
        if isinstance(value, float):
            return f"{value:.3f}"
        return str(value).replace("&", "&amp;").replace("<", "&lt;").replace("|", "&#124;").replace("\n", "<br>").replace("\r", "")

    blocks = []
    for stratum in dict.fromkeys(row["stratum"] for row in rows):
        selected = [row for row in rows if row["stratum"] == stratum]
        fields = [name for name in selected[0] if name != "stratum"]
        lines = [f"## {cell(stratum)}", "", "| " + " | ".join(fields) + " |",
                 "| " + " | ".join("---" for _ in fields) + " |"]
        lines += ["| " + " | ".join(cell(row[name]) for name in fields) + " |" for row in selected]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def contrast(a, b, label_a, label_b, out, threshold=.3, groups=None, master_seed=20260719):
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be finite and in [0, 1]")
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"{out}: output directory must be empty")
    scores_a, scores_b = read_scores(a), read_scores(b)
    reviews = sorted(scores_a.keys() & scores_b.keys())
    group_map = read_groups(groups, reviews)
    per_review, tables = [], {}
    for review in reviews:
        ra, rb = scores_a[review], scores_b[review]
        if ra.keys() != rb.keys():
            raise ValueError(f"{a} / {b}: review {review}: record ids differ")
        for key in ra:
            for field in ("label", "label_ta", "has_abstract"):
                if ra[key][field] != rb[key][field]:
                    raise ValueError(f"{a} / {b}: review {review}, id {key}: {field} differs")
        rows, tables[review] = review_rows(review, ra, rb, group_map.get(review, ""), threshold)
        per_review.extend(rows)
    final_counts = {review: sum(row["label"] for row in scores_a[review].values()) for review in reviews}
    strata = [("all", reviews), ("r_final<20", [r for r in reviews if final_counts[r] < 20]),
              ("r_final>=20", [r for r in reviews if final_counts[r] >= 20])]
    if groups is not None:
        strata += [("group:" + group, [r for r in reviews if group_map[r] == group])
                   for group in sorted({group_map[r] for r in reviews})]
    rng = np.random.default_rng(np.random.SeedSequence(master_seed, spawn_key=(zlib.crc32(b"contrast"),)))
    summary = []
    for stratum, members in strata:
        count = len(members)
        indices = rng.integers(count, size=(2000, count))
        member_set = set(members)
        for view in VIEWS:
            for target in TARGETS:
                rows = [row for row in per_review if row["review"] in member_set and row["view"] == view and row["target"] == target]
                summary.append(summarize(rows, stratum, view, target, indices, tables))
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[2],
                              capture_output=True, text=True, check=True).stdout.strip()
    manifest = dict(inputs={"a": {"path": str(a), "sha256": dataset.sha256(a)},
                            "b": {"path": str(b), "sha256": dataset.sha256(b)}},
                    label_a=label_a, label_b=label_b, threshold=threshold, master_seed=master_seed,
                    n_reviews=len(reviews), reviews_only_a=sorted(scores_a.keys() - scores_b.keys()),
                    reviews_only_b=sorted(scores_b.keys() - scores_a.keys()), git_revision=revision,
                    versions=dict(numpy=np.__version__, scipy=scipy.__version__, Python=platform.python_version()))
    if groups is not None:
        manifest["inputs"]["groups"] = dict(path=str(groups), sha256=dataset.sha256(groups))
    for side, scores in (("a", scores_a), ("b", scores_b)):
        manifest[f"no_output_{side}"] = sum(row["p"] is None for records in scores.values() for row in records.values())
        manifest[f"compared_no_output_{side}"] = sum(row["p"] is None for r in reviews for row in scores[r].values())
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "per_review.csv", per_review, PER_REVIEW_FIELDS)
    write_csv(out / "summary.csv", summary, list(summary[0]))
    (out / "summary.md").write_text(markdown(summary), encoding="utf-8")
    dataset.json_write(out / "manifest.json", manifest)
    print(markdown([row for row in summary if row["stratum"] == "all"]), end="")
    return per_review, summary, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("a", "b", "label-a", "label-b", "out"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--threshold", type=float, default=.3)
    parser.add_argument("--groups")
    parser.add_argument("--master-seed", type=int, default=20260719)
    contrast(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()

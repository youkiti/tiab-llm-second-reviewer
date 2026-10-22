"""Effort of a perfect ranking that finds every positive before the spend stopping test (post hoc).

Added after the external-validation results were seen; post hoc arithmetic.
Under a perfect ranking, every abstract-stage positive (r_ta) is read first. One stopping
test on the remaining U = N - r_ta records then needs m_min(U, k0(r_ta), level) records
(target recall 0.95). The primary level is 0.025, the level of the first test under spend
(PROTOCOL.md 10.2: test t at 0.05 / 2**t); 0.05, a single unspent test, is reported for
reference. Effort (read fraction) = (r_ta + m) / N. This is not a lower bound for every
ranking: a procedure that tests before it has found every positive (within the same k0 band,
or when k0 exceeds U) can stop with less reading. It describes the scenario in which a
perfect ranking reads all positives first and then stops at its first test.
Effort counts each read record for two people, as strategies 2 and 3 do (two humans on all
records = 1.0); one human reading the same records costs half. The test stops only when the
sample holds no positive, so with an imperfect human whose specificity is sp, the chance that
none of the m sampled negatives is misjudged positive is sp**m; this is reported for
sp = 0.80, 0.98 and 0.995, assuming errors independent across records with a constant
rate (the human's misses among the r_ta positives are ignored). With sp of 0.98 or lower the
first test almost never passes; at 0.995 it passes in a minority of reviews with small m.
This covers the first test only: under spend a failed test moves its sample to the read set
and later tests can use smaller samples, which this script does not simulate. Input under --root: searchbench-20261001/datasets/searchbench-191-v2/reviews.jsonl
and searchbench-20261001/stage5-ex014513/reviews189.txt. Writes bound.csv and manifest.json.
"""

import argparse
import csv
import hashlib
import json
import statistics
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "simulation"))
from tiab_sim.stopping import k0, m_min  # noqa: E402

LEVELS = (("spend_first_0.025", Fraction(1, 40)), ("single_0.05", Fraction(1, 20)))
BANDS = ((0, 18), (19, 37), (38, 56), (57, None))
SPECIFICITIES = (0.80, 0.98, 0.995)


def load(root):
    ids_path = root / "searchbench-20261001/stage5-ex014513/reviews189.txt"
    reviews_path = root / "searchbench-20261001/datasets/searchbench-191-v2/reviews.jsonl"
    ids = ids_path.read_text(encoding="utf-8").split()
    if len(ids) != 189 or len(set(ids)) != 189:
        raise ValueError(f"{ids_path}: expected 189 distinct review ids")
    rows = {}
    with reviews_path.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            rows[row["review"]] = row
    missing = set(ids) - rows.keys()
    if missing:
        raise ValueError(f"{reviews_path}: missing {sorted(missing)}")
    return [rows[i] for i in ids], (ids_path, reviews_path)


def sample_size(row, level):
    n = row["n_records"]
    r_ta = row["r_ta"]
    if n <= 0 or not 0 <= r_ta <= n:
        raise ValueError(f"invalid counts for {row['review']}")
    u = n - r_ta
    return m_min(u, k0(r_ta), level) if u > 0 else 0


def bound(row, level):
    return (row["r_ta"] + sample_size(row, level)) / row["n_records"]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, required=True, help="simulation/results directory")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    args = parser.parse_args()
    rows, paths = load(args.root)
    values = []
    summaries = {}
    for name, level in LEVELS:
        effort = []
        for row in rows:
            value = bound(row, level)
            effort.append(value)
            values.append((name, row["review"], row["r_ta"], row["n_records"], value))
        q1, _, q3 = statistics.quantiles(effort, n=4, method="exclusive")
        summary = {
            "reviews": len(effort),
            "median": statistics.median(effort),
            "q1": q1,
            "q3": q3,
            "share_ge_0_5": sum(e >= 0.5 for e in effort) / len(effort),
            "bands": {},
        }
        for lo, hi in BANDS:
            band = [bound(row, level) for row in rows if row["r_ta"] >= lo and (hi is None or row["r_ta"] <= hi)]
            summary["bands"][f"{lo}-{'' if hi is None else hi}"] = {"n": len(band), "median": statistics.median(band)}
        summary["one_human_median"] = statistics.median(e / 2 for e in effort)
        sizes = [sample_size(row, level) for row in rows]
        summary["sample_size_median"] = statistics.median(sizes)
        summary["no_false_positive"] = {}
        for sp in SPECIFICITIES:
            probability = [sp ** m for m in sizes]
            summary["no_false_positive"][str(sp)] = {
                "median": statistics.median(probability),
                "reviews_gt_0_5": sum(p > 0.5 for p in probability),
            }
        summaries[name] = summary
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "bound.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("level", "review", "r_ta", "n_records", "effort_lower_bound"))
        writer.writerows(values)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent,
                            capture_output=True, text=True, check=True).stdout.strip()
    manifest = {
        "commit": commit,
        "post_hoc": True,
        "inputs": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        "summary": summaries,
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    main()

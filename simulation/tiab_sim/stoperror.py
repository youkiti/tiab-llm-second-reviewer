"""Descriptive Monte Carlo estimates of repeated stopping error and workload.

"Premature" uses the screening label (y), the label the test controls
(PROTOCOL.md 10.2 item 1), not final inclusion.
"""

import argparse
import csv
import json
import math
import sys
from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter

from . import runner


# v0 placeholder stress grid for PROTOCOL.md 14.2.
GRID = tuple(replace(runner.BASE,
                     scenario_id=f"stoperr_r{r}_auc{auc:.2f}_se{se:.2f}",
                     n=10000, p=r / 10000, auc=auc, se=se, sp=0.90)
             for r in (20, 50, 100, 300)
             for auc in (0.55, 0.75, 0.90) for se in (0.80, 0.95))
RETESTS = ("redraw", "cumulative", "single", "spend")
ARMS = ("priority_fixed", "low_fixed")
SUMMARY_COLUMNS = (
    "scope", "scenario_id", "arm", "retest", "runs", "premature_rate",
    "premature_mcse", "miss_rate", "stop_rate", "exhausted_rate",
    "mean_workload_fraction", "mean_n_tests", "mean_sensitivity",
    "max_premature_rate", "max_premature_scenario",
)


def _key(row):
    return row["scenario_id"], row["retest"], int(row["rep"]), row["arm"]


def read_runs(path):
    """Check the schema and retain the last row per run key."""
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != list(runner.COLUMNS):
            raise ValueError("existing CSV header does not match run columns")
        return {_key(row): row for row in reader}


def run_grid(scenarios, reps, out_dir):
    """Append missing units with paired streams (PROTOCOL.md 14.3, 19)."""
    if reps < 1:
        raise ValueError("reps must be >= 1")
    scenarios = list(scenarios)
    out_dir = Path(out_dir)
    path = out_dir / "runs.csv"
    seen = read_runs(path) if path.exists() else {}
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = dict(grid=[asdict(s) for s in scenarios], reps=reps,
                    master_seed=runner.MASTER_SEED, arms=ARMS, retest_rules=RETESTS,
                    git_revision=runner.git_revision())
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    has_header = path.exists()
    written = 0
    start = perf_counter()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=runner.COLUMNS)
        if not has_header:
            writer.writeheader()
            handle.flush()
        for scenario in scenarios:
            for retest in RETESTS:
                current = replace(scenario, retest=retest)
                for rep in range(reps):
                    missing = tuple(arm for arm in ARMS
                                    if (scenario.scenario_id, retest, rep, arm) not in seen)
                    if missing:
                        for row in runner.run_one(current, rep, runner.MASTER_SEED, missing):
                            writer.writerow(row)
                            handle.flush()
                            seen[_key(row)] = row
                            written += 1
                print(f"{scenario.scenario_id}/{retest}: {reps} reps done, "
                      f"{written} rows written, {perf_counter() - start:.2f}s", flush=True)
    return written


def summary_rows(rows):
    """Summarize unique runs; maximum ties use lexical scenario order."""
    unique = {_key(row): row for row in rows}
    groups = {}
    for row in unique.values():
        groups.setdefault((row["scenario_id"], row["arm"], row["retest"]), []).append(row)
    result, aggregates = [], {}
    for (sid, arm, retest), runs in sorted(groups.items()):
        n = len(runs)
        premature = sum(int(r["stopped_by_test"]) == 1 and int(r["y"]) == 0
                        for r in runs) / n
        row = dict(scope="scenario", scenario_id=sid, arm=arm, retest=retest, runs=n,
                   premature_rate=premature, premature_mcse=math.sqrt(premature * (1 - premature) / n),
                   miss_rate=sum(int(r["y"]) == 0 for r in runs) / n,
                   stop_rate=sum(int(r["stopped_by_test"]) for r in runs) / n,
                   exhausted_rate=sum(int(r["exhausted"]) for r in runs) / n)
        for field in ("workload_fraction", "n_tests", "sensitivity"):
            row["mean_" + field] = sum(float(r[field]) for r in runs) / n
        result.append(row)
        aggregates.setdefault((arm, retest), []).append(row)
    for (arm, retest), scenarios in sorted(aggregates.items()):
        worst = max(scenarios, key=lambda r: r["premature_rate"])
        result.append(dict(scope="maximum", scenario_id="all", arm=arm, retest=retest,
                           runs=sum(r["runs"] for r in scenarios),
                           max_premature_rate=worst["premature_rate"],
                           max_premature_scenario=worst["scenario_id"]))
    return [{key: row.get(key, "") for key in SUMMARY_COLUMNS} for row in result]


def summarize(out_dir, markdown=False):
    """Write summary.csv and print CSV or a Markdown table."""
    out_dir = Path(out_dir)
    rows = summary_rows(read_runs(out_dir / "runs.csv").values())
    with (out_dir / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    if markdown:
        print("| " + " | ".join(SUMMARY_COLUMNS) + " |")
        print("| " + " | ".join("---" for _ in SUMMARY_COLUMNS) + " |")
        for row in rows:
            print("| " + " | ".join(str(row[k]) for k in SUMMARY_COLUMNS) + " |")
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=SUMMARY_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description=__doc__)
    if argv and argv[0] == "summarize":
        parser.add_argument("out")
        parser.add_argument("--markdown", action="store_true")
        args = parser.parse_args(argv[1:])
        summarize(args.out, args.markdown)
        return
    parser.add_argument("--reps", type=int, default=2500)
    parser.add_argument("--out", required=True)
    parser.add_argument("--grid", choices=("stress", "tiny"), default="stress",
                        help="tiny is a computational test only")
    args = parser.parse_args(argv)
    if args.reps < 1:
        parser.error("reps must be >= 1")
    scenarios = GRID if args.grid == "stress" else (
        replace(runner.BASE, scenario_id="stoperr_tiny", n=200, p=0.10, auc=0.55),)
    start = perf_counter()
    written = run_grid(scenarios, args.reps, args.out)
    print(f"Wrote {written} rows in {perf_counter() - start:.2f}s", flush=True)


if __name__ == "__main__":
    main()

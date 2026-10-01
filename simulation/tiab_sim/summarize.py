"""Scenario/arm success and workload summaries (PROTOCOL.md 9.3, 12, 15.2)."""

import argparse
import csv
from pathlib import Path
from statistics import mean, median

from scipy.stats import beta


def lower_limit(x: int, n: int, alpha: float = 0.05) -> float:
    """One-sided Clopper-Pearson lower limit (PROTOCOL.md 12.1, 15.2)."""
    return 0.0 if x == 0 else float(beta.ppf(alpha, x, n - x + 1))


def summarize_rows(rows: list[dict]) -> list[dict]:
    """Summarize independent synthetic runs per scenario (14.2, 15.2)."""
    groups = {}
    for row in rows:
        groups.setdefault((row["scenario_id"], row["arm"]), []).append(row)
    summaries = []
    for (scenario_id, arm), group in groups.items():
        result = dict(scenario_id=scenario_id, arm=arm)
        for field in ("n", "p", "se", "sp", "auc", "n_pos", "n_neg", "c1", "c2"):
            result[field] = float(group[0][field]) if field not in ("n", "n_pos", "n_neg") else int(group[0][field])
        runs = len(group)
        successes = sum(int(row["y"]) for row in group)
        result.update(runs=runs, pi_hat=successes / runs,
                      lcl95=lower_limit(successes, runs), premature_rate=1 - successes / runs)
        for source, suffix in (("sensitivity", "sensitivity"), ("workload_fraction", "workload")):
            values = [float(row[source]) for row in group]
            result[f"mean_{suffix}"] = mean(values)
            result[f"median_{suffix}"] = median(values)
        result["stop_rate"] = mean(int(row["stopped_by_test"]) for row in group)
        result["exhausted_rate"] = mean(int(row["exhausted"]) for row in group)
        adaptive = [row for row in group if row["sel_cat"] not in (None, "")]
        for field in ("cat_agree_rate", "danger_rate", "fallback_rate", "single_rate"):
            result[field] = ""
        if adaptive:
            result["cat_agree_rate"] = mean(int(row["sel_cat"]) == int(row["true_cat"]) for row in adaptive)
            result["danger_rate"] = mean(int(row["sel_cat"]) in (0, 1, 2) and
                                         int(row["sel_cat"]) > int(row["true_cat"]) for row in adaptive)
            result["fallback_rate"] = mean(int(row["sel_cat"]) == 3 for row in adaptive)
            result["single_rate"] = mean(int(row["sel_single"]) for row in adaptive)
        summaries.append({key: round(value, 4) if isinstance(value, float) else value
                          for key, value in result.items()})
    return summaries


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs_csv")
    parser.add_argument("--out")
    parser.add_argument("--markdown", action="store_true")
    args = parser.parse_args(argv)
    path = Path(args.runs_csv)
    out = Path(args.out) if args.out else path.with_name("summary.csv")
    text_fields = {"scenario_id", "arm", "sel_spanned", "safety_order", "stop_rule",
                   "trigger", "retest", "low_procedure", "rank_shape", "target_recall", "alpha", "procedure"}
    int_fields = {"n", "n_pos", "n_neg", "draws", "plateau_steps", "master_seed", "rep",
                  "r", "true_cat", "sel_cat", "sel_single", "audit_n", "tp", "fn", "y",
                  "unique_human", "n_tests", "stopped_by_test", "exhausted",
                  "calib_batch", "calib_n", "calib_pos", "spot_n", "audit_census", "y90", "hybrid_cut",
                  "r_final", "tp_final", "y_final", "y90_final", "advanced"}
    with path.open(newline="", encoding="utf-8") as handle:
        rows = [{key: value if key in text_fields or value == "" else
                 int(value) if key in int_fields else float(value)
                 for key, value in row.items()} for row in csv.DictReader(handle)]
    summaries = summarize_rows(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as handle:
        if summaries:
            writer = csv.DictWriter(handle, fieldnames=list(summaries[0]))
            writer.writeheader()
            writer.writerows(summaries)
    print(f"Wrote {len(summaries)} summary rows to {out}")
    if args.markdown:
        columns = ("scenario_id", "arm", "runs", "pi_hat", "lcl95", "mean_workload",
                   "cat_agree_rate", "danger_rate", "fallback_rate")
        print("| " + " | ".join(columns) + " |")
        print("| " + " | ".join("---" for _ in columns) + " |")
        for row in summaries:
            print("| " + " | ".join(str(row[key]) for key in columns) + " |")


if __name__ == "__main__":
    main()

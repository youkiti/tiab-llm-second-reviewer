"""Estimation-only replay questions (PROTOCOL.md 9.3, 15.5, 15.7).

spend is fixed by PROTOCOL.md 10.2 item 1 (v1.15); other re-test rules
and the historical hybrid cut remain available to reproduce explorations.
"""

import argparse
import csv
import hashlib
import io
import json
import platform
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import numpy as np
import scipy
from scipy.stats import beta

from . import compare, runner
from .checked import checked_rows
from .estimate import category_of
from .replay import load_scores

RULES = dict(redraw="protocol_v0", cumulative="protocol_cumulative",
             single="protocol_single", spend="protocol_spend")
AVAILABLE_RULES = dict(RULES, spend_exact="protocol_spend_exact", confseq="protocol_confseq")
ARMS = ("low_fixed", "priority_fixed", "adaptive_stratified")
CONFIDENCE = 0.9875
CELL_COLUMNS = ("review", "chunk_start", "chunk_reps", "rule", "arm", "n", "r", "r_final",
                "reps", "stopped", "premature", "premature_final", "exhausted",
                "sum_workload", "sum_unique_human", "sum_n_tests", "elapsed_s")
THEORY = dict(single="one test at level α", spend="levels α/2^j sum to less than α",
              redraw="no proof that the whole procedure keeps α",
              cumulative="no proof that the whole procedure keeps α",
              spend_exact="levels α/2^j sum to less than α; a sample with positives may still reject",
              confseq="one confidence sequence at level α, valid at every look")


def _write(path, rows, markdown=False, columns=None):
    rows = [compare._blank_undefined(row) for row in rows]
    columns = columns or (list(rows[0]) if rows else [])
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    if markdown:
        print("| " + " | ".join(columns) + " |")
        print("| " + " | ".join("---" for _ in columns) + " |")
        for row in rows:
            print("| " + " | ".join(str(row[key]) for key in columns) + " |")


def _scores(path, reviews_file=None):
    scores = load_scores(path)
    if reviews_file:
        requested = set(Path(reviews_file).read_text(encoding="utf-8").split())
        if requested - scores.keys():
            raise ValueError("unknown review ids in reviews-file")
        scores = {key: value for key, value in scores.items() if key in requested}
        if not scores:
            raise ValueError("reviews-file selects no reviews")
    return scores


def read_cells(path, repair=False):
    """Last row wins; ignore an interrupted final append (PROTOCOL.md 19)."""
    path = Path(path)
    if not path.exists():
        return []
    data = path.read_bytes()
    if not data:
        return []
    if not data.endswith(b"\n"):
        data = data[:data.rfind(b"\n") + 1]
        print("Notice: dropped truncated final line from cells.csv", flush=True)
        if repair:
            path.write_bytes(data)
    reader = csv.DictReader(io.StringIO(data.decode("utf-8")))
    if reader.fieldnames != list(CELL_COLUMNS):
        raise ValueError("cells.csv header does not match")
    unique = {}
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("malformed cells.csv row")
        unique[row["review"], int(row["chunk_start"]), row["rule"], row["arm"]] = row
    return list(unique.values())


def run_unit(scores, review, start, count, threshold, missing, master_seed, draws, rules=None):
    """Aggregate replay outcomes without retaining full runs (PROTOCOL.md 10.2, 19)."""
    rules = RULES if rules is None else rules
    begun = perf_counter()
    cells = {}
    for rep in range(start, start + count):
        scenarios, datasets = compare.build_replay_set(
            {review: scores[review]}, threshold, master_seed, rep, draws, missing=missing)
        scenario = scenarios[0]
        for rule, config in rules.items():
            for row in runner.run_one(replace(scenario, **compare.CONFIGS[config]),
                                      rep, master_seed, ARMS, dataset=datasets[scenario.scenario_id]):
                key = rule, row["arm"]
                if key not in cells:
                    cells[key] = dict(review=review, chunk_start=start, chunk_reps=count,
                        rule=rule, arm=row["arm"], n=row["n"], r=row["r"], r_final=row["r_final"],
                        reps=0, stopped=0, premature=0 if row["r"] else "",
                        premature_final=0 if row["r_final"] else "", exhausted=0,
                        sum_workload=0.0, sum_unique_human=0, sum_n_tests=0)
                cell = cells[key]
                cell["reps"] += 1
                cell["stopped"] += int(row["stopped_by_test"])
                for field, positive, outcome in (("premature", "r", "y"),
                                                  ("premature_final", "r_final", "y_final")):
                    if row[positive]:
                        cell[field] += int(bool(row["stopped_by_test"]) and int(row[outcome]) == 0)
                cell["exhausted"] += int(row["exhausted"])
                for target, source in (("sum_workload", "workload_fraction"),
                                       ("sum_unique_human", "unique_human"), ("sum_n_tests", "n_tests")):
                    cell[target] += row[source]
    elapsed = perf_counter() - begun
    return [dict(cell, elapsed_s=elapsed) for cell in cells.values()]


def _initialize(path, reviews_file, options):
    global _WORKER_SCORES, _WORKER_OPTIONS
    _WORKER_SCORES = _scores(path, reviews_file)
    _WORKER_OPTIONS = options


def _worker(unit):
    return run_unit(_WORKER_SCORES, *unit, **_WORKER_OPTIONS)


def stoprule_run(args):
    """Freeze inputs and append completed work units (PROTOCOL.md 19)."""
    if min(args.reps, args.chunk, args.workers, args.draws) < 1 or not 0 <= args.threshold <= 1:
        raise ValueError("reps, chunk, workers, draws must be positive; threshold must be in [0, 1]")
    names = [name.strip() for name in args.rules.split(",")]
    if any(name not in AVAILABLE_RULES for name in names):
        raise ValueError("unknown rule in --rules")
    rules = {name: AVAILABLE_RULES[name] for name in names}
    scores = _scores(args.scores, args.reviews_file)
    def digest(path):
        with Path(path).open("rb") as handle:
            return hashlib.file_digest(handle, "sha256").hexdigest()
    frozen = dict(scores_file=Path(args.scores).name, scores_sha256=digest(args.scores),
                  threshold=args.threshold, missing=args.missing, reps=args.reps, chunk=args.chunk,
                  master_seed=args.master_seed, draws=args.draws, rules=rules, arms=list(ARMS),
                  configs={rule: compare.CONFIGS[config] for rule, config in rules.items()},
                  reviews_file=Path(args.reviews_file).name if args.reviews_file else None,
                  reviews_file_sha256=digest(args.reviews_file) if args.reviews_file else None,
                  reviews=len(scores), records=sum(len(s.p) for s in scores.values()),
                  review_ids=list(scores))
    out = Path(args.out)
    manifest_path = out / "manifest.json"
    invocations = []
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        invocations = old.pop("invocations", [])
        if old != frozen:
            raise ValueError("existing manifest.json differs from requested experiment")
    elif (out / "cells.csv").exists():
        raise ValueError("cells.csv exists without manifest.json")
    out.mkdir(parents=True, exist_ok=True)
    invocation = dict(git_revision=runner.git_revision(), versions=dict(python=platform.python_version(),
                      numpy=np.__version__, scipy=scipy.__version__), workers=args.workers,
                      start_time=datetime.now(timezone.utc).isoformat(), end_time=None)
    invocations.append(invocation)
    def save():
        manifest_path.write_text(json.dumps(dict(frozen, invocations=invocations), indent=2) + "\n",
                                 encoding="utf-8")
    save()
    try:
        present = {(r["review"], int(r["chunk_start"]), r["rule"], r["arm"])
                   for r in read_cells(out / "cells.csv", repair=True)}
        units = [(review, start, min(args.chunk, args.reps - start)) for review in scores
                 for start in range(0, args.reps, args.chunk)
                 if not all((review, start, rule, arm) in present for rule in rules for arm in ARMS)]
        if not units:
            print("Nothing to do: all work units are complete.", flush=True)
            return
        options = dict(threshold=args.threshold, missing=args.missing,
                       master_seed=args.master_seed, draws=args.draws, rules=rules)
        pool = None
        if args.workers > 1:
            pool = ProcessPoolExecutor(args.workers, initializer=_initialize,
                                       initargs=(args.scores, args.reviews_file, options))
            futures = [pool.submit(_worker, unit) for unit in units]
            results = (future.result() for future in as_completed(futures))
        else:
            results = (run_unit(scores, *unit, **options) for unit in units)
        try:
            path = out / "cells.csv"
            header = not path.exists() or path.stat().st_size == 0
            with path.open("a", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=CELL_COLUMNS)
                if header:
                    writer.writeheader()
                    handle.flush()
                for i, rows in enumerate(results, 1):
                    writer.writerows(rows)
                    handle.flush()
                    row = rows[0]
                    print(f"unit {i}/{len(units)} {row['review']} reps {row['chunk_start']}–"
                          f"{row['chunk_start'] + row['chunk_reps'] - 1}: {row['elapsed_s']:.2f}s", flush=True)
        finally:
            if pool is not None:
                pool.shutdown()
    finally:
        invocation["end_time"] = datetime.now(timezone.utc).isoformat()
        save()


def upper_limit(k, n):
    """One-sided Clopper–Pearson limit, estimation only (PROTOCOL.md 15.5)."""
    return 1.0 if k == n else float(beta.ppf(CONFIDENCE, k + 1, n - k))


def _distribution(values, prefix=""):
    values = list(values)
    return {prefix + name: float(function(values)) if values else ""
            for name, function in (("maximum", np.max), ("mean", np.mean),
                                   ("median", np.median), ("p90", lambda v: np.percentile(v, 90)))}


def recommend(rules, reps, cells):
    """Mechanical rule fixed before results in experiment_plan_searchbench.md 7.1.

    Estimation only (PROTOCOL.md 15.5); no discretionary promotion of failed rules.
    """
    qualified = [r for r in rules if r["qualifies"]]
    winner = min(qualified, key=lambda r: (r["workload_adaptive"], r["mean"])) if qualified else None
    return dict(recommended=winner["rule"] if winner else None,
                reason=None if winner else "no rule keeps every cell's upper limit at or below 0.05",
                reps=reps, cells=cells, confidence=CONFIDENCE,
                rules=[{k: r[k] for k in ("rule", "cells_over", "qualifies", "workload_adaptive", "mean")}
                       for r in rules])


def stoprule_summarize(directory, markdown=False, allow_partial=False):
    """Summarize stopped-and-premature counts over all reps (PROTOCOL.md 10.2, 15.5)."""
    out = Path(directory)
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    selected_rules = manifest.get("rules", RULES)
    groups = {}
    for row in read_cells(out / "cells.csv"):
        if row["review"] not in manifest["review_ids"] or row["rule"] not in selected_rules or row["arm"] not in ARMS:
            raise ValueError("unknown cell key")
        groups.setdefault((row["review"], row["rule"], row["arm"]), []).append(row)
    totals, present_reps = [], {}
    for review in manifest["review_ids"]:
        sets = []
        for rule in selected_rules:
            for arm in ARMS:
                rows = groups.get((review, rule, arm), [])
                seen = set()
                for row in rows:
                    start, count = int(row["chunk_start"]), int(row["chunk_reps"])
                    if (start not in range(0, manifest["reps"], manifest["chunk"]) or
                            count != min(manifest["chunk"], manifest["reps"] - start) or
                            int(row["reps"]) != count):
                        raise ValueError("invalid chunk range or replication count")
                    seen.update(range(start, start + count))
                sets.append(seen)
                if rows:
                    if len({(r["n"], r["r"], r["r_final"]) for r in rows}) != 1:
                        raise ValueError("inconsistent review counts")
                    total = dict(rule=rule, review=review, arm=arm,
                                 **{k: int(rows[0][k]) for k in ("n", "r", "r_final")})
                    for key in ("reps", "stopped", "premature", "sum_workload", "sum_n_tests"):
                        total[key] = sum(float(r[key]) for r in rows) if rows[0][key] != "" else ""
                    totals.append(total)
        if any(s != sets[0] for s in sets):
            raise ValueError("partial data requires the same replications for every rule and arm")
        if not allow_partial and sets[0] != set(range(manifest["reps"])):
            raise ValueError("review lacks required replications; use --allow-partial")
        present_reps[review] = len(sets[0])
    partial = any(n != manifest["reps"] for n in present_reps.values())
    status = "partial: only present replications used" if partial else "complete"
    cells = []
    for total in totals:
        if total["r"] < 1:
            continue
        k, n = int(total["premature"]), int(total["reps"])
        upper = upper_limit(k, n)
        cells.append(dict(**{key: total[key] for key in ("rule", "review", "arm", "n", "r", "r_final")},
                          reps=n, stopped=int(total["stopped"]), premature=k, premature_rate=k / n,
                          upper=upper, over=int(upper > .05), mean_workload=total["sum_workload"] / n,
                          mean_n_tests=total["sum_n_tests"] / n, status=status))
    rules = []
    for rule in selected_rules:
        selected = [c for c in cells if c["rule"] == rule]
        over = sum(c["over"] for c in selected)
        row = dict(rule=rule, cells=len(selected), cells_over=over, qualifies=int(over == 0),
                   **_distribution(c["premature_rate"] for c in selected))
        for arm in ARMS:
            row.update(_distribution((c["premature_rate"] for c in selected if c["arm"] == arm), arm + "_"))
            values = [t["sum_workload"] / t["reps"] for t in totals if t["rule"] == rule and t["arm"] == arm]
            row["workload_adaptive" if arm == "adaptive_stratified" else "workload_" + arm] = (
                float(np.mean(values)) if values else "")
        row.update(theory=THEORY[rule], status=status)
        rules.append(row)
    if not totals:
        raise ValueError("no replications present")
    recommendation = recommend(rules, present_reps if partial else manifest["reps"], len(cells) // len(selected_rules))
    recommendation.update(status=status)
    _write(out / "cells_summary.csv", cells, markdown, columns=(
        "rule", "review", "arm", "n", "r", "r_final", "reps", "stopped", "premature",
        "premature_rate", "upper", "over", "mean_workload", "mean_n_tests", "status"))
    _write(out / "rules.csv", rules, markdown)
    (out / "recommendation.json").write_text(json.dumps(recommendation, indent=2) + "\n", encoding="utf-8")


def _runs(directory):
    rows = compare._read_csv(Path(directory) / "runs.csv")
    return list({(r["config"], r["scenario_id"], int(r["rep"]), r["arm"]): r for r in rows}.values())


def prevalence_rows(rows):
    """Only the requested prevalence indicators (PROTOCOL.md 9.3)."""
    oracle = {(r["config"], r["scenario_id"], r["rep"]): float(r["workload_fraction"])
              for r in rows if r["arm"] == "adaptive_oracle"}
    groups = {}
    for row in rows:
        if row["arm"] in ("adaptive_stratified", "adaptive_srs") and row["est_med"] != "":
            groups.setdefault((row["config"], row["arm"]), []).append(row)
    result = []
    for (config, arm), group in sorted(groups.items()):
        for stratum in ("all", "0", "1", "2"):
            selected = [r for r in group if stratum == "all" or int(r["true_cat"]) == int(stratum)]
            def avg(values):
                values = list(values)
                return float(np.mean(values)) if values else ""
            errors = [float(r["est_med"]) - int(r["r"]) / int(r["n"]) for r in selected]
            widths = [float(r["est_hi"]) - float(r["est_lo"]) for r in selected]
            keys = [(r["config"], r["scenario_id"], r["rep"]) for r in selected]
            if oracle and any(key not in oracle for key in keys):
                raise ValueError("missing paired adaptive_oracle run")
            result.append(dict(config=config, arm=arm, stratum=stratum, runs=len(selected),
                bias=avg(errors), mae=avg(abs(e) for e in errors),
                rmse=float(np.sqrt(np.mean(np.square(errors)))) if errors else "",
                coverage=avg(float(r["est_lo"]) <= int(r["r"]) / int(r["n"]) <= float(r["est_hi"])
                             for r in selected), mean_width=avg(widths),
                median_width=float(np.median(widths)) if widths else "",
                category_accuracy=avg(category_of(float(r["est_med"]), float(r["c1"]), float(r["c2"]))
                                      == int(r["true_cat"]) for r in selected),
                agreement=avg(int(r["sel_cat"]) == int(r["true_cat"]) for r in selected),
                danger_rate=avg(int(r["sel_cat"]) in (0, 1, 2) and int(r["sel_cat"]) > int(r["true_cat"])
                                for r in selected),
                safe_side_rate=avg(int(r["sel_cat"]) == 3 or int(r["sel_cat"]) < int(r["true_cat"])
                                   for r in selected),
                fallback_rate=avg(int(r["sel_cat"]) == 3 for r in selected),
                mean_workload=avg(float(r["workload_fraction"]) for r in selected),
                extra_workload=avg(float(r["workload_fraction"]) - oracle[key]
                                   for r, key in zip(selected, keys)) if oracle else ""))
    return result


def labels_rows(rows, scores, threshold):
    """Compare screening and final labels (PROTOCOL.md 7, 14.2, 15.7 item 8)."""
    reps, reviews, groups = {}, {}, {}
    for row in rows:
        sid = row["scenario_id"]
        reps.setdefault(sid, set()).add(int(row["rep"]))
        counts = int(row["r"]), int(row["r_final"])
        if sid in reviews and reviews[sid] != counts:
            raise ValueError("inconsistent review counts")
        reviews[sid] = counts
        groups.setdefault((row["config"], row["arm"]), []).append(row)
    if any(len(values) != 1 for values in reps.values()):
        raise ValueError("labels requires one replication per review")
    arms = []
    for (config, arm), group in sorted(groups.items()):
        selected = [r for r in group if int(r["r_final"]) >= 1]
        values = [float(r["sensitivity"]) - float(r["sensitivity_final"]) for r in selected]
        row = dict(config=config, arm=arm, reviews=len(values),
                   mean=float(np.mean(values)) if values else "", median=float(np.median(values)) if values else "",
                   minimum=min(values) if values else "", maximum=max(values) if values else "")
        row.update({f"p{q}": float(np.percentile(values, q)) if values else "" for q in (10, 25, 75, 90)})
        row.update(recall_ok_final_miss=sum(int(r["y"]) == 1 and int(r["y_final"]) == 0 for r in selected),
                   final_ok_recall_miss=sum(int(r["y"]) == 0 and int(r["y_final"]) == 1 for r in selected))
        arms.append(row)
    model = []
    for review, score in scores.items():
        valid = ~np.isnan(score.p)
        ta = score.label if score.label_ta is None else score.label_ta
        row = dict(review=review)
        for name, mask in (("final", score.label), ("excluded", ta & ~score.label)):
            count = int((mask & valid).sum())
            positive = int((mask & valid & (score.p >= threshold)).sum())
            row.update({name + "_n": count, name + "_positive": positive,
                        name + "_share": positive / count if count else ""})
        model.append(row)
    pooled, means = dict(review="pooled"), dict(review="review_mean")
    for name in ("final", "excluded"):
        for suffix in ("_n", "_positive"):
            pooled[name + suffix] = sum(r[name + suffix] for r in model)
            means[name + suffix] = float(np.mean([r[name + suffix] for r in model])) if model else ""
        pooled[name + "_share"] = pooled[name + "_positive"] / pooled[name + "_n"] if pooled[name + "_n"] else ""
        values = [r[name + "_share"] for r in model if r[name + "_share"] != ""]
        means[name + "_share"] = float(np.mean(values)) if values else ""
    model.extend((pooled, means))
    values = [final / ta for ta, final in reviews.values() if ta >= 1]
    ratio = dict(count=len(values), minimum=min(values) if values else "")
    ratio.update({f"p{q}": float(np.percentile(values, q)) if values else "" for q in (10, 25, 50, 75, 90)})
    ratio["maximum"] = max(values) if values else ""
    ratio.update({f"share_le_{cut}": float(np.mean(np.array(values) <= cut)) if values else ""
                  for cut in (0.2, 0.33, 0.5)})
    ratio["share_eq_1"] = float(np.mean(np.array(values) == 1)) if values else ""
    return arms, model, [ratio]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    stop = commands.add_parser("stoprule").add_subparsers(dest="action", required=True)
    run = stop.add_parser("run")
    for name in ("scores", "out"):
        run.add_argument("--" + name, required=True)
    run.add_argument("--reps", type=int, required=True)
    run.add_argument("--missing", choices=("as_is", "forced"), required=True)
    run.add_argument("--threshold", type=float, default=.3)
    run.add_argument("--reviews-file")
    run.add_argument("--rules", default=",".join(RULES))
    for name, default in (("chunk", 50), ("workers", 1), ("master-seed", runner.MASTER_SEED), ("draws", 10000)):
        run.add_argument("--" + name, type=int, default=default)
    summary = stop.add_parser("summarize")
    summary.add_argument("directory")
    summary.add_argument("--allow-partial", action="store_true")
    prevalence = commands.add_parser("prevalence")
    prevalence.add_argument("directory")
    labels = commands.add_parser("labels")
    labels.add_argument("--runs", dest="directory", required=True)
    labels.add_argument("--scores", required=True)
    labels.add_argument("--threshold", type=float, default=.3)
    checked = commands.add_parser("checked", description=checked_rows.__doc__)
    checked.add_argument("--runs", dest="directory", required=True)
    checked.add_argument("--ids", required=True)
    for command in (summary, prevalence, labels, checked):
        command.add_argument("--markdown", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "stoprule":
        if args.action == "run":
            stoprule_run(args)
        else:
            stoprule_summarize(args.directory, args.markdown, args.allow_partial)
    elif args.command == "prevalence":
        _write(Path(args.directory) / "prevalence.csv", prevalence_rows(_runs(args.directory)), args.markdown)
    elif args.command == "checked":
        ids = json.loads(Path(args.ids).read_text(encoding="utf-8"))
        rows, absent = checked_rows(args.directory, _runs(args.directory), ids)
        _write(Path(args.directory) / "checked_counts.csv", rows, args.markdown)
        print(f"not in this run: {len(absent)}")
        print(json.dumps(absent, ensure_ascii=False))
    else:
        if not 0 <= args.threshold <= 1:
            raise ValueError("threshold must lie in [0, 1]")
        out = Path(args.directory)
        rows, scores = _runs(out), load_scores(args.scores)
        manifest_path = out / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        if manifest.get("reviews_file"):
            ids = {r["scenario_id"] for r in rows}
            scores = {key: value for key, value in scores.items() if "replay_" + key in ids}
        for name, result in zip(("arms", "model", "ratio"), labels_rows(rows, scores, args.threshold)):
            _write(out / f"labels_{name}.csv", result, args.markdown)


if __name__ == "__main__":
    main()

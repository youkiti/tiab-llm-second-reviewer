"""Paired stopping-rule comparisons on frozen reviews (PROTOCOL.md 14.2, 15.5).

Criteria (b), pooled sensitivity, and (c), 90% review sensitivity, are reference
criteria. PROTOCOL.md 12.1 states that the primary criterion is not the lower
limit of a pooled sensitivity.
"""

import argparse
import csv
import hashlib
import io
import json
import platform
import zlib
from dataclasses import asdict, fields, replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import scipy

from . import runner, summarize
from .replay import dataset_from_scores, load_scores, observed
from .runner import ALL_ARMS, BASE, MASTER_SEED, Scenario
from .stopping import k0, m_min
from .synth import Dataset, HumanParams


DATA_FILES = (Path(__file__).parent / "data" / "chen_r_counts.csv",
              Path(__file__).parent / "data" / "chen_manual_search_n.csv")
CONFIGS = {
    "protocol_v0": {},
    "protocol_window": dict(checkpoint_step=0.02, trigger="window"),
    "protocol_window_cum": dict(checkpoint_step=0.02, trigger="window", retest="cumulative"),
    "relaxed_90_05": dict(checkpoint_step=0.02, trigger="window", retest="cumulative",
                          target_recall="0.90"),
    "relaxed_95_10": dict(checkpoint_step=0.02, trigger="window", retest="cumulative",
                          alpha="0.10"),
    "relaxed_90_10": dict(checkpoint_step=0.02, trigger="window", retest="cumulative",
                          target_recall="0.90", alpha="0.10"),
    "ranked_window": dict(checkpoint_step=0.02, stop_rule="ranked_window", trigger="every"),
    **{f"hybrid_cut_{cut}": dict(hybrid_cut=cut) for cut in (19, 50, 100, 200)},
}
CONFIG_DESCRIPTIONS = {
    "protocol_v0": "Inside PROTOCOL.md 10.2: v0 plateau timing and redraw tests.",
    "protocol_window": "Inside PROTOCOL.md 10.2: v0 window timing and redraw tests.",
    "protocol_window_cum": "Inside PROTOCOL.md 10.2: v0 window timing and cumulative tests.",
    "relaxed_90_05": "A reference rule outside PROTOCOL.md 10.2: target 0.90, alpha 0.05.",
    "relaxed_95_10": "A reference rule outside PROTOCOL.md 10.2: target 0.95, alpha 0.10.",
    "relaxed_90_10": "A reference rule outside PROTOCOL.md 10.2: target 0.90, alpha 0.10.",
    "ranked_window": "A reference rule outside PROTOCOL.md 10.2: ranked-window stopping.",
    **{f"hybrid_cut_{cut}": f"Hybrid cut {cut}: guaranteed mode inside PROTOCOL.md 10.2 "
       f"at or above {cut} eligible records found, LLM mode (a reference rule outside "
       "PROTOCOL.md 10.2) below." for cut in (19, 50, 100, 200)},
}
COLUMNS = ("config", *runner.COLUMNS)
STRATA = ("all", "1-18", "19-49", "50-99", "100-199", ">=200")
SUMMARY_COLUMNS = (
    "config", "arm", "stratum", "reviews", "pi95", "pi95_lcl", "pi90", "pi90_lcl",
    "pooled_sensitivity", "pooled_lcl", "mean_workload", "weighted_workload",
    "mean_floor", "mean_excess", "mean_sensitivity", "stop_rate", "exhausted_rate",
    "guaranteed_rate", "pi95_ta", "pooled_sensitivity_ta", "advanced_share",
)
CRITERIA_COLUMNS = ("pi95", "pi95_lcl", "pi90", "pi90_lcl",
                    "pooled_sensitivity", "pooled_lcl")
PAIR_COLUMNS = (
    "config", "arm", "stratum", "reviews", "mean_workload", "ref_workload",
    "diff_workload", "diff_workload_lo", "diff_workload_hi",
    "records_saved", "records_saved_lo", "records_saved_hi",
    "mean_sensitivity", "ref_sensitivity", "diff_sensitivity",
    "diff_sensitivity_lo", "diff_sensitivity_hi", *CRITERIA_COLUMNS, "miss_rate90", "advanced_share",
)


REPS_COLUMNS = (
    "config", "arm", "reviews", "reps", "mean_workload", "mean_workload_lo",
    "mean_workload_hi", "mean_sensitivity", "mean_sensitivity_lo",
    "mean_sensitivity_hi", "pooled_sensitivity", "miss_rate95", "miss_rate90",
    "advanced_share", "mean_calib_n", "median_calib_threshold",
    "mean_filtered_share", "mean_filter_sensitivity", "no_filter_rate",
)


def reps_rows(rows) -> list[dict]:
    """Estimation only, no test or p-value (PROTOCOL.md 15.5).

    A reference summary, not the protocol's criterion (PROTOCOL.md 12.1).
    Bootstrap whole reviews after averaging their replications.
    """
    unique = {(r["config"], r["scenario_id"], int(r["rep"]), r["arm"]): r for r in rows}
    if not unique:
        return []
    seeds = {int(r["master_seed"]) for r in unique.values()}
    if len(seeds) != 1:
        raise ValueError("summary requires a single master_seed")
    groups, population = {}, set()
    for (config, sid, rep, arm), row in unique.items():
        groups.setdefault((config, arm), {})[sid, rep] = row
        population.add((sid, rep))
    if any(set(group) != population for group in groups.values()):
        raise ValueError("summary requires complete paired reviews across configs and arms")
    reviews = sorted({sid for sid, rep in population})
    reps = sorted({rep for sid, rep in population})
    if population != {(sid, rep) for sid in reviews for rep in reps}:
        raise ValueError("every review must have the same reps")
    rng = np.random.default_rng(np.random.SeedSequence(
        seeds.pop(), spawn_key=(zlib.crc32(b"compare_reps"),)))
    indices = rng.integers(len(reviews), size=(2000, len(reviews)))
    result = []
    for (config, arm), group in sorted(groups.items()):
        runs = [group[sid, rep] for sid in reviews for rep in reps]
        row = dict(config=config, arm=arm, reviews=len(reviews), reps=len(reps))

        def cluster_mean(values):
            return np.asarray(values).reshape(len(reviews), len(reps)).mean(axis=1)

        for field, name in (("workload_fraction", "mean_workload"),
                            ("sensitivity_final", "mean_sensitivity")):
            means = cluster_mean([float(r[field]) for r in runs])
            row[name] = float(means.mean())
            lo, hi = np.percentile(means[indices].mean(axis=1), [2.5, 97.5])
            row[name + "_lo"], row[name + "_hi"] = float(lo), float(hi)
        total = sum(int(r["r_final"]) for r in runs)
        row["pooled_sensitivity"] = (sum(int(r["tp_final"]) for r in runs) / total
                                     if total else float("nan"))
        for field, name in (("y_final", "miss_rate95"), ("y90_final", "miss_rate90")):
            row[name] = float(cluster_mean([int(r[field]) == 0 for r in runs]).mean())
        row["advanced_share"] = float(cluster_mean([
            int(r["advanced"]) / int(r["n"]) for r in runs]).mean())
        for field, name in (("calib_n", "mean_calib_n"),
                            ("calib_threshold", "median_calib_threshold"),
                            ("filtered_share", "mean_filtered_share"),
                            ("filter_sensitivity_final", "mean_filter_sensitivity")):
            values = [float(r[field]) for r in runs if r.get(field, "") != ""]
            row[name] = (float(np.median(values) if field == "calib_threshold" else
                               np.mean(values)) if values else "")
        filtered = [float(r["filtered_share"]) for r in runs if r.get("filtered_share", "") != ""]
        row["no_filter_rate"] = float(np.mean(np.asarray(filtered) == 0)) if filtered else ""
        result.append({key: row[key] for key in REPS_COLUMNS})
    return result


def _read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def build_realistic_set(k, master_seed=MASTER_SEED, r_multiplier=1,
                        prior=runner.DEV_PRIOR, draws=10000) -> list[Scenario]:
    """v0 placeholder review population for PROTOCOL.md 14.2.

    R is reconstructed from Cochrane's listed studies and likely undercounts
    records advanced to full text, hence the multiplier. N and R are drawn
    independently before rejecting prevalence above 0.30. R=0 reviews are
    omitted because sensitivity is undefined (PROTOCOL.md 12.1).
    """
    if (isinstance(r_multiplier, (bool, np.bool_)) or
            not isinstance(r_multiplier, (int, np.integer)) or r_multiplier < 1):
        raise ValueError("r_multiplier must be a positive integer")
    if not isinstance(k, (int, np.integer)) or k < 1:
        raise ValueError("k must be a positive integer")
    counts = [row for row in _read_csv(DATA_FILES[0]) if int(row["r"]) >= 1]
    values = np.array([int(row["r"]) for row in counts])
    weights = np.array([int(row["reviews"]) for row in counts], dtype=float)
    weights /= weights.sum()
    ns = [int(row["n"]) for row in _read_csv(DATA_FILES[1])]
    if int(values.min()) * r_multiplier / max(ns) > 0.30:
        raise ValueError("r_multiplier leaves no admissible review")
    rng = np.random.default_rng(np.random.SeedSequence(
        master_seed, spawn_key=(zlib.crc32(b"realistic_set"), int(r_multiplier))))
    reviews = []
    for i in range(k):
        while True:
            r = int(rng.choice(values, p=weights)) * r_multiplier
            n = int(rng.choice(ns))
            if r / n <= 0.30:
                break
        se, sp, auc = (float(rng.uniform(*prior[key])) for key in ("se", "sp", "auc"))
        reviews.append(replace(BASE, scenario_id=f"real_m{r_multiplier}_{i:04d}",
                               n=n, p=r / n, se=se, sp=sp, auc=auc, draws=draws))
    return reviews


def build_replay_set(scores_by_review, threshold, master_seed=MASTER_SEED, rep=0,
                     draws=10000, human=HumanParams()) -> tuple[list[Scenario], dict[str, Dataset]]:
    """Pair real reviews with fixed replay streams (PROTOCOL.md 14.1, 19)."""
    reviews, datasets = [], {}
    for review, scores in scores_by_review.items():
        sid = f"replay_{review}"
        dataset = dataset_from_scores(scores, threshold,
                                      runner.replay_dataset_rng(sid, rep, master_seed), human)
        metrics = observed(scores, threshold)
        if np.isnan(metrics["auc"]):
            metrics["auc"] = 0.5
        reviews.append(replace(BASE, scenario_id=sid, n=dataset.n,
                               p=dataset.r / dataset.n, draws=draws, **asdict(human), **metrics))
        datasets[sid] = dataset
    return reviews, datasets


def _validate_names(configs, arms):
    for name, values, choices in (("configs", configs, CONFIGS), ("arms", arms, ALL_ARMS)):
        if not values or len(set(values)) != len(values) or any(v not in choices for v in values):
            raise ValueError(f"{name} must be a nonempty unique subset")


def run_compare(reviews, out_dir, configs, arms, rep=0, master_seed=MASTER_SEED,
                progress=None, datasets=None) -> int:
    """Append missing paired arms and flush each unit (PROTOCOL.md 15.5, 19).

    Callers keep review definitions and streams fixed; the CLI verifies the
    frozen experiment. progress receives (config, completed_reviews, total).
    """
    _validate_names(configs, arms)
    reviews = list(reviews)
    path = Path(out_dir) / "runs.csv"
    seen = set()
    if path.exists():
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != list(COLUMNS):
                raise ValueError("existing CSV header does not match compare columns")
            seen = {(r["config"], r["scenario_id"], int(r["rep"]), r["arm"]) for r in reader}
    path.parent.mkdir(parents=True, exist_ok=True)
    has_header = path.exists()
    written = 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        if not has_header:
            writer.writeheader()
            handle.flush()
        for config in configs:
            for i, review in enumerate(reviews, 1):
                missing = tuple(arm for arm in arms
                                if (config, review.scenario_id, rep, arm) not in seen)
                if missing:
                    kwargs = {} if datasets is None else {"dataset": datasets[review.scenario_id]}
                    if config.startswith("hybrid_cut_"):
                        rows = []
                        for hybrid in (False, True):
                            subset = tuple(arm for arm in missing if (arm == "hybrid_fixed") == hybrid)
                            if subset:
                                scenario = replace(review, **CONFIGS[config]) if hybrid else review
                                rows.extend(runner.run_one(scenario, rep, master_seed, subset, **kwargs))
                        rows.sort(key=lambda row: missing.index(row["arm"]))
                    else:
                        rows = runner.run_one(replace(review, **CONFIGS[config]),
                                              rep, master_seed, missing, **kwargs)
                    for row in rows:
                        writer.writerow(dict(config=config, **row))
                        seen.add((config, review.scenario_id, rep, row["arm"]))
                        written += 1
                    handle.flush()
                if progress is not None:
                    progress(config, i, len(reviews))
    print(f"Wrote {written} rows to {path}", flush=True)
    return written


def _freeze(reviews, out_dir, r_multiplier, master_seed, draws, configs, arms, rep=0,
            prior=runner.DEV_PRIOR, reps=1):
    """Refuse changed experiments and retain invocation provenance (PROTOCOL.md 19).

    Older manifests without prior are intentionally refused on resume.
    """
    manifest = dict(k=len(reviews), r_multiplier=r_multiplier, master_seed=master_seed,
                    rep=rep, reps=reps, draws=draws, configs={name: dict(overrides=CONFIGS[name],
                    description=CONFIG_DESCRIPTIONS[name]) for name in configs},
                    prior={key: list(value) for key, value in prior.items()},
                    arms=list(arms), data_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                                for path in DATA_FILES})
    manifest["data"] = {key: getattr(reviews[0], key) for key in
                        ("inc_share", "se_final", "h_se", "h_se_ta", "h_sp", "rho_hl", "rho_hh", "calib_batch")}
    _freeze_set(reviews, out_dir, manifest)


def _freeze_replay(reviews, out_dir, scores_path, threshold, master_seed, draws,
                   configs, arms, rep=0, reps=1):
    """Freeze replay source and invocation provenance (PROTOCOL.md 19)."""
    scores_path = Path(scores_path)
    with scores_path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    manifest = dict(source="replay", scores_file=scores_path.name, scores_sha256=digest,
                    threshold=threshold, reviews=len(reviews), records=sum(r.n for r in reviews),
                    master_seed=master_seed, rep=rep, reps=reps, draws=draws,
                    configs={name: dict(overrides=CONFIGS[name],
                    description=CONFIG_DESCRIPTIONS[name]) for name in configs}, arms=list(arms))
    manifest["data"] = {key: getattr(reviews[0], key) for key in
                        ("h_se", "h_se_ta", "h_sp", "rho_hl", "rho_hh", "calib_batch")}
    _freeze_set(reviews, out_dir, manifest)


def _same_scenarios(a, b):
    """Equality of scenario lists in which NaN fields match NaN fields."""
    def same(x, y):
        return x == y or (isinstance(x, float) and isinstance(y, float) and
                          x != x and y != y)
    return len(a) == len(b) and all(
        (d := asdict(u)).keys() == (e := asdict(v)).keys() and
        all(same(d[k], e[k]) for k in d) for u, v in zip(a, b))


def _freeze_set(reviews, out_dir, manifest):
    """Refuse changed scenario rows or manifest fields (PROTOCOL.md 19)."""
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=[field.name for field in fields(Scenario)])
    writer.writeheader()
    for review in reviews:
        record = asdict(review)
        record["safety_order"] = "|".join(map(str, review.safety_order))
        writer.writerow(record)
    frozen = stream.getvalue().encode("utf-8")
    out_dir = Path(out_dir)
    set_path, manifest_path = out_dir / "set.csv", out_dir / "manifest.json"
    if set_path.exists() and set_path.read_bytes() != frozen:
        raise ValueError("existing set.csv differs from requested experiment")
    invocations = []
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        invocations = old.pop("invocations", [])
        if old != manifest:
            raise ValueError("existing manifest.json differs from requested experiment")
    invocations.append(dict(git_revision=runner.git_revision(), versions=dict(
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__)))
    manifest["invocations"] = invocations
    out_dir.mkdir(parents=True, exist_ok=True)
    set_path.write_bytes(frozen)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


@lru_cache(maxsize=None)
def workload_floor(n: int, r: int) -> float:
    """Perfect-ranking one-test floor at 0.95/0.05 (PROTOCOL.md 10.2 item 1)."""
    return (r + m_min(n - r, k0(r))) / n


def _stratum(r):
    return STRATA[1 + sum(r >= boundary for boundary in (19, 50, 100, 200))]


def _paired_groups(rows):
    """Deduplicate and validate paired review inputs (PROTOCOL.md 15.5).

    Legacy rows without final outcomes treat screening as the reference label.
    """
    unique = {(r["config"], r["scenario_id"], int(r["rep"]), r["arm"]): r for r in rows}
    if not unique:
        return {}, {}, None
    seeds = {int(r["master_seed"]) for r in unique.values()}
    if len(seeds) != 1:
        raise ValueError("summary requires a single master_seed")
    if len({key[2] for key in unique}) != 1:
        raise ValueError("summary requires one replication per review")
    groups, population = {}, {}
    for (config, sid, rep, arm), row in unique.items():
        key = (sid, rep)
        row = dict(row)
        for new, old in (("r_final", "r"), ("tp_final", "tp"),
                         ("sensitivity_final", "sensitivity"), ("y_final", "y"),
                         ("y90_final", "y90"), ("advanced", "tp")):
            row.setdefault(new, row[old])
        nr = (int(row["n"]), int(row["r"]), int(row["r_final"]))
        if key in population and population[key] != nr:
            raise ValueError("paired reviews have inconsistent n, r, or r_final")
        population[key] = nr
        groups.setdefault((config, arm), {})[key] = row
    if any(set(group) != set(population) for group in groups.values()):
        raise ValueError("summary requires complete paired reviews across configs and arms")
    return groups, population, seeds.pop()


def summarize_rows(rows):
    """Summarize paired review outcomes (PROTOCOL.md 12.1, 15.5).

    Criteria (b) and (c) are reference criteria, not the protocol's criterion:
    PROTOCOL.md 12.1's primary criterion is not the lower limit of a pooled
    sensitivity. The bootstrap resamples whole reviews, not individual records.
    """
    return _summarize_groups(*_paired_groups(rows))


def _summarize_groups(groups, population, master_seed):
    if not groups:
        return []
    rng = np.random.default_rng(np.random.SeedSequence(
        master_seed, spawn_key=(zlib.crc32(b"compare_bootstrap"),)))
    summaries = []
    for stratum in STRATA:
        keys = sorted(key for key, (_, _, r) in population.items()
                      if stratum == "all" or _stratum(r) == stratum)
        count = len(keys)
        indices = rng.integers(count, size=(2000, count)) if count else None
        for (config, arm), group in groups.items():
            result = dict(config=config, arm=arm, stratum=stratum, reviews=count)
            if not count:
                summaries.append({**result, **dict.fromkeys(SUMMARY_COLUMNS[4:], "")})
                continue
            selected = [group[key] for key in keys]

            def values(field):
                return np.array([float(row[field]) for row in selected])

            r, tp, n = values("r_final"), values("tp_final"), values("n")
            floor = np.array([workload_floor(int(nn), int(rr)) for nn, rr in zip(n, values("r"))])
            workload = values("workload_fraction")
            result.update(pi95=float(values("y_final").mean()),
                          pi95_lcl=summarize.lower_limit(int(values("y_final").sum()), count),
                          pi90=float(values("y90_final").mean()),
                          pi90_lcl=summarize.lower_limit(int(values("y90_final").sum()), count),
                          pooled_sensitivity=float(tp.sum() / r.sum()),
                          pooled_lcl=float(np.percentile(tp[indices].sum(axis=1) /
                                                        r[indices].sum(axis=1), 5)),
                          mean_workload=float(workload.mean()),
                          weighted_workload=float((workload * n).sum() / n.sum()),
                          mean_floor=float(floor.mean()), mean_excess=float((workload - floor).mean()),
                          mean_sensitivity=float(values("sensitivity_final").mean()),
                          stop_rate=float(values("stopped_by_test").mean()),
                          exhausted_rate=float(values("exhausted").mean()),
                          guaranteed_rate=float(np.mean([
                              row.get("procedure") == "hybrid_guaranteed" for row in selected]))
                          if any(row.get("procedure", "").startswith("hybrid_")
                                 for row in group.values()) else "")
            result.update(pi95_ta=float(values("y").mean()),
                          pooled_sensitivity_ta=float(values("tp").sum() / values("r").sum()),
                          advanced_share=float((values("advanced") / n).mean()))
            summaries.append(result)
    return summaries


def pair_rows(rows, reference="all_human") -> list[dict]:
    """Paired, estimation-only comparison (PROTOCOL.md 15.5).

    There is no superiority test or p-value. The 95% intervals are two-sided
    percentile intervals over reviews. With one synthetic run per review the
    unit is the review; PROTOCOL.md 15.2 uses the review family.
    """
    groups, population, master_seed = _paired_groups(rows)
    if not groups:
        return []
    for config, _ in groups:
        if (config, reference) not in groups:
            raise ValueError(f"reference arm {reference!r} missing from config {config!r}")
    summaries = {(row["config"], row["arm"], row["stratum"]): row
                 for row in _summarize_groups(groups, population, master_seed)}
    rng = np.random.default_rng(np.random.SeedSequence(
        master_seed, spawn_key=(zlib.crc32(b"compare_pairs"),)))
    results = []
    for stratum in STRATA:
        keys = sorted(key for key, (_, _, r) in population.items()
                      if stratum == "all" or _stratum(r) == stratum)
        count = len(keys)
        indices = rng.integers(count, size=(2000, count)) if count else None
        for (config, arm), group in groups.items():
            if arm == reference:
                continue
            result = dict(config=config, arm=arm, stratum=stratum, reviews=count)
            if not count:
                results.append({**result, **dict.fromkeys(PAIR_COLUMNS[4:], "")})
                continue
            ref = groups[(config, reference)]
            summary = summaries[(config, arm, stratum)]
            ref_summary = summaries[(config, reference, stratum)]
            result.update({field: summary[field] for field in CRITERIA_COLUMNS})
            for suffix in ("workload", "sensitivity"):
                result[f"mean_{suffix}"] = summary[f"mean_{suffix}"]
                result[f"ref_{suffix}"] = ref_summary[f"mean_{suffix}"]
            for field, name, sign in (("workload_fraction", "diff_workload", 1),
                                      ("workload_fraction", "records_saved", -1),
                                      ("sensitivity_final", "diff_sensitivity", 1)):
                delta = np.array([sign * (float(group[key][field]) - float(ref[key][field]))
                                  for key in keys])
                if name == "records_saved":
                    delta *= np.array([float(group[key]["n"]) for key in keys])
                lo, hi = np.percentile(delta[indices].mean(axis=1), [2.5, 97.5])
                result.update({name: float(delta.mean()), f"{name}_lo": float(lo),
                               f"{name}_hi": float(hi)})
            result["miss_rate90"] = float(np.mean([int(group[key]["y90_final"]) == 0 for key in keys]))
            result["advanced_share"] = summary["advanced_share"]
            results.append(result)
    return results


def _pairs_markdown(rows, summaries, reference):
    columns = ("arm", "reviews", "mean_workload", "diff_workload [lo, hi]",
               "records_saved [lo, hi]", "mean_sensitivity", "diff_sensitivity [lo, hi]",
               "pi95 (lcl)", "pi90", "miss_rate90", "advanced_share", "pooled_sensitivity (lcl)")

    def interval(row, name):
        if name not in row:
            return ""
        digits = 1 if name == "records_saved" else 3
        return (f"{row[name]:.{digits}f} [{row[name + '_lo']:.{digits}f}, "
                f"{row[name + '_hi']:.{digits}f}]")

    for ref in summaries:
        if ref["arm"] != reference or ref["stratum"] != "all":
            continue
        config = ref["config"]
        print(f"\n{config}\n")
        print("| " + " | ".join(columns) + " |")
        print("| " + " | ".join("---" for _ in columns) + " |")
        selected = [dict(ref, miss_rate90=1 - ref["pi90"])]
        selected.extend(row for row in rows if row["config"] == config and row["stratum"] == "all")
        for row in selected:
            record = (row["arm"], str(row["reviews"]), f"{row['mean_workload']:.3f}",
                      interval(row, "diff_workload"), interval(row, "records_saved"),
                      f"{row['mean_sensitivity']:.3f}", interval(row, "diff_sensitivity"),
                      f"{row['pi95']:.3f} ({row['pi95_lcl']:.3f})", f"{row['pi90']:.3f}",
                      f"{row['miss_rate90']:.3f}", f"{row['advanced_share']:.3f}",
                      f"{row['pooled_sensitivity']:.3f} ({row['pooled_lcl']:.3f})")
            print("| " + " | ".join(record) + " |")


def _markdown(rows):
    def table(columns, records):
        print("| " + " | ".join(columns) + " |")
        print("| " + " | ".join("---" for _ in columns) + " |")
        for record in records:
            print("| " + " | ".join(f"{value:.3f}" if isinstance(value, float) else str(value)
                                    for value in record) + " |")

    columns = (*tuple(key for key in SUMMARY_COLUMNS[:12] if key != "stratum"),
               "guaranteed_rate", "pi95_ta", "pooled_sensitivity_ta", "advanced_share")
    table(columns, [[row[key] for key in columns] for row in rows if row["stratum"] == "all"])
    lookup = {(r["config"], r["arm"], r["stratum"]): r for r in rows}
    pairs = list(dict.fromkeys((r["config"], r["arm"]) for r in rows))
    counts = [lookup[(*pairs[0], s)]["reviews"] if pairs else 0 for s in STRATA[1:]]
    records, seen = [], set()
    for config, arm in pairs:
        if config not in seen:
            records.append([config, "mean_floor", *[lookup[(config, arm, s)]["mean_floor"]
                                                     for s in STRATA[1:]]])
            seen.add(config)
        records.append([config, arm, *[lookup[(config, arm, s)]["mean_workload"] for s in STRATA[1:]]])
    print()
    table(("config", "arm", *[f"{s} (n={n})" for s, n in zip(STRATA[1:], counts)]), records)


def _se_range(value):
    try:
        lo, hi = map(float, value.split(","))
        if 0 < lo <= hi <= 1:
            return lo, hi
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("se-range must be LO,HI with 0 < LO <= HI <= 1")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--k", type=int, default=200)
    run.add_argument("--r-multiplier", type=int, default=1)
    run.add_argument("--out", required=True)
    run.add_argument("--configs", default=",".join(CONFIGS))
    run.add_argument("--arms", default=",".join(ALL_ARMS))
    run.add_argument("--master-seed", type=int, default=MASTER_SEED)
    run.add_argument("--draws", type=int, default=10000)
    run.add_argument("--se-range", type=_se_range)
    replay = commands.add_parser("replay")
    replay.add_argument("--scores", required=True)
    replay.add_argument("--threshold", type=float, default=0.3)
    replay.add_argument("--out", required=True)
    replay.add_argument("--configs", default=",".join(CONFIGS))
    replay.add_argument("--arms", default=",".join(ALL_ARMS))
    replay.add_argument("--master-seed", type=int, default=MASTER_SEED)
    replay.add_argument("--draws", type=int, default=10000)
    run.add_argument("--inc-share", type=float, default=1.0)
    run.add_argument("--se-final", type=float)
    for command in (run, replay):
        command.add_argument("--calib-batch", type=int, default=500)
        command.add_argument("--reps", type=int, default=1)
        for name, default in asdict(HumanParams()).items():
            command.add_argument("--" + name.replace("_", "-"), type=float, default=default)
    summary = commands.add_parser("summarize")
    summary.add_argument("out_dir")
    summary.add_argument("--markdown", action="store_true")
    pairs = commands.add_parser("pairs")
    pairs.add_argument("out_dir")
    pairs.add_argument("--reference", default="all_human")
    pairs.add_argument("--markdown", action="store_true")
    reps = commands.add_parser("reps")
    reps.add_argument("out_dir")
    reps.add_argument("--markdown", action="store_true")
    args = parser.parse_args(argv)
    if args.command in ("run", "replay"):
        if args.reps < 1 or args.calib_batch < 1:
            parser.error("reps and calib-batch must be >= 1")
        configs = tuple(name.strip() for name in args.configs.split(","))
        arms = tuple(name.strip() for name in args.arms.split(","))
        _validate_names(configs, arms)
        human = HumanParams(**{key: getattr(args, key) for key in asdict(HumanParams())})
        datasets = None
        if args.command == "replay":
            scores = load_scores(args.scores)
            reviews, datasets = build_replay_set(scores, args.threshold,
                                                 args.master_seed, draws=args.draws, human=human)
            reviews = [replace(review, calib_batch=args.calib_batch) for review in reviews]
            _freeze_replay(reviews, args.out, args.scores, args.threshold, args.master_seed,
                           args.draws, configs, arms, reps=args.reps)
        else:
            prior = dict(runner.DEV_PRIOR)
            if args.se_range is not None:
                prior["se"] = args.se_range
            reviews = build_realistic_set(args.k, args.master_seed, args.r_multiplier,
                                          prior=prior, draws=args.draws)
            if not 0 < args.inc_share <= 1:
                raise ValueError("inc_share must lie in (0, 1]")
            if args.se_final is not None and not 0 <= args.se_final <= 1:
                raise ValueError("se_final must lie in [0, 1]")
            reviews = [replace(review, inc_share=args.inc_share, se_final=args.se_final,
                               calib_batch=args.calib_batch, **asdict(human)) for review in reviews]
            _freeze(reviews, args.out, args.r_multiplier, args.master_seed, args.draws, configs, arms,
                    prior=prior, reps=args.reps)

        def progress(config, completed, total):
            if completed % 10 == 0 or completed == total:
                print(f"{config}: {completed}/{total} reviews complete", flush=True)

        for rep in range(args.reps):
            if args.command == "replay" and rep:
                current, datasets = build_replay_set(
                    scores, args.threshold, args.master_seed, rep=rep,
                    draws=args.draws, human=human)
                current = [replace(review, calib_batch=args.calib_batch) for review in current]
                if not _same_scenarios(current, reviews):
                    raise ValueError("replay scenario list differs across reps")
            run_compare(reviews, args.out, configs, arms, rep=rep,
                        master_seed=args.master_seed, progress=progress, datasets=datasets)
    else:
        out = Path(args.out_dir)
        source = _read_csv(out / "runs.csv")
        if args.command == "reps":
            rows = reps_rows(source)
            path = out / "reps.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=REPS_COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
            print(f"Wrote {len(rows)} summary rows to {path}", flush=True)
            if args.markdown:
                print("| " + " | ".join(REPS_COLUMNS) + " |")
                print("| " + " | ".join("---" for _ in REPS_COLUMNS) + " |")
                for row in rows:
                    print("| " + " | ".join(
                        f"{row[key]:.3f}" if isinstance(row[key], float) else str(row[key])
                        for key in REPS_COLUMNS) + " |")
            return
        paired = args.command == "pairs"
        rows = pair_rows(source, args.reference) if paired else summarize_rows(source)
        path = out / ("pairs.csv" if paired else "summary.csv")
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=PAIR_COLUMNS if paired else SUMMARY_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Wrote {len(rows)} {'paired' if paired else 'summary'} rows to {path}", flush=True)
        if args.markdown:
            if paired:
                _pairs_markdown(rows, summarize_rows(source), args.reference)
            else:
                _markdown(rows)


if __name__ == "__main__":
    main()

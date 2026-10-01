"""Frozen paired comparisons and reference summaries."""

import csv
import hashlib
import json
import subprocess
import sys
import zlib
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np
import pytest

from tiab_sim import compare, runner
from tiab_sim.runner import ARMS, BASE, MASTER_SEED
from tiab_sim.stopping import m_min


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize("multiplier", [1, 3])
def test_realistic_set(multiplier):
    reviews = compare.build_realistic_set(100, r_multiplier=multiplier, draws=20)
    assert reviews == compare.build_realistic_set(100, r_multiplier=multiplier, draws=20)
    assert reviews != compare.build_realistic_set(100, master_seed=42, r_multiplier=multiplier, draws=20)
    counts = [row for row in read_csv(compare.DATA_FILES[0]) if int(row["r"]) >= 1]
    rs = [int(row["r"]) for row in counts]
    weights = np.array([int(row["reviews"]) for row in counts], dtype=float)
    ns = [int(row["n"]) for row in read_csv(compare.DATA_FILES[1])]
    assert len(counts) == 291 and sum(int(row["reviews"]) for row in counts) == 8608 - 334
    assert len(ns) == 22
    rng = np.random.default_rng(np.random.SeedSequence(
        MASTER_SEED, spawn_key=(zlib.crc32(b"realistic_set"), multiplier)))
    for i, review in enumerate(reviews):
        while True:
            r = int(rng.choice(rs, p=weights / weights.sum())) * multiplier
            n = int(rng.choice(ns))
            if r / n <= 0.30:
                break
        expected = [float(rng.uniform(*runner.DEV_PRIOR[key])) for key in ("se", "sp", "auc")]
        assert (review.se, review.sp, review.auc) == tuple(expected)
        assert review.n == n and review.p == r / n and n in ns
        assert review.scenario_id == f"real_m{multiplier}_{i:04d}"
        assert r >= 1 and r % multiplier == 0 and review.p <= 0.30
        assert runner.dataset_for(review, 0).r == r


@pytest.mark.parametrize("multiplier", [0, -1, 1.5, True, "3", 100000])
def test_invalid_multiplier(multiplier):
    with pytest.raises(ValueError, match="r_multiplier"):
        compare.build_realistic_set(1, r_multiplier=multiplier)


def test_configs_and_resume(tmp_path, monkeypatch, capsys):
    review = replace(BASE, n=200, p=0.1, draws=20)
    for name, overrides in compare.CONFIGS.items():
        assert replace(review, **overrides).scenario_id == review.scenario_id
        assert "PROTOCOL.md 10.2" in compare.CONFIG_DESCRIPTIONS[name]
    configs = ("protocol_v0", "protocol_window")
    calls = []
    original = runner.run_one

    def tracked(scenario, rep, master_seed, arms):
        calls.append((scenario, rep, arms))
        return original(scenario, rep, master_seed, arms)

    monkeypatch.setattr(runner, "run_one", tracked)
    assert compare.run_compare([review], tmp_path, configs, ARMS) == 2 * len(ARMS)
    saved = read_csv(tmp_path / "runs.csv")
    expected = original(review, 0)
    for actual, row in zip(saved, expected):
        assert {k: actual[k] for k in runner.COLUMNS if k != "elapsed_ms"} == {
            k: str(v) for k, v in row.items() if k != "elapsed_ms"}
    calls.clear()
    assert compare.run_compare([review], tmp_path, configs, ARMS) == 0
    assert not calls and "Wrote 0 rows" in capsys.readouterr().out
    path = tmp_path / "runs.csv"
    lines = path.read_bytes().splitlines(keepends=True)
    path.write_bytes(b"".join(lines[:-2]))
    assert compare.run_compare([review], tmp_path, configs, ARMS) == 2
    assert len(calls) == 1 and calls[0][2] == ARMS[-2:]
    restored = read_csv(path)
    assert [{k: v for k, v in row.items() if k != "elapsed_ms"} for row in restored] == [
        {k: v for k, v in row.items() if k != "elapsed_ms"} for row in saved]
    path.write_text("wrong,header\n", encoding="utf-8")
    with pytest.raises(ValueError, match="header"):
        compare.run_compare([review], tmp_path, configs, ARMS)


def hand_rows():
    rows = []
    for config in ("protocol_v0", "ranked_window"):
        for arm in ("a", "b"):
            for i, (r, tp, n, human) in enumerate([
                (18, 18, 100, 50), (19, 18, 200, 80), (49, 40, 300, 150),
                (50, 48, 400, 200), (99, 90, 500, 250), (100, 95, 1000, 600),
                (199, 180, 2000, 1000), (200, 170, 3000, 1200),
            ]):
                rows.append(dict(config=config, arm=arm, scenario_id=f"s{i}", rep=0,
                                 master_seed=MASTER_SEED, n=n, r=r, tp=tp,
                                 y=int(tp / r >= 0.95), y90=int(tp / r >= 0.90),
                                 sensitivity=tp / r, unique_human=human, workload_fraction=human / n,
                                 stopped_by_test=i % 2, exhausted=1 - i % 2))
    return rows


def test_summary_arithmetic_and_pairing():
    rows = hand_rows()
    result = compare.summarize_rows(rows)
    assert result == compare.summarize_rows(rows)
    shuffled = [rows[i] for i in np.random.default_rng(7).permutation(len(rows))]
    key = lambda row: (row["config"], row["arm"], row["stratum"])
    assert sorted(result, key=key) == sorted(compare.summarize_rows(shuffled), key=key)
    overall = result[0]
    assert overall["reviews"] == 8
    assert overall["pi95"] == 3 / 8 and overall["pi90"] == 6 / 8
    assert overall["pi95_lcl"] == compare.summarize.lower_limit(3, 8)
    assert overall["pi90_lcl"] == compare.summarize.lower_limit(6, 8)
    assert overall["pooled_sensitivity"] == 659 / 734
    assert overall["weighted_workload"] == 3530 / 7500
    base = rows[:8]
    assert overall["mean_workload"] == np.mean([r["workload_fraction"] for r in base])
    assert overall["mean_sensitivity"] == np.mean([r["sensitivity"] for r in base])
    assert overall["stop_rate"] == overall["exhausted_rate"] == 0.5
    assert overall["mean_excess"] == pytest.approx(overall["mean_workload"] - overall["mean_floor"])
    rng = np.random.default_rng(np.random.SeedSequence(
        MASTER_SEED, spawn_key=(zlib.crc32(b"compare_bootstrap"),)))
    indices = rng.integers(8, size=(2000, 8))
    tp, r = (np.array([row[field] for row in base]) for field in ("tp", "r"))
    assert overall["pooled_lcl"] == np.percentile(tp[indices].sum(axis=1) / r[indices].sum(axis=1), 5)
    for row in result:
        assert row["pooled_lcl"] <= row["pooled_sensitivity"]
        assert row["reviews"] == dict(zip(compare.STRATA, (8, 1, 2, 2, 2, 1)))[row["stratum"]]
        equivalent = next(r for r in result if r["stratum"] == row["stratum"])
        assert row["pooled_lcl"] == equivalent["pooled_lcl"]
    assert compare.workload_floor(10000, 100) == (100 + m_min(9900, 6)) / 10000
    assert compare.summarize_rows([dict(rows[0], y=0), *rows]) == result


def test_summary_empty_and_incomplete():
    assert compare.summarize_rows([]) == []
    rows = hand_rows()
    for changed, match in ((rows[:-1], "complete paired"),
                           ([*rows, dict(rows[0], master_seed=7)], "master_seed"),
                           ([*rows, dict(rows[0], n=999)], "inconsistent"),
                           ([*rows, dict(rows[0], rep=1)], "replication")):
        with pytest.raises(ValueError, match=match):
            compare.summarize_rows(changed)


def test_cli_end_to_end(tmp_path, capsys):
    args = ["run", "--k", "2", "--draws", "20", "--configs", "protocol_v0,protocol_window_cum",
            "--out", str(tmp_path)]
    start = perf_counter()
    compare.main(args)
    compare.main(["summarize", str(tmp_path), "--markdown"])
    elapsed = perf_counter() - start
    assert all((tmp_path / name).exists() for name in ("set.csv", "manifest.json", "runs.csv", "summary.csv"))
    assert len(read_csv(tmp_path / "runs.csv")) == 4 * len(runner.ALL_ARMS)
    summaries = read_csv(tmp_path / "summary.csv")
    assert len(summaries) == 2 * len(runner.ALL_ARMS) * len(compare.STRATA)
    assert any(row["reviews"] == "0" and row["pooled_lcl"] == "" for row in summaries)
    output = capsys.readouterr().out
    assert "pooled_lcl" in output and "mean_floor" in output and ">=200 (n=" in output
    manifest_path = tmp_path / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["master_seed"] == MASTER_SEED and manifest["rep"] == 0
    assert manifest["arms"] == list(runner.ALL_ARMS)
    assert manifest["data_sha256"] == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in compare.DATA_FILES}
    frozen = read_csv(tmp_path / "set.csv")
    assert [(row["scenario_id"], int(row["n"]), float(row["p"]), int(row["draws"]))
            for row in frozen] == [(review.scenario_id, review.n, review.p, review.draws)
                                   for review in compare.build_realistic_set(2, draws=20)]
    manifest["invocations"][0]["git_revision"] = "old"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    compare.main(args)
    assert "Wrote 0 rows" in capsys.readouterr().out
    assert len(json.loads(manifest_path.read_text(encoding="utf-8"))["invocations"]) == 2
    print(f"Tiny CLI end-to-end: {elapsed:.3f}s", flush=True)


@pytest.mark.parametrize("file", ["set.csv", "manifest.json"])
def test_cli_refuses_changed_experiment(tmp_path, file):
    args = ["run", "--k", "1", "--draws", "10", "--arms", "all_human", "--out", str(tmp_path)]
    compare.main(args)
    path = tmp_path / file
    if file == "set.csv":
        path.write_bytes(path.read_bytes().replace(b"real_m1_0000", b"changed"))
    else:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["configs"]["protocol_v0"]["overrides"] = {"alpha": "0.10"}
        path.write_text(json.dumps(manifest), encoding="utf-8")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(ValueError, match=file):
        compare.main(args)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_compare_imports_without_optuna():
    code = "import sys; sys.modules['optuna'] = None; import tiab_sim.compare"
    subprocess.run([sys.executable, "-c", code], check=True,
                   cwd=Path(compare.__file__).resolve().parents[1])


def test_pairs_arithmetic_and_bootstrap():
    rows = hand_rows()
    for row in rows:
        if row["arm"] == "b":
            row["unique_human"] -= int(row["scenario_id"][1:]) * 2
            row["workload_fraction"] = row["unique_human"] / row["n"]
            row["tp"] -= 1
            row["sensitivity"] = row["tp"] / row["r"]
            row["y"] = int(row["sensitivity"] >= 0.95)
            row["y90"] = int(row["sensitivity"] >= 0.90)
    result = compare.pair_rows(rows, "a")
    assert result == compare.pair_rows(iter(rows), "a")
    assert result == compare.pair_rows([dict(rows[0], unique_human=0), *rows], "a")
    key = lambda row: (row["config"], row["arm"], row["stratum"])
    shuffled = [rows[i] for i in np.random.default_rng(7).permutation(len(rows))]
    assert sorted(result, key=key) == sorted(compare.pair_rows(shuffled, "a"), key=key)
    summaries = {key(row): row for row in compare.summarize_rows(rows)}
    rng = np.random.default_rng(np.random.SeedSequence(
        MASTER_SEED, spawn_key=(zlib.crc32(b"compare_pairs"),)))
    for stratum in compare.STRATA:
        selected = [r for r in rows if r["config"] == "protocol_v0" and r["arm"] == "a"
                    and (stratum == "all" or compare._stratum(r["r"]) == stratum)]
        indices = rng.integers(len(selected), size=(2000, len(selected)))
        for row in (r for r in result if r["stratum"] == stratum):
            arm_summary = summaries[key(row)]
            ref_summary = summaries[(row["config"], "a", stratum)]
            assert row["reviews"] == len(selected)
            for field in compare.CRITERIA_COLUMNS:
                assert row[field] == arm_summary[field]
            for suffix in ("workload", "sensitivity"):
                assert row[f"mean_{suffix}"] == arm_summary[f"mean_{suffix}"]
                assert row[f"ref_{suffix}"] == ref_summary[f"mean_{suffix}"]
            saved = np.array([int(r["scenario_id"][1:]) * 2 for r in selected])
            deltas = {"records_saved": np.array([
                          (r["workload_fraction"] - (r["unique_human"] - s) / r["n"]) * r["n"]
                          for r, s in zip(selected, saved)]),
                      "diff_workload": np.array([(r["unique_human"] - s) / r["n"] -
                                                 r["workload_fraction"] for r, s in zip(selected, saved)]),
                      "diff_sensitivity": np.array([(r["tp"] - 1) / r["r"] - r["sensitivity"]
                                                    for r in selected])}
            for field, delta in deltas.items():
                lo, hi = np.percentile(delta[indices].mean(axis=1), [2.5, 97.5])
                assert row[field] == float(delta.mean())
                assert (row[field + "_lo"], row[field + "_hi"]) == (lo, hi)
                assert lo <= row[field] <= hi
            assert row["miss_rate90"] == np.mean([(r["tp"] - 1) / r["r"] < 0.90 for r in selected])


def test_pairs_identical_empty_and_validation():
    rows = hand_rows()
    assert compare.pair_rows([]) == []
    for row in compare.pair_rows(rows, "a"):
        for field in ("diff_workload", "records_saved", "diff_sensitivity"):
            assert row[field] == row[field + "_lo"] == row[field + "_hi"] == 0
    sparse = [r for r in rows if r["scenario_id"] == "s0"]
    for row in compare.pair_rows(sparse, "a"):
        if row["stratum"] not in ("all", "1-18"):
            assert row["reviews"] == 0
            assert all(row[k] == "" for k in compare.PAIR_COLUMNS[4:])
    for changed, match in ((rows[:-1], "complete paired"),
                           ([*rows, dict(rows[0], master_seed=7)], "master_seed"),
                           ([*rows, dict(rows[0], r=999)], "inconsistent"),
                           ([*rows, dict(rows[0], rep=1)], "replication"),
                           ([r for r in rows if (r["config"], r["arm"]) !=
                            ("ranked_window", "a")], "ranked_window")):
        with pytest.raises(ValueError, match=match):
            compare.pair_rows(changed, "a")
    with pytest.raises(ValueError, match="protocol_v0"):
        compare.pair_rows(rows)


def test_pairs_cli_criteria_and_markdown(tmp_path, capsys):
    compare.main(["run", "--k", "2", "--draws", "20", "--configs", "protocol_v0,protocol_window",
                  "--arms", "all_human,llm_only_fixed", "--out", str(tmp_path)])
    compare.main(["summarize", str(tmp_path)])
    capsys.readouterr()
    compare.main(["pairs", str(tmp_path), "--markdown"])
    pairs = read_csv(tmp_path / "pairs.csv")
    summaries = {(r["config"], r["arm"], r["stratum"]): r
                 for r in read_csv(tmp_path / "summary.csv")}
    assert len(pairs) == 2 * len(compare.STRATA)
    for row in pairs:
        summary = summaries[(row["config"], row["arm"], row["stratum"])]
        assert all(row[field] == summary[field] for field in compare.CRITERIA_COLUMNS)
    output = capsys.readouterr().out
    assert output.count("| arm | reviews |") == 2
    data_lines = [line for line in output.splitlines() if line.startswith(("| all_human |", "| llm_only_fixed |"))]
    assert [line.split(" | ")[0] for line in data_lines] == ["| all_human", "| llm_only_fixed"] * 2
    for line in data_lines[::2]:
        cells = line.split("|")
        assert all(cells[i].strip() == "" for i in (4, 5, 7))
    compare.main(["pairs", str(tmp_path), "--reference", "llm_only_fixed"])
    assert {row["arm"] for row in read_csv(tmp_path / "pairs.csv")} == {"all_human"}

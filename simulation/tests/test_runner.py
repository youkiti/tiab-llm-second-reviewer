"""Grid, paired random streams, and durable CSV checks (14.2, 15.5, 19)."""

import csv
from dataclasses import replace

import numpy as np
import pytest

from tiab_sim.arms import ARMS
from tiab_sim.runner import BASE, build_grid, dataset_for, main, run_grid, run_one


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def without_time(rows):
    return [{k: v for k, v in row.items() if k != "elapsed_ms"} for row in rows]


def test_grid():
    grid = build_grid("one_factor")
    ids = [s.scenario_id for s in grid]
    assert len(set(ids)) == len(ids)
    assert ids[0] == "base"
    assert {"n=500", "p=0.001", "c=0.002-0.02"} <= set(ids)
    factors = {"n": [500, 2000, 10000, 50000],
               "p": [0.001, 0.005, 0.01, 0.02, 0.05, 0.10, 0.30],
               "se": [0.80, 0.85, 0.90, 0.95, 0.99], "sp": [0.80, 0.90, 0.95, 0.99],
               "auc": [0.75, 0.90, 0.95], "n_pos": [100, 200, 300, 500]}
    expected = 1 + sum(sum(v != getattr(BASE, k) for v in values)
                       for k, values in factors.items())
    expected += sum((a, b) != (BASE.c1, BASE.c2)
                    for a in [0.002, 0.005, 0.01] for b in [0.02, 0.05, 0.10])
    assert len(grid) == expected
    assert build_grid("base") == [BASE]
    with pytest.raises(ValueError):
        build_grid("unknown")


def test_csv_resume_and_streams(tmp_path):
    grid = build_grid("smoke")
    path = tmp_path / "runs.csv"
    assert run_grid(grid, 2, path) == 3 * 2 * len(ARMS)
    rows = read(path)
    assert len(rows) == 3 * 2 * len(ARMS)
    expected_header = ("scenario_id n p se sp auc n_pos n_neg c1 c2 draws checkpoint_step "
                       "plateau_steps safety_order stop_rule target_recall alpha trigger retest "
                       "low_procedure spot_n rank_shape hybrid_cut inc_share se_final h_se h_se_ta h_sp rho_hl rho_hh calib_batch master_seed rep data_rep arm r true_cat est_lo est_med est_hi "
                       "sel_cat sel_single sel_spanned audit_n audit_census tp fn sensitivity y y90 r_final tp_final sensitivity_final y_final y90_final advanced unique_human "
                       "workload_fraction procedure n_tests stopped_by_test exhausted calib_n calib_pos calib_threshold filtered_share filter_sensitivity_final elapsed_ms").split()
    assert list(rows[0]) == expected_header
    for row in rows:
        assert row["safety_order"] == "3|0|1|2"
        assert int(row["r"]) >= 1 and int(row["y"]) in (0, 1)
        assert 0 <= float(row["workload_fraction"]) <= 1
        assert int(row["unique_human"]) <= int(row["n"])
    original = path.read_bytes()
    assert run_grid(grid, 2, path) == 0
    assert path.read_bytes() == original
    assert run_grid(grid, 3, path) == 3 * len(ARMS)
    resumed = read(path)
    assert len(resumed) == len({(r["scenario_id"], r["rep"], r["arm"]) for r in resumed})
    other = tmp_path / "other.csv"
    run_grid(grid, 2, other)
    assert without_time(read(other)) == without_time(rows)
    subset = tmp_path / "subset.csv"
    run_grid(grid, 2, subset, arms=("adaptive_stratified",))
    assert without_time(read(subset)) == without_time(
        [r for r in rows if r["arm"] == "adaptive_stratified"])
    run_grid(grid, 2, subset)
    key = lambda r: (r["scenario_id"], r["rep"], r["arm"])
    assert sorted(without_time(read(subset)), key=key) == sorted(without_time(rows), key=key)


def test_safety_order_csv(tmp_path):
    scenario = replace(BASE, scenario_id="mid", n=2000, n_pos=100, n_neg=100,
                       draws=2000, safety_order=(3, 1, 0, 2))
    path = tmp_path / "mid.csv"
    run_grid([scenario], 1, path)
    assert all(row["safety_order"] == "3|1|0|2" for row in read(path))


def test_scenario_filter_preserves_streams(tmp_path):
    grid = build_grid("smoke")
    full = tmp_path / "full.csv"
    part = tmp_path / "part.csv"
    run_grid(grid, 2, full)
    run_grid(grid[1:2], 2, part)
    assert without_time(read(part)) == without_time(
        [r for r in read(full) if r["scenario_id"] == grid[1].scenario_id])


def test_scenario_order_preserves_streams(tmp_path):
    grid = build_grid("smoke")
    full = tmp_path / "full.csv"
    rev = tmp_path / "rev.csv"
    run_grid(grid, 2, full)
    run_grid(list(reversed(grid)), 2, rev)
    key = lambda r: (r["scenario_id"], r["rep"], r["arm"])
    assert sorted(without_time(read(rev)), key=key) == sorted(
        without_time(read(full)), key=key)


def test_cli_scenario_filter_preserves_streams(tmp_path):
    full = tmp_path / "full.csv"
    part = tmp_path / "part.csv"
    main(["--grid", "smoke", "--reps", "1", "--out", str(full)])
    main(["--grid", "smoke", "--reps", "1", "--out", str(part),
          "--scenario", "p0.10"])
    assert without_time(read(part)) == without_time(
        [r for r in read(full) if r["scenario_id"] == "smoke_p0.10"])


def test_cli(tmp_path, capsys):
    path = tmp_path / "r.csv"
    args = ["--grid", "smoke", "--reps", "1", "--out", str(path)]
    main(args)
    assert path.exists() and str(path) in capsys.readouterr().out
    main(args)
    assert "Zero rows written" in capsys.readouterr().out


def test_pinned_dataset():
    scenario = build_grid("smoke")[0]
    pinned = dataset_for(scenario, 1, data_rep=0)
    assert np.array_equal(pinned.labels, dataset_for(scenario, 0).labels)
    assert not np.array_equal(pinned.labels, dataset_for(scenario, 1).labels)
    assert all(r["rep"] == 1 and r["data_rep"] == 0
               for r in run_one(scenario, 1, data_rep=0))

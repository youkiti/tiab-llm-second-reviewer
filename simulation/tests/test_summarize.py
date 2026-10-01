"""Success probability and category summaries (PROTOCOL.md 9.3, 15.2)."""

import csv

import pytest

import sample_size_power
from tiab_sim import summarize
from tiab_sim.arms import ARMS
from tiab_sim.runner import build_grid, run_grid
from tiab_sim.summarize import lower_limit, main, summarize_rows


@pytest.mark.parametrize("x,n", [(0, 10), (10, 10), (96, 100), (5, 7)])
def test_lower_limit(x, n):
    assert lower_limit(x, n) == sample_size_power.lower_limit(x, n)


def test_hand_summary():
    base = dict(scenario_id="test", n=100, p=0.01, se=0.9, sp=0.9, auc=0.9,
                n_pos=10, n_neg=10, c1=0.005, c2=0.05, true_cat=1,
                stopped_by_test=1, exhausted=0)
    rows = [dict(base, arm="adaptive_stratified", y=y, sensitivity=sensitivity,
                 workload_fraction=work, sel_cat=cat, sel_single=single)
            for y, sensitivity, work, cat, single in
            [(1, 1.0, 0.2, 1, 1), (0, 0.9, 0.4, 2, 0), (1, 1.0, 0.6, 3, 0)]]
    rows += [dict(base, arm="all_human", y=1, sensitivity=1.0, workload_fraction=1.0,
                  sel_cat="", sel_single="", stopped_by_test=0, exhausted=1)
             for _ in range(3)]
    adaptive, fixed = summarize_rows(rows)
    assert adaptive["pi_hat"] == round(2 / 3, 4)
    assert adaptive["lcl95"] == round(lower_limit(2, 3), 4)
    assert adaptive["mean_workload"] == 0.4
    for field in ("cat_agree_rate", "danger_rate", "fallback_rate", "single_rate"):
        assert adaptive[field] == round(1 / 3, 4)
        assert fixed[field] == ""
    assert fixed["pi_hat"] == fixed["mean_workload"] == 1.0
    assert adaptive["median_sensitivity"] == 1.0
    assert adaptive["median_workload"] == 0.4
    assert adaptive["premature_rate"] == 0.3333
    assert fixed["stop_rate"] == 0 and fixed["exhausted_rate"] == 1


def test_end_to_end(tmp_path, capsys):
    runs = tmp_path / "runs.csv"
    summary = tmp_path / "summary.csv"
    run_grid(build_grid("smoke"), 2, runs)
    main([str(runs), "--out", str(summary), "--markdown"])
    with summary.open(newline="", encoding="utf-8") as handle:
        assert len(list(csv.DictReader(handle))) == 3 * len(ARMS)
    assert "adaptive_stratified" in capsys.readouterr().out


def test_runner_column_types(tmp_path, monkeypatch):
    runs = tmp_path / "runs.csv"
    run_grid(build_grid("smoke")[:1], 1, runs, arms=("priority_fixed",))
    captured = []
    monkeypatch.setattr(summarize, "summarize_rows", lambda rows: captured.extend(rows) or [])
    main([str(runs)])
    for field in ("stop_rule", "trigger", "retest", "low_procedure", "rank_shape",
                  "target_recall", "alpha"):
        assert isinstance(captured[0][field], str)
    for field in ("spot_n", "audit_census", "y90"):
        assert type(captured[0][field]) is int

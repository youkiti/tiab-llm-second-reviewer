import csv
import json
import subprocess
import sys
from dataclasses import replace
from fractions import Fraction

import numpy as np
import pytest

from tiab_sim import runner, stoperror, strategies
from tiab_sim.oracle import Oracle
from tiab_sim.stopping import ALPHA, k0, m_min
from tiab_sim.strategies import Context, StrategyParams, run_low, run_prioritized


def rng():
    return np.random.default_rng(np.random.SeedSequence(runner.MASTER_SEED))


@pytest.mark.parametrize("procedure", [run_low, run_prioritized])
@pytest.mark.parametrize("positive", [False, True])
def test_single(procedure, positive):
    ctx = Context(1000, np.zeros(1000, dtype=bool), np.arange(1000))
    truth = np.full(1000, positive, dtype=bool)
    outputs = []
    for retest in ("single", "redraw"):
        view = Oracle(truth).view()
        result = procedure(ctx, view, StrategyParams(retest=retest, trigger="every"), rng())
        outputs.append((result, [(tag, ids.tolist()) for tag, ids in view.events]))
        if retest == "single":
            assert result.n_tests == 1
            assert result.stopped_by_test is not positive
            if positive:
                assert result.exhausted and view.n_revealed == ctx.n
                if procedure == run_prioritized:
                    assert view.events[-1][0] == "priority"
                    assert np.all(np.diff(view.events[-1][1]) < 0)
    if not positive:
        assert outputs[0] == outputs[1]


@pytest.mark.parametrize("procedure", [run_low, run_prioritized])
def test_spend_levels_and_samples(monkeypatch, procedure):
    original = strategies.stopping_test
    calls = []

    def capture(view, cand, found, gen, alpha, target):
        result = original(view, cand, found, gen, alpha, target)
        calls.append((alpha, result))
        assert isinstance(alpha, Fraction)
        assert result.m == m_min(len(cand), k0(found, target), alpha)
        assert result.m >= m_min(len(cand), k0(found, target), ALPHA)
        return result

    monkeypatch.setattr(strategies, "stopping_test", capture)
    truth = np.ones(1000, dtype=bool)
    view = Oracle(truth).view()
    view.reveal(np.arange(100), tag="initial")
    ctx = Context(1000, np.zeros(1000, dtype=bool), np.arange(1000))
    result = procedure(ctx, view, StrategyParams(retest="spend", trigger="every"), rng())
    assert len(calls) == result.n_tests >= 2
    assert [level for level, _ in calls] == [ALPHA / 2**j for j in range(1, len(calls) + 1)]
    first = calls[0][1]
    assert first.m == m_min(first.u, first.k0, ALPHA / 2)


@pytest.mark.parametrize("retest", ["single", "spend"])
def test_ranked_window_unchanged(retest):
    scenario = replace(runner.BASE, n=200, p=0.1, stop_rule="ranked_window")
    baseline = runner.run_one(scenario, 0, arms=stoperror.ARMS)
    actual = runner.run_one(replace(scenario, retest=retest), 0, arms=stoperror.ARMS)
    assert [{k: v for k, v in r.items() if k not in ("retest", "elapsed_ms")} for r in actual] == [
        {k: v for k, v in r.items() if k not in ("retest", "elapsed_ms")} for r in baseline]


def test_cli_resume_and_summary(tmp_path, monkeypatch, capsys):
    scenario = replace(runner.BASE, scenario_id="tiny", n=200, p=0.1, auc=0.55)
    monkeypatch.setattr(stoperror, "GRID", (scenario,))
    original = runner.run_one
    datasets = {}

    def capture(s, rep, master_seed, arms):
        ds = runner.dataset_for(s, rep, master_seed)
        if rep in datasets:
            for field in ("labels", "llm_positive", "score", "final"):
                np.testing.assert_array_equal(getattr(ds, field), getattr(datasets[rep], field))
        datasets[rep] = ds
        return original(s, rep, master_seed, arms)

    monkeypatch.setattr(runner, "run_one", capture)
    args = ["--reps", "3", "--out", str(tmp_path)]
    stoperror.main(args)
    path = tmp_path / "runs.csv"
    saved = path.read_bytes()
    rows = list(stoperror.read_runs(path).values())
    assert len(rows) == 24
    assert tuple(rows[0]) == runner.COLUMNS
    assert {r["r"] for r in rows} == {"20"}
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["reps"] == 3 and manifest["master_seed"] == runner.MASTER_SEED
    assert manifest["retest_rules"] == list(stoperror.RETESTS)
    stoperror.main(args)
    assert path.read_bytes() == saved
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=runner.COLUMNS)
        writer.writeheader()
        writer.writerows(rows[:-1])
    stoperror.main(args)
    restored = list(stoperror.read_runs(path).values())
    assert len(restored) == 24
    assert {k: v for k, v in restored[-1].items() if k != "elapsed_ms"} == {
        k: v for k, v in rows[-1].items() if k != "elapsed_ms"}
    stoperror.main(["summarize", str(tmp_path), "--markdown"])
    with (tmp_path / "summary.csv").open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert tuple(reader.fieldnames) == stoperror.SUMMARY_COLUMNS
        summary = list(reader)
    assert len(summary) == 16
    assert "| premature_rate |" in capsys.readouterr().out


def test_header_refused(tmp_path):
    (tmp_path / "runs.csv").write_text("wrong\n", encoding="utf-8")
    with pytest.raises(ValueError, match="header"):
        stoperror.run_grid([], 3, tmp_path)
    assert not (tmp_path / "manifest.json").exists()


def test_summary_last_row_and_maximum():
    base = dict(scenario_id="a", arm="low_fixed", retest="redraw", rep=0,
                stopped_by_test=1, y=1, exhausted=0, workload_fraction=0.4,
                n_tests=2, sensitivity=0.9)
    rows = [base, dict(base, y=0), dict(base, rep=1, stopped_by_test=0, y=0, exhausted=1),
            dict(base, scenario_id="b")]
    summary = stoperror.summary_rows(rows)
    a, b, maximum = summary
    assert a["runs"] == 2 and a["premature_rate"] == 0.5
    assert a["premature_mcse"] == pytest.approx(np.sqrt(0.5 * 0.5 / 2))
    assert a["miss_rate"] == 1 and a["stop_rate"] == a["exhausted_rate"] == 0.5
    assert a["mean_workload_fraction"] == 0.4 and a["mean_n_tests"] == 2
    assert a["mean_sensitivity"] == 0.9 and b["premature_rate"] == 0
    assert maximum["max_premature_rate"] == 0.5 and maximum["max_premature_scenario"] == "a"


def test_grid_and_no_optuna():
    assert len(stoperror.GRID) == 24
    assert {s.auc for s in stoperror.GRID} == {0.55, 0.75, 0.90}
    assert {round(s.p * s.n) for s in stoperror.GRID} == {20, 50, 100, 300}
    assert runner.dataset_for(stoperror.GRID[0], 0).n == 10000
    subprocess.run([sys.executable, "-c",
                    "import sys; sys.modules['optuna'] = None; import tiab_sim.stoperror"],
                   check=True, capture_output=True)

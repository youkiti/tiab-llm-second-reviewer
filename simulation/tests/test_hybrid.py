"""Hybrid mode boundaries, paired streams, and comparison provenance."""

import csv
import json
from dataclasses import replace

import numpy as np
import pytest

from tiab_sim import compare, runner, summarize
from tiab_sim.oracle import Oracle
from tiab_sim.strategies import Context, StrategyParams, run_hybrid, run_llm_spot


def events(view):
    return [(tag, ids.tolist()) for tag, ids in view.events]


@pytest.mark.parametrize("retest", ["redraw", "cumulative"])
@pytest.mark.parametrize("spot_n", [0, 100, 2000])
@pytest.mark.parametrize("index", [0, 1, 2])
def test_hybrid_llm_matches_spot(retest, spot_n, index):
    ds = runner.dataset_for(runner.build_grid("smoke")[index], 0)
    ctx = Context(ds.n, ds.llm_positive, ds.score)
    params = StrategyParams(hybrid_cut=ds.r + 1, spot_n=spot_n, retest=retest)
    outputs = []
    for procedure in (run_llm_spot, run_hybrid):
        view = Oracle(ds.labels).view()
        view.reveal([0, 1], tag="initial")
        rng = np.random.default_rng(np.random.SeedSequence(runner.MASTER_SEED))
        result = procedure(ctx, view, params, rng)
        outputs.append((result, events(view), rng.random()))
    spot = outputs[0][0]
    name = ("hybrid_all_checked" if spot.exhausted else
            "hybrid_spot_test" if spot.stopped_by_test else "hybrid_spot_stop")
    assert outputs[1] == (replace(spot, name=name), *outputs[0][1:])


@pytest.mark.parametrize("index", [0, 1, 2])
def test_hybrid_zero_cut(index):
    ds = runner.dataset_for(runner.build_grid("smoke")[index], 0)
    view = Oracle(ds.labels).view()
    result = run_hybrid(Context(ds.n, ds.llm_positive, ds.score), view,
                        StrategyParams(hybrid_cut=0), np.random.default_rng(runner.MASTER_SEED))
    tags = [tag for tag, _ in view.events]
    assert result.name == ("hybrid_all_checked" if result.exhausted else "hybrid_cut_test")
    assert tags[:2] == ["llm_positive", "spot_check"]
    assert tags[2:] and set(tags[2:]) <= {"priority", "stop_test"}
    assert result.n_tests == tags.count("stop_test")


@pytest.mark.parametrize("found,mode", [(2, "hybrid_all_checked"), (3, "hybrid_all_checked")])
def test_hybrid_boundary_after_spot(found, mode):
    truth = np.arange(10) < found
    ctx = Context(10, np.arange(10) < 1, np.zeros(10))
    view = Oracle(truth).view()
    result = run_hybrid(ctx, view, StrategyParams(hybrid_cut=3, spot_n=9),
                        np.random.default_rng(runner.MASTER_SEED))
    assert view.positives_found == found and result.name == mode
    assert result.exhausted and result.n_tests == 0


@pytest.mark.parametrize("cut", [-1, 1.5, "50", True, np.bool_(False)])
def test_invalid_hybrid_cut(cut):
    ctx = Context(10, np.zeros(10, dtype=bool), np.zeros(10))
    view = Oracle(np.ones(10, dtype=bool)).view()
    with pytest.raises(ValueError, match="hybrid_cut"):
        run_hybrid(ctx, view, StrategyParams(hybrid_cut=cut),
                   np.random.default_rng(runner.MASTER_SEED))
    assert not view.events


def read(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_hybrid_configs_and_runner_summary(tmp_path):
    review = replace(runner.BASE, n=200, p=0.1, draws=20)
    configs = ("protocol_v0", "hybrid_cut_19", "hybrid_cut_50", "hybrid_cut_100", "hybrid_cut_200")
    compare.run_compare([review], tmp_path, configs, runner.ARMS)
    rows = read(tmp_path / "runs.csv")
    base = {row["arm"]: row for row in rows if row["config"] == "protocol_v0"}
    for row in rows:
        assert row["procedure"]
        if row["arm"] == "hybrid_fixed":
            cut = 50 if row["config"] == "protocol_v0" else int(row["config"].rsplit("_", 1)[1])
            assert int(row["hybrid_cut"]) == cut
            assert row["procedure"].startswith("hybrid_") and row["audit_n"] == "0"
        else:
            assert {k: v for k, v in row.items() if k not in ("config", "elapsed_ms")} == {
                k: v for k, v in base[row["arm"]].items() if k not in ("config", "elapsed_ms")}
    assert base["all_human"]["procedure"] == "all_human"
    assert base["low_fixed"]["procedure"] == "low"
    assert base["priority_fixed"]["procedure"] == "prioritized"
    path = tmp_path / "grid.csv"
    runner.run_grid([review], 1, path)
    summarize.main([str(path), "--out", str(tmp_path / "grid_summary.csv")])
    assert len(read(tmp_path / "grid_summary.csv")) == len(runner.ARMS)


def test_se_range_cli_and_resume(tmp_path):
    args = ["run", "--k", "12", "--draws", "10", "--configs", "protocol_v0",
            "--arms", "hybrid_fixed", "--out", str(tmp_path)]
    compare.main([*args, "--se-range", "0.90,0.99"])
    rows = read(tmp_path / "set.csv")
    defaults = compare.build_realistic_set(12, draws=10)
    assert all(0.90 <= float(row["se"]) <= 0.99 for row in rows)
    assert [(int(row["n"]), float(row["p"])) for row in rows] == [(r.n, r.p) for r in defaults]
    manifest_path = tmp_path / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["prior"] == {k: list(v) for k, v in dict(runner.DEV_PRIOR, se=(0.90, 0.99)).items()}
    compare.main([*args, "--se-range", "0.90,0.99"])
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(ValueError, match="differs"):
        compare.main([*args, "--se-range", "0.91,0.99"])
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
    del manifest["prior"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest.json"):
        compare.main([*args, "--se-range", "0.90,0.99"])


@pytest.mark.parametrize("value", ["0,1", "-0.1,0.9", "0.99,0.9", "0.9,1.1", "nan,1",
                                       "0.9,inf", "0.9", "0.9,1,1", "bad,1"])
def test_invalid_se_range_cli(tmp_path, value):
    with pytest.raises(SystemExit) as error:
        compare.main(["run", "--out", str(tmp_path), f"--se-range={value}"])
    assert error.value.code == 2 and not list(tmp_path.iterdir())


def test_equal_se_bounds_and_manifest_prior(tmp_path):
    prior = dict(runner.DEV_PRIOR, se=(0.95, 0.95))
    assert compare._se_range("0.95,0.95") == prior["se"]
    reviews = compare.build_realistic_set(20, prior=prior, draws=10)
    defaults = compare.build_realistic_set(20, draws=10)
    assert all(review.se == 0.95 for review in reviews)
    assert [(r.n, r.p, r.sp, r.auc) for r in reviews] == [(r.n, r.p, r.sp, r.auc) for r in defaults]
    args = (reviews, tmp_path, 1, runner.MASTER_SEED, 10, ("protocol_v0",), ("hybrid_fixed",))
    compare._freeze(*args, prior=prior)
    with pytest.raises(ValueError, match="manifest.json"):
        compare._freeze(*args, prior=runner.DEV_PRIOR)


def test_guaranteed_rate_and_markdown(capsys):
    rows = []
    for arm in ("hybrid_fixed", "all_human"):
        for i, r in enumerate((10, 20, 30, 100)):
            procedure = "all_human" if arm == "all_human" else (
                "hybrid_cut_test" if i in (1, 3) else "hybrid_spot_stop")
            rows.append(dict(config="protocol_v0", arm=arm, scenario_id=str(i), rep=0,
                             master_seed=runner.MASTER_SEED, n=1000, r=r, tp=r,
                             y=1, y90=1, sensitivity=1, unique_human=500,
                             workload_fraction=0.5, stopped_by_test=1, exhausted=0,
                             procedure=procedure))
    summaries = compare.summarize_rows(rows)
    for row in summaries:
        expected = {"all": 0.5, "1-18": 0.0, "19-49": 0.5, "100-199": 1.0}.get(row["stratum"], "")
        assert row["guaranteed_rate"] == (expected if row["arm"] == "hybrid_fixed" else "")
    compare._markdown(summaries)
    assert "guaranteed_rate" in capsys.readouterr().out.splitlines()[0]

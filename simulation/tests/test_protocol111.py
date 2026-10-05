"""Protocol v1.11 forced checks, comparison paths, and threshold arms."""

import csv
import gzip
import json
from dataclasses import fields, replace

import numpy as np
import pytest
from scipy.stats import rankdata

from tiab_sim import compare, runner
from tiab_sim.arms import ARMS, EstimateParams, run_arm
from tiab_sim.calibrated_arms import CALIB_ARMS, run_calibrated_arm
from tiab_sim.estimate import HIGH, MID
from tiab_sim.oracle import Oracle
from tiab_sim.replay import ReviewScores, dataset_from_scores
from tiab_sim.strategies import (
    Context, StrategyParams, run_by_category, run_hybrid, run_llm_spot, run_prioritized,
    run_sample_threshold, run_score_rank,
)
from tiab_sim.synth import Dataset, HumanParams, draw_humans


def rng():
    return np.random.default_rng(np.random.SeedSequence(runner.MASTER_SEED))


class Ordered:
    def __init__(self, n):
        self.n = n
        self.calls = 0

    def permutation(self, n):
        assert n == self.n
        self.calls += 1
        return np.arange(n)


def test_replay_missing_modes_and_legacy_draws():
    source = ReviewScores("a", np.array([1, 0, 1, 0], dtype=bool),
                          np.array([.8, .1, .2, .9]), np.array([1, 0, 0, 1], dtype=bool))
    legacy_rng, forced_rng, as_is_rng = rng(), rng(), rng()
    human = HumanParams()
    score = source.p + legacy_rng.random(4) * 1e-9
    u = np.empty(4)
    for mask in (source.label, ~source.label):
        size = int(mask.sum())
        u[mask] = 1 - (rankdata(score[mask], method="ordinal") - legacy_rng.random(size)) / size
    h1, h2 = draw_humans(source.label, source.label, u, human, legacy_rng)
    legacy = Dataset(4, source.label, source.p >= .5, score, 2, source.label, 2,
                     h1, h2, filter_score=source.p)
    as_is = dataset_from_scores(source, .5, as_is_rng, missing="as_is")
    forced = dataset_from_scores(source, .5, forced_rng, missing="forced")
    for field in fields(Dataset):
        np.testing.assert_equal(getattr(as_is, field.name), getattr(legacy, field.name))
        if field.name not in ("forced", "llm_positive"):
            np.testing.assert_equal(getattr(forced, field.name), getattr(as_is, field.name))
    np.testing.assert_array_equal(forced.forced, ~source.has_abstract)
    assert forced.llm_positive[forced.forced].all()
    assert as_is.forced is None
    np.testing.assert_array_equal(legacy_rng.random(20), as_is_rng.random(20))
    np.testing.assert_array_equal(forced_rng.random(20), rng_after_replay(source))
    with pytest.raises(ValueError, match="missing"):
        dataset_from_scores(source, .5, rng(), missing="other")
    for arm in ("low_fixed", "llm_only_fixed", "hybrid_fixed", "score_rank_fixed",
                "sample_threshold_fixed"):
        view = Oracle(forced.labels).view()
        run_arm(arm, Context(4, forced.llm_positive, forced.score, forced.forced,
                             forced.filter_score), view, EstimateParams(),
                StrategyParams(sample_batch=1, spot_n=0), rng())
        assert view.revealed_mask[forced.forced].all()


def rng_after_replay(source):
    gen = rng()
    dataset_from_scores(source, .5, gen, missing="as_is")
    return gen.random(20)


@pytest.mark.parametrize("path", ["all_checked", "cut_test", "spot_test", "spot_stop"])
def test_hybrid_paths(path):
    n = 100
    truth = np.arange(n) < 60
    llm = np.arange(n) < 59
    params = StrategyParams(spot_n=1, hybrid_cut=100, checkpoint_step=.01)
    if path == "all_checked":
        params = replace(params, spot_n=n)
    elif path == "cut_test":
        params = replace(params, hybrid_cut=50)
    elif path == "spot_stop":
        truth = llm.copy()
    gen = rng()
    if path == "spot_test":
        chosen = rng().choice(np.flatnonzero(~llm), 1, replace=False)[0]
        truth[59] = False
        truth[chosen] = True
    view = Oracle(truth).view()
    result = run_hybrid(Context(n, llm, -np.arange(n)), view, params, gen)
    assert result.name == "hybrid_" + path
    assert result.n_tests == sum(tag == "stop_test" for tag, _ in view.events)
    if path == "spot_stop":
        assert result.n_tests == 0 and not result.stopped_by_test
        spot = run_llm_spot(Context(n, llm, -np.arange(n)), Oracle(truth).view(), params, rng())
        assert spot.name == "llm_spot" and spot.n_tests == 0 and not spot.stopped_by_test
    elif path != "all_checked":
        assert result.stopped_by_test and result.n_tests >= 1


@pytest.mark.parametrize("extend", [False, True])
def test_threshold_sample_usable_positives_and_inclusive_ties(extend):
    truth = np.array([1, 1, 1, 1, 0, 0, 0, 0], dtype=bool)
    forced = np.array([1, extend, 0, 0, 0, 0, 1, 0], dtype=bool)
    cut = np.array([.01, .7, .8, .6, .6, .59, .1, .9])
    ctx = Context(8, truth, cut + np.arange(8) * 1e-9, forced, cut)
    gen = Ordered(8)
    view = Oracle(truth).view()
    batch = 2 if extend else 4
    result = run_sample_threshold(ctx, view, StrategyParams(sample_batch=batch), gen)
    assert gen.calls == 1
    assert (result.calib_n, result.calib_pos, result.calib_threshold) == (4, 2 if extend else 3, .6)
    assert result.name == "sample_threshold" and result.n_tests == 0
    assert not result.stopped_by_test and not result.exhausted
    np.testing.assert_array_equal(view.revealed_mask, [1, 1, 1, 1, 1, 0, 1, 1])
    assert [ids.tolist() for tag, ids in view.events if tag == "forced"] == [[6]]
    assert [ids.tolist() for tag, ids in view.events if tag == "above_threshold"] == [[4, 7]]
    assert sum(tag == "threshold_sample" for tag, _ in view.events) == (2 if extend else 1)


@pytest.mark.parametrize("batch", [2, 5, 10])
@pytest.mark.parametrize("usable", [False, True])
def test_threshold_census_and_last_short_batch(batch, usable):
    truth = np.array([1, 0, 0, 0, usable], dtype=bool)
    forced = np.array([1, 0, 0, 0, 0], dtype=bool)
    ctx = Context(5, truth, np.arange(5), forced)
    view = Oracle(truth).view()
    result = run_sample_threshold(ctx, view, StrategyParams(sample_batch=batch), Ordered(5))
    assert result.exhausted and view.n_revealed == result.calib_n == 5
    assert result.calib_pos == int(usable)
    assert result.calib_threshold == (4 if usable else None)
    assert all(tag == "threshold_sample" for tag, _ in view.events)


@pytest.mark.parametrize("batch", [0, -1, 1.5, True, np.bool_(True), None, "2"])
def test_sample_batch_validation(batch):
    with pytest.raises(ValueError, match="sample_batch"):
        StrategyParams(sample_batch=batch)


def test_score_rank_forced_first_and_unforced_equivalence():
    ds = runner.dataset_for(replace(runner.BASE, n=500, p=.1), 0)
    ctx = Context(ds.n, ds.llm_positive, ds.score)
    views = [Oracle(ds.labels).view(), Oracle(ds.labels).view()]
    a = run_prioritized(ctx, views[0], StrategyParams(), rng())
    b = run_score_rank(ctx, views[1], StrategyParams(), rng())
    assert a == b
    np.testing.assert_array_equal(views[0].revealed_mask, views[1].revealed_mask)
    forced = np.arange(ds.n) >= 490
    view = Oracle(ds.labels).view()
    run_score_rank(replace(ctx, forced=forced), view, StrategyParams(), rng())
    assert view.events[0][0] == "forced"
    np.testing.assert_array_equal(view.events[0][1], np.flatnonzero(forced))
    assert ARMS[-2:] == ("score_rank_fixed", "sample_threshold_fixed")


def forced_ranking_context(category):
    n = 1000
    truth = np.arange(n) < (20 if category == MID else 100)
    forced = np.arange(n) >= 900
    return Context(n, truth | forced, -np.arange(n), forced), truth


@pytest.mark.parametrize("category", [MID, HIGH])
def test_by_category_forced_before_early_stop(category):
    ctx, truth = forced_ranking_context(category)
    view = Oracle(truth).view()
    result = run_by_category(ctx, view, category, StrategyParams(checkpoint_step=.01), rng())
    assert result.stopped_by_test and not result.exhausted
    assert view.revealed_mask[ctx.forced].all()
    assert view.events[0][0] == "forced"
    np.testing.assert_array_equal(view.events[0][1], np.flatnonzero(ctx.forced))


@pytest.mark.parametrize("category", [MID, HIGH])
def test_adaptive_oracle_forced_before_early_stop(category):
    ctx, truth = forced_ranking_context(category)
    view = Oracle(truth).view()
    result = run_arm("adaptive_oracle", ctx, view, EstimateParams(),
                     StrategyParams(checkpoint_step=.01), rng(), true_category=category)
    assert result.sel_category == category
    assert result.strategy.stopped_by_test and not result.strategy.exhausted
    assert view.revealed_mask[ctx.forced].all()


@pytest.mark.parametrize("category", [MID, HIGH])
def test_by_category_without_forced_preserves_draws(category):
    ctx, truth = forced_ranking_context(category)
    ctx = replace(ctx, forced=None)
    views = [Oracle(truth).view(), Oracle(truth).view()]
    direct_rng, adaptive_rng = rng(), rng()
    params = StrategyParams(checkpoint_step=.01)
    direct = run_prioritized(ctx, views[0], params, direct_rng)
    adaptive = run_by_category(ctx, views[1], category, params, adaptive_rng)
    assert direct == adaptive
    np.testing.assert_array_equal(views[0].revealed_mask, views[1].revealed_mask)
    np.testing.assert_array_equal(direct_rng.random(20), adaptive_rng.random(20))


@pytest.mark.parametrize("category", [MID, HIGH])
def test_priority_fixed_without_llm_may_leave_forced_unchecked(category):
    """The comparison without LLM is exempt from section 18's forced checks."""
    ctx, truth = forced_ranking_context(category)
    view = Oracle(truth).view()
    result = run_arm("priority_fixed", ctx, view, EstimateParams(),
                     StrategyParams(checkpoint_step=.01), rng())
    assert result.strategy.stopped_by_test and not result.strategy.exhausted
    assert not view.revealed_mask[ctx.forced].all()


@pytest.mark.parametrize("arm", CALIB_ARMS)
def test_calibrated_forced_never_filters_or_sets_threshold(arm):
    truth = np.array([1, 0, 1, 0, 1, 0, 0], dtype=bool)
    cut = np.array([.01, .2, .7, .1, .05, .6, .7])
    ds = Dataset(7, truth, truth, cut, 3, truth, 3, truth, truth,
                 forced=np.array([1, 0, 0, 0, 1, 0, 0], dtype=bool))
    result = run_calibrated_arm(arm, ds, Ordered(7), 2)
    assert result["calib_n"] == 4 and result["calib_threshold"] == .7
    assert result["unique_human"] == 6 and result["filtered_share"] == 1 / 7
    assert result["filter_sensitivity_final"] == 1
    no_forced = replace(ds, forced=None)
    assert run_calibrated_arm(arm, no_forced, rng(), 2) == run_calibrated_arm(
        arm, replace(ds, forced=np.zeros(7, dtype=bool)), rng(), 2)


def read(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize("command", ["run", "replay"])
def test_cli_reviewer_defaults_missing_and_reps(tmp_path, monkeypatch, command):
    monkeypatch.setattr(compare, "build_realistic_set", lambda *a, **kw: [
        replace(runner.BASE, n=12, p=.25, draws=10)])
    source_args = ["--k", "1"]
    if command == "replay":
        path = tmp_path / "scores.gz"
        records = [dict(id=str(i), review="a", label=int(i < 3), p=i/12,
                        has_abstract=i != 0) for i in range(12)]
        path.write_bytes(gzip.compress("".join(json.dumps(r) + "\n" for r in records).encode()))
        source_args = ["--scores", str(path), "--missing", "as_is"]
    out = tmp_path / "out"
    args = [command, *source_args, "--out", str(out), "--configs", "protocol_v0",
            "--arms", "sample_threshold_fixed", "--reps", "2", "--h-se", "0.95",
            "--calib-batch", "4", "--draws", "10"]
    compare.main(args)
    scenario = read(out / "set.csv")[0]
    assert float(scenario["h_se"]) == float(scenario["h_se_ta"]) == .95
    assert float(scenario["h_sp"]) == .8
    for row in read(out / "runs.csv"):
        assert int(row["calib_n"]) in (4, 8, 12)
        assert int(row["calib_pos"]) >= 1
        assert float(row["filtered_share"]) == (12 - int(row["unique_human"])) / 12
        assert row["filter_sensitivity_final"] == ""
    if command == "replay":
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        assert manifest["data"]["missing"] == "as_is"
        before = {p.name: p.read_bytes() for p in out.iterdir()}
        with pytest.raises(ValueError, match="manifest.json differs"):
            compare.main([*args, "--missing", "forced"])
        assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    compare.main([*args, "--out", str(tmp_path / "outside"), "--h-se-ta", "0.8"])
    assert float(read(tmp_path / "outside" / "set.csv")[0]["h_se_ta"]) == .8


@pytest.mark.parametrize("reps", [1, 2])
def test_paths_cli(tmp_path, capsys, reps):
    rows = [dict(config="c", arm=arm, procedure=procedure, scenario_id=str(i), rep=rep,
                 workload_fraction=w, tp_final=tp, r_final=r, sensitivity_final=tp/r)
            for arm in ("a", "b") for rep in range(reps)
            for i, (procedure, w, tp, r) in enumerate((
                ("x", .2, 10, 10), ("x", .4, 10, 20), ("y", .9, 19, 20)))]
    with (tmp_path / "runs.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    compare.main(["paths", str(tmp_path), "--markdown"])
    result = read(tmp_path / "paths.csv")
    assert len(result) == 4 and "run_share" in capsys.readouterr().out
    for row in result:
        x = row["procedure"] == "x"
        assert int(row["runs"]) == (2 if x else 1) * reps
        assert float(row["run_share"]) == pytest.approx(2/3 if x else 1/3)
        assert float(row["mean_workload"]) == pytest.approx(.3 if x else .9)
        assert float(row["pooled_sensitivity"]) == pytest.approx(2/3 if x else .95)
        assert float(row["pi95"]) == (.5 if x else 1)
    assert compare.paths_rows([]) == []

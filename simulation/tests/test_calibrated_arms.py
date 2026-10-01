"""Calibrated reference arms and review-cluster replication summaries."""

import csv
import gzip
import json
import zlib
from dataclasses import replace

import numpy as np
import pytest

from tiab_sim import compare, runner
from tiab_sim.calibrated_arms import CALIB_ARMS, calibrate, run_calibrated_arm
from tiab_sim.replay import ReviewScores, dataset_from_scores
from tiab_sim.synth import Dataset, HumanParams, make_dataset


class Ordered:
    def __init__(self, order):
        self.order = np.array(order)
        self.calls = 0

    def permutation(self, n):
        assert n == len(self.order)
        self.calls += 1
        return self.order.copy()


def hand_dataset():
    labels, llm, h1, h2 = [np.array(v, dtype=bool) for v in (
        [0, 1, 0, 0, 1, 0, 1, 0], [0, 1, 0, 1, 1, 1, 0, 0],
        [0, 1, 0, 0, 1, 0, 0, 0], [0, 1, 1, 0, 1, 1, 1, 0])]
    return Dataset(8, labels, llm, np.array([.1, .6, .2, .3, .9, .7, .5, .05]),
                   3, labels.copy(), 3, h1, h2)


@pytest.mark.parametrize("i,pos,threshold,passing,advanced,judgments,ceiling,filtered", [
    (0, 1, .6, 2, 3, 11, 2/3, 2/8), (1, 1, .6, 2, 3, 10, 2/3, 2/8),
    (2, 2, .2, 3, 4, 12, 1, 1/8), (3, 2, .2, 3, 4, 11, 1, 1/8),
    (4, 1, .6, 2, 3, 8, 2/3, 2/8), (5, 1, .6, 2, 3, 7, 2/3, 2/8),
    (6, 1, .6, 2, 3, 8, 2/3, 2/8), (7, 1, .6, 2, 3, 7, 2/3, 2/8),
])
def test_hand(i, pos, threshold, passing, advanced, judgments, ceiling, filtered):
    ds = hand_dataset()
    arm = CALIB_ARMS[i]
    gen = Ordered(range(8))
    h1, h2 = (ds.labels, ds.labels) if "exact" in arm else (ds.human1, ds.human2)
    s = h1 | h2 if "dual" in arm else h1 | (ds.llm_positive & ~h1 & h2)
    assert calibrate(gen.order, s, ds.score, 4) == (4, threshold)
    ev = run_calibrated_arm(arm, ds, gen, 4)
    assert gen.calls == 1
    assert ev == dict(r=3, tp=2, fn=1, sensitivity=2/3, r_final=3, tp_final=2,
                     sensitivity_final=2/3, advanced=advanced, unique_human=4 + passing,
                     workload_fraction=judgments/16, procedure=arm, calib_n=4,
                     calib_pos=pos, calib_threshold=threshold, filtered_share=filtered,
                     filter_sensitivity_final=ceiling)
    ids = {1, 2, 4, 5} if i in (2, 3) else {1, 4, 5}
    for record in range(8):
        probe = replace(ds, final=np.arange(8) == record, r_final=1)
        assert run_calibrated_arm(arm, probe, Ordered(range(8)), 4)["tp_final"] == int(record in ids)


def test_extension_and_census():
    ds = hand_dataset()
    order = [0, 3, 7, 2, 5, 6, 1, 4]
    assert calibrate(order, ds.labels, ds.score, 2) == (6, .5)
    ev = run_calibrated_arm(CALIB_ARMS[0], ds, Ordered(order), 2)
    assert (ev["calib_n"], ev["calib_threshold"]) == (6, .5)
    empty = np.zeros(8, dtype=bool)
    ds = replace(ds, human1=empty, human2=empty)
    for arm in (CALIB_ARMS[2], CALIB_ARMS[6]):
        ev = run_calibrated_arm(arm, ds, Ordered(order), 3)
        assert (ev["calib_n"], ev["calib_pos"], ev["calib_threshold"],
                ev["filtered_share"], ev["filter_sensitivity_final"]) == (8, 0, "", 0, 1)
    for batch in (8, 50):
        for arm in CALIB_ARMS:
            ev = run_calibrated_arm(arm, ds, Ordered(order), batch)
            assert ev["calib_n"] == ev["unique_human"] == 8
            assert ev["filtered_share"] == 0


@pytest.mark.parametrize("batch", [0, -1, True, np.bool_(False), 1.5, "4", None])
def test_invalid_batch(batch):
    ds = hand_dataset()
    with pytest.raises(ValueError, match="batch"):
        calibrate(range(8), ds.labels, ds.score, batch)
    with pytest.raises(ValueError, match="batch"):
        run_calibrated_arm(CALIB_ARMS[0], ds, Ordered(range(8)), batch)


def test_unknown_arm():
    with pytest.raises(ValueError, match="unknown"):
        run_calibrated_arm("calib_wrong", hand_dataset(), Ordered(range(8)))


def strip(rows):
    return [{k: v for k, v in row.items() if k != "elapsed_ms"} for row in rows]


def test_shared_stream(monkeypatch):
    scenario = replace(runner.BASE, n=1000, p=.2, calib_batch=20, draws=10)
    orders = []
    original = runner.run_calibrated_arm

    def track(arm, ds, rng, batch):
        order = rng.permutation(ds.n)
        orders.append(order)
        return original(arm, ds, Ordered(order), batch)

    monkeypatch.setattr(runner, "run_calibrated_arm", track)
    rows = runner.run_one(scenario, 0, arms=CALIB_ARMS, data_rep=0)
    assert all(np.array_equal(orders[0], order) for order in orders)
    exact = [r for r in rows if "_exact_" in r["arm"]]
    assert len({(r["calib_n"], r["calib_threshold"]) for r in exact}) == 1
    assert strip(runner.run_one(scenario, 0, arms=CALIB_ARMS[::-1], data_rep=0)) == strip(rows[::-1])
    assert strip(runner.run_one(scenario, 0, arms=CALIB_ARMS[::2], data_rep=0)) == strip(rows[::2])
    runner.run_one(scenario, 1, arms=CALIB_ARMS, data_rep=0)
    assert not np.array_equal(orders[0][:20], orders[-1][:20])
    assert runner.ALL_ARMS[-8:] == CALIB_ARMS


def hand_rows():
    rows = []
    for sid, rep, w, tp, r, cn, threshold, filtered, ceiling in (
        ("a", 0, .2, 8, 10, 4, .6, .5, .8), ("a", 1, .4, 10, 10, 6, .4, .25, 1),
        ("b", 0, .6, 10, 20, 8, "", 0, 1), ("b", 1, .8, 18, 20, 10, .2, .25, .9),
    ):
        rows.append(dict(config="c", arm="calib", scenario_id=sid, rep=rep,
                         master_seed=runner.MASTER_SEED, workload_fraction=w,
                         sensitivity_final=tp/r, tp_final=tp, r_final=r,
                         y_final=int(tp/r >= .95), y90_final=int(tp/r >= .90),
                         n=100, advanced=20, calib_n=cn, calib_threshold=threshold,
                         filtered_share=filtered, filter_sensitivity_final=ceiling))
    return rows


def test_reps_arithmetic_and_bootstrap():
    rows = hand_rows()
    result = compare.reps_rows(rows)
    row = result[0]
    assert tuple(row) == compare.REPS_COLUMNS
    assert row["reviews"] == row["reps"] == 2
    assert row["mean_workload"] == pytest.approx(.5)
    assert row["mean_sensitivity"] == pytest.approx(.8)
    assert row["pooled_sensitivity"] == 46/60
    assert row["miss_rate95"] == .75 and row["miss_rate90"] == .5
    assert row["advanced_share"] == .2
    assert row["mean_calib_n"] == 7 and row["median_calib_threshold"] == .4
    assert row["mean_filtered_share"] == .25
    assert row["mean_filter_sensitivity"] == pytest.approx(.925)
    assert row["no_filter_rate"] == .25
    assert compare.reps_rows([dict(rows[0], workload_fraction=99), *rows]) == result
    assert compare.reps_rows(rows[::-1]) == result
    rng = np.random.default_rng(np.random.SeedSequence(
        runner.MASTER_SEED, spawn_key=(zlib.crc32(b"compare_reps"),)))
    indices = rng.integers(2, size=(2000, 2))
    for name, means in (("mean_workload", [.3, .7]), ("mean_sensitivity", [.9, .7])):
        lo, hi = np.percentile(np.array(means)[indices].mean(axis=1), [2.5, 97.5])
        assert row[name + "_lo"] == pytest.approx(lo)
        assert row[name + "_hi"] == pytest.approx(hi)
    other = [dict(r, arm="human", calib_n="", calib_threshold="", filtered_share="",
                  filter_sensitivity_final="") for r in rows]
    summaries = compare.reps_rows(rows + other)
    assert summaries[0]["mean_workload_lo"] == summaries[1]["mean_workload_lo"]
    assert all(summaries[1][k] == "" for k in compare.REPS_COLUMNS[-5:])
    assert compare.reps_rows([]) == []
    assert compare.reps_rows(rows[:1])[0]["reps"] == 1
    for invalid in (rows[:-1], rows + other[:-1], [*rows, dict(rows[0], master_seed=1)]):
        with pytest.raises(ValueError):
            compare.reps_rows(invalid)
    for fn in (compare.summarize_rows, compare.pair_rows):
        with pytest.raises(ValueError, match="replication"):
            fn(rows)


@pytest.mark.parametrize("command", ["run", "replay"])
def test_reps_cli(tmp_path, capsys, command, monkeypatch):
    if command == "run":
        monkeypatch.setattr(compare, "build_realistic_set", lambda *a, **kw: [
            replace(runner.BASE, scenario_id="small", n=80, p=.2, draws=10)])
        source_args = ["--k", "1"]
    else:
        scores = tmp_path / "scores.gz"
        scores.write_bytes(gzip.compress(("".join(json.dumps(dict(
            id=str(i), review="a", label=int(i < 4), p=i/20, has_abstract=True)) + "\n"
            for i in range(20))).encode("utf-8")))
        source_args = ["--scores", str(scores)]
    out = tmp_path / "out"
    args = [command, *source_args, "--out", str(out), "--configs", "protocol_v0",
            "--draws", "10", "--reps", "3", "--calib-batch", "4"]
    compare.main(args)
    with (out / "runs.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 3 * len(runner.ALL_ARMS)
    for arm in runner.ALL_ARMS:
        assert {r["rep"] for r in rows if r["arm"] == arm} == {"0", "1", "2"}
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["reps"] == 3 and manifest["data"]["calib_batch"] == 4
    frozen = (out / "set.csv").read_bytes()
    capsys.readouterr()
    compare.main(args)
    assert capsys.readouterr().out.count("Wrote 0 rows") == 3
    assert (out / "set.csv").read_bytes() == frozen
    for extra in (["--reps", "2"], ["--calib-batch", "5"]):
        with pytest.raises(ValueError, match="differs"):
            compare.main(args + extra)
    compare.main(["reps", str(out), "--markdown"])
    assert "mean_calib_n" in capsys.readouterr().out
    with (out / "reps.csv").open(encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == list(compare.REPS_COLUMNS)
        assert len(list(reader)) == len(runner.ALL_ARMS)
    for cmd in ("summarize", "pairs"):
        with pytest.raises(ValueError, match="replication"):
            compare.main([cmd, str(out)])
    for extra in (["--reps", "0"], ["--calib-batch", "0"]):
        with pytest.raises(SystemExit):
            compare.main(args + extra)


@pytest.mark.parametrize("arm", CALIB_ARMS)
def test_replay_filter_is_inclusive_on_unjittered_probability(arm):
    label = np.arange(20) < 10
    scores = ReviewScores("a", label, np.where(label, .3, .1), np.ones(20, dtype=bool))
    ds = dataset_from_scores(scores, .5, np.random.default_rng(0),
                             human=HumanParams(1.0, 1.0, 1.0, 0.0, 0.0))
    assert (ds.human1 == label).all() and (ds.human2 == label).all()
    assert ds.filter_score is not None and (ds.score != ds.filter_score).any()
    order = [0, 10, 11, 12, *[i for i in range(20) if i not in (0, 10, 11, 12)]]
    ev = run_calibrated_arm(arm, ds, Ordered(order), 4)
    assert ev["calib_n"] == 4 and ev["calib_pos"] == 1
    assert ev["calib_threshold"] == .3
    assert ev["filter_sensitivity_final"] == 1
    assert ev["filtered_share"] == 7 / 20


@pytest.mark.parametrize("arm", CALIB_ARMS)
def test_synthetic_filter_uses_score(arm):
    ds = make_dataset(200, .1, .9, .9, .8, np.random.default_rng(1))
    assert ds.filter_score is None
    same = replace(ds, filter_score=ds.score.copy())
    order = np.random.default_rng(2).permutation(200)
    assert (run_calibrated_arm(arm, ds, Ordered(order), 20) ==
            run_calibrated_arm(arm, same, Ordered(order), 20))


def test_same_scenarios_is_nan_aware():
    a = [replace(runner.BASE, scenario_id="x", p=float("nan"))]
    b = [replace(runner.BASE, scenario_id="x", p=float("nan"))]
    assert a != b and compare._same_scenarios(a, b)
    assert not compare._same_scenarios(a, [replace(b[0], scenario_id="y")])
    assert not compare._same_scenarios(a, a + b)
    assert not compare._same_scenarios(a, [replace(b[0], p=.2)])
    assert not compare._same_scenarios([replace(a[0], p=.2)], b)


def test_replay_reps_with_all_positive_review(tmp_path, capsys):
    scores = tmp_path / "scores.gz"
    rows = [dict(id=f"a{i}", review="allpos", label=1, p=.1 * (i % 9) + .05,
                 has_abstract=True) for i in range(12)]
    rows += [dict(id=f"b{i}", review="mixed", label=int(i < 4), p=i / 20,
                  has_abstract=True) for i in range(20)]
    scores.write_bytes(gzip.compress("".join(json.dumps(r) + "\n" for r in rows).encode("utf-8")))
    out = tmp_path / "out"
    args = ["replay", "--scores", str(scores), "--out", str(out), "--reps", "2",
            "--configs", "protocol_v0", "--draws", "10",
            "--arms", "single_human,calib_dual_exact_adj"]
    compare.main(args)
    with (out / "runs.csv").open(encoding="utf-8") as handle:
        got = list(csv.DictReader(handle))
    assert len(got) == 2 * 2 * 2
    for rep in ("0", "1"):
        assert len({r["scenario_id"] for r in got if r["rep"] == rep}) == 2
    capsys.readouterr()
    compare.main(args)
    assert capsys.readouterr().out.count("Wrote 0 rows") == 2

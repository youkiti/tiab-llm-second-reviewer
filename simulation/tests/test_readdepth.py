"""Synthetic checks of the fixed read-depth experiment plan."""

import gzip
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from tiab_sim import readdepth as rd
from tiab_sim.oracle import Oracle
from tiab_sim.replay import ReviewScores
from tiab_sim.runner import MASTER_SEED
from tiab_sim.strategies import Context, read_order, run_read_depth


def context(n, forced=None):
    return Context(n, np.zeros(n, dtype=bool), -np.arange(n, dtype=float), forced)


def run(ta, depth, window=0, forced=None, final=None):
    ctx = context(len(ta), forced)
    oracle = Oracle(np.array(ta, dtype=bool), final)
    view = oracle.view()
    result = run_read_depth(ctx, view, depth, window)
    return view, oracle.evaluate(view), result


def test_forced_order_clipping_and_result():
    forced = np.array([False, True, False, True, False])
    assert read_order(context(5, forced)).tolist() == [1, 3, 0, 2, 4]
    view, ev, result = run([0, 0, 1, 0, 0], 0, forced=forced)
    assert view.events[0][0] == "forced"
    assert view.events[0][1].tolist() == [1, 3]
    assert ev["unique_human"] == 2
    assert (result.name, result.n_tests, result.stopped_by_test, result.exhausted) == (
        "read_depth", 0, False, False)
    view, _, result = run([0] * 5, 99, forced=forced)
    assert result.exhausted and view.n_revealed == 5
    assert run([0] * 5, 0)[0].n_revealed == 0


@pytest.mark.parametrize("value", [-1, True, np.bool_(False), 1.2, "2"])
def test_invalid_depth_arguments(value):
    for depth, window in ((value, 0), (0, value)):
        with pytest.raises(ValueError, match="nonnegative integers"):
            run([0, 1], depth, window)


def test_required_depth_exact_integer_boundary():
    final = np.array([1] * 18 + [0] * 7 + [1, 0, 1], dtype=bool)
    d = rd.required_depth(final, read_order(context(len(final))))
    assert d == 26
    assert run(final, d)[1]["tp_final"] == 19
    assert run(final, d - 1)[1]["tp_final"] == 18
    assert rd.required_depth(np.zeros(3, dtype=bool), np.arange(3)) is None


@pytest.mark.parametrize("ta,depth,window,expected", [
    ([1, 0, 1, 0, 0, 0, 1], 2, 3, 6),
    ([1, 0, 0, 0, 1], 4, 3, 4),
    ([1, 0, 0, 0, 1], 1, 3, 4),
    ([0, 0, 1, 1], 1, 3, 1),
    ([1, 0, 1, 0, 1], 1, 3, 5),
    ([1, 0], 0, 3, 0),
])
def test_extension(ta, depth, window, expected):
    view, _, result = run(ta, depth, window)
    assert view.n_revealed == expected
    assert result.exhausted == (expected == len(ta))
    if expected > depth:
        assert view.events[-1][0] == "read_depth_extend"


@pytest.mark.parametrize("window", [0, 3])
def test_final_does_not_change_reveals(window):
    ta = [1, 0, 1, 0, 0, 0, 1]
    a = run(ta, 2, window, final=np.array(ta, dtype=bool))[0]
    b = run(ta, 2, window, final=np.zeros(len(ta), dtype=bool))[0]
    np.testing.assert_array_equal(a.revealed_mask, b.revealed_mask)
    assert [(t, i.tolist()) for t, i in a.events] == [(t, i.tolist()) for t, i in b.events]


def test_split_and_grids():
    ids = [f"r{i:03}" for i in range(189)]
    split = rd.make_split(ids, MASTER_SEED, 0)
    assert list(map(len, split)) == [63, 63, 63]
    assert sorted(sum(split, [])) == ids
    assert split == rd.make_split(ids[::-1], MASTER_SEED, 0)
    assert split != rd.make_split(ids, MASTER_SEED, 1)
    with pytest.raises(ValueError, match="unique"):
        rd.make_split(["a", "a"], MASTER_SEED, 0)
    assert rd.GRIDS["A0"] == tuple(i / 20 for i in range(20, 3, -1))
    assert rd.GRIDS["A2"] == tuple(i / 4 for i in range(12, -5, -1))
    assert [len(rd.GRIDS[c]) for c in rd.GRIDS] == [17, 9, 17]
    assert (rd.GRIDS["A1"][0], rd.GRIDS["A1"][-1]) == (0, .3)
    row = dict(n=100, n_valid=100, n_forced=0)
    assert rd.candidate_depth("A0", .55, row, None) == 55
    assert rd.candidate_depth("A0", .2, dict(row, n_valid=0), None) == 100


@pytest.mark.parametrize("m,k,passed", [(62, 2, True), (62, 3, False),
                                      (60, 1, True), (60, 2, False), (0, 0, False)])
def test_calibration_boundaries(m, k, passed):
    adopted, walk = rd.calibration_walk([1], lambda _: k, m)
    assert walk[0]["pass"] is passed
    assert adopted == (1 if passed else "all_read")


def test_calibration_stops_at_first_nonpass():
    adopted, walk = rd.calibration_walk([0, 1, 2], lambda v: [2, 3, 0][v], 62)
    assert adopted == 0
    assert [r["value"] for r in walk] == [0, 1]


def test_selection_stable_tie_and_safest_failure():
    rows = [dict(r_final=1), dict(r_final=0)]
    chosen, kept = rd.select_candidate(rows, rd.GRIDS, lambda c, v, r: dict(fail=False, workload=.5))
    assert chosen == "A0"
    assert kept["A0"]["value"] == .2
    chosen, kept = rd.select_candidate(rows, ("A0", "A1"), lambda c, v, r: dict(
        fail=c == "A1", workload=.7 if r["r_final"] else .1))
    assert chosen == "A0" and kept["A0"]["workload"] == pytest.approx(.7)
    assert kept["A1"] == dict(value="all_read", workload=1.)


def quantile_rows():
    rows = []
    for x in (-2, -1, 0, 1, 2):
        for residual in (-.8, -.7, -.6, -.5, -.4, -.3, -.2, -.1, 0, .1):
            n = 100000
            d = round((n + 1) / (1 + np.exp(-(.2 + .4 * x + residual))) - .5)
            rows.append(dict(n=n, d=d, n_valid=n, n_forced=0, r_final=1,
                             **{f: x if i == 0 else 0. for i, f in enumerate(rd.FEATURES)}))
    return rows


def test_quantile_linear_and_train_scaling():
    rows = quantile_rows()
    model, reason = rd.fit_quantile(rows)
    assert reason == "" and model is not None
    x = np.array([[r[f] for f in rd.FEATURES] for r in rows])
    np.testing.assert_allclose(model.mean, x.mean(axis=0))
    assert model.scale[1] == 1
    assert model.coef[1] / model.scale[0] == pytest.approx(.4, abs=.025)
    assert model.coef[0] == pytest.approx(.2, abs=.11)
    eval_row = dict(rows[0], log_n=1e9)
    rd.candidate_depth("A2", 0, eval_row, None, model)
    again, _ = rd.fit_quantile(rows)
    np.testing.assert_array_equal(again.coef, model.coef)
    assert rd.fit_quantile([dict(rows[0], r_final=0)])[0] is None


def test_quantile_failed_or_nonfinite(monkeypatch):
    for result in (SimpleNamespace(success=False, message="failed"),
                   SimpleNamespace(success=True, x=np.full(7, np.nan))):
        monkeypatch.setattr(rd, "linprog", lambda *a, **k: result)
        assert rd.fit_quantile(quantile_rows())[0] is None


@pytest.mark.parametrize("b,c,target", [(0, 0, .0143), (1, 0, .0237), (4, 0, .0470),
                                       (5, 1, .0495), (1, 1, .0189), (2, 1, .0273)])
def test_tango_targets(b, c, target):
    assert rd.tango_upper(b, c, 186) == pytest.approx(target, abs=5e-5)


def test_tango_edges():
    assert rd.tango_upper(4, 0, 4) == 1
    assert -1 < rd.tango_upper(0, 4, 4) < 1
    for b, c, n in ((-1, 0, 5), (4, 3, 5), (0, 0, 0), (True, 0, 5)):
        with pytest.raises(ValueError):
            rd.tango_upper(b, c, n)


def test_gate_arithmetic():
    rows = [dict(review=str(i), r_final=int(v is not None), d_frac=v)
            for i, v in enumerate((.2, .5, .8, None))]
    baseline = {str(i): dict(base_workload=.4) for i in range(4)}
    gate = rd.gate_summary(rows, baseline, 1)
    assert gate["optimistic_floor"] == pytest.approx(.7 / 4)
    assert gate["mean_d_frac_all"] == pytest.approx(1.5 / 4)
    assert gate["evaluable"] == 3 and gate["proceed"]
    assert rd.gate_summary(rows, baseline, 11)["optimistic_floor"] == 0


@pytest.fixture
def files(tmp_path):
    scores = tmp_path / "scores.jsonl.gz"
    records = []
    for i in range(12):
        for j in range(8):
            records.append(dict(id=f"r{i}_{j}", review=f"r{i}", label=int(i > 0 and j == 2),
                                label_ta=int(j in (1, 2)), p=None if j == 7 or i == 11 else (7 - j) / 10,
                                has_abstract=j != 6))
    with gzip.open(scores, "wt", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
    criteria = tmp_path / "criteria.csv"
    criteria.write_text("review,chars\n" + "".join(f"r{i},{100+i}\n" for i in range(12)), encoding="utf-8")
    baseline = tmp_path / "baseline.csv"
    baseline.write_text("config,scenario_id,arm,rep,workload_fraction,r_final,tp_final,y_final\n" +
                        "".join(f"base,replay_r{i},arm,0,1,{int(i>0)},{int(i>0)},1\n" for i in range(12)),
                        encoding="utf-8")
    out = tmp_path / "out"
    args = ["--scores", str(scores), "--out", str(out), "--baseline-runs", str(baseline),
            "--baseline-config", "base", "--baseline-arm", "arm"]
    return args, criteria, out, records


def test_depth_fit_end_to_end(files, tmp_path, monkeypatch):
    args, criteria, out, records = files
    with pytest.raises(ValueError, match="existing"):
        rd.main(["fit", *args, "--boot", "10"])
    original = rd.depth_rows

    def check_split_first(*a):
        assert (out / "split.json").exists()
        return original(*a)

    monkeypatch.setattr(rd, "depth_rows", check_split_first)
    rd.main(["depth", *args, "--criteria-lengths", str(criteria)])
    frozen = {name: (out / name).read_bytes() for name in ("split.json", "depths.csv")}
    ids = tmp_path / "ids.json"
    ids.write_text(json.dumps([records[0]["id"]]), encoding="utf-8")
    monkeypatch.setattr(rd, "depth_rows", lambda *a: pytest.fail("fit recomputed depths"))
    rd.main(["fit", *args, "--boot", "10", "--ids", str(ids), "--markdown"])
    for name in ("gate.json", "rounds.csv", "reviews.csv", "splits.csv", "summary.json", "manifest.json"):
        assert (out / name).is_file()
    for name, content in frozen.items():
        assert (out / name).read_bytes() == content
    rows = rd._csv(out / "reviews.csv")
    assert Counter((r["window"], r["review"]) for r in rows) == Counter(
        (str(w), f"r{i}") for w in (0, 100) for i in range(12))
    assert all(r["value"] == "all_read" and r["unique_human"] == "8" for r in rows)
    assert len(rd._csv(out / "rounds.csv")) == 126
    assert len(rd._csv(out / "splits.csv")) == 42
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["100"]["role"] == "supplementary"
    assert summary["0"]["ids_not_revealed"] == 0
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["criteria_lengths_sha256"] == rd._hash(criteria)
    assert manifest["record_count"] == 96
    (out / "split.json").write_text("{}", encoding="utf-8")
    for command, extra in (("depth", ["--criteria-lengths", str(criteria)]), ("fit", [])):
        with pytest.raises(ValueError, match="frozen split"):
            rd.main([command, *args, *extra])


def test_features_and_cache(files):
    args, criteria, out, records = files
    rd.main(["depth", *args, "--criteria-lengths", str(criteria)])
    row = rd._csv(out / "depths.csv")[0]
    assert float(row["share_pos"]) == 5 / 8
    assert float(row["share_mid"]) == 2 / 8
    assert float(row["share_noabs"]) == 1 / 8
    assert float(row["top1_mean"]) == .7
    assert row["d"] == ""
    scores = rd._scores(args[1])
    datasets = rd.build_replay_set(scores, .3)[1]
    cache = rd.Outcomes(datasets)
    a = cache.outcome("r1", 3, 0)
    assert not cache.masks
    b = cache.outcome("r1", 3, 0, keep_mask=True)
    mask = b.pop("revealed_mask")
    assert a == b and mask.sum() == 3
    assert len(cache.cache) == 1
    with pytest.raises(ValueError, match="criteria"):
        rd.depth_rows(scores, datasets, {})


def test_top_one_percent_counts_all_records():
    p = np.r_[np.linspace(0, 1, 101), np.full(199, np.nan)]
    scores = {"r": ReviewScores("r", np.zeros(300, dtype=bool), p, np.ones(300, dtype=bool))}
    ds = rd.build_replay_set(scores, .3)[1]
    row = rd.depth_rows(scores, ds, {"r": 1})[0]
    assert row["top1_mean"] == pytest.approx(.99)


def test_baseline_missing_duplicate(files):
    args, criteria, out, records = files
    baseline = args[5]
    path = Path(baseline)
    original = path.read_text(encoding="utf-8")
    path.write_text(original + original.splitlines()[1] + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate baseline"):
        rd.main(["depth", *args, "--criteria-lengths", str(criteria)])
    path.write_text("\n".join(original.splitlines()[:-1]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing baseline"):
        rd.main(["depth", *args, "--criteria-lengths", str(criteria)])


def test_rerank_missing_ties_and_order():
    p = np.array([[np.nan, .8, .1, .2, .1, .1],
                  [np.nan, .5, .8, np.nan, .2, .8],
                  [np.nan, .5, .4, .2, .1, .8]])
    jev = np.array([0, 1, 3, 2, 5, 4])
    maximum, rescue = rd.rerank_orders(jev, p)
    assert maximum.tolist() == [0, 1, 2, 5, 3, 4]
    assert rescue.tolist() == [0, 1, 3, 2, 5, 4]


def test_rerank_cli_alignment_and_tango(files, tmp_path):
    args, _, out, records = files
    others = []
    for i in range(2):
        path = tmp_path / f"other{i}.gz"
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for record in reversed(records):
                handle.write(json.dumps(dict(record, label=0)) + "\n")
        others.extend(["--other", f"model{i}={path}"])
    rd.main(["rerank", "--scores", args[1], "--out", str(out), *others])
    assert len(rd._csv(out / "rerank.csv")) == 12
    summary = json.loads((out / "rerank_summary.json").read_text(encoding="utf-8"))
    assert summary["max_minus_jev"]["mean"] == 0
    assert summary["rescue_minus_jev"]["mean"] == 0
    rd.main(["tango", "--n", "186", "--max-b", "2", "--max-c", "1", "--margin", ".02",
             "--out", str(out)])
    assert len(rd._csv(out / "tango_table.csv")) == 6


def test_rescue_keeps_jev_order_within_rescued():
    p = np.array([[.9, .2, .1], [.0, .4, .9], [.0, .0, .0]])
    _, rescue = rd.rerank_orders(np.array([0, 1, 2]), p)
    assert rescue.tolist() == [0, 1, 2]

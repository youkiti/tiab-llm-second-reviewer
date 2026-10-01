"""Real-score replay, paired streams, and frozen CLI outputs."""

import csv
import gzip
import hashlib
import json
import zlib
from dataclasses import FrozenInstanceError, replace

import numpy as np
import pytest

from tiab_sim import compare, runner
from tiab_sim.estimate import category_of
from tiab_sim.replay import ReviewScores, dataset_from_scores, load_scores, observed
from tiab_sim.synth import HumanParams


def record(id="a:0", review="a", label=1, p=0.3, has_abstract=True):
    return dict(id=id, review=review, label=label, p=p, has_abstract=has_abstract)


def write_scores(path, records):
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for item in records:
            handle.write(json.dumps(item) + "\n")
    return path


def scores(label=(1, 0, 1, 0), p=(0.3, 0.3, 0.1, 0.0)):
    return ReviewScores("a", np.array(label, dtype=bool), np.array(p, dtype=float),
                        np.zeros(len(label), dtype=bool))


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_load_order_types_and_counts(tmp_path):
    path = write_scores(tmp_path / "scores.gz", [record(review="b"),
                        record("a:1", label=0, p=0.2, has_abstract=False),
                        record("b:1", review="b", label=0, p=0.9)])
    loaded = load_scores(path)
    assert list(loaded) == ["b", "a"]
    assert loaded["b"].review == "b"
    assert loaded["b"].label.tolist() == [True, False]
    assert loaded["b"].p.tolist() == [0.3, 0.9]
    assert loaded["a"].has_abstract.tolist() == [False]
    assert sum(len(s.label) for s in loaded.values()) == 3
    for s in loaded.values():
        assert s.label.dtype == bool and s.has_abstract.dtype == bool and s.p.dtype == float
    with pytest.raises(FrozenInstanceError):
        loaded["a"].review = "changed"


@pytest.mark.parametrize("key", ["id", "review", "label", "p", "has_abstract"])
def test_missing_keys(tmp_path, key):
    bad = record("a:1")
    del bad[key]
    with pytest.raises(ValueError, match="line 2"):
        load_scores(write_scores(tmp_path / "scores.gz", [record(), bad]))


@pytest.mark.parametrize("updates", [dict(label=-1), dict(label=2), dict(label="1"),
    dict(label=None), dict(p=-0.01), dict(p=1.01), dict(p=float("nan")),
    dict(p=float("inf")), dict(p="0.3"), dict(p=None), dict(id=[]),
    dict(review=None), dict(has_abstract="false")])
def test_invalid_fields(tmp_path, updates):
    with pytest.raises(ValueError, match="line 2"):
        load_scores(write_scores(tmp_path / "scores.gz", [record(), dict(record("a:1"), **updates)]))


def test_duplicate_empty_and_malformed(tmp_path):
    path = tmp_path / "scores.gz"
    with pytest.raises(ValueError, match="line 2: duplicate"):
        load_scores(write_scores(path, [record(), record(review="other")]))
    with pytest.raises(ValueError, match="line 1: empty"):
        load_scores(write_scores(path, []))
    for bad in ("{broken", "[]", "null", ""):
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            handle.write(json.dumps(record()) + "\n" + bad + "\n")
        with pytest.raises(ValueError, match="line 2"):
            load_scores(path)


def test_dataset_threshold_and_ties():
    s = scores()
    ds = dataset_from_scores(s, 0.3, np.random.default_rng(42), missing="as_is")
    assert ds.labels is s.label
    assert ds.n == 4 and ds.r == 2
    np.testing.assert_array_equal(ds.llm_positive, [True, True, False, False])
    np.testing.assert_array_equal(ds.score,
        dataset_from_scores(s, 0.3, np.random.default_rng(42)).score)
    assert ds.score[0] != ds.score[1]
    order = s.p[:, None] < s.p[None, :]
    assert np.all((ds.score[:, None] < ds.score[None, :])[order])
    assert not np.array_equal(ds.score, dataset_from_scores(s, 0.3, np.random.default_rng(7)).score)
    for threshold in (0, 1):
        np.testing.assert_array_equal(dataset_from_scores(s, threshold, np.random.default_rng(1),
                                                        missing="as_is").llm_positive,
                                      s.p >= threshold)


@pytest.mark.parametrize("size", [1, 3])
def test_small_class_reviewer_marginals(size):
    s = scores((1,) * size + (0,), np.linspace(0.1, 0.9, size + 1))
    human = HumanParams(h_se=0.87, h_se_ta=0.87, h_sp=0.95,
                        rho_hl=0.8, rho_hh=0.8)
    rng = np.random.default_rng(20260719)
    included = np.zeros(size + 1)
    for _ in range(20_000):
        included += dataset_from_scores(s, 0.3, rng, human).human1
    rates = included / 20_000
    assert rates[:size].mean() == pytest.approx(0.87, abs=0.01)
    assert rates[size] == pytest.approx(0.05, abs=0.01)


def test_reviewer_correlation_score_direction():
    s = scores((1,) * 50, np.linspace(0.1, 0.9, 50))
    human = HumanParams(rho_hl=0.8, rho_hh=0.8)
    rng = np.random.default_rng(20260719)
    included = np.zeros(50)
    for _ in range(1_000):
        included += dataset_from_scores(s, 0.3, rng, human).human1
    assert included[25:].mean() > included[:25].mean()


@pytest.mark.parametrize("threshold", [-0.1, 1.1, float("nan")])
def test_invalid_threshold(threshold):
    with pytest.raises(ValueError, match="threshold"):
        dataset_from_scores(scores(), threshold, np.random.default_rng(1))


def test_no_positive_and_observed():
    with pytest.raises(ValueError, match="positive label"):
        dataset_from_scores(scores((0, 0), (0.1, 0.9)), 0.3, np.random.default_rng(1))
    assert observed(scores(), 0.3) == dict(se=0.5, sp=0.5, auc=0.625)
    for label in ((0, 0), (1, 1)):
        metrics = observed(scores(label, (0.1, 0.9)), 0.3)
        assert np.isnan(metrics["auc"])
        assert np.isnan(metrics["se" if label[0] == 0 else "sp"])


def test_replay_set_and_streams():
    source = {"z": scores((1, 0), (0.0, 1.0)), "a": scores((1, 1), (0.1, 0.9))}
    reviews, datasets = compare.build_replay_set(source, 0.3, rep=2, draws=20)
    assert [s.scenario_id for s in reviews] == ["replay_z", "replay_a"]
    assert (reviews[0].se, reviews[0].sp, reviews[0].auc) == (0, 0, 0)
    assert reviews[1].auc == 0.5 and np.isnan(reviews[1].sp)
    assert all(s.n == 2 and s.draws == 20 for s in reviews)
    for review, s in zip(reviews, source.values()):
        ds = datasets[review.scenario_id]
        assert review.p == ds.r / ds.n
        children = np.random.SeedSequence(runner.MASTER_SEED, spawn_key=(
            zlib.crc32(review.scenario_id.encode("utf-8")), 2)).spawn(1 + len(runner.ARMS))
        np.testing.assert_array_equal(ds.score, s.p + np.random.default_rng(children[0]).random(2) * 1e-9)


def test_injected_dataset_and_arm_streams(monkeypatch):
    s = scores()
    ds = dataset_from_scores(s, 0.3, np.random.default_rng(1), missing="as_is")
    scenario = replace(runner.BASE, draws=20)

    def unexpected(*args):
        raise AssertionError("synthetic generation called")

    monkeypatch.setattr(runner, "dataset_for", unexpected)
    rows = runner.run_one(scenario, 3, dataset=ds)
    assert all(row["n"] == 4 and row["r"] == 2 and
               row["true_cat"] == category_of(0.5, scenario.c1, scenario.c2) for row in rows)
    human = next(row for row in rows if row["arm"] == "all_human")
    assert human["unique_human"] == 4 and human["sensitivity"] == 1
    only = next(row for row in rows if row["arm"] == "llm_only_fixed")
    assert only["tp"] == int((s.label & (s.p >= 0.3)).sum())
    assert only["unique_human"] == int((s.p >= 0.3).sum())
    subset = runner.run_one(scenario, 3, arms=("adaptive_stratified",), dataset=ds)[0]
    full = next(row for row in rows if row["arm"] == "adaptive_stratified")
    assert {k: v for k, v in subset.items() if k != "elapsed_ms"} == {
        k: v for k, v in full.items() if k != "elapsed_ms"}
    with pytest.raises(ValueError, match="dataset and data_rep"):
        runner.run_one(scenario, 3, data_rep=0, dataset=ds)


def test_replay_cli_resume_and_summaries(tmp_path, capsys):
    path = write_scores(tmp_path / "scores.gz", [record(f"{review}:{i}", review, label, p)
        for i, (label, p) in enumerate(zip((1, 0, 1, 0), (0.3, 0.3, 0.1, 0.0)))
        for review in ("c", "a", "b")])
    out = tmp_path / "out"
    args = ["replay", "--scores", str(path), "--out", str(out), "--draws", "20",
            "--configs", "protocol_v0,hybrid_cut_19", "--arms", "all_human,llm_only_fixed,hybrid_fixed"]
    compare.main(args)
    assert "protocol_v0: 3/3" in capsys.readouterr().out
    saved = (out / "runs.csv").read_bytes()
    assert len(read_csv(out / "runs.csv")) == 18
    assert [r["scenario_id"] for r in read_csv(out / "set.csv")] == ["replay_c", "replay_a", "replay_b"]
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["source"] == "replay" and manifest["scores_file"] == path.name
    assert manifest["scores_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert (manifest["reviews"], manifest["records"], manifest["threshold"]) == (3, 12, 0.3)
    assert manifest["master_seed"] == runner.MASTER_SEED and manifest["rep"] == 0
    assert manifest["draws"] == 20 and len(manifest["configs"]) == 2
    assert manifest["arms"] == ["all_human", "llm_only_fixed", "hybrid_fixed"]
    assert not {"prior", "k", "r_multiplier"} & manifest.keys()
    compare.main(args)
    assert "Wrote 0 rows" in capsys.readouterr().out
    assert (out / "runs.csv").read_bytes() == saved
    compare.main(["summarize", str(out)])
    compare.main(["pairs", str(out)])
    assert read_csv(out / "summary.csv") and read_csv(out / "pairs.csv")
    with pytest.raises(ValueError, match="differs"):
        compare.main([*args, "--threshold", "0.4"])
    with pytest.raises(ValueError, match="manifest.json differs"):
        compare.main([*args, "--threshold", "0.29"])
    write_scores(path, [record()])
    with pytest.raises(ValueError, match="differs"):
        compare.main(args)

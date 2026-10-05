"""Pre-replay checks for screening decisions and final inclusion."""

import csv
import gzip
import hashlib
import json
from dataclasses import replace

import numpy as np
import pytest
from scipy.stats import rankdata

from tiab_sim import compare, runner, summarize
from tiab_sim.arms import ARMS, EstimateParams, run_arm
from tiab_sim.estimate import category_of
from tiab_sim.oracle import Oracle
from tiab_sim.replay import ReviewScores, dataset_from_scores, load_scores, observed
from tiab_sim.strategies import Context, StrategyParams
from tiab_sim.synth import HumanParams, draw_humans


def rng():
    return np.random.default_rng(np.random.SeedSequence(runner.MASTER_SEED))


def write_scores(path, records):
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
    return path


def records():
    return [dict(id=str(i), review="a", label=final, label_ta=ta, p=p,
                 has_abstract=abstract)
            for i, (final, ta, p, abstract) in enumerate([
                (1, 1, None, True), (0, 1, .8, True),
                (0, 0, .1, False), (0, 0, .2, True),
                (1, 1, .9, True), (0, 0, None, True)])]


def execute(ds, arm, est=None, strat=None):
    oracle = Oracle(ds.labels, ds.final)
    view = oracle.view()
    est = est or EstimateParams(n_pos=2, n_neg=2, draws=100)
    result = run_arm(arm, Context(ds.n, ds.llm_positive, ds.score, ds.forced,
                                 ds.filter_score), view, est,
                     strat or StrategyParams(trigger="every", sample_batch=2), rng(),
                     category_of(ds.r / ds.n, est.c1, est.c2))
    return result, view, oracle.evaluate(view)


@pytest.mark.parametrize("missing", ["forced", "as_is"])
@pytest.mark.parametrize("arm", ["low_fixed", "score_rank_fixed",
    "sample_threshold_fixed", "llm_only_fixed", "hybrid_fixed", "adaptive_stratified"])
def test_no_record_dropped(tmp_path, missing, arm):
    source = load_scores(write_scores(tmp_path / "scores.gz", records()))["a"]
    ds = dataset_from_scores(source, .5, rng(), missing=missing)
    assert ds.n == len(records()) == 6
    expected = np.array([True, False, missing == "forced", False, False, True])
    np.testing.assert_array_equal(ds.forced, expected)
    assert np.all(ds.llm_positive[expected])
    assert ds.filter_score[[0, 5]].tolist() == [1., 1.]
    _, view, ev = execute(ds, arm)
    assert view.revealed_mask[expected].all()
    if arm == "llm_only_fixed":
        assert ev["tp_final"] == 2


@pytest.mark.parametrize("arm", ["adaptive_stratified", "adaptive_srs"])
@pytest.mark.parametrize("size", [1, 20])
def test_forced_census_separate_from_audit(tmp_path, arm, size):
    ds = dataset_from_scores(load_scores(write_scores(
        tmp_path / "scores.gz", records()))["a"], .5, rng(), missing="forced")
    result, view, ev = execute(ds, arm, EstimateParams(size, size, draws=100))
    forced_tag, forced_ids = view.events[0]
    audit_tag, audit_ids = view.events[1]
    assert forced_tag == "forced" and audit_tag == "audit"
    np.testing.assert_array_equal(forced_ids, np.flatnonzero(ds.forced))
    assert not ds.forced[audit_ids].any()
    assert result.audit_n == min(size, 2) + min(size, 1) == len(audit_ids)
    if arm == "adaptive_stratified":
        assert ds.llm_positive[audit_ids].sum() == min(size, 2)
        assert (~ds.llm_positive[audit_ids]).sum() == min(size, 1)
    if size == 20:
        assert result.est_lo == result.est_med == result.est_hi == ds.r / ds.n
        assert result.audit_census == (2 if arm == "adaptive_stratified" else 1)
    all_ids = np.concatenate([ids for _, ids in view.events])
    assert ev["unique_human"] == len(set(all_ids)) == len(all_ids)


@pytest.mark.parametrize("arm", ARMS)
def test_final_label_only_affects_scoring(arm):
    n = 240
    ta = np.arange(n) % 4 == 0
    p = np.linspace(0, 1, n)
    p[0] = np.nan
    first = ReviewScores("a", ta.copy(), p, np.ones(n, bool), ta)
    second = replace(first, label=ta & (np.arange(n) < 80))
    outputs = [execute(dataset_from_scores(s, .5, rng()), arm)
               for s in (first, second)]
    left, right = outputs
    assert left[0] == right[0]
    assert [(t, ids.tolist()) for t, ids in left[1].events] == [
        (t, ids.tolist()) for t, ids in right[1].events]
    assert {k: v for k, v in left[2].items() if not k.endswith("_final")} == {
        k: v for k, v in right[2].items() if not k.endswith("_final")}
    assert left[2]["r_final"] != right[2]["r_final"]


@pytest.mark.parametrize("arm", ["adaptive_stratified", "low_fixed", "priority_fixed"])
@pytest.mark.parametrize("retest", ["redraw", "cumulative", "single", "spend"])
def test_stop_samples_are_fresh_and_counts_unique(arm, retest):
    n = 1000
    source = ReviewScores("a", np.ones(n, bool), np.zeros(n), np.ones(n, bool))
    ds = dataset_from_scores(source, .5, rng())
    result, view, ev = execute(ds, arm,
        EstimateParams(5, 5, c1=.8, c2=.9, draws=100),
        StrategyParams(retest=retest, trigger="every"))
    seen, tests = set(), 0
    for tag, ids in view.events:
        if tag == "stop_test":
            tests += 1
            assert seen.isdisjoint(ids)
        seen.update(ids)
    assert tests >= 1
    assert ev["unique_human"] == len(seen)
    if retest == "single":
        assert result.strategy.n_tests == 1
        assert result.strategy.exhausted and not result.strategy.stopped_by_test
        assert len(seen) == n


def test_loader_fallback_and_invalid_two_labels(tmp_path):
    path = tmp_path / "scores.gz"
    old = [{k: v for k, v in rec.items() if k != "label_ta"} for rec in records()]
    source = load_scores(write_scores(path, old))["a"]
    assert source.label_ta is None
    ds = dataset_from_scores(source, .5, rng())
    np.testing.assert_array_equal(ds.labels, ds.final)
    for change, match in [({"label_ta": None}, "label_ta"),
                          ({"label_ta": 0}, "subset"),
                          ({"p": float("nan")}, "p must"),
                          ({"p": float("inf")}, "p must"),
                          ({"p": 1.1}, "p must")]:
        bad = records()
        bad[0].update(change)
        with pytest.raises(ValueError, match=match):
            load_scores(write_scores(path, bad))
    bad = records()
    del bad[-1]["label_ta"]
    with pytest.raises(ValueError, match="mixed label_ta"):
        load_scores(write_scores(path, bad))


@pytest.mark.parametrize("missing", ["forced", "as_is"])
def test_legacy_dataset_matches_two_class_formula(missing):
    source = ReviewScores("old", np.array([1, 0, 1, 0, 1], bool),
                          np.array([.3, .3, .9, .1, .9]),
                          np.array([1, 0, 1, 1, 1], bool))
    human = HumanParams(rho_hl=.5, rho_hh=.25)
    expected_rng = rng()
    score = source.p + expected_rng.random(5) * 1e-9
    u = np.empty(5)
    for mask in (source.label, ~source.label):
        size = int(mask.sum())
        u[mask] = 1 - (rankdata(score[mask], method="ordinal")
                       - expected_rng.random(size)) / size
    h1, h2 = draw_humans(source.label, source.label, u, human, expected_rng)
    ds = dataset_from_scores(source, .5, rng(), human, missing)
    expected_forced = ~source.has_abstract if missing == "forced" else None
    expected_positive = source.p >= .5
    if expected_forced is not None:
        expected_positive |= expected_forced
    for field, expected in dict(labels=source.label, final=source.label,
            score=score, llm_positive=expected_positive, human1=h1, human2=h2,
            forced=expected_forced).items():
        np.testing.assert_array_equal(getattr(ds, field), expected)


def test_observed_uses_valid_outputs_and_distinct_targets():
    source = ReviewScores("a", np.array([1, 1, 0, 0, 0], bool),
                          np.array([np.nan, .5, .2, .5, .1]),
                          np.ones(5, bool), np.array([1, 1, 1, 0, 0], bool))
    assert observed(source, .5) == dict(se=.5, sp=.5, se_final=1., auc=5/6)
    reviews, _ = compare.build_replay_set({"a": source}, .5)
    for key, value in observed(source, .5).items():
        assert getattr(reviews[0], key) == value
    empty = replace(source, p=np.full(5, np.nan))
    assert all(np.isnan(v) for v in observed(empty, .5).values())
    assert compare.build_replay_set({"a": empty}, .5)[0][0].auc == .5


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_undefined_csv_and_aggregations(tmp_path):
    source = []
    for review, final, ta in [("yes", 1, 1), ("ta", 0, 1), ("zero", 0, 0)]:
        source.extend(dict(id=f"{review}:{i}", review=review, label=final if i == 0 else 0,
                           label_ta=ta if i == 0 else 0, p=.8, has_abstract=True)
                      for i in range(4))
    path = write_scores(tmp_path / "scores.gz", source)
    out = tmp_path / "out"
    compare.main(["replay", "--scores", str(path), "--out", str(out),
                  "--configs", "protocol_v0", "--arms", ",".join(runner.ALL_ARMS),
                  "--draws", "20"])
    rows = read_csv(out / "runs.csv")
    for row in rows:
        if int(row["r_final"]) == 0:
            assert all(row[k] == "" for k in
                       ("sensitivity_final", "y_final", "y90_final", "filter_sensitivity_final"))
        if int(row["r"]) == 0:
            assert all(row[k] == "" for k in ("sensitivity", "y", "y90"))
    for command in ("summarize", "pairs", "reps", "paths"):
        compare.main([command, str(out), "--markdown"])
    summary = read_csv(out / "summary.csv")
    all_human = next(r for r in summary if r["arm"] == "all_human" and r["stratum"] == "all")
    assert [all_human[k] for k in ("reviews", "reviews_final", "reviews_ta")] == ["3", "1", "2"]
    assert float(all_human["pi95"]) == 1
    assert float(all_human["pi95_lcl"]) == summarize.lower_limit(1, 1)
    assert all(r["reviews"] == "1" for r in summary if r["stratum"] == "1-18")
    assert all(r["reviews_final"] == "1" for r in read_csv(out / "reps.csv"))
    undefined = [r for r in rows if r["scenario_id"] != "replay_yes"]
    for output in (compare.summarize_rows(undefined), compare.pair_rows(undefined)):
        for row in output:
            assert row["pi95"] == row["mean_sensitivity"] == row["pooled_sensitivity"] == ""
    for row in compare.reps_rows(undefined):
        assert row["mean_sensitivity"] == row["miss_rate95"] == row["miss_rate90"] == ""
    for row in compare.paths_rows(undefined):
        assert row["pi95"] == row["pooled_sensitivity"] == ""


def test_configs_order_and_cutoffs_preserve_audit():
    bounds = [f"bounds_{c1!r}_{c2!r}" for c1 in (.002, .005, .01)
              for c2 in (.02, .05, .10) if (c1, c2) != (.005, .05)]
    names = ["protocol_cumulative", *bounds, "audit_100", "audit_500"]
    assert list(compare.CONFIGS)[-16:-4] == [*names, "protocol_v115"]
    assert list(compare.CONFIG_DESCRIPTIONS)[-16:-4] == [*names, "protocol_v115"]
    baseline = replace(runner.BASE, **compare.CONFIGS["protocol_v0"])
    cumulative = replace(runner.BASE, **compare.CONFIGS["protocol_cumulative"])
    assert replace(cumulative, retest=baseline.retest) == baseline
    assert cumulative.retest == "cumulative"
    source = ReviewScores("a", np.arange(100) < 3, np.linspace(0, 1, 100), np.ones(100, bool))
    ds = dataset_from_scores(source, .5, rng())
    original = EstimateParams(100, 100, draws=20)
    changed = replace(original, **{key: compare.CONFIGS["bounds_0.005_0.02"][key]
                                  for key in ("c1", "c2")})
    a, va, _ = execute(ds, "adaptive_stratified", original)
    b, vb, _ = execute(ds, "adaptive_stratified", changed)
    np.testing.assert_array_equal(va.events[0][1], vb.events[0][1])
    assert a.sel_category != b.sel_category
    assert category_of(.03, original.c1, original.c2) != category_of(.03, changed.c1, changed.c2)


def test_reviews_file_order_manifest_and_unknown(tmp_path):
    source = []
    for review in ("b", "a", "c"):
        source.extend(dict(rec, id=review + rec["id"], review=review) for rec in records())
    path = write_scores(tmp_path / "scores.gz", source)
    selected = tmp_path / "reviews.txt"
    selected.write_text("c\n\nb\n", encoding="utf-8")
    out = tmp_path / "out"
    args = ["replay", "--scores", str(path), "--out", str(out),
            "--configs", "protocol_v0", "--arms", "all_human", "--draws", "20"]
    compare.main([*args, "--reviews-file", str(selected)])
    assert [r["scenario_id"] for r in read_csv(out / "set.csv")] == ["replay_b", "replay_c"]
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["reviews_file"] == selected.name
    assert manifest["reviews_file_sha256"] == hashlib.sha256(selected.read_bytes()).hexdigest()
    assert manifest["label_ta"] is True and manifest["records_no_output"] == 4
    selected.write_text("unknown\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown review ids"):
        compare.main([*args, "--reviews-file", str(selected)])
    args[args.index(str(out))] = str(tmp_path / "unfiltered")
    compare.main(args)
    manifest = json.loads((tmp_path / "unfiltered" / "manifest.json").read_text())
    assert manifest["reviews_file"] is manifest["reviews_file_sha256"] is None
    assert manifest["records_no_output"] == 6


def test_reviewer_transform_uses_three_classes_in_order():
    final = np.array([1, 0, 0, 1, 0, 0], bool)
    ta = np.array([1, 1, 0, 1, 1, 0], bool)
    source = ReviewScores("a", final, np.array([.5, .2, .1, .8, .6, .2]),
                          np.ones(6, bool), ta)
    human = HumanParams(h_se=.9, h_se_ta=.6, rho_hl=.5, rho_hh=.25)
    expected_rng = rng()
    score = source.p + expected_rng.random(6) * 1e-9
    u = np.empty(6)
    for mask in (final, ta & ~final, ~ta):
        size = int(mask.sum())
        u[mask] = 1 - (rankdata(score[mask], method="ordinal")
                       - expected_rng.random(size)) / size
    h1, h2 = draw_humans(ta, final, u, human, expected_rng)
    actual_rng = rng()
    ds = dataset_from_scores(source, .5, actual_rng, human)
    np.testing.assert_array_equal(ds.human1, h1)
    np.testing.assert_array_equal(ds.human2, h2)
    np.testing.assert_array_equal(actual_rng.random(10), expected_rng.random(10))


@pytest.mark.parametrize("arm", ["adaptive_stratified", "adaptive_srs"])
def test_all_false_forced_preserves_streams(arm):
    source = ReviewScores("a", np.arange(100) % 5 == 0,
                          np.linspace(0, 1, 100), np.ones(100, bool))
    ds = dataset_from_scores(source, .5, rng(), missing="as_is")
    left = execute(ds, arm)
    right = execute(replace(ds, forced=np.zeros(100, bool)), arm)
    assert left[0] == right[0]
    assert left[2] == right[2]
    assert [(t, ids.tolist()) for t, ids in left[1].events if ids.size] == [
        (t, ids.tolist()) for t, ids in right[1].events if ids.size]

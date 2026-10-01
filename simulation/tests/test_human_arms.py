"""Two-stage outcomes and imperfect reviewer comparisons."""

import csv
import gzip
import json
from dataclasses import replace

import numpy as np
import pytest
from scipy.stats import norm

from tiab_sim import compare, runner
from tiab_sim.human_arms import HUMAN_ARMS, run_human_arm
from tiab_sim.oracle import Oracle
from tiab_sim.replay import dataset_from_scores, load_scores
from tiab_sim.synth import Dataset, HumanParams, draw_humans, make_dataset, round_half_up


def rng():
    return np.random.default_rng(np.random.SeedSequence(runner.MASTER_SEED))


@pytest.mark.parametrize("shape", ["binormal", "front_loaded"])
def test_original_arrays(shape):
    gen = rng()
    n, r, auc = 2000, 200, 0.8
    labels = np.zeros(n, dtype=bool)
    labels[gen.choice(n, r, replace=False)] = True
    positive = gen.random(n) < np.where(labels, 0.9, 0.2)
    if shape == "binormal":
        score = gen.normal(np.where(labels, np.sqrt(2) * norm.ppf(auc), 0), 1)
    else:
        hard = gen.random(n) < (0.995 - auc) / (0.995 - 0.5)
        score = gen.normal(np.where(labels & ~hard, np.sqrt(2) * norm.ppf(0.995), 0), 1)
    ds = make_dataset(n, 0.1, 0.9, 0.8, auc, rng(), shape)
    for actual, expected in ((ds.labels, labels), (ds.final, labels),
                             (ds.llm_positive, positive), (ds.score, score)):
        np.testing.assert_array_equal(actual, expected)


def test_reference_subset_and_llm():
    ds = make_dataset(300000, 0.6, 0.8, 0.9, 0.8, rng(), inc_share=0.33)
    changed = make_dataset(300000, 0.6, 0.8, 0.9, 0.8, rng(), inc_share=0.33, se_final=0.2)
    assert ds.r_final == max(1, round_half_up(0.33 * ds.r))
    assert not np.any(ds.final & ~ds.labels)
    assert abs(changed.llm_positive[ds.final].mean() - 0.2) < 0.01
    assert abs(ds.llm_positive[ds.final].mean() - 0.8) < 0.01
    np.testing.assert_array_equal(ds.llm_positive[~ds.final], changed.llm_positive[~ds.final])


@pytest.mark.parametrize("share", [0, -0.1, 1.1, float("nan")])
def test_invalid_share(share):
    with pytest.raises(ValueError, match="inc_share"):
        make_dataset(10, 0.1, 0.9, 0.9, 0.8, rng(), inc_share=share)


@pytest.mark.parametrize("params", [dict(h_se=-0.1), dict(h_se_ta=1.1), dict(h_sp=float("nan")),
    dict(rho_hl=1), dict(rho_hl=-1), dict(rho_hl=0.8, rho_hh=0), dict(rho_hh=1.1)])
def test_invalid_human(params):
    with pytest.raises(ValueError):
        HumanParams(**params)


def test_copula_marginals_and_dependence():
    n = 300000
    labels = np.arange(n) < 200000
    final = np.arange(n) < 100000
    gen = rng()
    u = gen.random(n)
    outcomes = []
    for hl, hh in ((0, 0), (0, 0.9), (0.8, 0.8)):
        a, b = draw_humans(labels, final, u, HumanParams(0.7, 0.6, 0.8, hl, hh), gen)
        for h in (a, b):
            for mask, expected in ((final, 0.7), (labels & ~final, 0.6), (~labels, 0.2)):
                assert abs(h[mask].mean() - expected) < 0.01
        outcomes.append((a, b))
    a, b = outcomes[0]
    assert abs(np.corrcoef(a[final], b[final])[0, 1]) < 0.02
    assert np.mean(outcomes[1][0] == outcomes[1][1]) > np.mean(a == b) + 0.15
    assert np.mean(outcomes[2][0][final] == (u[final] < 0.7)) > np.mean(a[final] == (u[final] < 0.7)) + 0.15


def hand_dataset():
    arrays = [np.array(v, dtype=bool) for v in (
        [1, 1, 1, 0, 0, 0], [1, 1, 0, 1, 1, 0],
        [1, 0, 1, 0, 0, 0], [1, 0, 0, 0, 0, 1], [0, 1, 1, 1, 0, 0])]
    labels, llm, final, h1, h2 = arrays
    return Dataset(6, labels, llm, np.arange(6), 3, final, 2, h1, h2)


def test_oracle_reference():
    ds = hand_dataset()
    oracle = Oracle(ds.labels, ds.final)
    view = oracle.view()
    view.reveal([0, 1, 3])
    ev = oracle.evaluate(view)
    assert (ev["tp"], ev["tp_final"], ev["sensitivity_final"], ev["advanced"]) == (2, 1, 0.5, 2)
    with pytest.raises(ValueError, match="subset"):
        Oracle(ds.labels, np.ones(6, dtype=bool))


@pytest.mark.parametrize("arm,ids,judgments", [
    ("single_human", [0, 5], 6), ("dual_human", [0, 1, 2, 3, 5], 12),
    ("human_llm_union", [0, 1, 3, 4, 5], 6), ("human_llm_adjudicated", [0, 1, 3, 5], 9)])
def test_human_counts(arm, ids, judgments):
    ds = hand_dataset()
    ev = run_human_arm(arm, ds)
    assert ev == dict(r=3, tp=int(ds.labels[ids].sum()), fn=3 - int(ds.labels[ids].sum()),
                     sensitivity=ds.labels[ids].sum() / 3, r_final=2,
                     tp_final=int(ds.final[ids].sum()), sensitivity_final=ds.final[ids].sum() / 2,
                     advanced=len(ids), unique_human=6, workload_fraction=judgments / 12,
                     procedure=arm)


def test_all_streams_and_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "perf_counter", lambda: 0.0)
    scenario = replace(runner.BASE, n=100, draws=20)
    all_rows = runner.run_one(scenario, 0, arms=runner.ALL_ARMS)
    original = runner.run_one(scenario, 0)
    assert len(all_rows) == 24
    assert all(tuple(row) == runner.COLUMNS for row in all_rows)
    strip = lambda rows: [{k: v for k, v in row.items() if k != "elapsed_ms"} for row in rows]
    assert strip(all_rows[:12]) == strip(original)
    humans = runner.run_one(scenario, 0, arms=HUMAN_ARMS)
    assert all_rows[12:16] == humans
    ds = runner.dataset_for(scenario, 0)
    for row in all_rows[12:16]:
        expected = run_human_arm(row["arm"], ds)
        assert {key: row[key] for key in expected} == expected
    for row in all_rows[12:]:
        assert row["audit_n"] == row["audit_census"] == row["n_tests"] == row["stopped_by_test"] == 0
        assert row["exhausted"] == 1 and row["est_lo"] == row["sel_cat"] == ""
    path = tmp_path / "runs.csv"
    assert runner.run_grid([scenario], 1, path, arms=HUMAN_ARMS) == 4
    assert runner.run_grid([scenario], 1, path, arms=runner.ALL_ARMS) == 20
    assert runner.run_grid([scenario], 1, path, arms=runner.ALL_ARMS) == 0


def test_replay_rates_and_original_score(tmp_path):
    path = tmp_path / "scores.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for i in range(100000):
            handle.write(json.dumps(dict(id=str(i), review="a", label=int(i % 2 == 0),
                                        p=(i % 100) / 100, has_abstract=True)) + "\n")
    scores = load_scores(path)["a"]
    params = HumanParams(0.7, 0.4, 0.8, 0.8, 0.8)
    ds = dataset_from_scores(scores, 0.3, rng(), params)
    other = dataset_from_scores(scores, 0.3, rng(), params)
    np.testing.assert_array_equal(ds.score, scores.p + rng().random(ds.n) * 1e-9)
    for name in ("human1", "human2"):
        np.testing.assert_array_equal(getattr(ds, name), getattr(other, name))
        assert abs(getattr(ds, name)[ds.final].mean() - 0.7) < 0.01
        assert abs(getattr(ds, name)[~ds.final].mean() - 0.2) < 0.01


def test_reference_summary_and_pairs():
    rows = []
    for sid, n, r, rf, tp, tpf, w, advanced in (
            ("a", 100, 40, 10, 38, 8, 0.5, 45), ("b", 200, 80, 20, 70, 20, 0.75, 80)):
        common = dict(config="protocol_v0", scenario_id=sid, rep=0, master_seed=runner.MASTER_SEED,
                      n=n, r=r, r_final=rf, unique_human=n, stopped_by_test=0, exhausted=1)
        rows.extend([dict(common, arm="all_human", tp=r, tp_final=rf, sensitivity=1,
                          sensitivity_final=1, y=1, y90=1, y_final=1, y90_final=1,
                          workload_fraction=1, advanced=r),
                     dict(common, arm="single_human", tp=tp, tp_final=tpf, sensitivity=tp/r,
                          sensitivity_final=tpf/rf, y=int(tp/r >= .95), y90=int(tp/r >= .9),
                          y_final=int(tpf/rf >= .95), y90_final=int(tpf/rf >= .9),
                          workload_fraction=w, advanced=advanced)])
    summary = next(r for r in compare.summarize_rows(rows) if r["arm"] == "single_human" and r["stratum"] == "all")
    assert summary["pi95"] == summary["pi90"] == summary["pi95_ta"] == 0.5
    assert summary["pooled_sensitivity"] == 28 / 30
    assert summary["pooled_sensitivity_ta"] == 108 / 120
    assert summary["mean_sensitivity"] == 0.9
    assert summary["advanced_share"] == (0.45 + 0.4) / 2
    assert summary["weighted_workload"] == 200 / 300
    assert summary["mean_floor"] == np.mean([compare.workload_floor(100, 40), compare.workload_floor(200, 80)])
    pair = compare.pair_rows(rows)[0]
    assert pair["records_saved"] == 50
    assert pair["diff_sensitivity"] == pytest.approx(-0.1)
    assert pair["advanced_share"] == summary["advanced_share"]
    assert pair["miss_rate90"] == 0.5
    strata = {r["stratum"]: r["reviews"] for r in compare.summarize_rows(rows) if r["arm"] == "single_human"}
    assert strata["1-18"] == strata["19-49"] == 1


@pytest.mark.parametrize("command", ["run", "replay"])
def test_human_cli_freeze(tmp_path, command):
    out = tmp_path / "out"
    args = [command, "--out", str(out), "--draws", "10", "--configs", "protocol_v0"]
    if command == "run":
        args += ["--k", "1", "--inc-share", "0.33"]
    else:
        path = tmp_path / "scores.gz"
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for i in range(20):
                handle.write(json.dumps(dict(id=str(i), review="a", label=int(i < 4),
                                            p=i / 20, has_abstract=True)) + "\n")
        args += ["--scores", str(path)]
    compare.main(args)
    compare.main(["summarize", str(out), "--markdown"])
    compare.main(["pairs", str(out), "--markdown"])
    for name in ("summary.csv", "pairs.csv"):
        with (out / name).open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert set(HUMAN_ARMS) <= {row["arm"] for row in rows}
        assert all("advanced_share" in row for row in rows)
    manifest = json.loads((out / "manifest.json").read_text())
    assert len(manifest["data"]) == (8 if command == "run" else 7)
    compare.main(args)
    with pytest.raises(ValueError, match="set.csv differs"):
        compare.main([*args, "--h-se", "0.8"])

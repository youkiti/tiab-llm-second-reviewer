"""Post hoc robustness of the human-error assumptions (docs/posthoc_astra_plan.md P1)."""

import csv
import gzip
import json

import numpy as np
import pytest

from tiab_sim import compare, posthoc_astra as pa, runner
from tiab_sim.human_arms import run_human_arm
from tiab_sim.replay import ReviewScores, dataset_from_scores
from tiab_sim.synth import HumanParams

REVIEWS = ("RA", "RB", "RC", "RD", "RE")
N_RECORDS = 60
N_FINAL = 10
JEV_MISSES = 4


def make_scores(review, seed):
    """Sixty records, ten final inclusions of which four fall below the 0.3 threshold."""
    rng = np.random.default_rng(seed)
    label = np.zeros(N_RECORDS, dtype=bool)
    label[:N_FINAL] = True
    p = rng.uniform(0.0, 0.25, N_RECORDS)
    p[JEV_MISSES:N_FINAL] = rng.uniform(0.4, 0.9, N_FINAL - JEV_MISSES)
    p[N_FINAL:N_FINAL + 8] = rng.uniform(0.3, 0.7, 8)
    ids = tuple(f"{review}:{i}" for i in range(N_RECORDS))
    return ReviewScores(review, label, p, np.ones(N_RECORDS, dtype=bool), None, ids)


@pytest.fixture
def scores():
    return {review: make_scores(review, i) for i, review in enumerate(REVIEWS)}


@pytest.fixture
def inputs(tmp_path, scores):
    path = tmp_path / "scores.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for s in scores.values():
            for i, rid in enumerate(s.ids):
                handle.write(json.dumps(dict(id=rid, review=s.review, label=int(s.label[i]),
                                             p=float(s.p[i]), has_abstract=True)) + "\n")
    listing = tmp_path / "reviews.csv"
    with listing.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["cochrane_id", "n_records", "r_final", "r_ta"])
        for review in scores:
            writer.writerow([review, N_RECORDS, N_FINAL, N_FINAL])
    return path, listing


def mapping_for(scores):
    """Five two-record studies per review, built from the final inclusions."""
    result = {}
    for review, s in scores.items():
        result[review] = {f"study{k}": {s.ids[2 * k], s.ids[2 * k + 1]} for k in range(N_FINAL // 2)}
    return result


@pytest.mark.parametrize("corr", ["none", "primary", "strong"])
def test_base_reproduces_replay_dataset(scores, corr):
    params = pa.human_params(0.87, 0.80, corr)
    for review, s in scores.items():
        rng = runner.replay_dataset_rng(f"replay_{review}", 0, runner.MASTER_SEED)
        expected = dataset_from_scores(s, 0.3, runner.replay_dataset_rng(f"replay_{review}", 0, runner.MASTER_SEED),
                                       params, "as_is")
        got = pa.dataset_for(pa.draw_base(s, 0.3, rng), params)
        for field in ("labels", "llm_positive", "score", "final", "human1", "human2", "filter_score"):
            assert np.array_equal(getattr(got, field), getattr(expected, field))
        assert (got.n, got.r, got.r_final) == (expected.n, expected.r, expected.r_final)


@pytest.mark.parametrize("corr", ["none", "primary"])
def test_rep0_reproduces_stored_arm_results(scores, corr):
    params = pa.human_params(0.87, 0.80, corr)
    scenarios, datasets = compare.build_replay_set(scores, 0.3, runner.MASTER_SEED, rep=0, human=params,
                                                   missing="as_is")
    for scenario in scenarios:
        review = scenario.scenario_id.removeprefix("replay_")
        base = pa.draw_base(scores[review], 0.3, runner.replay_dataset_rng(scenario.scenario_id, 0,
                                                                          runner.MASTER_SEED))
        ds = pa.dataset_for(base, params)
        for procedure in pa.PROCEDURES:
            stored = run_human_arm(procedure, datasets[scenario.scenario_id])
            got = run_human_arm(procedure, ds)
            assert (got["tp_final"], got["advanced"]) == (stored["tp_final"], stored["advanced"])


def test_independent_sharing_reproduces_dataset(scores):
    params = pa.human_params(0.87, 0.80, "primary")
    mapping = mapping_for(scores)
    for review, s in scores.items():
        rng = runner.replay_dataset_rng(f"replay_{review}", 0, runner.MASTER_SEED)
        base = pa.draw_base(s, 0.3, rng)
        layout = pa.study_layout(s.ids, mapping[review])
        e1, e2 = pa.shared_noise(base, layout, "independent", review, 0, runner.MASTER_SEED)
        ds = pa.dataset_for(base, params, e1, e2)
        expected = dataset_from_scores(s, 0.3, runner.replay_dataset_rng(f"replay_{review}", 0, runner.MASTER_SEED),
                                       params, "as_is")
        assert np.array_equal(ds.human1, expected.human1)
        assert np.array_equal(ds.human2, expected.human2)


def test_full_sharing_is_identical_within_study(scores):
    params = pa.human_params(0.87, 0.80, "none")
    mapping = mapping_for(scores)
    seen_difference = False
    for review, s in scores.items():
        for rep in range(20):
            rng = runner.replay_dataset_rng(f"replay_{review}", rep, runner.MASTER_SEED)
            base = pa.draw_base(s, 0.3, rng)
            layout = pa.study_layout(s.ids, mapping[review])
            e1, e2 = pa.shared_noise(base, layout, "full", review, rep, runner.MASTER_SEED)
            ds = pa.dataset_for(base, params, e1, e2)
            for ids in mapping[review].values():
                a, b = sorted(s.ids.index(i) for i in ids)
                assert ds.human1[a] == ds.human1[b]
                assert ds.human2[a] == ds.human2[b]
            own = pa.dataset_for(base, params)
            seen_difference |= not np.array_equal(own.human1, ds.human1)
    assert seen_difference


def test_half_sharing_keeps_marginal_and_mixes(scores):
    review = REVIEWS[0]
    s = scores[review]
    mapping = mapping_for(scores)
    layout = pa.study_layout(s.ids, mapping[review])
    rng = runner.replay_dataset_rng(f"replay_{review}", 0, runner.MASTER_SEED)
    base = pa.draw_base(s, 0.3, rng)
    e1, _ = pa.shared_noise(base, layout, "half", review, 0, runner.MASTER_SEED)
    member = layout["group"] >= 0
    changed = e1 != base.e1
    assert 0 < changed[member].sum() < member.sum()
    assert not changed[~member].any()


def test_study_found_counts_any_report(scores):
    review = REVIEWS[0]
    s = scores[review]
    layout = pa.study_layout(s.ids, mapping_for(scores)[review])
    mask = np.zeros(N_RECORDS, dtype=bool)
    mask[[0, 2, 3]] = True
    assert pa.study_found(layout, mask) == 2


def test_heterogeneity_stream_is_separate_and_mean_exact():
    assert pa.review_h_se("RA", 3, 0.0, runner.MASTER_SEED) == 0.87
    draws = np.array([pa.review_h_se("RA", rep, 0.10, runner.MASTER_SEED) for rep in range(4000)])
    assert abs(draws.mean() - 0.87) < 0.01
    assert abs(draws.std() - 0.10) < 0.01
    assert pa.review_h_se("RA", 3, 0.05, runner.MASTER_SEED) == pa.review_h_se("RA", 3, 0.05, runner.MASTER_SEED)
    assert pa.review_h_se("RA", 3, 0.05, runner.MASTER_SEED) != pa.review_h_se("RB", 3, 0.05, runner.MASTER_SEED)


def test_poisson_binomial_matches_enumeration():
    probabilities = [0.1, 0.5, 0.9, 0.3]
    expected = 0.0
    for mask in range(16):
        bits = [(mask >> i) & 1 for i in range(4)]
        if sum(bits) <= 2:
            expected += np.prod([p if b else 1 - p for p, b in zip(probabilities, bits)])
    assert pa.poisson_binomial_cdf(probabilities, 2) == pytest.approx(expected)


def test_analytic_pass_agrees_with_simulation(inputs):
    scores_path, listing = inputs
    ctx = pa.Context(scores_path, listing)
    pairs = pa.jev_misses(ctx)
    assert all(pair == (N_FINAL, JEV_MISSES) for pair in pairs.values())
    analytic, probabilities = pa.analytic_pass(list(pairs.values()), 0.87)
    assert probabilities[0] == pytest.approx(1 - 0.87**JEV_MISSES)
    config = pa.grid_configs([0.87], [0.80], ["none"])[0]
    reps = 1500
    passed = 0
    for rep in range(reps):
        rows = pa.unit_grid(ctx, rep, config)["main"]
        union = [r for r in rows if r["procedure"] == "human_llm_union"][0]
        passed += union["passed"]
    simulated = passed / reps
    # binomial standard error at 1500 reps is at most 0.013; 0.05 is nearly four of them
    assert abs(simulated - analytic) < 0.05


def test_p1b_conditional_and_phi(inputs):
    scores_path, listing = inputs
    ctx = pa.Context(scores_path, listing)
    config = pa.grid_configs([0.87], [0.80], ["strong"])[0]
    independent = pa.grid_configs([0.87], [0.80], ["none"])[0]
    strong, none = [], []
    for rep in range(100):
        strong.append(pa.unit_grid(ctx, rep, config)["p1b"][0])
        none.append(pa.unit_grid(ctx, rep, independent)["p1b"][0])
    def mean(rows, key):
        return np.mean([r[key] for r in rows if r[key] is not None])
    assert mean(strong, "p_human_miss_given_jev_miss") > mean(none, "p_human_miss_given_jev_miss")
    assert mean(none, "p_human_miss_given_jev_miss") == pytest.approx(0.13, abs=0.06)


def run_p1a(inputs, out, reps="2"):
    scores_path, listing = inputs
    pa.main(["p1a", "--scores-a", str(scores_path), "--review-list", str(listing), "--out", str(out),
             "--reps", reps, "--h-se", "0.87,0.95", "--h-sp", "0.80", "--corr", "none,primary"])


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_resume_does_not_duplicate_rows(inputs, tmp_path):
    out = tmp_path / "out"
    run_p1a(inputs, out, "2")
    first = read(out / "p1a.csv")
    first_b = read(out / "p1b.csv")
    assert len(first) == 2 * 2 * 2 * 2 and len(first_b) == 2 * 2 * 2
    run_p1a(inputs, out, "2")
    assert read(out / "p1a.csv") == first
    assert read(out / "p1b.csv") == first_b
    keys = [(r["config"], r["rep"], r["procedure"]) for r in read(out / "p1a.csv")]
    assert len(keys) == len(set(keys))
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["master_seed"] == runner.MASTER_SEED and manifest["reps"] == 2
    assert manifest["grids"]["p1a"]["reps"] == 2 and len(manifest["grids"]["p1a"]["configs"]) == 4
    assert set(manifest["input_sha256"]) == {"scores_a", "review_list"}


def test_restart_with_other_reps_or_configs_is_refused(inputs, tmp_path):
    scores_path, listing = inputs
    out = tmp_path / "out"
    run_p1a(inputs, out, "2")
    before = read(out / "p1a.csv")
    for reps in ("1", "3"):
        with pytest.raises(ValueError, match="different reps or configs"):
            run_p1a(inputs, out, reps)
    with pytest.raises(ValueError, match="different reps or configs"):
        pa.main(["p1a", "--scores-a", str(scores_path), "--review-list", str(listing), "--out", str(out),
                 "--reps", "2", "--h-se", "0.87", "--h-sp", "0.80", "--corr", "none,primary"])
    assert read(out / "p1a.csv") == before


def test_resume_drops_torn_last_line(inputs, tmp_path):
    out = tmp_path / "out"
    run_p1a(inputs, out, "1")
    complete = read(out / "p1a.csv")
    path = out / "p1a.csv"
    raw = path.read_bytes()
    path.write_bytes(raw[:-15])
    run_p1a(inputs, out, "1")
    assert read(path) == complete


def test_parallel_matches_serial(inputs, tmp_path):
    scores_path, listing = inputs
    serial, parallel = tmp_path / "serial", tmp_path / "parallel"
    run_p1a(inputs, serial, "2")
    pa.main(["p1a", "--scores-a", str(scores_path), "--review-list", str(listing), "--out", str(parallel),
             "--reps", "2", "--workers", "2", "--h-se", "0.87,0.95", "--h-sp", "0.80", "--corr", "none,primary"])
    key = lambda r: (r["config"], r["rep"], r["procedure"])
    assert sorted(read(serial / "p1a.csv"), key=key) == sorted(read(parallel / "p1a.csv"), key=key)


def test_summarize_and_analytic(inputs, tmp_path, capsys):
    scores_path, listing = inputs
    out = tmp_path / "out"
    run_p1a(inputs, out, "3")
    pa.main(["p1e", "--scores-a", str(scores_path), "--review-list", str(listing), "--out", str(out),
             "--h-se", "0.87,0.95"])
    pa.main(["summarize", "--out", str(out), "--markdown"])
    summary = read(out / "p1a_summary.csv")
    assert len(summary) == 2 * 2 * 2
    union = [r for r in summary if r["procedure"] == "human_llm_union" and r["config"].startswith("se0.87")]
    assert all(r["reps"] == "3" and r["misses_diff_vs_dual_mean"] != "" for r in union)
    merged = read(out / "p1e_summary.csv")
    assert [r["h_se"] for r in merged] == ["0.87", "0.95"]
    assert all(r["simulated_pass_prob"] != "" for r in merged)
    assert len(read(out / "p1b_summary.csv")) == 4


def test_share_and_hetero_units(inputs, scores, tmp_path):
    scores_path, listing = inputs
    ctx = pa.Context(scores_path, listing, mapping=mapping_for(scores))
    for config in pa.share_configs(modes=("independent", "full")):
        rows = pa.unit_share(ctx, 0, config)["main"]
        assert {(r["procedure"], r["level"]) for r in rows} == {
            (p, level) for p in pa.PROCEDURES for level in ("report", "study")}
    study = [r for r in rows if r["level"] == "study" and r["procedure"] == "human_llm_union"][0]
    assert study["r_total"] == len(REVIEWS) * N_FINAL // 2
    for config in pa.hetero_configs():
        rows = pa.unit_hetero(ctx, 0, config)["main"]
        assert len(rows) == 2


def test_p1c_report_level_rep0_independent_matches_p1a(inputs, scores):
    scores_path, listing = inputs
    ctx = pa.Context(scores_path, listing, mapping=mapping_for(scores))
    share = pa.unit_share(ctx, 0, pa.share_configs(corr=("none",), modes=("independent",))[0])["main"]
    grid = pa.unit_grid(ctx, 0, pa.grid_configs([0.87], [0.80], ["none"])[0])["main"]
    keep = ("procedure", "fails", "misses", "r_total", "fulltext_share_median")
    got = {r["procedure"]: {k: r[k] for k in keep} for r in share if r["level"] == "report"}
    want = {r["procedure"]: {k: r[k] for k in keep} for r in grid}
    assert got == want

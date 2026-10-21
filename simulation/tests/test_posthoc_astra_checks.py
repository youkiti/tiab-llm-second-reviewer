"""Post hoc checks of thresholds, stop-test samples, the positive threshold and cost
(docs/posthoc_astra_plan.md P4a, P4b, P4d, P4g and P2a, P2b)."""

import csv
import gzip
import json
import math

import numpy as np
import pytest

from tiab_sim import compare, posthoc_astra as pa, posthoc_astra_checks as pc, runner, stopping, validation
from tiab_sim.human_arms import run_human_arm
from tiab_sim.replay import ReviewScores

REVIEWS = ("RA", "RB", "RC")
N_RECORDS = 80
N_FINAL = 8
N_TA = 12


def make_scores(review, seed):
    """Eighty records, eight final inclusions inside twelve title/abstract positives, one missing output."""
    rng = np.random.default_rng(seed)
    label_ta = np.zeros(N_RECORDS, dtype=bool)
    label_ta[:N_TA] = True
    label = np.zeros(N_RECORDS, dtype=bool)
    label[:N_FINAL] = True
    p = rng.uniform(0.0, 1.0, N_RECORDS)
    p[N_RECORDS - 1] = np.nan
    ids = tuple(f"{review}:{i}" for i in range(N_RECORDS))
    return ReviewScores(review, label, p, np.ones(N_RECORDS, dtype=bool), label_ta, ids)


@pytest.fixture
def scores_a():
    return {review: make_scores(review, i) for i, review in enumerate(REVIEWS)}


@pytest.fixture
def scores_b():
    return {review: make_scores(review, 10 + i) for i, review in enumerate(REVIEWS)}


def write_scores(path, scores):
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for s in scores.values():
            for i, rid in enumerate(s.ids):
                p = None if np.isnan(s.p[i]) else float(s.p[i])
                handle.write(json.dumps(dict(id=rid, review=s.review, label=int(s.label[i]),
                                             label_ta=int(s.label_ta[i]), p=p, has_abstract=True)) + "\n")


def write_review_list(path, scores):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["cochrane_id", "n_records", "r_final", "r_ta"])
        for review in scores:
            writer.writerow([review, N_RECORDS, N_FINAL, N_TA])


def stored_s1(scores, corr):
    """The stored replay's strategy 1 rows: build_replay_set and run_human_arm, as the runner does."""
    params = pa.human_params(0.87, 0.80, corr)
    scenarios, datasets = compare.build_replay_set(scores, 0.3, runner.MASTER_SEED, rep=0, human=params,
                                                   missing="as_is")
    rows = {}
    for scenario in scenarios:
        review = scenario.scenario_id.removeprefix("replay_")
        ev = run_human_arm("human_llm_union", datasets[scenario.scenario_id])
        rows[review] = (ev["tp_final"], ev["advanced"])
    return rows


def table_csv(path, rows):
    columns = ["procedure", "review", "n", "r_final", "tp_final", "fn_final", "sens_final", "fail", "effort",
               "advanced_share"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for r in rows:
            writer.writerow({c: ("" if r[c] is None else r[c]) for c in columns})


def row(procedure, review, n, r, tp, effort=0.0, advanced=0.1):
    return validation.review_row(procedure, review, n, r, tp, effort, advanced)


def test_p4a_counts_use_exact_levels():
    rows = [row("x", "a", 100, 20, 20), row("x", "b", 100, 20, 19), row("x", "c", 100, 100, 99),
            row("x", "d", 100, 100, 90), row("x", "e", 100, 20, 17), row("x", "f", 100, 0, 0)]
    (counts,) = pc.p4a_counts(rows)
    assert counts["reviews"] == 6
    assert counts["evaluable"] == 5
    assert counts["ge_090"] == 4
    assert counts["ge_095"] == 3
    assert counts["ge_099"] == 2
    assert counts["zero_miss"] == 1
    below = pc.p4a_below(rows)
    assert [(b["review"], b["r_final"], b["fn_final"]) for b in below] == [("d", 100, 10), ("e", 20, 3)]
    assert below[1]["miss_share"] == pytest.approx(0.15)


def test_p4a_counts_per_procedure_in_file_order():
    rows = [row("s1", "a", 100, 10, 10), row("ref", "a", 100, 10, 9), row("s1", "b", 100, 10, 9)]
    assert [c["procedure"] for c in pc.p4a_counts(rows)] == ["s1", "ref"]


@pytest.mark.parametrize("r_ta,k", [(0, 1), (18, 1), (19, 2), (37, 2), (38, 3), (100, 6)])
def test_k0_is_floor_r_over_19_plus_one(r_ta, k):
    assert stopping.k0(r_ta) == k == r_ta // 19 + 1
    assert pc.stop_test_sample(10000, r_ta)["k0"] == k


def test_exact_sample_equals_approximation_when_one_record_is_needed():
    result = pc.stop_test_sample(100, 5)
    assert result["k0"] == 1
    assert result["records_left"] == 95
    assert result["approx_fraction"] == pytest.approx(0.95)
    assert result["exact_sample"] == stopping.m_min(95, 1) == 91
    assert result["approx_sample"] == 91
    assert result["exact_fraction"] == pytest.approx(91 / 95)


def test_exact_sample_matches_hypergeometric_zero_probability():
    result = pc.stop_test_sample(500, 40)
    left, k, m = result["records_left"], result["k0"], result["exact_sample"]
    assert k == 3
    zero = lambda size: math.comb(left - size, k) / math.comb(left, k)
    assert zero(m) <= 0.05 < zero(m - 1)
    assert abs(result["exact_fraction"] - result["approx_fraction"]) < 0.01


def test_exact_sample_is_zero_when_the_null_is_impossible():
    result = pc.stop_test_sample(40, 38)
    assert result["k0"] == 3
    assert result["records_left"] == 2
    assert result["h0_possible"] == 0
    assert result["exact_sample"] == 0


def test_p4b_rows_and_summary():
    rows = pc.p4b_rows([("a", 1000, 3, 10), ("b", 1000, 30, 40), ("c", 1000, 5, 18)])
    assert [r["r_ta_at_most_18"] for r in rows] == [1, 0, 1]
    assert all(r["r_found_basis"] == "r_ta_all_found" for r in rows)
    summary = pc.p4b_summary(rows)
    assert summary[0]["group"] == "all"
    assert summary[0]["reviews"] == 3
    assert {s["group"] for s in summary} == {"all", "k0=1", "k0=3"}


def test_p4d_main_threshold_reproduces_the_stored_rows(scores_a, scores_b, tmp_path):
    p_b = {review: s.p for review, s in scores_b.items()}
    humans = {corr: pc.human_decisions(scores_a, corr) for corr in ("none", "primary")}
    rows = pc.p4d_rows_at(scores_a, p_b, humans, 0.3)
    for name, corr in (("s1_union_independent", "none"), ("s1_union_dependent", "primary")):
        expected = stored_s1(scores_a, corr)
        for r in rows:
            if r["procedure"] == name:
                tp, advanced = expected[r["review"]]
                assert r["tp_final"] == tp
                assert r["advanced_share"] == advanced / r["n"]
    write_scores(tmp_path / "a.gz", scores_a)
    write_scores(tmp_path / "b.gz", scores_b)
    expected_counts = {review: (N_RECORDS, N_FINAL, N_TA) for review in REVIEWS}
    reference, _ = validation.score_rows(tmp_path / "a.gz", tmp_path / "b.gz", 0.3, expected_counts)
    for stored in reference:
        if stored["procedure"] in ("s4_either", "ref_a_alone"):
            mine = next(r for r in rows if r["procedure"] == stored["procedure"] and r["review"] == stored["review"])
            assert mine["tp_final"] == stored["tp_final"]
            assert mine["advanced_share"] == stored["advanced_share"]


def test_p4d_check_detects_a_changed_stored_row(scores_a, scores_b):
    p_b = {review: s.p for review, s in scores_b.items()}
    humans = {corr: pc.human_decisions(scores_a, corr) for corr in ("none", "primary")}
    rows = pc.p4d_rows_at(scores_a, p_b, humans, 0.3)
    assert all(not (r["mismatched_tp_final"] or r["mismatched_advanced_share"])
               for r in pc.check_against_table(rows, rows))
    changed = [dict(r) for r in rows]
    changed[0]["tp_final"] = changed[0]["tp_final"] - 1
    changed[1]["advanced_share"] = changed[1]["advanced_share"] + 0.01
    check = pc.check_against_table(rows, changed)
    assert sum(r["mismatched_tp_final"] for r in check) == 1
    assert sum(r["mismatched_advanced_share"] for r in check) == 1


def test_p4d_curve_is_monotone_for_the_model_and_human_rows_dominate(scores_a, scores_b):
    p_b = {review: s.p for review, s in scores_b.items()}
    humans = {corr: pc.human_decisions(scores_a, corr) for corr in ("none", "primary")}
    curve = pc.p4d_curve(scores_a, p_b, humans)
    assert len({r["threshold"] for r in curve}) == 19
    for method in pc.CURVE_METHODS:
        series = [r for r in curve if r["method"] == method]
        shares = [r["fulltext_share_pooled"] for r in series]
        assert shares == sorted(shares, reverse=True)
    by = {(r["threshold"], r["method"]): r for r in curve}
    for threshold in pc.CURVE_THRESHOLDS:
        assert by[threshold, "jev_or_qwen"]["fn_final"] <= by[threshold, "jev"]["fn_final"]
        assert by[threshold, "human1_jev"]["fn_final"] <= by[threshold, "jev"]["fn_final"]


def test_p4d_judgement_flags_changes_relative_to_the_main_threshold(scores_a, scores_b):
    p_b = {review: s.p for review, s in scores_b.items()}
    humans = {corr: pc.human_decisions(scores_a, corr) for corr in ("none", "primary")}
    judged, by_threshold = pc.p4d_judgement(scores_a, p_b, humans)
    assert set(by_threshold) == set(pc.JUDGEMENT_THRESHOLDS)
    assert len(judged) == 3 * len(pc.JUDGEMENT_ROWS)
    assert all(r["pass_changed_vs_030"] == 0 for r in judged if r["threshold"] == 0.3)


def test_p4d_command_writes_outputs_and_fails_on_a_different_table(scores_a, scores_b, tmp_path):
    write_scores(tmp_path / "a.gz", scores_a)
    write_scores(tmp_path / "b.gz", scores_b)
    write_review_list(tmp_path / "list.csv", scores_a)
    p_b = {review: s.p for review, s in scores_b.items()}
    humans = {corr: pc.human_decisions(scores_a, corr) for corr in ("none", "primary")}
    rows = pc.p4d_rows_at(scores_a, p_b, humans, 0.3)
    table_csv(tmp_path / "table.csv", rows)
    arguments = ["p4d", "--scores-a", str(tmp_path / "a.gz"), "--scores-b", str(tmp_path / "b.gz"),
                 "--review-list", str(tmp_path / "list.csv"), "--table", str(tmp_path / "table.csv"),
                 "--out", str(tmp_path / "out")]
    pc.main(arguments)
    manifest = json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["input_sha256"]) == {"scores_a", "scores_b", "review_list", "table"}
    assert "post hoc" in manifest["analysis"]
    assert (tmp_path / "out" / "p4d_curve.csv").is_file()
    rows[0]["tp_final"] = max(0, rows[0]["tp_final"] - 1) if rows[0]["tp_final"] else rows[0]["tp_final"] + 1
    table_csv(tmp_path / "table.csv", rows)
    with pytest.raises(ValueError, match="stored table"):
        pc.main(arguments)


def test_p4g_strict_is_inside_broad_and_counts_match():
    labels = ["count", "unsure", "not", "unsure", "count", "not"]
    finals = ["count", "count", "not", "not", "count", "not"]
    review = ["r1", "r1", "r2", "r2", "r3", "r3"]
    subtype = ["condition", "other", None, None, "condition", None]
    readings = [dict(record_id=f"x:{i}", review=review[i], label=labels[i], subtype=subtype[i]) for i in range(6)]
    confirmed = [dict(r, final=finals[i]) for i, r in enumerate(readings)]
    rows, cross, subtype_columns = pc.p4g_61(readings, confirmed)
    strict, broad = rows
    assert (strict["records"], strict["reviews"]) == (2, 2)
    assert (broad["records"], broad["reviews"]) == (3, 2)
    assert strict["subtype_condition"] == 2 and broad["subtype_other"] == 1
    assert strict["records"] <= broad["records"]
    assert sum(c["records"] for c in cross) == 6
    assert subtype_columns == ["subtype_condition", "subtype_other"]
    bad = [dict(c, final="not") if c["label"] == "count" else c for c in confirmed]
    with pytest.raises(ValueError, match="strict"):
        pc.p4g_61(readings, bad)


def test_p2a_s1_set_equals_run_human_arm_advanced(scores_a, scores_b):
    p_b = {review: s.p for review, s in scores_b.items()}
    for review, s in scores_a.items():
        rng = runner.replay_dataset_rng(f"replay_{review}", 0, runner.MASTER_SEED)
        base = pa.draw_base(s, 0.3, rng)
        for h_sp in pc.H_SP_CHECK:
            ds = pa.dataset_for(base, pa.human_params(0.87, h_sp, "none"))
            masks = pc.fulltext_masks(ds, pc.model_positive(p_b[review], 0.3))
            assert int(masks["s1"].sum()) == run_human_arm("human_llm_union", ds)["advanced"]
            assert int(masks["dual"].sum()) == run_human_arm("dual_human", ds)["advanced"]
            assert int(masks["ref_a_alone"].sum()) == int(ds.llm_positive.sum())
            assert np.array_equal(masks["s4_either"], ds.llm_positive | pc.model_positive(p_b[review], 0.3))


def test_p2a_summary_ratio_and_pooled():
    rows = []
    for review, (s1, dual) in {"a": (50, 100), "b": (30, 30), "c": (90, 30)}.items():
        counts = dict.fromkeys(pc.P2_PROCEDURES, 0)
        counts.update(s1=s1, dual=dual)
        rows.extend(pc.p2a_rows(review, 1000, 0.8, counts))
    summary = {s["procedure"]: s for s in pc.p2a_summary(rows)}
    assert summary["s1"]["ratio_median"] == pytest.approx(1.0)
    assert summary["s1"]["ratio_q1"] == pytest.approx(0.75)
    assert summary["s1"]["ratio_q3"] == pytest.approx(2.0)
    assert summary["s1"]["ratio_pooled"] == pytest.approx(170 / 160)
    assert summary["dual"]["ratio_pooled"] == 1.0


def test_break_even_formula():
    assert pc.break_even(100, 200, 30, 10) == pytest.approx(5.0)
    assert pc.break_even(100, 200, 10, 10) is None
    assert pc.break_even(100, 200, 5, 10) is None


def test_p2b_cost_is_equal_at_the_break_even_k_and_strictly_cheaper_below():
    base = dict.fromkeys(pc.P2_PROCEDURES, 0)
    rows = pc.p2a_rows("a", 1000, 0.8, dict(base, s1=300, dual=100))
    rows += pc.p2a_rows("b", 1000, 0.8, dict(base, s1=50, dual=100))
    efforts = {"a": (0.5, 1.0), "b": (0.5, 1.0)}
    wide, costs = pc.p2b_rows(rows, efforts, ks=(1, 4, 5, 20))
    a = next(w for w in wide if w["review"] == "a")
    assert a["judgments_s1"] == 1000
    assert a["judgments_dual"] == 2000
    assert a["k_star"] == pytest.approx(1000 / 200)
    assert next(w for w in wide if w["review"] == "b")["k_star_infinite"] == 1
    at = {(c["review"], c["k"]): c for c in costs}
    assert at["a", 1]["s1_cheaper"] == 1
    assert at["a", 4]["s1_cheaper"] == 1
    assert at["a", 5]["cost_s1"] == at["a", 5]["cost_dual"]
    assert at["a", 5]["s1_cheaper"] == 0
    assert at["a", 20]["s1_cheaper"] == 0
    assert all(at["b", k]["s1_cheaper"] == 1 for k in (1, 4, 5, 20))
    cheaper, kstar = pc.p2b_summary(wide, costs)
    assert [c["s1_cheaper"] for c in cheaper] == [2, 2, 1, 1]
    assert kstar[0]["k_star_infinite"] == 1
    assert kstar[0]["k_star_finite"] == 1


def test_p4a_p4b_p4g_commands_write_manifests(scores_a, tmp_path):
    table_csv(tmp_path / "table.csv", [row("x", "a", 100, 10, 9, advanced=0.1)])
    pc.main(["p4a", "--table", str(tmp_path / "table.csv"), "--out", str(tmp_path / "p4a")])
    assert json.loads((tmp_path / "p4a" / "manifest.json").read_text(encoding="utf-8"))["git_revision"]
    write_scores(tmp_path / "a.gz", scores_a)
    write_review_list(tmp_path / "list.csv", scores_a)
    pc.main(["p4b", "--scores-a", str(tmp_path / "a.gz"), "--review-list", str(tmp_path / "list.csv"),
             "--out", str(tmp_path / "p4b")])
    with (tmp_path / "p4b" / "p4b_reviews.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 3
    assert all(r["k0"] == "1" and r["r_ta_at_most_18"] == "1" for r in rows)


def write_json_lines(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def bench_review(tmp_path, rid, pmcid, title, pmids=(), tier="cc-by", wrapped=False,
                 criteria_title="Criteria for considering studies for this review", criteria_text="", after_criteria=""):
    entry = dict(cochrane_id=rid, pmcid=pmcid, tier=tier)
    path = tmp_path / "bench" / "data" / "processed" / tier / "search_screen_benchmark" / "labels"
    write_json_lines(path / (pmcid + ".jsonl"),
                     [dict(pmid=pmid, label="included") for pmid in pmids]
                     + [dict(pmid="excluded", label="abstract_excluded")])
    path = pc.xml_path(tmp_path / "bench", entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = (
        '<article><back><ref-list><ref><article-title>Reference title</article-title></ref></ref-list></back>'
        f'<front><article-meta><title-group><article-title>{title}</article-title></title-group>'
        f'</article-meta></front><body><sec><title>{criteria_title}</title>{criteria_text}'
        '<sec><title>Types of studies</title><sec><title>Nested title</title></sec></sec>'
        f'<sec><title>Types of outcome measures</title></sec></sec>{after_criteria}</body></article>')
    path.write_text(f"<pmc-articleset>{text}</pmc-articleset>" if wrapped else text, encoding="utf-8")
    return entry


def write_entries(path, entries):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["cochrane_id", "pmcid", "tier"])
        writer.writeheader()
        writer.writerows(entries)


@pytest.fixture
def overlap_args(tmp_path):
    external = [bench_review(tmp_path, "A", "PMC1", "Own <italic>title</italic>", ["1", "2"]),
                bench_review(tmp_path, "B", "PMC2", "Unique external"),
                bench_review(tmp_path, "C", "PMC3", "Title: Ａlpha!"),
                bench_review(tmp_path, "D", "PMC4", "Only references match"),
                bench_review(tmp_path, "E", "PMC5", "Own title", ["2"])]
    development = [bench_review(tmp_path, "X", "PMC6", "Different title", ["1", "2"]),
                   bench_review(tmp_path, "B.pub2", "PMC7", "Updated review"),
                   bench_review(tmp_path, "Y", "PMC8", "TITLE ＡLPHA", wrapped=True),
                   bench_review(tmp_path, "Z", "PMC9", "Unrelated title", ["2"]),
                   dict(cochrane_id="unused", pmcid="PMC_unused", tier="cc-by")]
    write_entries(tmp_path / "external.csv", external)
    write_entries(tmp_path / "dev.csv", development)
    (tmp_path / "ids.txt").write_text("X\nB.pub2\nY\nZ\n", encoding="utf-8")
    return ["p4c", "--review-list", str(tmp_path / "external.csv"),
            "--dev-review-list", str(tmp_path / "dev.csv"), "--dev-ids", str(tmp_path / "ids.txt"),
            "--bench-root", str(tmp_path / "bench"), "--out", str(tmp_path / "out")]


def test_p4c_relations_and_exclusions(overlap_args, tmp_path):
    pc.main(overlap_args)
    pairs = pc._csv(tmp_path / "out" / "p4c_pairs.csv")
    lookup = {(r["review_a"], r["review_b"]): r for r in pairs}
    assert lookup["A", "X"]["shared_pmids"] == "2"
    assert lookup["B", "B.pub2"]["same_cochrane_id"] == "True"
    assert lookup["C", "Y"]["same_title"] == "True"
    assert lookup["A", "E"]["set_pair"] == "61-61"
    assert lookup["X", "Z"]["set_pair"] == "189-189"
    assert not any("D" in (r["review_a"], r["review_b"]) for r in pairs)
    assert all(r["review_a"] in {"A", "B", "C", "E"} for r in pairs if r["set_pair"] == "61-189")
    assert pairs == sorted(pairs, key=lambda r: (r["set_pair"], r["review_a"], r["review_b"]))
    reviews = {r["review"]: r for r in pc._csv(tmp_path / "out" / "p4c_reviews.csv")}
    assert reviews["A"]["related_dev_reviews"] == "2"
    assert reviews["A"]["shared_pmids_dev"] == "2"
    assert reviews["D"]["excluded"] == "False"
    excluded = (tmp_path / "out" / "p4c_excluded_reviews.txt").read_text(encoding="utf-8").splitlines()
    assert excluded[0].startswith("#")
    assert excluded[1:] == ["A", "B", "C", "E"]
    summary = {r["set_pair"]: r for r in pc._csv(tmp_path / "out" / "p4c_summary.csv")}
    assert summary["61-189"]["related_pairs"] == "6"
    assert summary["189-189"]["reviews"] == "2"
    manifest = json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["input_sha256"]) == {"review_list", "dev_review_list", "dev_ids", "labels", "xml"}
    assert all(len(digest) == 64 for digest in manifest["input_sha256"].values())


def test_p4c_disjoint_review_ids(overlap_args, tmp_path):
    entries = pc._csv(tmp_path / "dev.csv") + [pc._csv(tmp_path / "external.csv")[0]]
    write_entries(tmp_path / "dev.csv", entries)
    (tmp_path / "ids.txt").write_text("A\n", encoding="utf-8")
    with pytest.raises(ValueError, match="IDs in both sets.*A"):
        pc.main(overlap_args)


@pytest.mark.parametrize("missing", ["labels", "xml", "title", "dev_id"])
def test_p4c_missing_sources(overlap_args, tmp_path, missing):
    if missing == "labels":
        path = tmp_path / "bench/data/processed/cc-by/search_screen_benchmark/labels/PMC1.jsonl"
        path.unlink()
    elif missing == "xml":
        (tmp_path / "bench/data/raw/cc-by/pmc_xml/PMC1.xml").unlink()
    elif missing == "title":
        (tmp_path / "bench/data/raw/cc-by/pmc_xml/PMC1.xml").write_text(
            "<article><back><article-title>Reference only</article-title></back></article>", encoding="utf-8")
    else:
        (tmp_path / "ids.txt").write_text("unknown\n", encoding="utf-8")
    with pytest.raises((ValueError, FileNotFoundError)):
        pc.main(overlap_args)


@pytest.fixture
def extract_args(tmp_path):
    sibling = ('<sec><title>Outcome measures</title><p>Must report death.</p></sec>'
               '<sec><title>Data analysis</title><p>Not criteria.</p></sec>')
    entries = [bench_review(tmp_path, "A", "PMC1", "Title", wrapped=True, criteria_text="Any\n hos pital",
                            after_criteria=sibling),
               bench_review(tmp_path, "B", "PMC2", "Other title", tier="cc-by-nc", criteria_title="Other section")]
    write_entries(tmp_path / "external.csv", entries)
    protocol = dict(cochrane_id="A", pmcid="PMC1", tier="cc-by", objectives=" Aim ",
                    eligibility=dict(types_of_studies=" Trials ", types_of_participants=" ",
                                     types_of_interventions="Drug",
                                     types_of_outcomes=" Must report survival. Must report death. ",
                                     arbitrary_section=" Any hospital Not criteria. ", empty_section=" \n"))
    write_json_lines(tmp_path / "bench/data/processed/cc-by/gold/task1_protocol.jsonl", [protocol])
    write_json_lines(tmp_path / "bench/data/processed/cc-by-nc/gold/task1_protocol.jsonl",
                     [dict(cochrane_id="B", pmcid="PMC2", tier="cc-by-nc", eligibility={})])
    write_json_lines(tmp_path / "reviews.jsonl", [
        dict(review="A", criteria=dict(short="unused", long="Objectives: Aim\n\nTypes of studies: Trials"
                                       "\n\nTypes of interventions: Drug"), criteria_parts_missing={}),
        dict(review="B", criteria=dict(short="", long=""), criteria_parts_missing={})])
    return ["p4e-extract", "--review-list", str(tmp_path / "external.csv"),
            "--reviews-jsonl", str(tmp_path / "reviews.jsonl"), "--bench-root", str(tmp_path / "bench"),
            "--out", str(tmp_path / "out")]


def test_p4e_extract_outside_sections(extract_args, tmp_path, capsys):
    pc.main(extract_args)
    rows = pc._csv(tmp_path / "out/p4e_sections.csv")
    assert rows[0]["passed_sections"] == "Objectives;Types of studies;Types of interventions"
    assert rows[0]["outside_sections"] == "types_of_outcomes;arbitrary_section"
    assert rows[0]["outside_chars"] == str(len("Must report survival. Must report death.")
                                           + len("Any hospital Not criteria."))
    assert rows[0]["criteria_chars"] == str(len(pc.json_lines(tmp_path / "reviews.jsonl")[0]["criteria"]["long"]))
    assert rows[0]["xml_criteria_subsections"] == "Types of studies;Types of outcome measures;Outcome measures"
    assert pc.json_lines(tmp_path / "out/p4e_outside.jsonl") == [
        dict(review="A", sections=dict(types_of_outcomes="Must report survival. Must report death.",
                                       arbitrary_section="Any hospital Not criteria.")),
        dict(review="B", sections={})]
    assert pc.json_lines(tmp_path / "out/p4e_xml_criteria.jsonl") == [
        dict(review="A", text="Criteria for considering studies for this review Any\n hos pital "
                               "Types of studies Nested title Types of outcome measures "
                               "Outcome measures Must report death."),
        dict(review="B", text="")]
    assert "reviews without XML criteria section: 1" in capsys.readouterr().out
    manifest = json.loads((tmp_path / "out/manifest.json").read_text(encoding="utf-8"))
    assert "p4e_xml_criteria.jsonl" in manifest["outputs"]


@pytest.mark.parametrize("section, text, valid", [
    ("arbitrary_section", "Any hospital", True),
    ("types_of_outcomes", "Must report death.", True),
    ("types_of_outcomes", "Must report survival.", False),
    ("arbitrary_section", "Not criteria.", False)])
def test_p4e_verify_xml_quotes(extract_args, tmp_path, section, text, valid):
    pc.main(extract_args)
    write_json_lines(tmp_path / "judgments.jsonl", [
        dict(review="A", applies=True, kinds=["other"], quotes=[dict(section=section, text=text)]),
        dict(review="B", applies=False, kinds=[], quotes=[])])
    args = ["p4e-verify", "--outside", str(tmp_path / "out/p4e_outside.jsonl"),
            "--xml-text", str(tmp_path / "out/p4e_xml_criteria.jsonl"),
            "--judgments", str(tmp_path / "judgments.jsonl"), "--out", str(tmp_path / "verified")]
    if valid:
        pc.main(args)
        assert pc._csv(tmp_path / "verified/p4e_problems.csv") == []
        manifest = json.loads((tmp_path / "verified/manifest.json").read_text(encoding="utf-8"))
        assert manifest["input_sha256"]["xml_text"] == pc._hash(tmp_path / "out/p4e_xml_criteria.jsonl")
        assert manifest["parameters"]["xml_check"] is True
    else:
        with pytest.raises(ValueError, match="judgment problems"):
            pc.main(args)
        assert pc._csv(tmp_path / "verified/p4e_problems.csv") == [
            dict(review="A", problem=f"quote not in XML: {section}")]


def test_p4e_extract_mismatching_long(extract_args, tmp_path):
    rows = pc.json_lines(tmp_path / "reviews.jsonl")
    for row in rows:
        row["criteria"]["long"] = "changed"
    write_json_lines(tmp_path / "reviews.jsonl", rows)
    with pytest.raises(ValueError, match="rebuilt long criteria differ: A, B"):
        pc.main(extract_args)


@pytest.mark.parametrize("change", ["duplicate", "wrong_id", "missing"])
def test_p4e_extract_protocol_matching(extract_args, tmp_path, change):
    path = tmp_path / "bench/data/processed/cc-by/gold/task1_protocol.jsonl"
    rows = pc.json_lines(path)
    if change == "duplicate":
        rows *= 2
    elif change == "wrong_id":
        rows[0]["cochrane_id"] = "wrong"
    else:
        rows = []
    write_json_lines(path, rows)
    with pytest.raises(ValueError, match="protocol: A"):
        pc.main(extract_args)


@pytest.fixture
def verify_args(tmp_path):
    write_json_lines(tmp_path / "outside.jsonl", [
        dict(review="A", sections=dict(outcomes="Only studies\n reporting survival. Comparators allowed.")),
        dict(review="B", sections={})])
    write_json_lines(tmp_path / "judgments.jsonl", [
        dict(review="A", applies=True, kinds=["outcome", "comparator"],
             quotes=[dict(section="outcomes", text="studies  reporting\nsurvival.")], note="Required"),
        dict(review="B", applies=False, kinds=[], quotes=[], note="None")])
    return ["p4e-verify", "--outside", str(tmp_path / "outside.jsonl"),
            "--judgments", str(tmp_path / "judgments.jsonl"), "--out", str(tmp_path / "out")]


def test_p4e_verify_valid(verify_args, tmp_path):
    pc.main(verify_args)
    assert pc._csv(tmp_path / "out/p4e_problems.csv") == []
    rows = pc._csv(tmp_path / "out/p4e_judgments.csv")
    assert rows[0]["kinds"] == "outcome;comparator"
    assert rows[0]["n_quotes"] == "1"
    summary = {r["group"]: int(r["reviews"]) for r in pc._csv(tmp_path / "out/p4e_summary.csv")}
    assert summary == {"total reviews": 2, "applies": 1, "outcome": 1, "comparator": 1, "setting": 0, "other": 0}
    assert (tmp_path / "out/manifest.json").is_file()


def test_p4e_verify_missing_xml_text(verify_args, tmp_path):
    write_json_lines(tmp_path / "xml.jsonl", [dict(review="A", text="studies reporting survival.")])
    with pytest.raises(ValueError, match="judgment problems"):
        pc.main(verify_args + ["--xml-text", str(tmp_path / "xml.jsonl")])
    assert pc._csv(tmp_path / "out/p4e_problems.csv") == [dict(review="B", problem="missing XML text")]


def test_p4e_verify_collects_all_problems(verify_args, tmp_path):
    rows = pc.json_lines(tmp_path / "judgments.jsonl")[:1]
    rows[0]["kinds"] = ["invalid"]
    rows[0]["quotes"] = [dict(section="outcomes", text="Reporting survival."),
                          dict(section="unknown", text="anything")]
    rows.append(dict(review="C", applies=True, kinds=["other"], quotes=[], note=""))
    write_json_lines(tmp_path / "judgments.jsonl", rows)
    with pytest.raises(ValueError, match="judgment problems"):
        pc.main(verify_args)
    problems = pc._csv(tmp_path / "out/p4e_problems.csv")
    for review, message in [("B", "missing review"), ("A", "quote not found"), ("A", "unknown section"),
                            ("A", "invalid kind"), ("C", "applies true requires quotes"), ("C", "unknown review")]:
        assert any(r["review"] == review and message in r["problem"] for r in problems)


@pytest.mark.parametrize("change, message", [
    ("duplicate", "duplicate judgment"), ("bool", "applies must be a bool"),
    ("empty_kinds", "applies true requires kinds"), ("false_kinds", "applies false requires empty kinds"),
    ("duplicate_kinds", "duplicate kinds")])
def test_p4e_verify_schema_problems(verify_args, tmp_path, change, message):
    rows = pc.json_lines(tmp_path / "judgments.jsonl")
    if change == "duplicate":
        rows.append(rows[0])
    elif change == "bool":
        rows[0]["applies"] = 1
    elif change == "empty_kinds":
        rows[0]["kinds"] = []
    elif change == "false_kinds":
        rows[0]["applies"] = False
    else:
        rows[0]["kinds"] = ["outcome", "outcome"]
    write_json_lines(tmp_path / "judgments.jsonl", rows)
    with pytest.raises(ValueError):
        pc.main(verify_args)
    assert any(message in r["problem"] for r in pc._csv(tmp_path / "out/p4e_problems.csv"))


@pytest.mark.parametrize("command", ["p4c", "p4e-extract", "p4e-verify"])
def test_new_command_help(command, capsys):
    with pytest.raises(SystemExit) as exc:
        pc.main([command, "--help"])
    assert exc.value.code == 0
    assert "--out" in capsys.readouterr().out

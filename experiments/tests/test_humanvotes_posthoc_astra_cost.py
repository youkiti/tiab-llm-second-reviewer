"""Synthetic checks for the post hoc Vembye re-read sensitivity (P2c) and subgroup definitions (P4g)."""

import gzip
import json

import pytest
from scipy.stats import binom

from tiab_exp.dataset import sha256
from tiab_exp.humanvotes import combine, posthoc_astra_cost as cost
from tiab_exp.humanvotes.posthoc_astra import decided_votes


def write_rows(path, rows):
    body = "".join(json.dumps(r) + "\n" for r in rows).encode("utf-8")
    path.write_bytes(gzip.compress(body, mtime=0) if path.suffix == ".gz" else body)


@pytest.fixture
def fixture(tmp_path):
    bench = tmp_path / "bench"
    bench.mkdir()
    # review, id, final, TA, decided votes, jev p, jev status, qwen p
    cases = [("a", "0", 1, 1, ["include", "exclude"], .5, "ok", .1),
             ("a", "1", 1, 0, ["exclude", "exclude"], None, "failed", .9),
             ("a", "2", 0, None, ["include", "exclude"], .1, "ok", .1),
             ("a", "3", 1, 1, ["include", "include", "exclude"], .1, "ok", .1),
             ("a", "4", 0, 0, ["exclude", "exclude"], .8, "ok", .1),
             ("a", "5", 0, 0, ["exclude", "exclude"], .9, "ok", .1),
             ("b", "0", 1, 1, ["exclude", "exclude"], .9, "ok", .1),
             ("b", "1", 1, 1, ["include", "include"], .1, "ok", .1),
             ("b", "2", 0, 0, ["exclude", "exclude"], .1, "ok", .1)]
    labels, votes, jev, qwen = [], [], [], []
    for review, number, final, ta, decisions, p, status, q in cases:
        labels.append(dict(review_id=review, record_id=number, label_final=final, label_ta=ta,
                           raw=dict(final_basis="human")))
        for rater, decision in enumerate(decisions):
            votes.append(dict(review_id=review, record_id=number, rater_id=f"r{rater}",
                              stage="title_abstract", decision=decision))
        base = dict(id=f"{review}:{number}", review=review, label=final, label_ta=ta, has_abstract=True)
        jev.append(dict(base, p=p, status=status))
        qwen.append(dict(base, p=q, status="ok"))
    write_rows(bench / "reviews.jsonl", [dict(review_id="a", n_label_final_pos=3),
                                         dict(review_id="b", n_label_final_pos=2)])
    write_rows(bench / "labels.jsonl.gz", labels)
    write_rows(bench / "votes.jsonl.gz", votes)
    (bench / "benchmark.json").write_text(json.dumps(dict(created="fixed", files={
        name: sha256(bench / name) for name in ("reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz")
    })), encoding="utf-8")
    paths = [tmp_path / "jev.jsonl.gz", tmp_path / "qwen.jsonl.gz"]
    write_rows(paths[0], jev)
    write_rows(paths[1], qwen)
    for path in paths:
        (tmp_path / (path.name + ".meta.json")).write_text('{"source":"synthetic"}', encoding="utf-8")
    return bench, [f"jev={paths[0]}", f"qwen={paths[1]}"]


def loaded(fixture):
    bench, scores = fixture
    return combine.read_inputs(bench, scores, 0.3)


def cells_and_rules(fixture):
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = loaded(fixture)
    cells = cost.two_vote_cells(targets, labels, decided_votes(votes), models)
    rules = combine.tabulate(targets, metadata, labels, decided, models)[0]
    return cells, rules


def test_cells_count_the_two_vote_records(fixture):
    cells, _ = cells_and_rules(fixture)
    assert sum(sum(c.values()) for c in cells.values()) == 8
    assert cells["a"][1, 1, 0, 1] == 1
    assert cells["a"][1, 0, 0, 1] == 1
    assert cells["b"][1, 1, 1, 0] == 1


@pytest.mark.parametrize("p_final,p_other,rule", [(1.0, 1.0, "single_or_jev"), (0.0, 0.0, "human_single")])
def test_extreme_probabilities_reproduce_combine_rules(fixture, p_final, p_other, rule):
    cells, rules = cells_and_rules(fixture)
    for review, c in cells.items():
        got = cost.reread_row(review, cost.review_totals(c), p_final, p_other)
        expected = next(r for r in rules if r["review_id"] == review and r["set"] == "two_votes" and r["rule"] == rule)
        assert got["n"] == expected["n"]
        assert got["r_final"] == expected["r_final"]
        assert got["expected_tp_final"] == expected["tp_final"]
        assert got["expected_selected"] == expected["selected"]


def test_all_final_rereads_pass_and_no_other_reproduces_single_or_jev_sensitivity(fixture):
    cells, rules = cells_and_rules(fixture)
    for review, c in cells.items():
        got = cost.reread_row(review, cost.review_totals(c), 1.0, 0.0)
        expected = next(r for r in rules if r["review_id"] == review and r["set"] == "two_votes"
                        and r["rule"] == "single_or_jev")
        assert got["expected_tp_final"] == expected["tp_final"]
        assert got["expected_selected"] <= expected["selected"]


def test_no_rereads_equals_human_single_even_with_high_pass_probabilities():
    cells = {"x": {(1, 1, 0, 0): 3, (1, 1, 1, 0): 2, (0, 0, 0, 0): 5}}
    (row,) = [cost.reread_row("x", cost.review_totals(cells["x"]), 0.95, 0.5)]
    assert row["reread_votes_final"] == row["reread_votes_other"] == 0
    assert row["expected_tp_final"] == 3 + 4
    assert row["effort"] == 0.5


def test_probability_of_reaching_the_level_is_the_binomial_tail():
    # ten final records both raters excluded and Jev positive: each single-human workflow has R = 10
    # records and needs all 10 re-reads to pass (20 x gain >= 19 x 10 gives gain = 10 > 9.5)
    totals = cost.review_totals({(1, 0, 0, 1): 10})
    assert (totals["r_final"], totals["reread_final"]) == (20, 20)
    assert [(w["r_final"], w["base_tp"], w["reread_final"]) for w in totals["workflows"]] == [(10, 0, 10)] * 2
    assert cost.need_gain(10, 0) == 10
    row = cost.reread_row("x", totals, 0.95, 0.1)
    assert row["prob_ge_095_a"] == row["prob_ge_095_b"] == pytest.approx(0.95**10)
    assert row["prob_sensitivity_ge_095"] == pytest.approx(0.95**10)
    assert row["prob_sensitivity_ge_095"] < binom.sf(18, 20, 0.95)
    assert cost.reread_row("x", totals, 1.0, 0.0)["prob_sensitivity_ge_095"] == 1.0
    assert cost.reread_row("x", totals, 0.0, 0.0)["prob_sensitivity_ge_095"] == 0.0


def test_level_already_reached_needs_no_gain():
    totals = cost.review_totals({(1, 1, 1, 0): 20, (1, 0, 0, 1): 1})
    assert cost.need_gain(totals["r_final"], totals["base_tp"]) == 0
    assert cost.reread_row("x", totals, 0.0, 0.0)["prob_sensitivity_ge_095"] == 1.0


def test_effort_counts_one_judgment_per_reread():
    cells = {(1, 0, 0, 1): 2, (0, 1, 0, 1): 3, (0, 0, 0, 0): 5}
    totals = cost.review_totals(cells)
    row = cost.reread_row("x", totals, 0.9, 0.2)
    reads = 2 * 2 + 3 * 1
    assert row["effort"] == pytest.approx(0.5 + reads / (2 * 20))
    assert row["expected_selected"] == pytest.approx(3 * 1 + 4 * 0.9 + 3 * 0.2)


def test_expectations_rise_with_the_final_pass_probability(fixture):
    cells, _ = cells_and_rules(fixture)
    reviews, pooled_rows = cost.p2c_tables(cells)
    assert len(pooled_rows) == len(cost.P_FINAL) * len(cost.P_OTHER)
    by = {(r["p_final"], r["p_other"]): r for r in pooled_rows}
    assert by[1.0, 0.05]["expected_missed"] == 0
    assert by[0.75, 0.05]["expected_missed"] > by[0.95, 0.05]["expected_missed"] > 0
    assert by[1.0, 0.5]["selected_share"] > by[1.0, 0.05]["selected_share"]
    assert by[1.0, 0.5]["effort"] == by[1.0, 0.05]["effort"]
    assert len(reviews) == len(pooled_rows) * 2


def test_reference_rows_use_combine_values(fixture):
    cells, rules = cells_and_rules(fixture)
    rows = {r["rule"]: r for r in cost.reference_rows(rules, cells)}
    assert rows["human_or"]["effort"] == 1.0
    assert rows["human_single"]["effort"] == 0.5
    assert rows["single_or_jev"]["effort"] > 0.5
    assert rows["single_or_jev"]["tp_final"] == rows["single_or_jev"]["r_final"] - rows["single_or_jev"]["missed"]


def write_definitions(tmp_path, target_ids):
    labels = ["count", "unsure", "not", "count"]
    final = ["count", "count", "not", "count"]
    readings = [dict(record_id=i, review=i.split(":")[0], label=labels[k], subtype=None)
                for k, i in enumerate(target_ids)]
    confirmed = [dict(r, confirmed=final[k]) for k, r in enumerate(readings)]
    (tmp_path / "readings.json").write_text(json.dumps(readings), encoding="utf-8")
    (tmp_path / "confirmed.json").write_text(json.dumps(confirmed), encoding="utf-8")
    return readings, confirmed


def test_strict_definition_is_inside_the_broad_one(fixture, tmp_path):
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = loaded(fixture)
    records = cost.subgroup_records(targets, metadata, labels, decided, models)
    assert sorted(records) == ["a:0", "a:1", "b:0", "b:1"]
    readings, confirmed = write_definitions(tmp_path, sorted(records))
    strict, broad = cost.definition_sets(readings, confirmed, records)
    assert strict == {"a:0", "b:1"}
    assert broad == {"a:0", "a:1", "b:1"}
    assert strict < broad
    rows = cost.p4g_rows(records, strict, broad)
    by = {(r["definition"], r["group"]): r for r in rows}
    assert by["strict_claude_count", "subgroup"]["records"] == 2
    assert by["broad_confirmed_count", "subgroup"]["records"] == 3
    for definition in ("strict_claude_count", "broad_confirmed_count"):
        assert by[definition, "subgroup"]["records"] + by[definition, "other"]["records"] == 4
    broad_group = by["broad_confirmed_count", "subgroup"]
    assert broad_group["human_vote_include"] == 1 + 0 + 2
    assert broad_group["human_pair_union"] == 2
    assert broad_group["jev_positive"] == 2
    assert broad_group["human_single_or_jev"] == 2 + 2 + 2
    assert broad_group["reviews"] == 2
    other = by["broad_confirmed_count", "other"]
    assert (other["records"], other["jev_positive"], other["human_single_or_jev"]) == (1, 1, 2)


def test_definition_sets_reject_a_strict_record_that_is_not_broad(fixture, tmp_path):
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = loaded(fixture)
    records = cost.subgroup_records(targets, metadata, labels, decided, models)
    readings, confirmed = write_definitions(tmp_path, sorted(records))
    confirmed[0]["confirmed"] = "not"
    with pytest.raises(ValueError, match="strict"):
        cost.definition_sets(readings, confirmed, records)
    with pytest.raises(ValueError, match="differs"):
        cost.definition_sets(readings, confirmed[:-1], records)


def test_stored_tally_check_finds_a_difference(fixture, tmp_path):
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = loaded(fixture)
    records = cost.subgroup_records(targets, metadata, labels, decided, models)
    readings, confirmed = write_definitions(tmp_path, sorted(records))
    strict, broad = cost.definition_sets(readings, confirmed, records)
    rows = cost.p4g_rows(records, strict, broad)
    stored = dict(rows=[{k: v for k, v in r.items() if k != "definition"} for r in rows
                        if r["definition"] == "broad_confirmed_count"])
    assert cost.check_against_tally(rows, stored) == []
    stored["rows"][0]["jev_positive"] += 1
    (mismatch,) = cost.check_against_tally(rows, stored)
    assert mismatch["field"] == "jev_positive"


def test_commands_write_tables_and_manifests(fixture, tmp_path):
    bench, scores = fixture
    cost.analyze_p2c(bench, scores, tmp_path / "p2c")
    manifest = json.loads((tmp_path / "p2c" / "manifest.json").read_text(encoding="utf-8"))
    assert "post hoc" in manifest["note"]
    assert set(manifest["outputs"]) == {"p2c_reviews.csv", "p2c_pooled.csv", "p2c_reference.csv"}
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = loaded(fixture)
    records = cost.subgroup_records(targets, metadata, labels, decided, models)
    write_definitions(tmp_path, sorted(records))
    cost.analyze_p4g(bench, scores, tmp_path / "readings.json", tmp_path / "confirmed.json", tmp_path / "p4g")
    manifest = json.loads((tmp_path / "p4g" / "manifest.json").read_text(encoding="utf-8"))
    assert (manifest["strict_records"], manifest["broad_records"], manifest["target_records"]) == (2, 3, 4)
    assert (tmp_path / "p4g" / "p4g_vembye.csv").is_file()


def test_reach_probability_is_the_mean_of_the_two_workflows():
    # A includes both final records, B excludes both and Jev is positive: A is at 1.0, B needs both re-reads
    totals = cost.review_totals({(1, 1, 0, 1): 2})
    row = cost.reread_row("x", totals, 0.9, 0.1)
    assert row["prob_ge_095_a"] == 1.0
    assert row["prob_ge_095_b"] == pytest.approx(0.9**2)
    assert row["prob_sensitivity_ge_095"] == pytest.approx((1.0 + 0.9**2) / 2)

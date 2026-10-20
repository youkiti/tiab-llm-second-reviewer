"""Synthetic checks for the post hoc P3 Vembye re-analysis."""

import csv
import gzip
import json

import numpy as np
import pytest

from tiab_exp.dataset import sha256
from tiab_exp.humanvotes import combine, posthoc_astra


def write_rows(path, rows):
    body = "".join(json.dumps(r) + "\n" for r in rows).encode("utf-8")
    path.write_bytes(gzip.compress(body, mtime=0) if path.suffix == ".gz" else body)


@pytest.fixture
def fixture(tmp_path):
    bench = tmp_path / "bench"
    bench.mkdir()
    # review, id, final, TA, decided votes (None = undecided), jev p, jev status, qwen p, basis
    cases = [("a", "0", 1, 1, ["include", "exclude"], .5, "ok", .1, "human"),
             ("a", "1", 1, 0, ["exclude", "exclude"], None, "failed", .9, "exact_unreviewed"),
             ("a", "2", 0, None, ["include", "exclude"], .1, "ok", .1, None),
             ("a", "3", 1, 1, ["include", "include", "exclude"], .1, "ok", .1, "human"),
             ("a", "4", 1, 1, ["exclude", None], .1, "ok", .1, "human"),
             ("a", "5", 1, 1, [], .8, "ok", .1, "exact_unreviewed"),
             ("b", "0", 1, 1, ["exclude", "exclude"], .9, "ok", .1, "human"),
             ("b", "1", 1, 1, ["include", "include"], .1, "ok", .1, "human"),
             ("b", "2", 0, 0, ["exclude", "exclude"], .1, "ok", .1, None)]
    labels, votes, records, jev, qwen = [], [], [], [], []
    for review, number, final, ta, decisions, p, status, q, basis in cases:
        labels.append(dict(review_id=review, record_id=number, label_final=final, label_ta=ta,
                           raw=dict(final_basis=basis)))
        long = review == "a" and number == "1"
        records.append(dict(review_id=review, record_id=number, title="t", abstract="x" * (10000 if long else 5)))
        for rater, decision in enumerate(decisions):
            votes.append(dict(review_id=review, record_id=number, rater_id=f"r{rater}",
                              stage="title_abstract", decision=decision))
        base = dict(id=f"{review}:{number}", review=review, label=final, label_ta=ta, has_abstract=True)
        jev.append(dict(base, p=p, status=status))
        qwen.append(dict(base, p=q, status="ok"))
    write_rows(bench / "reviews.jsonl", [dict(review_id="a", n_label_final_pos=5),
                                         dict(review_id="b", n_label_final_pos=2)])
    write_rows(bench / "labels.jsonl.gz", labels)
    write_rows(bench / "votes.jsonl.gz", votes)
    write_rows(bench / "records.jsonl.gz", records)
    (bench / "benchmark.json").write_text(json.dumps(dict(created="fixed", files={
        name: sha256(bench / name) for name in ("reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz")
    })), encoding="utf-8")
    paths = [tmp_path / "jev.jsonl.gz", tmp_path / "qwen.jsonl.gz"]
    write_rows(paths[0], jev)
    write_rows(paths[1], qwen)
    for path in paths:
        (tmp_path / (path.name + ".meta.json")).write_text('{"source":"synthetic"}', encoding="utf-8")
    return bench, paths


def specs(fixture):
    return [f"{name}={path}" for name, path in zip(("jev", "qwen"), fixture[1])]


def read_csv(out, name):
    with (out / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def outputs(fixture, tmp_path):
    out = tmp_path / "p3"
    manifest = posthoc_astra.analyze(fixture[0], specs(fixture), out, bootstrap=60)
    reference = tmp_path / "combine"
    combine.analyze(fixture[0], specs(fixture), reference, bootstrap=60)
    return out, reference, manifest


def test_p3a_no_drop_equals_combine(outputs):
    out, reference, manifest = outputs
    rules = [r for r in read_csv(reference, "rules.csv") if r["set"] == "two_votes"]
    rows = {r["rule"]: r for r in read_csv(out, "p3a_leave_one_review_out.csv") if r["dropped_review"] == ""}
    for rule in posthoc_astra.RULES:
        for field in ("n", "r_final", "selected", "tp_final"):
            assert int(rows[rule][field]) == sum(int(r[field]) for r in rules if r["rule"] == rule)
    assert rows["human_or"]["selected_share_ratio_to_human_or"] == "1.0"
    dropped = [r for r in read_csv(out, "p3a_leave_one_review_out.csv") if r["dropped_review"] == "b" and r["rule"] == "human_or"]
    only_a = [r for r in rules if r["review_id"] == "a" and r["rule"] == "human_or"]
    assert int(dropped[0]["tp_final"]) == int(only_a[0]["tp_final"])
    assert len(read_csv(out, "p3a_leave_one_review_out.csv")) == 3 * 4
    assert manifest["bootstrap_unit"] == "review"


def test_p3b_pattern_counts(outputs):
    out, reference, manifest = outputs
    rows = read_csv(out, "p3b_patterns.csv")
    rules = {(r["review_id"], r["rule"]): r for r in read_csv(reference, "rules.csv") if r["set"] == "two_votes"}
    for review in ("a", "b"):
        rr = [r for r in rows if r["review_id"] == review]
        assert len(rr) == 8
        r_final = int(rules[review, "jev"]["r_final"])
        assert sum(int(r["observed"]) for r in rr) == r_final
        assert sum(float(r["expected_independent"]) for r in rr) == pytest.approx(r_final)
    observed = {(r["review_id"], r["human_a"], r["human_b"], r["jev"]): int(r["observed"]) for r in rows}
    assert observed["a", "1", "0", "1"] == 1
    assert observed["a", "0", "0", "1"] == 1
    assert observed["b", "1", "1", "0"] == 1


def test_p3c_pair_weights_and_bounds(outputs):
    out, reference, manifest = outputs
    rows = {(r["scope"], r["bound"], r["rule"]): r for r in read_csv(out, "p3c_vote_selection.csv")}
    many = rows["three_or_more_votes_only", "point", "human_or"]
    assert int(many["records"]) == 1
    assert float(many["r_final"]) == pytest.approx(1.0)
    assert float(many["tp_final"]) == pytest.approx(1.0)
    single = rows["three_or_more_votes_only", "point", "human_single"]
    assert float(single["r_final"]) == pytest.approx(2.0)
    assert float(single["tp_final"]) == pytest.approx(4 / 3)
    main = rows["main_two_votes", "point", "human_or"]
    both = rows["main_plus_three_or_more_votes", "point", "human_or"]
    assert float(both["r_final"]) == pytest.approx(float(main["r_final"]) + 1)
    # one vote (exclude) and no votes; Jev positive only for the second
    assert float(rows["fewer_than_two_votes_only", "lower", "human_or"]["tp_final"]) == 0
    assert float(rows["fewer_than_two_votes_only", "upper", "human_or"]["tp_final"]) == 2
    jev_lower = rows["fewer_than_two_votes_only", "lower", "single_or_jev"]
    assert (float(jev_lower["r_final"]), float(jev_lower["tp_final"])) == (4, 2)
    jev_upper = rows["fewer_than_two_votes_only", "upper", "single_or_jev"]
    assert (float(jev_upper["r_final"]), float(jev_upper["tp_final"])) == (4, 3)
    assert float(rows["main_plus_fewer_than_two_votes", "lower", "human_or"]["r_final"]) == float(main["r_final"]) + 2


def test_p3d_counts_and_split(outputs):
    out, reference, manifest = outputs
    status = read_csv(out, "p3d_status.csv")
    for row in status:
        assert int(row["status_ok"]) + int(row["status_not_ok"]) == int(row["n"])
    total = [r for r in status if r["review_id"] == "ALL"]
    assert sum(int(r["n"]) for r in total if r["model"] == "jev") == 9
    jev_final = [r for r in total if r["model"] == "jev" and r["label_final"] == "1"][0]
    assert (int(jev_final["status_not_ok"]), int(jev_final["n_long"]), int(jev_final["n_long_not_ok"])) == (1, 1, 1)
    split = {(r["review_id"], r["model"]): r for r in read_csv(out, "p3d_split.csv")}
    jev = split["ALL", "jev"]
    assert [int(jev[f]) for f in posthoc_astra.P3D_SPLIT_FIELDS[2:]] == [3, 2, 1, 0, 5, 3, 2, 0]
    qwen = split["ALL", "qwen"]
    assert [int(qwen[f]) for f in posthoc_astra.P3D_SPLIT_FIELDS[2:]] == [3, 1, 0, 2, 5, 2, 0, 3]
    for model in ("jev", "qwen"):
        row = split["ALL", model]
        assert (int(row["records_kept_valid_positive"]) + int(row["records_kept_status_not_ok"])
                + int(row["records_not_kept"])) == int(row["records_one_vote_excluded"])
        assert (int(row["votes_kept_valid_positive"]) + int(row["votes_kept_status_not_ok"])
                + int(row["votes_not_kept"])) == int(row["votes_excluded"])
        assert sum(int(split[r, model]["records_one_vote_excluded"]) for r in ("a", "b")) == int(
            row["records_one_vote_excluded"])


def test_p3e_is_review_level_and_matches_combine(outputs):
    out, reference, manifest = outputs
    rows = read_csv(out, "p3e_bootstrap.csv")
    assert {r["unit"] for r in rows} == {"review"}
    assert {r["reviews"] for r in rows} == {"2"}
    expected = [r for r in read_csv(reference, "paired.csv") if r["set"] == "two_votes"]
    assert [{k: v for k, v in r.items() if k != "unit"} for r in rows] == expected
    assert manifest["bootstrap"] == 60 and manifest["master_seed"] == 20260719


def test_p3f_basis_sums_to_overall(outputs):
    out, reference, manifest = outputs
    rows = read_csv(out, "p3f_basis.csv")
    for rule in posthoc_astra.RULES:
        rr = [r for r in rows if r["rule"] == rule]
        total = [r for r in read_csv(reference, "rules.csv") if r["set"] == "two_votes" and r["rule"] == rule]
        assert sum(int(r["r_final"]) for r in rr) == sum(int(r["r_final"]) for r in total)
        assert sum(int(r["tp_final"]) for r in rr) == sum(int(r["tp_final"]) for r in total)
        assert {r["overall_sensitivity"] for r in rr} == {rr[0]["overall_sensitivity"]}


def test_manifest(outputs, fixture):
    out, reference, manifest = outputs
    assert manifest["threshold"] == .3
    assert manifest["records_sha256"] == sha256(fixture[0] / "records.jsonl.gz")
    for name, digest in manifest["outputs"].items():
        assert sha256(out / name) == digest
    assert json.loads((out / "manifest.json").read_text(encoding="utf-8"))["reviews"] == ["a", "b"]


def test_missing_model_rejected(fixture, tmp_path):
    with pytest.raises(ValueError):
        posthoc_astra.analyze(fixture[0], [specs(fixture)[0]], tmp_path / "x", bootstrap=5)

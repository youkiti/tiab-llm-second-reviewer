"""Hand-counted synthetic benchmarks for descriptive human accuracy."""

import csv
import gzip
import json
import sys

import pytest

from tiab_exp.dataset import sha256
from tiab_exp.humanvotes import accuracy


def write_lines(path, rows):
    body = "".join(json.dumps(row) + "\n" for row in rows).encode("utf-8")
    path.write_bytes(gzip.compress(body, mtime=0) if path.suffix == ".gz" else body)


def refresh_hash(bench, name):
    path = bench / "benchmark.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["files"][name] = sha256(bench / name)
    path.write_text(json.dumps(manifest), encoding="utf-8")


@pytest.fixture
def bench(tmp_path):
    root = tmp_path / "bench"
    root.mkdir()
    write_lines(root / "reviews.jsonl", [
        dict(review_id="b", n_label_final_pos=0),
        dict(review_id="skip", n_label_final_pos=None),
        dict(review_id="a", group="test", n_label_final_pos=4)])
    labels, votes = [], []
    # Record, final, TA, decisions: missing decisions never become exclusions.
    cases = [("0", 1, None, []), ("1", 1, 1, ["exclude", None]),
             ("2", 1, 1, ["include", "exclude"]),
             ("3", 0, 0, ["include", "include"]),
             ("4", 1, 1, ["include", "include", "exclude"]),
             ("5", None, None, ["include", "exclude"]),
             ("6", 0, 0, ["include", "include", "include"])]
    for record, final, ta, decisions in cases:
        labels.append(dict(review_id="a", record_id=record, label_final=final,
                           label_ta=ta, raw=dict(final_basis="human" if final == 1 else None)))
        for number, decision in enumerate(decisions, 1):
            votes.append(dict(review_id="a", record_id=record, rater_id=f"r{number}",
                              stage="title_abstract", decision=decision,
                              undetermined_reason="no_answer" if decision is None else None))
    labels.append(dict(review_id="b", record_id="0", label_final=0, label_ta=None, raw={}))
    for rater, decision in (("r1", "exclude"), ("r4", None)):
        votes.append(dict(review_id="b", record_id="0", rater_id=rater,
                          stage="title_abstract", decision=decision, undetermined_reason=None))
    labels.append(dict(review_id="skip", record_id="0", label_final=None, label_ta=None, raw={}))
    votes.append(dict(review_id="skip", record_id="0", rater_id="r1", stage="title", decision="include"))
    write_lines(root / "labels.jsonl.gz", labels)
    write_lines(root / "votes.jsonl.gz", votes)
    (root / "benchmark.json").write_text(json.dumps(dict(
        created="fixed", files={name: sha256(root / name) for name in
                                ("reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz")})), encoding="utf-8")
    return root


def test_counts(bench):
    targets, raters, rules, coverage = accuracy.tabulate(bench)
    assert targets == ["a", "b"]
    fields = "n_votes n_undetermined n_decided n_final_null n_final_pos tp n_final_neg tn n_include".split()
    assert {(r["review_id"], r["rater_id"]): tuple(r[f] for f in fields) for r in raters} == {
        ("a", "r1"): (6, 0, 6, 1, 3, 2, 2, 0, 5),
        ("a", "r2"): (6, 1, 5, 1, 2, 1, 2, 0, 3),
        ("a", "r3"): (2, 0, 2, 0, 1, 0, 1, 0, 1),
        ("b", "r1"): (1, 0, 1, 0, 0, 0, 1, 1, 0),
        ("b", "r4"): (1, 1, 0, 0, 0, 0, 0, 0, 0)}
    for r in raters:
        assert r["n_decided"] == r["n_final_null"] + r["n_final_pos"] + r["n_final_neg"]
        assert r["group"] == ("test" if r["review_id"] == "a" else None)
    fields = "n r_final selected tp_final n_final_null".split()
    actual = {(r["review_id"], r["set"], r["rule"]): tuple(r[f] for f in fields) for r in rules}
    assert actual == {
        ("a", "two_votes", "or"): (2, 1, 2, 1, 1),
        ("a", "two_votes", "and"): (2, 1, 1, 0, 1),
        ("a", "two_votes", "single"): (4, 2, 3, 1, 2),
        ("a", "any_votes", "any"): (5, 3, 4, 2, 1),
        ("a", "any_votes", "all"): (5, 3, 2, 0, 1),
        ("a", "ta_label", "ta_decision"): (5, 3, 3, 3, 0),
        ("a", "all_records", "ta_decision_null_as_miss"): (6, 4, 3, 3, 1),
        ("b", "two_votes", "or"): (0, 0, 0, 0, 0),
        ("b", "two_votes", "and"): (0, 0, 0, 0, 0),
        ("b", "two_votes", "single"): (0, 0, 0, 0, 0),
        ("b", "any_votes", "any"): (1, 0, 0, 0, 0),
        ("b", "any_votes", "all"): (1, 0, 0, 0, 0),
        ("b", "ta_label", "ta_decision"): (0, 0, 0, 0, 0),
        ("b", "all_records", "ta_decision_null_as_miss"): (1, 0, 0, 0, 0)}
    fields = "review_id label_final final_basis label_ta k i".split()
    assert {tuple(r[f] for f in fields): r["n_records"] for r in coverage} == {
        ("a", 1, "human", None, "0", "0"): 1,
        ("a", 1, "human", 1, "1", "0"): 1,
        ("a", 1, "human", 1, "2", "1"): 1,
        ("a", 0, None, 0, "2", "2"): 1,
        ("a", 1, "human", 1, "3+", "2"): 1,
        ("a", None, None, None, "2", "1"): 1,
        ("a", 0, None, 0, "3+", "3+"): 1,
        ("b", 0, None, None, "1", "0"): 1}
    assert [sum(r["n_records"] for r in coverage if r["review_id"] == review)
            for review in targets] == [7, 1]


def test_outputs_and_markdown(bench, tmp_path, monkeypatch, capsys):
    first, second = tmp_path / "first", tmp_path / "second"
    monkeypatch.setattr(sys, "argv", ["accuracy", "--bench", str(bench), "--out", str(first), "--markdown"])
    accuracy.main()
    text = capsys.readouterr().out
    assert "| b | r1 | - | 1/1 (1.000) | 0/1 (0.000) |" in text
    assert "| b | r4 | - | - | - |" in text
    assert "| a | 7 | 4 | 1 | 1 | 1 | 1 | 1 |" in text
    assert "| a | 2 | 1 | 1/1 (1.000) | 1/2 (0.500) | 0/1 (0.000) | 2/2 (1.000) | 3/4 (0.750) | 1/2 (0.500) |" in text
    assert "| any_votes | any | selected | 2 | 0.400 | 0.400 | 0.000 | 0.800 | 4/6 (0.667) |" in text
    assert "pooled" in text
    summary = accuracy.analyze(str(bench), second)
    assert summary["counts"] == dict(records=8, votes_used=16, decided_votes=14,
                                      undetermined_votes=2, final_positives=4, final_null=1)
    assert summary["reviews"] == ["a", "b"]
    assert summary["bench"] == str(bench)
    manifest = json.loads((bench / "benchmark.json").read_text(encoding="utf-8"))
    assert summary["benchmark_files"] == manifest["files"]
    assert summary["verified_files"] == ["labels.jsonl.gz", "reviews.jsonl", "votes.jsonl.gz"]
    assert summary["benchmark_created"] == "fixed"
    for name in ("raters.csv", "rules.csv", "coverage.csv", "summary.json"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
        if name.endswith(".csv"):
            assert b"\r" not in (first / name).read_bytes()
            assert summary["outputs"][name] == sha256(first / name)
    with (first / "coverage.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert any(r["label_final"] == r["label_ta"] == r["final_basis"] == "" for r in rows)


@pytest.mark.parametrize("requested,message", [("unknown", "unknown review id"), ("skip", "no target reviews")])
def test_review_errors_write_nothing(bench, tmp_path, monkeypatch, capsys, requested, message):
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["accuracy", "--bench", str(bench), "--out", str(out), "--reviews", requested])
    with pytest.raises(SystemExit) as error:
        accuracy.main()
    assert error.value.code == 2
    assert message in capsys.readouterr().err
    assert not out.exists()


def test_restrict_reviews(bench, tmp_path):
    summary = accuracy.analyze(bench, tmp_path / "out", ["b", "skip"])
    assert summary["reviews"] == ["b"]
    assert summary["counts"] == dict(records=1, votes_used=2, decided_votes=1,
                                      undetermined_votes=1, final_positives=0, final_null=0)


@pytest.mark.parametrize("change,message", [("stage", "outside title_abstract"), ("duplicate", "duplicate")])
def test_invalid_votes(bench, tmp_path, change, message):
    with gzip.open(bench / "votes.jsonl.gz", "rt", encoding="utf-8") as handle:
        votes = [json.loads(line) for line in handle]
    if change == "stage":
        votes[0]["stage"] = "title"
    else:
        votes.append(votes[0])
    write_lines(bench / "votes.jsonl.gz", votes)
    refresh_hash(bench, "votes.jsonl.gz")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match=message):
        accuracy.analyze(bench, out)
    assert not out.exists()


@pytest.mark.parametrize("change", ["decision", "missing_hash"])
def test_benchmark_mismatch_writes_nothing(bench, tmp_path, change):
    if change == "decision":
        with gzip.open(bench / "votes.jsonl.gz", "rt", encoding="utf-8") as handle:
            votes = [json.loads(line) for line in handle]
        votes[0]["decision"] = "include"
        write_lines(bench / "votes.jsonl.gz", votes)
    else:
        path = bench / "benchmark.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        del manifest["files"]["votes.jsonl.gz"]
        path.write_text(json.dumps(manifest), encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match=r"benchmark\.json does not match: votes\.jsonl\.gz"):
        accuracy.analyze(bench, out)
    assert not out.exists()


def test_no_qualifying_review(bench, tmp_path):
    write_lines(bench / "reviews.jsonl", [dict(review_id="a", n_label_final_pos=None)])
    refresh_hash(bench, "reviews.jsonl")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="no target reviews"):
        accuracy.analyze(bench, out)
    assert not out.exists()

"""Hand-counted synthetic benchmarks for the read-only audit overlay."""

from collections import Counter
from copy import deepcopy
import csv
import gzip
import json
import sys

import pytest

from tiab_exp.dataset import json_lines, sha256
from tiab_exp.humanvotes import accuracy, audit_overlay as audit


def write_lines(path, rows):
    body = "".join(json.dumps(row) + "\n" for row in rows).encode("utf-8")
    path.write_bytes(gzip.compress(body, mtime=0) if path.suffix == ".gz" else body)


def refresh_hashes(root):
    (root / "benchmark.json").write_text(json.dumps(dict(created="fixed", files={
        name: sha256(root / name) for name in ("reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz")})), encoding="utf-8")


@pytest.fixture
def bench(tmp_path):
    root = tmp_path / "bench"
    root.mkdir()
    write_lines(root / "reviews.jsonl", [dict(review_id=r, group="test", n_label_final_pos=n)
                                         for r, n in [("a", 6), ("b", 0), ("empty", 0), ("skip", None)]])
    labels, votes = [], []
    cases = [("a", "miss", 0, ["D"], ["exclude", "exclude"], None),
             ("a", "pass", 1, ["D"], ["include", "include"], None),
             ("a", "aside", None, ["S"], ["exclude", None], "uncertain"),
             ("a", "conflict", None, ["C"], ["exclude", None], "conflicting"),
             ("a", "mixed", None, ["M", "U"], [], None),
             ("a", "gone", 0, ["G"], [], None),
             ("b", "other", None, [], [None], "uncertain"),
             ("b", "many", None, [], ["include"] * 4, None)]
    for review, record, ta, reports, decisions, reason in cases:
        ris = ["uncertainTA.ris"] if record == "aside" else ["a.ris", "uncertainTA.ris"] if record == "mixed" else ["a.ris"]
        labels.append(dict(review_id=review, record_id=record, label_ta=ta, label_final=1 if reports else None,
                           raw=dict(ris_files=ris, final_reports=reports, final_basis="human")))
        for number, decision in enumerate(decisions):
            votes.append(dict(review_id=review, record_id=record, rater_id=str(number), stage="title_abstract",
                              decision=decision, undetermined_reason=reason if decision is None else None))
    write_lines(root / "labels.jsonl.gz", labels)
    write_lines(root / "votes.jsonl.gz", votes)
    refresh_hashes(root)
    return root


@pytest.fixture
def corrections(tmp_path):
    data = dict(format=1, set_aside_as_pass=[dict(review_id="a", ris_file="uncertainTA.ris", undetermined_reason="uncertain")],
                links=[dict(review_id="a", record_id=record, report_id=report, relation=relation)
                       for record, report, relation in [("gone", "G", "different_item"),
                                                        ("mixed", "M", "other_version"), ("mixed", "U", "unclear")]])
    path = tmp_path / "corrections.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_versions_and_outputs(bench, corrections, tmp_path, monkeypatch, capsys):
    before = {p.name: sha256(p) for p in bench.iterdir()}
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["audit_overlay", "--bench", str(bench), "--out", str(out),
                                     "--corrections", str(corrections), "--markdown"])
    audit.main()
    text = capsys.readouterr().out
    assert text.startswith("These tables were added after the plan and are not the planned analysis.")
    assert sum(line.startswith("| ---") for line in text.splitlines()) == 3
    assert "| plan | ta_label | ta_decision | 1/3 (0.333) | 1/3 (0.333) |" in text
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["changes"] == dict(labels_set_aside_to_pass=1, votes_set_aside_to_include=1,
                                      links_removed=dict(different_item=1, other_version=1),
                                      links_unclear=1, records_turned_negative=1)
    assert summary["reviews"] == ["a", "b", "empty"]
    assert summary["corrections"] == dict(path=str(corrections), sha256=sha256(corrections))
    assert summary["benchmark_files"] == {k: before[k] for k in summary["verified_files"]}
    assert summary["benchmark_created"] == "fixed"
    for version in audit.VERSIONS:
        passed, strict = "set_aside_pass" in version, "links_strict" in version
        assert summary["versions"][version] == dict(records=8, final_positives=5 if strict else 6,
                                                    final_null=2, decided_votes=11 if passed else 10,
                                                    undetermined_votes=2 if passed else 3,
                                                    linked_reports=4 if strict else 6)
    rows = read_csv(out / "rules_versions.csv")
    expected = [{k: "" if v is None else str(v) for k, v in r.items()} for r in accuracy.tabulate(bench)[2]]
    assert [{k: v for k, v in r.items() if k != "version"} for r in rows if r["version"] == "plan"] == expected
    assert list(dict.fromkeys(r["version"] for r in rows)) == list(audit.VERSIONS)
    lookup = {(r["version"], r["review_id"], r["set"], r["rule"]): r for r in rows}
    for version, n, selected in [("plan", 2, 1), ("set_aside_pass", 3, 2)]:
        r = lookup[version, "a", "two_votes", "or"]
        assert [int(r[k]) for k in ("n", "r_final", "selected", "tp_final")] == [n, n, selected, selected]
        r = lookup[version, "a", "ta_label", "ta_decision"]
        assert [int(r[k]) for k in ("n", "r_final", "selected", "tp_final")] == [n + 1, n + 1, selected, selected]
    reports = read_csv(out / "report_rules.csv")
    assert len(reports) == 4 * 3 * 5
    rr = {(r["version"], r["review_id"], r["set"], r["rule"]): (int(r["n_reports"]), int(r["caught"])) for r in reports}
    assert rr["plan", "a", "two_votes", "or"] == (1, 1)
    assert rr["plan", "a", "two_votes", "and"] == (1, 1)
    assert rr["set_aside_pass", "a", "two_votes", "or"] == (2, 2)
    assert rr["set_aside_pass", "a", "two_votes", "and"] == (2, 1)
    assert rr["plan", "a", "all_reports", "any_record_ta_pass_null_as_miss"] == (6, 1)
    assert rr["links_strict", "a", "all_reports", "any_record_ta_pass_null_as_miss"] == (4, 1)
    assert all(r["n_reports"] == r["caught"] == "0" for r in reports if r["review_id"] == "empty")
    links = read_csv(out / "report_links.csv")
    assert len(links) == 7
    assert list(links[0]) == audit.LINK_FIELDS
    aside = next(r for r in links if r["record_id"] == "aside")
    assert [aside[k] for k in ("label_ta", "k", "i", "label_ta_set_aside_pass", "k_set_aside_pass", "i_set_aside_pass")] == ["", "1", "0", "1", "2", "1"]
    assert {p.name: sha256(p) for p in bench.iterdir()} == before
    for name, digest in summary["outputs"].items():
        assert sha256(out / name) == digest
        assert b"\r" not in (out / name).read_bytes()


def test_transforms_are_independent(bench, corrections):
    labels = {(r["review_id"], r["record_id"]): r for r in json_lines(bench / "labels.jsonl.gz")}
    votes = list(json_lines(bench / "votes.jsonl.gz"))
    original = deepcopy((labels, votes))
    data = json.loads(corrections.read_text(encoding="utf-8"))
    for version in audit.VERSIONS:
        ll, vv = audit.transform(labels, votes, data, version)
        assert ll is not labels and vv is not votes
        assert ll["a", "mixed"]["label_ta"] is None
        assert next(r for r in vv if r["undetermined_reason"] == "conflicting")["decision"] is None
        assert next(r for r in vv if r["review_id"] == "b" and r["record_id"] == "other")["decision"] is None
        if "links_strict" in version:
            assert ll["a", "gone"]["label_final"] == 0
            assert ll["a", "gone"]["raw"]["final_basis"] == "audit_removed"
            assert ll["a", "mixed"]["label_final"] == 1
            assert ll["a", "mixed"]["raw"]["final_reports"] == ["U"]
    assert (labels, votes) == original
    assert audit.vote_counts(votes)["b", "many"] == dict(k=4, i=4)


@pytest.mark.parametrize("change,message", [("format", "format"), ("relation", "unknown relation"),
    ("duplicate", "duplicate links"), ("record", "stale links"), ("report", "stale links"),
    ("aside", "unmatched set_aside_as_pass")])
def test_invalid_corrections_write_nothing(bench, corrections, tmp_path, change, message):
    data = json.loads(corrections.read_text(encoding="utf-8"))
    if change == "format":
        data["format"] = 2
    elif change == "relation":
        data["links"][0]["relation"] = "unknown"
    elif change == "duplicate":
        data["links"].append(data["links"][0])
    elif change in ("record", "report"):
        data["links"][0][change + "_id"] = "missing"
    else:
        data["set_aside_as_pass"][0]["review_id"] = "missing"
    corrections.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match=message) as exc:
        audit.analyze(bench, out, corrections)
    assert ("format" in str(exc.value) if change == "format" else
            str(data["set_aside_as_pass"][0] if change == "aside" else data["links"][0]) in str(exc.value))
    assert not out.exists()


@pytest.mark.parametrize("change,message", [("hash", "benchmark.json does not match"),
    ("stage", "outside title_abstract"), ("duplicate", "duplicate record/rater/stage"),
    ("decision", "invalid vote decision"), ("record", "vote has no label record")])
def test_invalid_bench_writes_nothing(bench, corrections, tmp_path, change, message):
    votes = list(json_lines(bench / "votes.jsonl.gz"))
    if change == "duplicate":
        votes.append(votes[0])
    elif change == "record":
        votes[0]["record_id"] = "missing"
    else:
        votes[0]["stage" if change == "stage" else "decision"] = "invalid"
    write_lines(bench / "votes.jsonl.gz", votes)
    if change != "hash":
        refresh_hashes(bench)
    out = tmp_path / "out"
    with pytest.raises(ValueError, match=message):
        audit.analyze(bench, out, corrections)
    assert not out.exists()


def test_bench_output_rejected(bench, corrections):
    before = {p.name: sha256(p) for p in bench.iterdir()}
    with pytest.raises(ValueError, match="outside the bench"):
        audit.analyze(bench, bench, corrections)
    assert {p.name: sha256(p) for p in bench.iterdir()} == before


def test_packaged_corrections():
    data = json.loads(audit.DEFAULT_CORRECTIONS.read_text(encoding="utf-8"))
    assert data["format"] == 1
    assert len(data["links"]) == 11
    assert len({(r["review_id"], r["record_id"], r["report_id"]) for r in data["links"]}) == 11
    assert Counter(r["relation"] for r in data["links"]) == dict(different_item=1, other_version=9, unclear=1)
    assert len(data["set_aside_as_pass"]) == 1

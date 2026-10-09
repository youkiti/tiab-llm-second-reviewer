"""Synthetic overlap counts, corrections and validation before writing."""

import csv
import gzip
import json
import sys

import pytest
from scipy.stats import multivariate_normal, norm

from tiab_exp.dataset import sha256
from tiab_exp.humanvotes import audit_overlay, combine, overlap


def write_rows(path, rows):
    body = "".join(json.dumps(r) + "\n" for r in rows).encode("utf-8")
    path.write_bytes(gzip.compress(body, mtime=0) if path.suffix == ".gz" else body)


@pytest.fixture
def fixture(tmp_path):
    bench = tmp_path / "bench"
    bench.mkdir()
    # review, final, TA, actual votes, first model decision (None means failed).
    cases = [("a", 1, 1, [1, 0], 1), ("a", 1, 0, [0, 0], None),
             ("a", 1, None, [1, 1], 0), ("a", 1, 1, [0, 0], 0),
             ("a", 0, 1, [1, 0], 0), ("a", 0, 0, [0, 0], 1),
             ("a", 0, None, [1, 1], 1), ("a", 1, None, [0, None], 0),
             ("a", 0, 0, [1, 0, 0], 1), ("a", 0, None, [], 0),
             ("b", 1, 0, [1, 0], 0), ("b", 0, 0, [1, 1], 0)]
    labels, votes, scores = [], [], []
    for number, (review, final, ta, decisions, a) in enumerate(cases):
        record = f"item:{number}"
        labels.append(dict(review_id=review, record_id=record, label_final=final, label_ta=ta,
                           raw=dict(ris_files=["uncertain.ris" if number == 7 else "a.ris"],
                                    final_reports=[str(number)] if final else [])))
        scores.append(dict(id=f"{review}:{record}", review=review, label=final, label_ta=ta,
                           status="failed" if a is None else "ok", p=a))
        for rater, decision in enumerate(decisions):
            votes.append(dict(review_id=review, record_id=record, rater_id=str(rater),
                              stage="title_abstract", decision={1: "include", 0: "exclude", None: None}[decision],
                              undetermined_reason="uncertain" if decision is None else None))
    write_rows(bench / "reviews.jsonl", [dict(review_id="a", group="test"), dict(review_id="b")])
    write_rows(bench / "labels.jsonl.gz", labels)
    write_rows(bench / "votes.jsonl.gz", votes)
    (bench / "benchmark.json").write_text(json.dumps(dict(created="fixed", files={
        name: sha256(bench / name) for name in ("reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz")
    })), encoding="utf-8")
    paths = [tmp_path / (name + ".jsonl.gz") for name in ("jev", "qwen")]
    write_rows(paths[0], scores)
    write_rows(paths[1], [dict(r, status="ok", p=1 if i in (2, 3, 4, 10) else 0) for i, r in enumerate(scores)])
    for path in paths:
        path.with_name(path.name + ".meta.json").write_text('{"source":"synthetic"}', encoding="utf-8")
    return bench, paths


def run(fixture, out, **kwargs):
    bench, paths = fixture
    return overlap.analyze(bench, [f"{name}={path}" for name, path in zip(("jev", "qwen"), paths)], out, **kwargs)


def read_csv(out, name):
    with (out / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def numbers(row, fields):
    return tuple(int(row[f]) for f in fields)


def test_exact_tables(fixture, tmp_path):
    out = tmp_path / "out"
    summary = run(fixture, out)
    cells = read_csv(out, "cells.csv")
    assert list(cells[0]) == overlap.CELL_FIELDS
    assert len(cells) == 2 * 3 * 4 * 3 * 2
    occupied = {("final_pos", 1, 1), ("final_pos", 0, 1), ("final_pos", 2, 0),
                ("final_pos", 0, 0), ("ta_only_pos", 1, 0), ("ta_neg", 0, 1), ("ta_null", 2, 1)}
    assert [r for r in cells if r["review_id"] == "a" and r["model"] == "jev"] == [
        dict(review_id="a", group="test", model="jev", stratum=s, human_includes=str(i), ai=str(a),
             n=str(int((s, i, a) in occupied)))
        for s in overlap.STRATA for i in range(3) for a in range(2)]
    assert list(dict.fromkeys(r["model"] for r in cells)) == ["jev", "qwen", "any"]
    misses = read_csv(out, "misses.csv")
    assert list(misses[0]) == overlap.MISS_FIELDS
    expected = {"a": (4, 1, 1, 1, 1, 8, 1, 3, 2, 2),
                "b": (1, 0, 0, 1, 0, 2, 0, 0, 1, 1),
                "ALL": (5, 1, 1, 2, 1, 10, 1, 3, 3, 3)}
    for r in misses:
        if r["model"] == "jev":
            assert numbers(r, overlap.MISS_FIELDS[3:]) == expected[r["review_id"]]
    assert numbers(next(r for r in misses if r["review_id"] == "a" and r["model"] == "any"),
                   overlap.MISS_FIELDS[3:]) == (4, 2, 2, 0, 0, 8, 3, 5, 0, 0)
    disagreement = read_csv(out, "disagreement.csv")
    assert list(disagreement[0]) == overlap.DISAGREE_FIELDS
    expected = {
        "a": [(4, 1, 8, 5), (1, 1, 2, 1), (1, 0, 2, 2), (1, 0, 2, 0), (7, 2, 14, 8)],
        "b": [(1, 1, 2, 1), (0, 0, 0, 0), (1, 0, 2, 2), (0, 0, 0, 0), (2, 1, 4, 3)],
        "ALL": [(5, 2, 10, 6), (1, 1, 2, 1), (2, 0, 4, 4), (1, 0, 2, 0), (9, 3, 18, 11)]}
    for review, values in expected.items():
        assert [numbers(r, overlap.DISAGREE_FIELDS[4:]) for r in disagreement
                if r["review_id"] == review and r["model"] == "jev"] == values
    assumption = read_csv(out, "assumption.csv")
    assert list(assumption[0]) == overlap.ASSUMPTION_FIELDS
    expected = {
        "a": [(4, 2, 1, 1, 8, 3, 4, 1, 4, 2), (1, 0, 1, 0, 2, 1, 0, 0, 2, 1),
              (1, 1, 0, 0, 2, 0, 2, 0, 0, 0), (1, 0, 0, 1, 2, 2, 2, 2, 0, 0)],
        "b": [(1, 0, 1, 0, 2, 1, 0, 0, 2, 1), (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
              (1, 0, 0, 1, 2, 2, 0, 0, 2, 2), (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)],
        "ALL": [(5, 2, 2, 1, 10, 4, 4, 1, 6, 3), (1, 0, 1, 0, 2, 1, 0, 0, 2, 1),
                (2, 1, 0, 1, 4, 2, 2, 0, 2, 2), (1, 0, 0, 1, 2, 2, 2, 2, 0, 0)]}
    for review, values in expected.items():
        assert [numbers(r, overlap.ASSUMPTION_FIELDS[4:-2]) for r in assumption
                if r["review_id"] == review and r["model"] == "jev"] == values
    assert all(r["tetrachoric_human_ai"] == r["tetrachoric_human_human"] == ""
               for r in assumption if r["stratum"] != "final_pos")
    assert all(r["group"] == "" for rows in (misses, disagreement, assumption) for r in rows if r["review_id"] == "ALL")
    assert summary["counts"] == dict(records=12, two_votes=dict(final_pos=5, ta_only_pos=1, ta_neg=2, ta_null=1))
    assert summary["reviews"] == ["a", "b"]
    assert summary["benchmark_created"] == "fixed"
    assert summary["verified_files"] == ["labels.jsonl.gz", "reviews.jsonl", "votes.jsonl.gz"]
    assert summary["benchmark_files"] == json.loads((fixture[0] / "benchmark.json").read_text())["files"]
    assert summary["note"] == "added after docs/experiment_plan_humanvotes.md; not the planned analysis"
    assert summary["threshold"] == .3
    for source, path in zip(summary["scores"], fixture[1]):
        assert source == dict(name=path.name.split(".")[0], path=str(path), sha256=sha256(path), meta=dict(source="synthetic"))
    assert set(summary["outputs"]) == set(overlap.FIELDS)
    for name, digest in summary["outputs"].items():
        assert sha256(out / name) == digest


def test_single_model(fixture, tmp_path):
    bench, paths = fixture
    out = tmp_path / "single"
    overlap.analyze(bench, [f"jev={paths[0]}"], out)
    assert all(r["model"] == "jev" for name in overlap.FIELDS for r in read_csv(out, name))


def test_tetrachoric():
    assert abs(overlap.tetrachoric(12, 18, 28, 42)) < 1e-3
    p, q = .4, .6
    joint = multivariate_normal.cdf(norm.ppf([p, q]), mean=[0, 0], cov=[[1, .5], [.5, 1]], rng=123)
    counts = [round(v * 1000000) for v in (joint, p - joint, q - joint, 1 - p - q + joint)]
    result = overlap.tetrachoric(*counts)
    assert result == overlap.tetrachoric(*counts)
    assert result == pytest.approx(.5, abs=.01)
    for i in range(4):
        cells = [10] * 4
        cells[i] = 0
        assert overlap.tetrachoric(*cells) is None
    assert overlap.tetrachoric(1000000, 1, 1, 1000000) is None


def test_bad_hash_writes_nothing(fixture, tmp_path):
    (fixture[0] / "votes.jsonl.gz").write_bytes(b"changed")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="does not match"):
        run(fixture, out)
    assert not out.exists()


@pytest.mark.parametrize("rule,field", [("human_or", "tp_final"), ("human_or", "selected"),
    ("human_or", "n"), ("single_or_jev", "tp_final"), ("jev", "tp_final"), ("jev", "selected"),
    ("any", "selected")])
def test_consistency_assertions(fixture, tmp_path, monkeypatch, rule, field):
    original = combine.tabulate
    def inconsistent(*args):
        result = original(*args)
        next(r for r in result[0] if r["review_id"] == "a" and r["set"] == "two_votes" and r["rule"] == rule)[field] += 1
        return result
    monkeypatch.setattr(combine, "tabulate", inconsistent)
    with pytest.raises(AssertionError):
        run(fixture, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.fixture
def corrections(tmp_path):
    path = tmp_path / "corrections.json"
    path.write_text(json.dumps(dict(format=1, links=[], set_aside_as_pass=[
        dict(review_id="a", ris_file="uncertain.ris", undetermined_reason="uncertain")])), encoding="utf-8")
    return path


def test_corrections(fixture, corrections, tmp_path):
    planned, out = tmp_path / "planned", tmp_path / "out"
    run(fixture, planned)
    summary = run(fixture, out, corrections=corrections)
    assert summary["corrections"] == dict(path=str(corrections), sha256=sha256(corrections))
    assert summary["versions"] == list(audit_overlay.VERSIONS)
    assert summary["counts"]["two_votes"]["final_pos"] == 5
    for name, fields in overlap.FIELDS.items():
        rows = read_csv(out, name)
        assert list(rows[0]) == ["version"] + fields
        assert list(dict.fromkeys(r["version"] for r in rows)) == list(audit_overlay.VERSIONS)
        assert [{k: v for k, v in r.items() if k != "version"} for r in rows if r["version"] == "plan"] == read_csv(planned, name)
    rows = read_csv(out, "misses.csv")
    passed = next(r for r in rows if (r["version"], r["review_id"], r["model"]) == ("set_aside_pass", "a", "jev"))
    assert numbers(passed, overlap.MISS_FIELDS[3:]) == (5, 1, 1, 2, 1, 10, 1, 3, 3, 3)


@pytest.mark.parametrize("change", ["non_target", "stale"])
def test_bad_corrections(fixture, corrections, tmp_path, change):
    data = json.loads(corrections.read_text())
    data["set_aside_as_pass"][0]["review_id" if change == "non_target" else "ris_file"] = "missing"
    if change == "stale":
        data["set_aside_as_pass"][0]["undetermined_reason"] = "missing"
    corrections.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        run(fixture, tmp_path / "out", corrections=corrections)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("corrected", [False, True])
def test_main_markdown(fixture, corrections, tmp_path, monkeypatch, capsys, corrected):
    bench, paths = fixture
    monkeypatch.setattr(sys, "argv", ["overlap", "--bench", str(bench), "--scores", f"jev={paths[0]}",
        "--out", str(tmp_path / "out"), "--markdown", *(["--corrections", str(corrections)] if corrected else [])])
    assert overlap.main() is None
    text = capsys.readouterr().out
    assert text.startswith("These tables were added after the plan and are not the planned analysis.")
    assert "0.87 for final_pos" in text and "0.20 for ta_neg" in text
    assert "| final_pos | 2 | 0.4375 | 0.40625 | 0.46875 |" in text
    assert "| ta_only_pos | 1 | 0.5 | 0.5 | 0.5 |" in text
    if corrected:
        assert all(f"## {v}" in text for v in audit_overlay.VERSIONS)

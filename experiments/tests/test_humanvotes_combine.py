"""Synthetic counts and input failures for combined human/model rules."""

import csv
import gzip
import hashlib
import json
import sys

import numpy as np
import pytest

from tiab_exp.dataset import json_lines, sha256
from tiab_exp.humanvotes import accuracy, audit_overlay, combine


def write_rows(path, rows):
    body = "".join(json.dumps(r) + "\n" for r in rows).encode("utf-8")
    path.write_bytes(gzip.compress(body, mtime=0) if path.suffix == ".gz" else body)


def refresh(bench):
    (bench / "benchmark.json").write_text(json.dumps(dict(created="fixed", files={
        name: sha256(bench / name) for name in ("reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz")
    })), encoding="utf-8")


@pytest.fixture
def fixture(tmp_path):
    bench = tmp_path / "bench"
    bench.mkdir()
    labels, votes, scores = [], [], []
    # final, TA, votes, p, status, basis
    cases = [(1, 1, ["include", "exclude"], .3, "ok", "human"),
             (1, 0, ["exclude", "exclude"], .2999, "ok", "exact_unreviewed"),
             (0, None, ["include", "exclude"], None, "failed", None),
             (1, 1, ["include", "include", "exclude"], .8, "ok", "both"),
             (0, 1, ["exclude", None], .1, "ok", None),
             (1, None, ["exclude", "exclude"], None, "unreadable", None)]
    for number, (final, ta, decisions, p, status, basis) in enumerate(cases):
        record = f"item:{number}"
        labels.append(dict(review_id="a:review", record_id=record, label_final=final,
                           label_ta=ta, raw=dict(final_basis=basis)))
        scores.append(dict(id=f"a:review:{record}", review="a:review", label=final,
                           label_ta=ta, p=p, status=status, has_abstract=True))
        for rater, decision in enumerate(decisions):
            votes.append(dict(review_id="a:review", record_id=record, rater_id=str(rater),
                              stage="title_abstract", decision=decision))
    labels.append(dict(review_id="b", record_id="0", label_final=0, label_ta=None, raw={}))
    scores.append(dict(id="b:0", review="b", label=0, label_ta=None, p=.1, status="ok", has_abstract=False))
    write_rows(bench / "reviews.jsonl", [dict(review_id="a:review", group="test", n_label_final_pos=4),
                                         dict(review_id="b", n_label_final_pos=0)])
    write_rows(bench / "labels.jsonl.gz", labels)
    write_rows(bench / "votes.jsonl.gz", votes)
    refresh(bench)
    paths = [tmp_path / (name + ".jsonl.gz") for name in ("jev", "qwen")]
    write_rows(paths[0], scores)
    second = [dict(r, p=.9, status="ok") if i == 1 else dict(r, p=.1, status="ok")
              for i, r in enumerate(scores)]
    write_rows(paths[1], second)
    for path in paths:
        (tmp_path / (path.name + ".meta.json")).write_text('{"source":"synthetic"}', encoding="utf-8")
    return bench, paths


def run(fixture, out, **kwargs):
    bench, paths = fixture
    return combine.analyze(bench, [f"{name}={path}" for name, path in zip(("jev", "qwen"), paths)],
                           out, bootstrap=kwargs.pop("bootstrap", 80), **kwargs)


def read_csv(out, name):
    with (out / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_rules_and_provenance(fixture, tmp_path):
    out = tmp_path / "out"
    summary = run(fixture, out)
    rows = read_csv(out, "rules.csv")
    assert list(rows[0]) == accuracy.RULE_FIELDS
    assert [(r["review_id"], r["set"], r["rule"]) for r in rows] == sorted(
        (r["review_id"], r["set"], r["rule"]) for r in rows)
    fields = "n r_final selected tp_final n_final_null".split()
    actual = {(r["set"], r["rule"]): tuple(int(r[f]) for f in fields) for r in rows if r["review_id"] == "a:review"}
    expected = {
        "two_votes": {"human_or": (4, 3, 2, 1), "human_single": (8, 6, 2, 1),
                      "single_or_jev": (8, 6, 6, 4), "single_or_qwen": (8, 6, 4, 3),
                      "single_or_any": (8, 6, 8, 6), "jev": (4, 3, 3, 2),
                      "qwen": (4, 3, 1, 1), "any": (4, 3, 4, 3)},
        "two_votes_ta_pass": {"human_or": (2, 1, 2, 1), "human_single": (4, 2, 2, 1),
                              "single_or_jev": (4, 2, 4, 2), "single_or_qwen": (4, 2, 2, 1),
                              "single_or_any": (4, 2, 4, 2), "jev": (2, 1, 2, 1),
                              "qwen": (2, 1, 0, 0), "any": (2, 1, 2, 1)},
        "all_records": {"jev": (6, 4, 4, 3), "qwen": (6, 4, 1, 1), "any": (6, 4, 5, 4)},
        "all_records_ta_pass": {"jev": (4, 2, 3, 2), "qwen": (4, 2, 0, 0), "any": (4, 2, 3, 2)}}
    assert actual == {(subset, rule): (*values, 0) for subset, rr in expected.items() for rule, values in rr.items()}
    assert all(int(r[f]) == 0 for r in rows if r["review_id"] == "b" and r["set"].startswith("two_votes") for f in fields)
    assert summary["counts"] == dict(records=7, final_positives=4, sets=dict(
        two_votes=4, two_votes_ta_pass=2, all_records=7, all_records_ta_pass=5))
    assert summary["threshold"] == .3 and summary["bootstrap"] == 80 and summary["master_seed"] == 20260719
    assert summary["reviews"] == ["a:review", "b"]
    assert summary["bench"] == str(fixture[0])
    assert summary["benchmark_files"] == json.loads((fixture[0] / "benchmark.json").read_text())["files"]
    assert summary["verified_files"] == ["labels.jsonl.gz", "reviews.jsonl", "votes.jsonl.gz"]
    assert summary["benchmark_created"] == "fixed"
    for source, path in zip(summary["scores"], fixture[1]):
        assert source == dict(name=path.name.split(".")[0], path=str(path), sha256=sha256(path), meta=dict(source="synthetic"))
    for name, digest in summary["outputs"].items():
        assert sha256(out / name) == digest
        assert b"\r" not in (out / name).read_bytes()
    reference = {(r["review_id"], r["rule"]): r for r in accuracy.tabulate(fixture[0])[2] if r["set"] == "two_votes"}
    for r in rows:
        if r["set"] == "two_votes" and r["rule"] in ("human_or", "human_single"):
            assert all(int(r[f]) == reference[r["review_id"], r["rule"][6:]][f] for f in fields)


def test_other_tables(fixture, tmp_path):
    out = tmp_path / "out"
    run(fixture, out)
    ta = {(r["review_id"], r["model"]): tuple(int(r[f]) for f in combine.TA_FIELDS[2:]) for r in read_csv(out, "ta_recall.csv")}
    assert ta == {("a:review", "jev"): (3, 2, 2), ("a:review", "qwen"): (3, 0, 2),
                  ("a:review", "any"): (3, 2, 2), ("b", "jev"): (0, 0, 1),
                  ("b", "qwen"): (0, 0, 1), ("b", "any"): (0, 0, 1)}
    status = {(r["review_id"], r["model"]): tuple(int(r[f]) for f in
              ("status_failed", "status_ok", "status_unreadable", "n_positive", "n_no_output"))
              for r in read_csv(out, "status.csv")}
    assert status == {("a:review", "jev"): (1, 4, 1, 4, 2), ("a:review", "qwen"): (0, 6, 0, 1, 0),
                      ("b", "jev"): (0, 1, 0, 0, 0), ("b", "qwen"): (0, 1, 0, 0, 0)}
    basis = read_csv(out, "basis.csv")
    lookup = {(r["set"], r["rule"], r["final_basis"]): (int(r["r_final"]), int(r["tp_final"])) for r in basis}
    assert lookup["two_votes", "human_single", "human"] == (2, 1)
    assert lookup["two_votes", "single_or_jev", ""] == (2, 2)
    assert lookup["two_votes", "single_or_jev", "exact_unreviewed"] == (2, 0)
    assert lookup["all_records", "jev", "both"] == (1, 1)
    assert lookup["all_records", "any", "exact_unreviewed"] == (1, 1)
    for row in read_csv(out, "rules.csv"):
        if row["set"] in ("two_votes", "all_records"):
            rr = [r for r in basis if all(r[k] == row[k] for k in ("review_id", "set", "rule"))]
            assert sum(int(r["r_final"]) for r in rr) == int(row["r_final"])
            assert sum(int(r["tp_final"]) for r in rr) == int(row["tp_final"])
    paired = read_csv(out, "paired.csv")[0]
    assert float(paired["sensitivity_difference"]) == pytest.approx(1 / 3)
    assert float(paired["selected_share_ratio"]) == 1.5
    assert int(paired["difference_dropped"]) > 0


def test_one_model_threshold_and_order(fixture, tmp_path, capsys):
    bench, paths = fixture
    out = tmp_path / "out"
    combine.analyze(bench, [f"jev={paths[0]}"], out, threshold=.31, bootstrap=10)
    rows = read_csv(out, "rules.csv")
    assert not any("any" in r["rule"] for r in rows)
    assert next(r["selected"] for r in rows if r["review_id"] == "a:review" and r["set"] == "two_votes" and r["rule"] == "jev") == "2"
    combine.analyze(bench, [f"qwen={paths[1]}", f"jev={paths[0]}"], out, show_markdown=True, bootstrap=10)
    text = capsys.readouterr().out
    assert "human_single | single_or_qwen | single_or_jev | single_or_any | qwen | jev | any" in text


@pytest.mark.parametrize("change", ["review_set", "record_set", "missing", "extra", "label", "label_ta",
    "duplicate_score", "p_null", "p_nan", "p_inf", "p_low", "p_high", "p_bool", "p_false", "p_string", "non_ok_p",
    "prefix", "empty", "final_null", "duplicate_label", "stage", "duplicate_vote", "orphan_vote", "decision",
    "hash", "missing_hash", "unknown_review", "missing_field"])
def test_failures_write_nothing(fixture, tmp_path, change):
    bench, paths = fixture
    scores = list(json_lines(paths[0]))
    labels = list(json_lines(bench / "labels.jsonl.gz"))
    votes = list(json_lines(bench / "votes.jsonl.gz"))
    if change == "review_set":
        write_rows(paths[1], list(json_lines(paths[1]))[:-1])
    elif change == "record_set":
        write_rows(paths[1], list(json_lines(paths[1]))[1:])
    elif change == "missing":
        scores.pop(0)
    elif change == "extra":
        scores.append(dict(scores[0], id="a:review:extra"))
    elif change in ("label", "label_ta"):
        scores[0][change] = 0
    elif change == "duplicate_score":
        scores.append(scores[0])
    elif change.startswith("p_"):
        scores[0]["p"] = dict(p_null=None, p_nan=float("nan"), p_inf=float("inf"), p_low=-.1,
                               p_high=1.1, p_bool=True, p_false=False, p_string=".5")[change]
    elif change == "non_ok_p":
        scores[2]["p"] = .1
    elif change == "prefix":
        scores[0]["id"] = "incorrect:prefix"
    elif change == "empty":
        scores = []
    elif change == "final_null":
        labels[0]["label_final"] = scores[0]["label"] = None
    elif change == "duplicate_label":
        labels.append(labels[0])
    elif change == "stage":
        votes[0]["stage"] = "title"
    elif change == "duplicate_vote":
        votes.append(votes[0])
    elif change == "orphan_vote":
        votes[0]["record_id"] = "missing"
    elif change == "decision":
        votes[0]["decision"] = "unsure"
    elif change == "unknown_review":
        write_rows(bench / "reviews.jsonl", list(json_lines(bench / "reviews.jsonl"))[1:])
    elif change == "missing_field":
        del scores[0]["label_ta"]
    write_rows(paths[0], scores)
    if change in ("missing", "extra", "final_null"):
        write_rows(paths[1], scores)
    write_rows(bench / "labels.jsonl.gz", labels)
    write_rows(bench / "votes.jsonl.gz", votes)
    refresh(bench)
    if change == "hash":
        write_rows(bench / "votes.jsonl.gz", votes[:-1])
    elif change == "missing_hash":
        path = bench / "benchmark.json"
        manifest = json.loads(path.read_text())
        del manifest["files"]["votes.jsonl.gz"]
        path.write_text(json.dumps(manifest), encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(ValueError) as exc:
        run(fixture, out)
    if change in ("missing", "extra"):
        assert "review a:review:" in str(exc.value) and "missing=" in str(exc.value) and "extra=" in str(exc.value)
    assert not out.exists()


@pytest.mark.parametrize("spec", ["jev", "=path", "UP=path", "a_b=path", "or=path", "any=path", "jev=", "duplicate"])
def test_bad_score_arguments(fixture, tmp_path, monkeypatch, spec):
    bench, paths = fixture
    arguments = [f"jev={paths[0]}"] * 2 if spec == "duplicate" else [spec]
    monkeypatch.setattr(sys, "argv", ["combine", "--bench", str(bench), "--out", str(tmp_path / "out"),
                                     *[v for argument in arguments for v in ("--scores", argument)]])
    with pytest.raises(SystemExit) as exc:
        combine.main()
    assert exc.value.code == 2
    assert not (tmp_path / "out").exists()


def test_targets_come_from_scores(fixture, tmp_path):
    bench, paths = fixture
    metadata = list(json_lines(bench / "reviews.jsonl"))
    metadata[0]["n_label_final_pos"] = None
    metadata.append(dict(review_id="skip", n_label_final_pos=None))
    write_rows(bench / "reviews.jsonl", metadata)
    labels = list(json_lines(bench / "labels.jsonl.gz"))
    labels.append(dict(review_id="skip", record_id="0", label_final=None, label_ta=None, raw={}))
    write_rows(bench / "labels.jsonl.gz", labels)
    refresh(bench)
    summary = run(fixture, tmp_path / "out")
    assert summary["reviews"] == ["a:review", "b"]
    assert summary["counts"]["records"] == 7


@pytest.mark.parametrize("kwargs", [dict(threshold=float("nan")), dict(threshold=-.1),
                                    dict(threshold=1.1), dict(bootstrap=0), dict(master_seed=-1)])
def test_invalid_parameters(fixture, tmp_path, kwargs):
    out = tmp_path / "out"
    with pytest.raises(ValueError):
        run(fixture, out, **kwargs)
    assert not out.exists()


def test_bootstrap_seed_and_identical_rules():
    rules = []
    for subset in combine.SETS[:2]:
        for i in range(7):
            for rule in ("human_or", "single_or_jev"):
                rules.append(dict(review_id=str(i), set=subset, rule=rule, n=20 + i,
                                  r_final=i, selected=2 + i, tp_final=i if rule == "human_or" else i // 2))
    def sample(seed):
        return combine.paired(rules, ["jev"], 19, np.random.default_rng(np.random.SeedSequence(seed)))
    assert sample(1) == sample(1)
    assert sample(1) != sample(2)
    for row in rules:
        row["tp_final"] = row["r_final"]
    for row in sample(1):
        assert row["sensitivity_difference"] == row["difference_low"] == row["difference_high"] == 0
        assert row["selected_share_ratio"] == row["ratio_low"] == row["ratio_high"] == 1
    for row in rules:
        row["selected"] = row["r_final"] = row["tp_final"] = 0
    for row in sample(1):
        assert row["difference_dropped"] == row["ratio_dropped"] == 19
        assert row["sensitivity_difference"] is row["difference_low"] is row["difference_high"] is None
        assert row["selected_share_ratio"] is row["ratio_low"] is row["ratio_high"] is None


def test_zero_positive_reviews_are_resampled():
    rules = []
    for subset in combine.SETS[:2]:
        for review, r, h, a in (("a", 1, 1, 1), ("b", 0, 1, 3)):
            for rule, selected in (("human_or", h), ("single_or_jev", a)):
                rules.append(dict(review_id=review, set=subset, rule=rule, n=4, r_final=r,
                                  selected=selected, tp_final=r))
    rows = combine.paired(rules, ["jev"], 200, np.random.default_rng(1))
    for row in rows:
        assert row["reviews"] == 2
        assert row["selected_share_ratio"] == 2
        assert (row["ratio_low"], row["ratio_high"]) == (1, 3)
        assert row["difference_dropped"] > 0 and row["ratio_dropped"] == 0


def test_main_markdown(fixture, tmp_path, monkeypatch, capsys):
    bench, paths = fixture
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["combine", "--bench", str(bench), "--scores", f"jev={paths[0]}",
                                     "--out", str(out), "--markdown", "--bootstrap", "20"])
    assert combine.main() is None
    text = capsys.readouterr().out
    titles = ["two_votes: sensitivity", "two_votes: selected share", "all_records: sensitivity",
              "all_records: selected share", "Across reviews", "Paired comparisons"]
    assert [text.index(t) for t in titles] == sorted(text.index(t) for t in titles)
    assert "| b | 0 | 0 | - | - | - | - |" in text
    assert "2/3 (0.667)" in text and "pooled" in text
    assert (out / "summary.json").exists()


def test_consistency_assertion_is_active(fixture, tmp_path, monkeypatch):
    original = accuracy.tabulate
    def inconsistent(*args, **kwargs):
        result = original(*args, **kwargs)
        for row in result[2]:
            row["tp_final"] += 1
        return result
    monkeypatch.setattr(accuracy, "tabulate", inconsistent)
    with pytest.raises(AssertionError):
        run(fixture, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_no_corrections_preserves_output_bytes(fixture, tmp_path):
    expected = {
        "basis.csv": "0d902e9cc93ce2c8466be44fd0deaac461cd0a056ab909e3ca5364e4ce6400a8",
        "paired.csv": "a45ecf9f6f659a1967b3433c6819d708fcf649fb7d09232267a37dc52dd64b21",
        "rules.csv": "928ed35863369115fcf9c247509caff8af7b49fcfd0759fbae148fb789f31d82",
        "status.csv": "c9192191b0bd4a77861e581b27b1ecbfcc2f6edc174cd05f82e105d52e7e40cb",
        "ta_recall.csv": "ba2d0ea44a805178493b2be3c4ccad1029e3d1b62d1c26a507336da481735f66"}
    out, explicit = tmp_path / "out", tmp_path / "explicit"
    summary = run(fixture, out)
    run(fixture, explicit, corrections=None)
    # summary.json holds paths and hashes of gzip inputs, which differ by platform: check its keys.
    assert set(summary) == {"bench", "benchmark_files", "verified_files", "benchmark_created", "scores",
                            "threshold", "bootstrap", "master_seed", "reviews", "counts", "outputs"}
    assert summary["outputs"] == expected
    assert {p.name for p in out.iterdir()} == {p.name for p in explicit.iterdir()} == set(expected) | {"summary.json"}
    assert (out / "summary.json").read_bytes() == (explicit / "summary.json").read_bytes()
    for name, digest in expected.items():
        body = (out / name).read_bytes()
        assert body == (explicit / name).read_bytes()
        assert hashlib.sha256(body).hexdigest() == digest


@pytest.fixture
def overlay_fixture(fixture, tmp_path):
    bench, paths = fixture
    labels = list(json_lines(bench / "labels.jsonl.gz"))
    labels[4].update(label_final=1, label_ta=None)
    for number, row in enumerate(labels):
        row["raw"].update(ris_files=["uncertainTA.ris" if number in (1, 4) else "a.ris"],
                          final_reports=[str(number)] if row["label_final"] else [])
    votes = list(json_lines(bench / "votes.jsonl.gz"))
    next(r for r in votes if r["decision"] is None)["undetermined_reason"] = "uncertain"
    write_rows(bench / "labels.jsonl.gz", labels)
    write_rows(bench / "votes.jsonl.gz", votes)
    metadata = list(json_lines(bench / "reviews.jsonl"))
    metadata[0]["n_label_final_pos"] = 5
    write_rows(bench / "reviews.jsonl", metadata)
    refresh(bench)
    for path in paths:
        rows = list(json_lines(path))
        rows[4].update(label=1, label_ta=None)
        write_rows(path, rows)
    corrections = tmp_path / "corrections.json"
    corrections.write_text(json.dumps(dict(format=1,
        set_aside_as_pass=[dict(review_id="a:review", ris_file="uncertainTA.ris", undetermined_reason="uncertain")],
        links=[dict(review_id="a:review", record_id="item:0", report_id="0", relation="different_item"),
               dict(review_id="a:review", record_id="item:5", report_id="5", relation="unclear")])), encoding="utf-8")
    return fixture, corrections


def test_overlay_counts_and_provenance(overlay_fixture, tmp_path):
    fixture, corrections = overlay_fixture
    out, planned = tmp_path / "out", tmp_path / "planned"
    baseline = run(fixture, planned)
    summary = run(fixture, out, corrections=corrections)
    assert {k: v for k, v in summary.items() if k != "overlay"} == baseline
    for name in baseline["outputs"]:
        assert (out / name).read_bytes() == (planned / name).read_bytes()
    overlay = summary["overlay"]
    assert overlay["corrections"] == dict(path=str(corrections), sha256=sha256(corrections))
    assert overlay["versions"] == list(audit_overlay.VERSIONS)
    assert overlay["note"] == "added after docs/experiment_plan_humanvotes.md; not the planned analysis"
    assert set(overlay["outputs"]) == {"rules_versions.csv", "paired_versions.csv", "changes_versions.csv"}
    for name, digest in overlay["outputs"].items():
        assert sha256(out / name) == digest
    for name, fields in (("rules", accuracy.RULE_FIELDS), ("paired", combine.PAIRED_FIELDS)):
        rows = read_csv(out, name + "_versions.csv")
        assert list(rows[0]) == ["version"] + fields
        assert list(dict.fromkeys(r["version"] for r in rows)) == list(audit_overlay.VERSIONS)
        assert [{k: v for k, v in r.items() if k != "version"} for r in rows if r["version"] == "plan"] == read_csv(out, name + ".csv")
    rows = read_csv(out, "rules_versions.csv")
    lookup = {(r["version"], r["set"], r["rule"]): r for r in rows if r["review_id"] == "a:review"}
    expected = {
        "plan": [(4, 3, 2, 1), (8, 6, 6, 4), (4, 3, 3, 2)],
        "set_aside_pass": [(5, 4, 3, 2), (10, 8, 7, 5), (5, 4, 3, 2)],
        "links_strict": [(4, 2, 2, 0), (8, 4, 6, 2), (4, 2, 3, 1)],
        "set_aside_pass+links_strict": [(5, 3, 3, 1), (10, 6, 7, 3), (5, 3, 3, 1)]}
    for version, values in expected.items():
        for rule, counts in zip(("human_or", "single_or_jev", "jev"), values):
            row = lookup[version, "two_votes", rule]
            assert tuple(int(row[f]) for f in ("n", "r_final", "selected", "tp_final")) == counts
            assert row["n_final_null"] == "0"
        passed, strict = "set_aside_pass" in version, "links_strict" in version
        for subset, n, r in (("two_votes_ta_pass", 4 if passed else 2, 3 if passed else 1),
                             ("all_records_ta_pass", 5 if passed else 3, 4 if passed else 2)):
            row = lookup[version, subset, "jev"]
            assert (int(row["n"]), int(row["r_final"])) == (n, r - strict)
    changes = read_csv(out, "changes_versions.csv")
    assert list(changes[0]) == combine.CHANGE_FIELDS
    assert [(r["version"], r["review_id"]) for r in changes] == [
        (version, review) for version in audit_overlay.VERSIONS for review in ("a:review", "b")]
    for row in changes:
        passed, strict = "set_aside_pass" in row["version"], "links_strict" in row["version"]
        expected = (6, 5 - strict, 4 if passed else 2, 2 if passed else 3,
                    5 if passed else 4, 3 + passed - strict) if row["review_id"] == "a:review" else (1, 0, 0, 1, 0, 0)
        assert tuple(int(row[f]) for f in combine.CHANGE_FIELDS[2:]) == expected


@pytest.mark.parametrize("function,message", [("tabulate", "plan overlay rules"), ("paired", "plan overlay paired")])
def test_overlay_assertions_fire(overlay_fixture, tmp_path, monkeypatch, function, message):
    fixture, corrections = overlay_fixture
    original = getattr(combine, function)
    calls = 0
    def inconsistent(*args, **kwargs):
        nonlocal calls
        result = original(*args, **kwargs)
        calls += 1
        if calls == 2:
            if function == "tabulate":
                result[0][0]["selected"] += 1
            else:
                result[0]["reviews"] += 1
        return result
    monkeypatch.setattr(combine, function, inconsistent)
    out = tmp_path / "out"
    with pytest.raises(AssertionError, match=message):
        run(fixture, out, corrections=corrections)
    assert not out.exists()


@pytest.mark.parametrize("change,message", [("stale", "stale links"), ("links", "non-target review"),
    ("set_aside_as_pass", "non-target review"), ("relation", "unknown relation"), ("format", "format")])
def test_overlay_invalid_writes_nothing(overlay_fixture, tmp_path, change, message):
    fixture, corrections = overlay_fixture
    data = json.loads(corrections.read_text(encoding="utf-8"))
    if change == "format":
        data["format"] = 2
    elif change in ("links", "set_aside_as_pass"):
        data[change][0]["review_id"] = "outside"
    else:
        data["links"][0]["report_id" if change == "stale" else "relation"] = "unknown"
    corrections.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(ValueError, match=message):
        run(fixture, out, corrections=corrections)
    assert list(out.iterdir()) == []


def test_overlay_main_markdown(overlay_fixture, tmp_path, monkeypatch, capsys):
    (bench, paths), corrections = overlay_fixture
    monkeypatch.setattr(sys, "argv", ["combine", "--bench", str(bench), "--scores", f"jev={paths[0]}",
        "--out", str(tmp_path / "out"), "--corrections", str(corrections), "--markdown", "--bootstrap", "20"])
    assert combine.main() is None
    text = capsys.readouterr().out
    sentence = "These overlay tables were added after the plan and are not the planned analysis."
    assert text.index(sentence) > text.index("Paired comparisons")
    overlay = text.split(sentence)[1]
    assert "| version | set | rule | measure | pooled |" in overlay
    assert "| plan | two_votes | jev | sensitivity | 2/3 (0.667) |" in overlay
    assert "| plan | two_votes | single_or_jev | 2 |" in overlay
    assert "| plan | 7 | 5 | 2 | 4 | 4 | 3 |" in overlay
    assert "_ta_pass | jev | sensitivity" not in overlay


def test_overlay_resamples_same_reviews(overlay_fixture, tmp_path, monkeypatch):
    fixture, corrections = overlay_fixture
    original = combine.paired
    states = []
    def capture(rules, models, bootstrap, rng):
        states.append(rng.bit_generator.state)
        return original(rules, models, bootstrap, rng)
    monkeypatch.setattr(combine, "paired", capture)
    run(fixture, tmp_path / "out", corrections=corrections, master_seed=71)
    assert len(states) == 5
    assert all(state == states[0] for state in states)
    assert states[0] == np.random.default_rng(np.random.SeedSequence(71)).bit_generator.state


def test_overlay_uses_score_targets(overlay_fixture, tmp_path):
    fixture, corrections = overlay_fixture
    bench, paths = fixture
    for path in paths:
        write_rows(path, [r for r in json_lines(path) if r["review"] == "a:review"])
    metadata = list(json_lines(bench / "reviews.jsonl"))
    metadata[0]["n_label_final_pos"] = None
    write_rows(bench / "reviews.jsonl", metadata)
    refresh(bench)
    out = tmp_path / "out"
    summary = run(fixture, out, corrections=corrections)
    assert summary["reviews"] == ["a:review"]
    assert {r["review_id"] for r in read_csv(out, "changes_versions.csv")} == {"a:review"}
    data = json.loads(corrections.read_text(encoding="utf-8"))
    data["set_aside_as_pass"].append(dict(review_id="b", ris_file="a.ris", undetermined_reason="uncertain"))
    corrections.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="non-target review"):
        run(fixture, tmp_path / "invalid", corrections=corrections)
    assert not (tmp_path / "invalid").exists()

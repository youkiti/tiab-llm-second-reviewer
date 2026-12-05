"""Synthetic final-inclusion counts and validation failures for post hoc counts."""

import gzip
import json
import sys

import pytest

from tiab_exp.dataset import json_lines, sha256
from tiab_exp.humanvotes import unpaired


def write_rows(path, rows):
    body = "".join(json.dumps(row) + "\n" for row in rows).encode("utf-8")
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
    # final, non-null vote count, Jev probability, status, Qwen probability
    cases = [(1, 0, .3, "ok", .1), (1, 1, None, "failed", .1),
             (1, 2, .3, "ok", .1), (1, 3, .2999, "ok", .8),
             (0, 0, None, "failed", .9)]
    for i, (final, k, p, status, qwen_p) in enumerate(cases):
        record = f"item:{i}"
        review = "a:review" if i < 3 else "b"
        labels.append(dict(review_id=review, record_id=record, label_final=final, label_ta=None, raw={}))
        scores.append(dict(id=f"{review}:{record}", review=review, label=final,
                           label_ta=None, p=p, status=status))
        # Null decisions must not contribute to k, including the k=0 case.
        for rater, decision in enumerate(["exclude"] * k + [None]):
            votes.append(dict(review_id=review, record_id=record, rater_id=str(rater),
                              stage="title_abstract", decision=decision))
    write_rows(bench / "reviews.jsonl", [dict(review_id="a:review"), dict(review_id="b")])
    write_rows(bench / "labels.jsonl.gz", labels)
    write_rows(bench / "votes.jsonl.gz", votes)
    refresh(bench)
    paths = [tmp_path / (name + ".jsonl.gz") for name in ("jev", "qwen")]
    write_rows(paths[0], scores)
    write_rows(paths[1], [dict(row, p=case[4], status="ok") for row, case in zip(scores, cases)])
    for path in paths:
        path.with_name(path.name + ".meta.json").write_text('{"source":"synthetic"}', encoding="utf-8")
    return bench, paths


def run(fixture, out, **kwargs):
    bench, paths = fixture
    return unpaired.analyze(bench, [f"{name}={path}" for name, path in zip(("jev", "qwen"), paths)],
                            out, **kwargs)


def test_counts_and_provenance(fixture, tmp_path):
    summary = run(fixture, tmp_path / "out")
    assert summary["counts"] == dict(final_inclusions=4, paired=1, unpaired=3,
                                     unpaired_by_k={"0": 1, "1": 1, "3+": 1})
    assert summary["models"] == {
        "jev": dict(paired=1, unpaired=2, unpaired_by_k={"0": 1, "1": 1, "3+": 0},
                    paired_non_ok_only=0, unpaired_non_ok_only=1),
        "qwen": dict(paired=0, unpaired=1, unpaired_by_k={"0": 0, "1": 0, "3+": 1},
                     paired_non_ok_only=0, unpaired_non_ok_only=0),
        "any": dict(paired=1, unpaired=3, unpaired_by_k={"0": 1, "1": 1, "3+": 1},
                    paired_non_ok_only=0, unpaired_non_ok_only=1)}
    reviews = summary["reviews"]
    assert reviews["a:review"]["counts"] == dict(final_inclusions=3, paired=1, unpaired=2,
                                                unpaired_by_k={"0": 1, "1": 1, "3+": 0})
    assert reviews["b"]["counts"] == dict(final_inclusions=1, paired=0, unpaired=1,
                                         unpaired_by_k={"0": 0, "1": 0, "3+": 1})
    assert reviews["a:review"]["models"]["jev"] == summary["models"]["jev"]
    assert reviews["b"]["models"]["qwen"] == summary["models"]["qwen"]
    assert summary["threshold"] == .3
    assert summary["post_hoc"] is True
    assert summary["plan"] == "docs/posthoc_unpaired_finals_plan.md"
    assert summary["bench"] == str(fixture[0])
    assert summary["benchmark_created"] == "fixed"
    assert summary["benchmark_files"] == json.loads((fixture[0] / "benchmark.json").read_text())["files"]
    assert summary["verified_files"] == ["labels.jsonl.gz", "reviews.jsonl", "votes.jsonl.gz"]
    assert summary["excluded_pairs"] == [list(pair) for pair in unpaired.EXCLUDED_PAIRS]
    for source, path in zip(summary["scores"], fixture[1]):
        assert source == dict(name=path.name.split(".")[0], path=str(path), sha256=sha256(path),
                              meta=dict(source="synthetic"))
    assert json.loads((tmp_path / "out" / "summary.json").read_text()) == summary


def test_one_model_and_threshold(fixture, tmp_path):
    bench, paths = fixture
    summary = unpaired.analyze(bench, [f"jev={paths[0]}"], tmp_path / "out", threshold=.31, exclude=())
    assert list(summary["models"]) == ["jev"]
    assert summary["models"]["jev"]["paired"] == 0
    assert summary["models"]["jev"]["unpaired"] == 1
    assert summary["excluded_pairs"] == []


def test_any_non_ok_only(fixture, tmp_path):
    rows = list(json_lines(fixture[1][1]))
    rows[1]["p"] = .3
    write_rows(fixture[1][1], rows)
    summary = run(fixture, tmp_path / "out")
    assert summary["models"]["jev"]["unpaired_non_ok_only"] == 1
    assert summary["models"]["any"]["unpaired_non_ok_only"] == 0


def test_exclude(fixture, tmp_path):
    summary = run(fixture, tmp_path / "out", exclude=(("b", "item:3"),))
    assert summary["counts"] == dict(final_inclusions=3, paired=1, unpaired=2,
                                     unpaired_by_k={"0": 1, "1": 1, "3+": 0})
    assert summary["models"]["qwen"]["unpaired"] == 0
    assert summary["reviews"]["b"]["counts"]["unpaired"] == 0


@pytest.mark.parametrize("pair", [("b", "missing"), ("b", "item:4")])
def test_invalid_exclusion_writes_nothing(fixture, tmp_path, pair):
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="excluded record must be a final inclusion"):
        run(fixture, out, exclude=(pair,))
    assert not out.exists()


def test_default_exclusions_required_for_target_review(fixture, tmp_path):
    bench, paths = fixture
    for filename in ("reviews.jsonl", "labels.jsonl.gz", "votes.jsonl.gz"):
        rows = list(json_lines(bench / filename))
        write_rows(bench / filename, [dict(row, review_id="campbell_class_size") if row["review_id"] == "b" else row
                                    for row in rows])
    refresh(bench)
    for path in paths:
        rows = list(json_lines(path))
        write_rows(path, [dict(row, review="campbell_class_size", id="campbell_class_size:" + row["id"][2:])
                          if row["review"] == "b" else row for row in rows])
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="excluded record must be a final inclusion"):
        run(fixture, out)
    assert not out.exists()


@pytest.mark.parametrize("failure", ["hash", "score", "threshold"])
def test_validation_writes_nothing(fixture, tmp_path, failure):
    bench, paths = fixture
    kwargs = {}
    if failure == "hash":
        write_rows(bench / "votes.jsonl.gz", [])
    elif failure == "score":
        rows = list(json_lines(paths[0]))
        rows[0]["p"] = 1.1
        write_rows(paths[0], rows)
    else:
        kwargs["threshold"] = float("nan")
    out = tmp_path / "out"
    with pytest.raises(ValueError):
        run(fixture, out, **kwargs)
    assert not out.exists()


def test_main_markdown(fixture, tmp_path, monkeypatch, capsys):
    bench, paths = fixture
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["unpaired", "--bench", str(bench), "--scores", f"jev={paths[0]}",
                                    "--scores", f"qwen={paths[1]}", "--out", str(out),
                                    "--threshold", "0.3", "--markdown", "--no-expected-counts"])
    unpaired.main()
    output = capsys.readouterr().out
    assert "Post hoc" in output
    assert "| Model | Paired selected | Unpaired selected |" in output
    assert "| jev | 1 | 2 | 1 | 1 | 0 | 1 |" in output
    assert "| any | 1 | 3 | 1 | 1 | 1 | 1 |" in output
    assert (out / "summary.json").is_file()


def test_main_enforces_planned_counts(fixture, tmp_path, monkeypatch):
    bench, paths = fixture
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["unpaired", "--bench", str(bench), "--scores", f"jev={paths[0]}",
                                    "--scores", f"qwen={paths[1]}", "--out", str(out)])
    with pytest.raises(SystemExit):
        unpaired.main()
    assert not out.exists()

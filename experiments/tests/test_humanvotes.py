"""Synthetic tests for pinned fetching and per-rater normalization."""

import csv
import gzip
import hashlib
import json
import sys

import pytest
import requests

from tiab_exp.dataset import json_lines, sha256
from tiab_exp.humanvotes import build, common as c, fetch, haq, mortensen as m, vallamchetla as v


def csv_file(root, name, fields, rows, encoding="utf-8"):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding=encoding, newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return path


class Response:
    def __init__(self, body=b"ok", status=200):
        self.body, self.status_code = body, status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_content(self, chunk_size):
        yield self.body


class Session:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


def source_file(body=b"ok"):
    return dict(id="test", files=[dict(path="nested/data.csv", url="https://raw.githubusercontent.com/a",
                                      sha256=hashlib.sha256(body).hexdigest(), bytes=len(body))])


def test_fetch_present(tmp_path):
    source = source_file()
    path = tmp_path / "test/nested/data.csv"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"ok")
    session = Session()
    assert fetch.fetch_source(source, tmp_path, session, sleep=lambda _: None) == [
        dict(path="nested/data.csv", status="present", reason=None, attempts=0)]
    assert session.calls == []


@pytest.mark.parametrize("response,reason", [(Response(b"404: Not Found"), "hash_mismatch"),
                                            (Response(status=503), "http_503")])
def test_fetch_bad_response(tmp_path, response, reason):
    session, sleeps = Session(*([response] * 4)), []
    result = fetch.fetch_source(source_file(), tmp_path, session, sleep=sleeps.append)
    assert result[0] == dict(path="nested/data.csv", status="failed", reason=reason, attempts=4)
    assert sleeps == [1, 2, 4]
    assert not list(tmp_path.rglob("*.part"))
    assert not (tmp_path / "test/nested/data.csv").exists()


def test_fetch_transport_retry(tmp_path):
    session = Session(requests.ConnectionError("https://signed.example/?secret=bad"), Response())
    sleeps = []
    result = fetch.fetch_source(source_file(), tmp_path, session, sleep=sleeps.append)
    assert result[0]["status"] == "downloaded" and result[0]["attempts"] == 2
    assert sleeps == [1]
    assert (tmp_path / "test/nested/data.csv").read_bytes() == b"ok"
    assert all(kwargs == dict(timeout=(15, 120), stream=True, allow_redirects=True)
               for _, kwargs in session.calls)


def test_fetch_sanitized_failure(tmp_path):
    session = Session(requests.ConnectionError("https://signed.example/?secret=bad"))
    result = fetch.fetch_source(source_file(), tmp_path, session, sleep=lambda _: None, max_attempts=1)
    assert result[0]["reason"] == "ConnectionError"
    assert "https" not in json.dumps(result)


@pytest.mark.parametrize("url", ["https://evil.example/file", "http://raw.githubusercontent.com/file"])
def test_fetch_reject_url_before_any_request(tmp_path, url):
    source = source_file()
    source["files"].append(dict(source["files"][0], url=url))
    session = Session()
    with pytest.raises(ValueError, match="allowed host"):
        fetch.fetch_source(source, tmp_path, session, sleep=lambda _: None)
    assert session.calls == []


def test_fetch_size_mismatch(tmp_path):
    source = source_file()
    source["files"][0]["bytes"] = 3
    result = fetch.fetch_source(source, tmp_path, Session(Response()), sleep=lambda _: None, max_attempts=1)
    assert result[0]["reason"] == "size_mismatch"
    assert not list(tmp_path.rglob("*.part"))


def test_fetch_main_summary_and_exit(tmp_path, monkeypatch, capsys):
    class ManagedSession(Session):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    source = source_file()
    monkeypatch.setattr(fetch, "sources", lambda: [source])
    monkeypatch.setattr(fetch.requests, "Session", lambda: ManagedSession(Response()))
    monkeypatch.setattr(sys, "argv", ["fetch", "--source", "all", "--out", str(tmp_path)])
    for summary in ("1 files, 0 present, 1 downloaded, 0 failed", "1 files, 1 present, 0 downloaded, 0 failed"):
        with pytest.raises(SystemExit) as exc:
            fetch.main()
        assert exc.value.code == 0
        assert summary in capsys.readouterr().out
    source["files"][0]["sha256"] = "0" * 64
    monkeypatch.setattr(fetch.requests, "Session", lambda: ManagedSession(*[Response(status=404) for _ in range(4)]))
    monkeypatch.setattr(fetch.time, "sleep", lambda _: None)
    with pytest.raises(SystemExit) as exc:
        fetch.main()
    assert exc.value.code == 1
    assert "1 files, 0 present, 0 downloaded, 1 failed" in capsys.readouterr().out


def valid_rows():
    return ([c.record("review", "a", 0, "title")],
            [c.vote("review", "a", "r001", "title", ("include", None), "unassisted", {}, {}, "in.csv")],
            [c.label("review", "a")])


@pytest.mark.parametrize("case,message", [
    ("duplicate_record", "duplicate record"), ("orphan_vote", "vote without record"),
    ("orphan_label", "label without record"), ("bad_ta", "invalid label_ta"),
    ("bad_final", "invalid label_final"), ("bad_reference", "invalid label_reference"),
    ("bad_decision", "invalid decision"), ("null_no_reason", "undetermined_reason"),
    ("nonnull_reason", "undetermined_reason"), ("duplicate_vote", "duplicate vote"),
    ("missing_label", "exactly one label"), ("duplicate_label", "exactly one label")])
def test_validate(case, message):
    records, votes, labels = valid_rows()
    if case == "duplicate_record":
        records *= 2
    elif case == "orphan_vote":
        votes[0]["record_id"] = "missing"
    elif case == "orphan_label":
        labels[0]["record_id"] = "missing"
    elif case.startswith("bad_") and case != "bad_decision":
        labels[0]["label_" + case[4:]] = 2
    elif case == "bad_decision":
        votes[0]["decision"] = "maybe"
    elif case == "null_no_reason":
        votes[0]["decision"] = None
    elif case == "nonnull_reason":
        votes[0]["undetermined_reason"] = "unparsed"
    elif case == "duplicate_vote":
        votes *= 2
    elif case == "missing_label":
        labels.clear()
    elif case == "duplicate_label":
        labels *= 2
    with pytest.raises(ValueError, match=message):
        c.validate(records, votes, labels)


def test_validate_before_writing(tmp_path):
    records, votes, labels = valid_rows()
    with pytest.raises(ValueError):
        c.write_benchmark(tmp_path / "out", {}, [], records, votes, [], {}, [])
    assert not (tmp_path / "out").exists()


def test_deterministic_output_and_counts(tmp_path):
    records, votes, labels = valid_rows()
    records += [c.record("review", "b", 1, "second")]
    labels += [c.label("review", "b", ta=0)]
    votes += [dict(votes[0], record_id="b", rater_id="r002")]
    reviews = [dict(review_id="review", title="Review", criteria=None)]
    for name, rs, vs, ls in (("a", records, votes, labels), ("b", records[::-1], votes[::-1], labels[::-1])):
        c.write_benchmark(tmp_path / name, {"id": "test", "files": []}, reviews, rs, vs, ls, {}, [])
    for filename in ("reviews.jsonl", "records.jsonl.gz", "votes.jsonl.gz", "labels.jsonl.gz"):
        assert (tmp_path / "a" / filename).read_bytes() == (tmp_path / "b" / filename).read_bytes()
    result = list(json_lines(tmp_path / "a/reviews.jsonl"))[0]
    assert result["n_label_ta_pos"] == 0 and result["n_label_final_pos"] is None
    assert result["n_records_with_votes"] == 2 and result["n_raters"] == 2
    manifest = json.loads((tmp_path / "a/benchmark.json").read_text())
    assert "files" not in manifest["source"]
    assert manifest["counts"] == dict(reviews=1, records=2, votes=2, labels=2)
    assert all(sha256(tmp_path / "a" / file) == digest for file, digest in manifest["files"].items())


def test_csv_encoding_and_required_column(tmp_path):
    csv_file(tmp_path, "a.csv", ["Title"], [{"Title": "café"}], "cp1252")
    encodings = {}
    assert c.read_csv(tmp_path, "a.csv", ["Title"], encodings)[1][0]["Title"] == "café"
    assert encodings == {"a.csv": "cp1252"}
    with pytest.raises(ValueError, match="a.csv: missing column Abstract"):
        c.read_csv(tmp_path, "a.csv", ["Abstract"], {})


@pytest.mark.parametrize("answers,expected", [
    (["No", "bad"], ("exclude", None)), (["Yes", "CantTell"], ("include", None)),
    (["Yes", "-"], (None, "incomplete")), (["Yes", "bad"], (None, "incomplete")),
    (["-", ""], (None, "no_answer")), (["bad", "-"], (None, "unparsed"))])
def test_worker_decision_states(answers, expected):
    assert m.worker_decision([m.classify_answer(a) for a in answers]) == expected


@pytest.mark.parametrize("answer,expected", [("NoInfo", "positive"), ("9", "negative"),
                                           ("10", "positive"), ("0", "unparsed"),
                                           ("-1", "unparsed"), ("text", "unparsed"),
                                           ("-", "unanswered"), ("", "unanswered")])
def test_numeric_answer(answer, expected):
    assert m.classify_answer(answer, numeric=True) == expected


def test_worker_exclusion_extraction():
    assert m.excluded_workers('x$WorkerId %in% c("private)a", \'private-b\'); WorkerId %in% c("later")') == {
        "private)a", "private-b"}
    with pytest.raises(ValueError, match="missing WorkerId"):
        m.excluded_workers("nothing")
    with pytest.raises(ValueError, match="unterminated"):
        m.excluded_workers('WorkerId %in% c("x"')


def mortensen_fixture(tmp_path, rid="appendicitis", honeypot=True):
    name, title = m.REVIEWS[rid]
    data_file, vote_file, final_file, script_file = m.review_files(rid, name)
    csv_file(tmp_path, data_file, ["abstractId", "title", "abstract", "pmid"], [
        dict(abstractId="a", title="First", abstract="text", pmid="same"),
        dict(abstractId="b", title="Second", abstract="", pmid="same")])
    questions = ["Question1", "Question2", "Question3"] + ([] if rid == "omega3" else ["Question4"])
    fields = ["WorkerId", "AbstractId", "Relevant", *questions] + (["Honeypot"] if honeypot else [])
    row = dict(WorkerId="private-worker", AbstractId="a", Relevant="1", **dict.fromkeys(questions, "Yes"))
    if rid == "appendicitis":
        row["Question2"] = "10"
    if rid == "protonbeam":
        row["Question4"] = "NoInfo"
    if honeypot:
        row["Honeypot"] = "1"
    rows = [row, dict(row), dict(row, AbstractId="missing")]
    csv_file(tmp_path, vote_file, fields, rows)
    csv_file(tmp_path, final_file, fields, rows)
    (tmp_path / script_file).write_text('data$WorkerId %in% c("private-worker")', encoding="utf-8")
    return name, title, fields, rows


@pytest.mark.parametrize("rid,honeypot", [("appendicitis", True), ("omega3", True), ("protonbeam", False)])
def test_mortensen_parser_and_anonymity(tmp_path, rid, honeypot):
    name, title, _, _ = mortensen_fixture(tmp_path, rid, honeypot)
    review, records, votes, labels, audit = m.parse_review(tmp_path, rid, name, title, c.rater_ids(["private-worker"]))
    assert len(votes) == 1 and votes[0]["decision"] == "include"
    assert votes[0]["flags"] == dict(honeypot=honeypot, author_excluded_worker=True)
    assert len(votes[0]["raw"]) == (3 if rid == "omega3" else 4)
    assert labels[1]["label_ta"] is None and labels[1]["label_final"] is None
    assert labels[0]["label_ta"] == labels[0]["label_final"] == 1
    assert audit["responses_without_record"] == dict(count=1, examples=["missing"])
    assert audit["duplicate_responses"] == 1 and audit["n_records_without_votes"] == 1
    assert audit["n_workers"] == audit["n_author_excluded_workers_present"] == 1
    c.write_benchmark(tmp_path / "out", {}, [review], records, votes, labels, audit, [])
    assert "private-worker" not in gzip.decompress((tmp_path / "out/votes.jsonl.gz").read_bytes()).decode()


@pytest.mark.parametrize("kind", ["nonconstant", "different_sets"])
def test_mortensen_label_integrity(tmp_path, kind):
    name, title, fields, rows = mortensen_fixture(tmp_path)
    vote_file, final_file = m.review_files("appendicitis", name)[1:3]
    if kind == "nonconstant":
        rows.append(dict(rows[0], AbstractId="b"))
        csv_file(tmp_path, vote_file, fields, rows)
        rows[1]["Relevant"] = "0"
    else:
        rows = rows[:2]
    csv_file(tmp_path, final_file, fields, rows)
    if kind == "different_sets":
        with pytest.raises(ValueError, match="sets differ"):
            m.parse_review(tmp_path, "appendicitis", name, title, c.rater_ids(["private-worker"]))
        return
    _, _, _, labels, audit = m.parse_review(tmp_path, "appendicitis", name, title, c.rater_ids(["private-worker"]))
    assert labels[0]["label_ta"] == 1 and labels[0]["label_final"] is None
    assert labels[0]["raw"] == {"Relevant": "1", "Relevant_Lvl2": "0|1"}
    assert labels[1]["label_ta"] == labels[1]["label_final"] == 1
    assert audit["conflicting_relevant"] == {
        vote_file: dict(count=0, examples=[]),
        final_file: dict(count=1, examples=[dict(abstract_id="a", values=["0", "1"])])}


def test_mortensen_unreadable_labels_and_final_without_ta(tmp_path):
    name, title, fields, rows = mortensen_fixture(tmp_path)
    for row in rows:
        row["Relevant"] = "bad"
    csv_file(tmp_path, m.review_files("appendicitis", name)[1], fields, rows)
    _, _, _, labels, audit = m.parse_review(tmp_path, "appendicitis", name, title, c.rater_ids(["private-worker"]))
    assert labels[0]["label_ta"] is None and audit["final_without_ta"] == 1
    assert audit["undetermined_labels"][m.review_files("appendicitis", name)[1]]["unparsed"] == 2


def test_mortensen_first_response_and_source_rater_order(tmp_path):
    for rid in m.REVIEWS:
        name, _, fields, rows = mortensen_fixture(tmp_path, rid, rid != "protonbeam")
        rows[0]["WorkerId"] = "z-worker"
        rows[1]["WorkerId"] = "z-worker"
        rows[1]["Question1"] = "No"
        rows[2]["WorkerId"] = "a-worker"
        csv_file(tmp_path, m.review_files(rid, name)[1], fields, rows)
    reviews, records, votes, labels, audit = m.parse(tmp_path)
    c.validate(records, votes, labels)
    assert len(reviews) == 4 and len(votes) == 4
    assert all(vote["rater_id"] == "r002" and vote["decision"] == "include" for vote in votes)
    assert all(a["duplicate_responses"] == 1 for a in audit.values())


def test_vallamchetla(tmp_path):
    fields = ["Title", "Abstract", "DOI", "PICOS Summary", "Gold_std dataset", *[r + "_reviewer" for r in v.RATERS]]
    base = dict(zip(fields, ["title", "", "", "secret summary", " Include ", "include", "?", "EXCLUDE", ""]))
    rows = [dict(base, **{"Gold_std dataset": val}) for val in (" Include ", "exclude", "bad", "")]
    csv_file(tmp_path, v.FILES[0], fields, rows)
    reviews, records, votes, labels, audit = v.parse(tmp_path)
    assert [x["condition"] for x in votes[:4]] == ["ai_summary", "unassisted", "ai_summary", "unassisted"]
    assert [x["flags"]["more_experienced"] for x in votes[:4]] == [False, False, True, True]
    assert [(x["decision"], x["undetermined_reason"]) for x in votes[:4]] == [
        ("include", None), (None, "unparsed"), ("exclude", None), (None, "no_answer")]
    assert [row["label_reference"] for row in labels] == [1, 0, None, None]
    assert all(row["label_ta"] is row["label_final"] is None for row in labels)
    assert "secret summary" not in json.dumps((reviews, records, votes, labels, audit))
    assert audit["duplicate_titles"] == 3 and audit["empty_dois"] == audit["empty_abstracts"] == 4
    assert audit["undetermined_labels"] == dict(unparsed=1, no_answer=1)
    assert [r["record_id"] for r in records] == ["0", "1", "2", "3"]


@pytest.mark.parametrize("cells,expected", [
    (("Irrelevant", "", "", "", ""), (0, 0, 1)),
    (("Relevant", "No", "", "", ""), (0, 0, 2)),
    (("Relevant", "Yes", "Irrelevant", "", ""), (0, 0, 3)),
    (("Relevant", "Yes", "Relevant", "Yes", "Included"), (1, 1, 4)),
    (("Relevant", "Yes", "Relevant", "Yes", "Excluded"), (1, 0, 5)),
    (("Relevant", "Yes", "Relevant", "", ""), (1, None, 6)),
    (("Relevant", "Yes", "", "", ""), (None, None, 7)),
    (("", "Yes", "Relevant", "Yes", "Included"), (None, None, 7)),
    (("Irrelevant", "unknown", "", "", ""), (None, None, 7)),
    (("Relevant", "Yes", "Relevant", "Yes", "unknown"), (None, None, 7)),
    (("Irrelevant", "Yes", "", "", ""), (None, None, 7)),
    (("Irrelevant", "", "Irrelevant", "", ""), (None, None, 7)),
    (("Irrelevant", "", "", "Yes", ""), (None, None, 7)),
    (("Irrelevant", "", "", "", "Included"), (None, None, 7)),
    (("Relevant", "No", "Relevant", "", ""), (None, None, 7)),
    (("Relevant", "No", "", "Yes", ""), (None, None, 7)),
    (("Relevant", "No", "", "", "Included"), (None, None, 7)),
    (("Relevant", "Yes", "Irrelevant", "Yes", ""), (None, None, 7)),
    (("Relevant", "Yes", "Irrelevant", "", "Included"), (None, None, 7)),
    (("Relevant", "", "Irrelevant", "", ""), (None, None, 7)),
    (("Irrelevant", "Yes", "Relevant", "Yes", "Included"), (None, None, 7)),
    (("Relevant", "", "Relevant", "Yes", "Included"), (None, None, 7)),
    (("Relevant", "", "Relevant", "Yes", "Excluded"), (None, None, 7)),
    (("Relevant", "", "Relevant", "", ""), (None, None, 7)),
    (("Relevant", "Yes", "Relevant", "", "Included"), (1, 1, 4)),
    (("Relevant", "Yes", "Relevant", "", "Excluded"), (1, 0, 5)),
    (("Relevant", "Yes", "Relevant", "Yes", ""), (1, None, 6))])
def test_haq_label_states(cells, expected):
    assert haq.stage_labels(dict(zip(haq.STAGES, cells))) == expected


def test_haq_votes_and_audit(tmp_path):
    fields = ["title", "doi", "title_vote_final", "exclusion_reason", *haq.RATERS, *haq.STAGES]
    row = dict.fromkeys(fields, "")
    row.update(title="title", title_vote_haq="y", title_vote_anand="n", title_vote_final="y", title_verdict="Irrelevant")
    csv_file(tmp_path, haq.FILES[0], fields, [row, dict(row, title_vote_haq="", title_verdict="")])
    reviews, records, votes, labels, audit = haq.parse(tmp_path)
    assert len(votes) == 4 and audit["disagreements"] == 1
    assert votes[2]["decision"] is None and votes[2]["undetermined_reason"] == "no_answer"
    assert all(vote["stage"] == "title" for vote in votes)
    assert all(record["abstract"] is None for record in records)
    assert labels[1]["label_ta"] is labels[1]["label_final"] is None
    assert audit["inconsistent_stage_rows"] == dict(count=1, examples=[1])
    assert audit["label_states"][1] == audit["label_states"][7] == 1
    assert audit["title_vote_final"] == {"y": 2}
    assert all(set(vote["raw"]) == {"title_vote"} for vote in votes)
    c.write_benchmark(tmp_path / "out", {}, reviews, records, votes, labels, audit, [])
    content = gzip.decompress((tmp_path / "out/votes.jsonl.gz").read_bytes()).decode()
    content = content.replace('"review_id":"haq2026"', '').replace('"review_id": "haq2026"', '')
    assert "haq" not in content.lower() and "anand" not in content.lower()


@pytest.mark.parametrize("exists", [False, True])
def test_build_rejects_missing_or_mismatching_raw(tmp_path, monkeypatch, capsys, exists):
    source = next(s for s in fetch.sources() if s["id"] == "haq2026")
    raw = tmp_path / "raw"
    if exists:
        path = raw / source["id"] / haq.FILES[0]
        path.parent.mkdir(parents=True)
        path.write_bytes(b"wrong")
    monkeypatch.setattr(sys, "argv", ["build", "--source", "haq2026", "--raw", str(raw), "--out", str(tmp_path / "out")])
    with pytest.raises(SystemExit) as exc:
        build.main()
    assert exc.value.code == 1
    assert not (tmp_path / "out").exists()
    assert haq.FILES[0] in capsys.readouterr().out


def test_build_continues_after_failure(tmp_path, monkeypatch):
    called = []

    def fake(source, raw, out):
        called.append(source["id"])
        if len(called) == 1:
            raise ValueError("missing file")

    monkeypatch.setattr(build, "build_source", fake)
    monkeypatch.setattr(sys, "argv", ["build", "--source", "all", "--raw", str(tmp_path), "--out", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        build.main()
    assert exc.value.code == 1 and called == [s["id"] for s in fetch.sources()]


def test_build_success_tracks_only_read_files(tmp_path):
    source = next(s for s in fetch.sources() if s["id"] == "haq2026")
    fields = ["title", "doi", "title_vote_final", "exclusion_reason", *haq.RATERS, *haq.STAGES]
    row = dict.fromkeys(fields, "")
    row.update(title="title", title_verdict="Irrelevant")
    path = csv_file(tmp_path / "raw" / source["id"], haq.FILES[0], fields, [row])
    source["files"] = [dict(path=haq.FILES[0], sha256=sha256(path))]
    build.build_source(source, tmp_path / "raw", tmp_path / "out")
    target = tmp_path / "out" / source["id"]
    manifest = json.loads((target / "benchmark.json").read_text())
    assert manifest["raw_files"] == source["files"]
    assert manifest["counts"] == dict(reviews=1, records=1, votes=2, labels=1)
    before = (target / "records.jsonl.gz").read_bytes()
    build.build_source(source, tmp_path / "raw", tmp_path / "out")
    assert (target / "records.jsonl.gz").read_bytes() == before

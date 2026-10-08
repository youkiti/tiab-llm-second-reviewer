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


def vembye_fixture(root, rows, ris=None, rid="example", encoding="utf-8"):
    from tiab_exp.humanvotes import vembye
    config = dict(review_id=rid, folder=rid, title="Example review", group="niph",
                  author_status="analysed", author_status_reason=None, report="report.html",
                  columns={"Include & keep": "include", "Exclude": "exclude", "Maybe": "uncertain", "Topic": "tag"},
                  ris={"in.ris": "include", "out.ris": "exclude", "other.ris": "other"})
    folder = root / rid
    folder.mkdir()
    header = "<tr>" + "".join(f"<th>{x}</th>" for x in
                             ["ItemId", "ShortTitle", "Title", "I/E/D/S flag", "Include &amp; keep ", "Exclude", "Maybe", "Topic"]) + "</tr>"
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in [key, "Short", "Title", flag, *cells]) + "</tr>"
                   for key, flag, cells in rows)
    (folder / "report.html").write_text("<table>" + header + '<tr><td colspan="8">FullPath:</td></tr>' + body + "</table>", encoding=encoding)
    if ris is None:
        ris = {"in.ris": [key for key, _, _ in rows]}
    for filename in config["ris"]:
        content = ris.get(filename, [])
        if isinstance(content, list):
            content = "".join(f"TY  - JOUR\nU1  - {key}\nT1  - First {key}\nER  - \n" for key in content)
        (folder / filename).write_text(content, encoding=encoding)
    return vembye, config


def vembye_span(name="Ann Example", attrs="", note=""):
    return f"<span {attrs}>{name}{note}</span>"


@pytest.mark.parametrize("roles,decision,reason", [
    ((0,), "include", None), ((1,), "exclude", None), ((0, 1), None, "conflicting"),
    ((2,), None, "uncertain"), ((3,), None, None),
    ((0, 2), "include", None), ((1, 2), "exclude", None), ((0, 1, 2), None, "conflicting")])
def test_vembye_vote_states(tmp_path, roles, decision, reason):
    cells = [vembye_span(attrs="class='complete'", note="<br />[info]: private note") if i in roles else "" for i in range(4)]
    module, config = vembye_fixture(tmp_path, [("a", "(E) Excluded", cells)])
    result = module.parse_review(tmp_path, config, c.rater_ids(["Ann Example"]))
    _, records, votes, labels, audit = result
    assert labels[0]["label_ta"] == 1 and labels[0]["raw"]["item_flag"] == "(E) Excluded"
    assert audit["non_data_rows"] == 1 and audit["n_report_rows"] == 1
    assert audit["cells_with_unparsed_text"] == 0
    if roles == (3,):
        assert votes == [] and audit["tag_only_entries"] == 1
        assert audit["raters_per_record"] == {0: 1}
    else:
        assert len(votes) == 1
        vote = votes[0]
        assert (vote["decision"], vote["undetermined_reason"]) == (decision, reason)
        assert vote["flags"] == dict(complete=True, has_note=True, also_uncertain=2 in roles and (0 in roles or 1 in roles))
        assert vote["raw"] == dict(columns=sorted(list(config["columns"])[i] for i in roles))
        assert vote["stage"] == "title_abstract" and vote["condition"] == "unassisted"
        assert vote["source_file"] == "example/report.html" and vote["rater_id"] == "r001"
        assert audit["decisions"][decision or reason] == 1
    assert "Ann Example" not in json.dumps(result) and "private note" not in json.dumps(result)
    c.validate(records, votes, labels)


def test_vembye_tag_flags_and_leftovers(tmp_path):
    cells = [vembye_span(), "unparsed text", "", vembye_span(attrs="class='complete'", note="[info]: private note")]
    module, config = vembye_fixture(tmp_path, [("a", "(S) Duplicate", cells)])
    _, _, votes, _, audit = module.parse_review(tmp_path, config, c.rater_ids(["Ann Example"]))
    assert votes[0]["flags"] == dict(complete=False, has_note=False, also_uncertain=False)
    assert votes[0]["raw"]["columns"] == ["Include & keep", "Topic"]
    assert audit["cells_with_unparsed_text"] == 1


@pytest.mark.parametrize("kind", ["unmapped", "missing"])
def test_vembye_columns_fail(tmp_path, kind):
    module, config = vembye_fixture(tmp_path, [])
    if kind == "unmapped":
        del config["columns"]["Topic"]
    else:
        config["columns"]["Absent"] = "include"
    with pytest.raises(ValueError, match=f"example: {kind} column " + ("Topic" if kind == "unmapped" else "Absent")):
        module.parse_review(tmp_path, config, {})


@pytest.mark.parametrize("filename", ["report.html", "in.ris"])
def test_vembye_missing_file(tmp_path, filename):
    module, config = vembye_fixture(tmp_path, [])
    (tmp_path / "example" / filename).unlink()
    with pytest.raises(ValueError, match="missing raw file"):
        module.parse_review(tmp_path, config, {})


def test_vembye_ris_labels_and_joins(tmp_path):
    rows = [(key, "(D) Deleted", [vembye_span(), "", "", ""]) for key in ("a", "b", "c", "d", "e", "orphan")]
    module, config = vembye_fixture(tmp_path, rows, {"in.ris": ["a", "c", "e", "a", "no-report"],
                                                   "out.ris": ["b", "c"], "other.ris": ["d", "e", "c"]})
    config["ris"]["in2.ris"] = "include"
    (tmp_path / "example/in2.ris").write_text("TY  - JOUR\nU1  - a\nT1  - Later\nER  -\n", encoding="utf-8")
    _, records, votes, labels, audit = module.parse_review(tmp_path, config, c.rater_ids(["Ann Example"]))
    assert {x["record_id"]: x["label_ta"] for x in labels} == dict(a=1, b=0, c=None, d=None, e=1, **{"no-report": 1})
    assert all(x["label_final"] is x["label_reference"] is None for x in labels)
    assert audit["conflicting_ris_roles"] == dict(count=1, examples=["c"])
    assert audit["other_role_records"] == {"other.ris": 1} and audit["other_role_overlap"] == 2
    assert audit["duplicate_ris_ids"] == 2
    assert audit["n_ris_records"] == dict(per_file={"in.ris": 5, "out.ris": 2, "other.ris": 3, "in2.ris": 1}, total=11)
    assert audit["report_rows_without_record"] == dict(count=1, item_flags={"(D) Deleted": 1}, examples=["orphan"])
    assert audit["records_without_report_row"] == 1
    assert {x["record_id"] for x in votes} == {"a", "b", "c", "d", "e"}
    assert records[0]["title"] == "First a" and records[0]["source_row"] == 0
    assert next(x for x in records if x["record_id"] == "b")["source_row"] == 5
    assert labels[0]["raw"]["ris_files"] == ["in.ris", "in2.ris"]
    assert next(x for x in labels if x["record_id"] == "no-report")["raw"]["item_flag"] is None
    assert audit["n_label_ta_pos"] == 3 and audit["n_label_ta_null"] == 2


def test_vembye_ris_continuations_and_encoding(tmp_path):
    ris = "TY  - JOUR\nT1  - No identifier\nER  -\nTY  - JOUR\nU1  - \nU1  - a\nU1  - ignored\nT1  - \nT1  - Café\n continued\nT1  - ignored\nAB  - First\n continuation\nAB  - Second\nDO  - \nDO  - 10/example\nDO  - ignored\nER  -\n"
    module, config = vembye_fixture(tmp_path, [("a", "(I) Included", [vembye_span("Zoë Example"), "", "", ""])], {"in.ris": ris}, encoding="cp1252")
    _, records, votes, _, audit = module.parse_review(tmp_path, config, c.rater_ids(["Zoë Example"]))
    assert records == [c.record("example", "a", 1, "Café continued", "First continuation Second", "10/example")]
    assert audit["ris_records_without_id"] == 1 and audit["n_ris_records"]["total"] == 2
    assert audit["encodings"]["example/in.ris"] == audit["encodings"]["example/report.html"] == "cp1252"
    assert votes[0]["rater_id"] == "r001"


def test_vembye_pairs_anonymity_and_review_metadata(tmp_path, monkeypatch):
    ann, bob, cal = [vembye_span(x + " Example") for x in ("Ann", "Bob", "Cal")]
    rows = [("a", "(I) Included", [ann, bob, "", ""]),
            ("b", "(I) Included", [ann + bob, "", "", ""]),
            ("c", "(I) Included", [ann + bob + cal, "", "", ""]),
            ("d", "(I) Included", ["", "", ann, ""]),
            ("e", "(I) Included", ["", "", "", ann]),
            ("f", "(I) Included", [ann + cal, "", "", ""])]
    module, first = vembye_fixture(tmp_path, rows)
    _, second = vembye_fixture(tmp_path, [("a", "(I) Included", [bob, "", "", ""])], rid="second")
    monkeypatch.setattr(module, "REVIEWS", [first, second])
    monkeypatch.setattr(module, "FINAL", {})
    monkeypatch.setattr(module, "CRITERIA", {})
    reviews, records, votes, labels, audit = module.parse(tmp_path)
    a = audit["example"]
    assert a["records_with_two_decisions"] == 3 and a["records_with_two_or_more_decisions"] == 4
    assert a["disagreements_among_two"] == 1 and a["decided_pairs"] == {"r001+r002": 2, "r001+r003": 1}
    assert a["raters_per_record"] == {0: 1, 1: 1, 2: 3, 3: 1} and a["n_raters"] == 3
    assert votes[-1]["rater_id"] == votes[1]["rater_id"] == "r002"
    c.write_benchmark(tmp_path / "out", {}, reviews, records, votes, labels, audit, [])
    for filename in ("votes.jsonl.gz", "labels.jsonl.gz", "reviews.jsonl", "benchmark.json"):
        data = (tmp_path / "out" / filename).read_bytes()
        content = (gzip.decompress(data) if filename.endswith(".gz") else data).decode()
        assert all(name + " Example" not in content for name in ("Ann", "Bob", "Cal"))
    saved = list(json_lines(tmp_path / "out/reviews.jsonl"))
    assert saved[0]["group"] == "niph" and saved[0]["author_status"] == "analysed"
    assert saved[0]["author_status_reason"] is None and saved[0]["criteria"] is None


def test_vembye_shipped_files_and_registry():
    from pathlib import Path
    from tiab_exp.humanvotes import vembye
    config = json.loads(Path(vembye.__file__).with_name("vembye_reviews.json").read_text(encoding="utf-8"))
    expected = tuple(f"{r['folder']}/{name}" for r in config["reviews"] for name in (r["report"], *r["ris"]))
    assert vembye.FILES == expected
    source = next(s for s in fetch.sources() if s["id"] == "vembye2025")
    assert set(expected) <= {f["path"] for f in source["files"]}
    assert build.PARSERS["vembye2025"] is vembye


@pytest.mark.parametrize("roles,expected", [
    (("include",), 1), (("exclude",), 0), (("include", "exclude"), None),
    (("other",), None), (("include", "other"), 1), (("exclude", "other"), 0),
    (("include", "exclude", "other"), None)])
def test_vembye_label_role_states(tmp_path, roles, expected):
    files = {"in.ris": "include", "out.ris": "exclude", "other.ris": "other"}
    module, config = vembye_fixture(tmp_path, [], {name: ["a"] for name, role in files.items() if role in roles})
    _, _, votes, labels, audit = module.parse_review(tmp_path, config, {})
    assert votes == [] and labels[0]["label_ta"] == expected
    assert audit["conflicting_ris_roles"]["count"] == int("include" in roles and "exclude" in roles)
    assert audit["other_role_overlap"] == int("other" in roles and len(roles) > 1)
    assert audit["other_role_records"] == ({"other.ris": 1} if roles == ("other",) else {})
    assert audit["n_label_ta_pos"] == expected
    assert labels[0]["label_final"] is labels[0]["label_reference"] is None


def test_vembye_decided_pair_limit_and_ties(tmp_path):
    names = [f"Person {i:02d} Example" for i in range(22)]
    rows = [(str(i), "(I) Included", [vembye_span(names[0]) + vembye_span(name), "", "", ""])
            for i, name in enumerate(names[1:])]
    rows.append(("repeat", "(I) Included", [vembye_span(names[0]) + vembye_span(names[-1]), "", "", ""]))
    module, config = vembye_fixture(tmp_path, rows)
    _, _, _, _, audit = module.parse_review(tmp_path, config, c.rater_ids(names))
    assert list(audit["decided_pairs"].items()) == [("r001+r022", 2)] + [(f"r001+r{i:03d}", 1) for i in range(2, 21)]
    assert audit["records_with_two_decisions"] == 22 and audit["disagreements_among_two"] == 0



def vembye_curated(reports):
    return dict(review_id="example", review_pdf=dict(file="review.pdf", sha256="abc"), reports=reports)


def test_vembye_curated_labels_criteria_and_audit(tmp_path, monkeypatch):
    module, first = vembye_fixture(tmp_path, [], {"in.ris": ["a", "d"], "out.ris": ["b"], "other.ris": ["c"]})
    _, second = vembye_fixture(tmp_path, [], {"in.ris": ["a"]}, rid="second")
    reports = [dict(report_id="z", status="human_link", records=["a", "c"]),
               dict(report_id="a", status="exact_unreviewed", records=["b", "c"])]
    reports += [dict(report_id=status, status=status, records=[]) for status in
                ("human_none", "no_candidate", "human_hold", "undecided_candidates")]
    fields = [dict(field="types_of_studies", heading="Studies", text="First\nsecond", segments=[]),
              dict(field="objectives", heading=None, text="Objective", human_note="not exported")]
    monkeypatch.setattr(module, "REVIEWS", [first, second])
    monkeypatch.setattr(module, "FINAL", {"example": vembye_curated(reports)})
    monkeypatch.setattr(module, "CRITERIA", {"example": dict(vembye_curated([]), fields=fields)})
    monkeypatch.setattr(module, "FINAL_DATA", {"curated": "final-date"})
    monkeypatch.setattr(module, "CRITERIA_DATA", {"curated": "criteria-date"})
    reviews, records, votes, labels, audit = module.parse(tmp_path)
    by_id = {row["record_id"]: row for row in labels if row["review_id"] == "example"}
    for key, ta, final, basis, report_ids in (("a", 1, 1, "human", ["z"]),
                                           ("b", 0, 1, "exact_unreviewed", ["a"]),
                                           ("c", None, 1, "both", ["a", "z"]),
                                           ("d", 1, 0, "not_linked", [])):
        row = by_id[key]
        assert (row["label_ta"], row["label_final"], row["label_reference"]) == (ta, final, None)
        assert row["raw"]["final_basis"] == basis and row["raw"]["final_reports"] == report_ids
    assert labels[-1]["label_final"] is None and labels[-1]["raw"]["final_basis"] is None
    assert labels[-1]["raw"]["final_reports"] == []
    assert audit["example"]["final_inclusion"] == dict(
        n_reports=6, reports_by_status={r["status"]: 1 for r in reports},
        n_reports_linked=2, n_reports_without_record=4, n_records_final_pos=3,
        records_by_basis=dict(human=1, exact_unreviewed=1, both=1),
        final_pos_by_label_ta={"1": 1, "0": 1, "null": 1},
        records_linked_by_several_reports=1, reports_linking_several_records=2)
    assert audit["example"]["criteria"] == dict(n_fields=2, fields=[f["field"] for f in fields], n_chars=21)
    assert audit["second"]["final_inclusion"] is audit["second"]["criteria"] is None
    c.write_benchmark(tmp_path / "out", {}, reviews, records, votes, labels, audit, [])
    saved, other = list(json_lines(tmp_path / "out/reviews.jsonl"))
    assert saved["criteria"] == [{k: f[k] for k in ("field", "heading", "text")} for f in fields]
    assert saved["criteria_source"] == dict(review_pdf="review.pdf", review_pdf_sha256="abc",
                                            curated="criteria-date", confirmed_by_human=True)
    assert saved["final_inclusion_source"] == dict(review_pdf="review.pdf", review_pdf_sha256="abc", curated="final-date")
    assert saved["n_included_reports"] == 6 and saved["n_label_final_pos"] == 3
    assert all(other[k] is None for k in ("criteria", "criteria_source", "final_inclusion_source", "n_included_reports"))


@pytest.mark.parametrize("status,records,message", [
    ("human_link", ["missing"], "example: report R: unknown record missing"),
    ("human_link", [], "invalid records"), ("exact_unreviewed", [], "invalid records"),
    ("human_none", ["a"], "invalid records"), ("no_candidate", ["a"], "invalid records"),
    ("human_hold", ["a"], "invalid records"), ("undecided_candidates", ["a"], "invalid records"),
    ("unknown", [], "unknown status unknown")])
def test_vembye_final_invalid_report(tmp_path, monkeypatch, status, records, message):
    module, config = vembye_fixture(tmp_path, [], {"in.ris": ["a"]})
    monkeypatch.setattr(module, "FINAL", {"example": vembye_curated([
        dict(report_id="R", status=status, records=records)])})
    with pytest.raises(ValueError, match=message):
        module.parse_review(tmp_path, config, {})


@pytest.mark.parametrize("data_name", ["FINAL", "CRITERIA"])
def test_vembye_unconfigured_curated_review(tmp_path, monkeypatch, data_name):
    module, config = vembye_fixture(tmp_path, [])
    monkeypatch.setattr(module, "REVIEWS", [config])
    monkeypatch.setattr(module, "FINAL", {})
    monkeypatch.setattr(module, "CRITERIA", {})
    monkeypatch.setattr(module, data_name, {"typo": {}})
    with pytest.raises(ValueError, match="typo: unconfigured review"):
        module.parse(tmp_path)


@pytest.mark.parametrize("data_name", ["FINAL", "CRITERIA"])
def test_vembye_independent_curations(tmp_path, monkeypatch, data_name):
    module, config = vembye_fixture(tmp_path, [], {"in.ris": ["a"]})
    monkeypatch.setattr(module, "REVIEWS", [config])
    monkeypatch.setattr(module, "FINAL", {})
    monkeypatch.setattr(module, "CRITERIA", {})
    monkeypatch.setattr(module, data_name, {"example": dict(vembye_curated([]), fields=[])})
    reviews, _, _, labels, audit = module.parse(tmp_path)
    assert (labels[0]["label_final"], reviews[0]["criteria"]) == ((0, None) if data_name == "FINAL" else (None, []))
    assert (audit["example"]["final_inclusion"] is not None) == (data_name == "FINAL")
    assert (audit["example"]["criteria"] is not None) == (data_name == "CRITERIA")


def test_vembye_shipped_curated_data():
    from pathlib import Path
    from tiab_exp.humanvotes import vembye
    root = Path(vembye.__file__).parent
    configured = {r["review_id"] for r in json.loads((root / "vembye_reviews.json").read_text(encoding="utf-8"))["reviews"]}
    linking = {"human_link", "exact_unreviewed"}
    non_linking = {"human_none", "no_candidate", "human_hold", "undecided_candidates"}
    allowed_fields = {"objectives", "types_of_studies", "types_of_participants", "types_of_interventions",
                      "types_of_comparisons", "types_of_outcomes", "settings_and_other", "exclusion_criteria", "eligibility_other"}
    for filename in ("vembye_final_inclusion.json", "vembye_criteria.json"):
        data = json.loads((root / filename).read_text(encoding="utf-8"))
        assert len(data["reviews"]) == 10
        for review in data["reviews"]:
            assert review["review_id"] in configured
            for report in review.get("reports", []):
                assert report["status"] in linking | non_linking
                assert bool(report["records"]) == (report["status"] in linking)
            for field in review.get("fields", []):
                assert field["field"] in allowed_fields and field["text"].strip()

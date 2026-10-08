import sys

import pytest

from tiab_exp import dataset, export
from tiab_exp.adapters import humanvotes


@pytest.fixture
def bench(tmp_path):
    reviews = [dict(review_id="A", title="Review", group="Campbell", n_records=3,
                    criteria=[dict(field="types_of_studies", heading="Design", text="  Trials\n  only  "),
                              dict(field="objectives", heading=None, text=" Aim\n\nDetails ")],
                    criteria_source={"pdf": "criteria.pdf"}, final_inclusion_source={"pdf": "final.pdf"},
                    n_included_reports=2),
               dict(review_id="B", criteria=None, n_records=1)]
    records = [dict(review_id="A", record_id=key, title=None, abstract=None) for key in ("9", "2", "5")]
    records.append(dict(review_id="B", record_id="9", title="Skip", abstract="Skip"))
    labels = [dict(review_id="A", record_id=key, label_ta=ta, label_final=final)
              for key, ta, final in (("9", None, 1), ("2", 0, 1), ("5", 1, 0))]
    labels.append(dict(review_id="B", record_id="9", label_ta=None, label_final=None))
    return tmp_path / "bench", reviews, records, labels


def save(bench):
    path, reviews, records, labels = bench
    path.mkdir(exist_ok=True)
    (path / "reviews.jsonl").write_text("".join(dataset.encode(r) + "\n" for r in reviews), encoding="utf-8")
    for filename, rows in (("records.jsonl.gz", records), ("labels.jsonl.gz", labels)):
        (path / filename).write_bytes(dataset.gzip_lines(rows))
    dataset.json_write(path / "benchmark.json", {"audit": {}})
    (path / "votes.jsonl.gz").write_bytes(b"not read")
    return path


def test_conversion(bench, tmp_path):
    path = save(bench)
    out = tmp_path / "out"
    humanvotes.convert(path, out)
    data = dataset.load(out)
    assert list(data.reviews) == ["A"]
    assert data.manifest["name"] == "humanvotes-vembye10"
    assert data.manifest["adapter"] == "humanvotes"
    assert data.manifest["label_ta_nullable"] is True
    assert data.manifest["counts"] == dict(reviews=1, records=3, r_ta=1, r_final=2, no_title=3, no_abstract=3)
    rows = data.records["A"]
    assert [r["id"] for r in rows] == ["A:9", "A:2", "A:5"]
    assert [(r["label_ta"], r["label"]) for r in rows] == [(None, 1), (0, 1), (1, 0)]
    assert all(r["title"] == r["abstract"] == "" for r in rows)
    assert all(r["has_title"] is False and r["has_abstract"] is False for r in rows)
    review = data.reviews["A"]
    assert review["r_ta"] == 1 and review["r_final"] == 2
    assert review["criteria"] == {"long": "### Types of studies\nDesign\nTrials\n  only\n\n### Objectives\nAim\n\nDetails"}
    assert review["criteria_parts_missing"] == {"long": []}
    assert review["meta"] == dict(title="Review", group="Campbell", criteria_source={"pdf": "criteria.pdf"},
                                  final_inclusion_source={"pdf": "final.pdf"}, n_included_reports=2,
                                  criteria_fields=["types_of_studies", "objectives"])
    assert data.manifest["source"] == dataset.source_info([path / name for name in
        ("reviews.jsonl", "records.jsonl.gz", "labels.jsonl.gz", "benchmark.json")])
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    assert set(before) == {"dataset.json", "reviews.jsonl", "records.jsonl.gz"}
    humanvotes.convert(path, out)
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}


@pytest.mark.parametrize("criteria", [None, [], "not a list"])
def test_no_selected_reviews(bench, tmp_path, criteria):
    bench[1][0]["criteria"] = criteria
    with pytest.raises(ValueError, match="no reviews with criteria"):
        humanvotes.convert(save(bench), tmp_path / "out")


@pytest.mark.parametrize("problem, message", [
    ("missing", "missing label row"), ("duplicate_label", "duplicate label row"),
    ("duplicate_record", "duplicate record id"), ("orphan", "label row without record")])
def test_bad_joins(bench, tmp_path, problem, message):
    _, _, records, labels = bench
    if problem == "missing":
        labels.pop(0)
    elif problem == "duplicate_label":
        labels.append(dict(labels[0]))
    elif problem == "duplicate_record":
        records.append(dict(records[0]))
    else:
        records.pop(0)
    with pytest.raises(ValueError, match=f"review A, record 9: {message}"):
        humanvotes.convert(save(bench), tmp_path / "out")


@pytest.mark.parametrize("field, value", [
    (field, value) for field in ("label_final", "label_ta")
    for value in (True, False, 0.0, 1.0, "0", "1", -1, 2)
] + [("label_final", None)])
def test_bad_labels(bench, tmp_path, field, value):
    bench[3][0][field] = value
    with pytest.raises(ValueError, match=f"review A, record 9: invalid {field}"):
        humanvotes.convert(save(bench), tmp_path / "out")


@pytest.mark.parametrize("problem", ["blank", "extra", "missing"])
def test_bad_criteria(bench, tmp_path, problem):
    item = bench[1][0]["criteria"][0]
    if problem == "blank":
        item["text"] = " \n\t "
    elif problem == "extra":
        item["extra"] = "unexpected"
    else:
        del item["heading"]
    with pytest.raises(ValueError, match="review A: invalid criteria"):
        humanvotes.convert(save(bench), tmp_path / "out")


def test_blank_heading(bench, tmp_path):
    bench[1][0]["criteria"][0]["heading"] = " \t "
    data = humanvotes.convert(save(bench), tmp_path / "out")
    assert data.reviews["A"]["criteria"]["long"].startswith("### Types of studies\nTrials\n  only\n\n")


def test_record_count(bench, tmp_path):
    bench[1][0]["n_records"] = 4
    with pytest.raises(ValueError, match="review A: n_records mismatch"):
        humanvotes.convert(save(bench), tmp_path / "out")


def test_empty_conversion(bench, tmp_path):
    bench[1][0]["n_records"] = 0
    bench[2].clear()
    bench[3].clear()
    with pytest.raises(ValueError, match="zero records"):
        humanvotes.convert(save(bench), tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_main(bench, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["humanvotes", "--bench", str(save(bench)),
                                     "--out", str(tmp_path / "out"), "--name", "custom"])
    humanvotes.main()
    lines = capsys.readouterr().out.splitlines()
    data = dataset.load(tmp_path / "out")
    assert data.manifest["name"] == "custom"
    assert lines == [f"{k}: {v}" for k, v in data.manifest["counts"].items()] + [
        "label_ta_null: 1", "label_final_positive_without_ta: 2"]


def test_export_nullable_label(tmp_path):
    rows = [dataset.record("A", "1", "Title", "Abstract", None, 1)]
    reviews = [dict(review="A", **dataset.counts(rows), criteria={"long": "Criteria"},
                    criteria_parts_missing={"long": []}, meta={})]
    data = dataset.write(tmp_path / "data", "tiny", "test", {}, reviews, rows, label_ta_nullable=True)
    folder = tmp_path / "run"
    folder.mkdir()
    dataset.json_write(folder / "manifest.json", dict(identity=dict(
        dataset_name="tiny", dataset_files=data.manifest["files"], model_id="fake",
        provider="fake", criteria="long", prompt_version="test")))
    dataset.json_write(folder / "ledger.jsonl", dict(key="A:1", review="A", status="ok", p=.7,
                                                    error_retries=0, unreadable_retries=0))
    out = tmp_path / "scores.jsonl.gz"
    assert export.export(folder, data.path, out)["counts"] == {"ok": 1}
    assert list(dataset.json_lines(out)) == [dict(id="A:1", review="A", label=1, label_ta=None,
                                                p=.7, has_abstract=True, status="ok")]

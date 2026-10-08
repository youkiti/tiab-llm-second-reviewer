import csv
import json

import numpy as np
import pytest

from tiab_exp import dataset, subset
from tiab_exp.adapters import chan_manual, searchbench


def make_data(path, n=3, reviews=("A", "B")):
    records = [dataset.record(rid, i, "title", "abstract", int(i == 0), int(i == 0))
               for rid in reviews for i in range(n)]
    review_rows = [dict(review=rid, **dataset.counts([r for r in records if r["review"] == rid]),
                        criteria={"short": "short " + rid, "long": "long " + rid},
                        criteria_parts_missing={"short": [], "long": []}, meta={}) for rid in reviews]
    return dataset.write(path, "tiny", "test", {}, review_rows, records)


def dump(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


@pytest.fixture
def bench(tmp_path):
    root, chan, csv_path = tmp_path / "bench", tmp_path / "chan", tmp_path / "reviews.csv"
    entries = []
    for rid, pmcid, tier in (("A", "PMC1", "cc-by"), ("B", "PMC2", "cc-by-nc")):
        base = root / "data" / "processed" / tier
        dump(base / "search_screen_benchmark" / "labels" / (pmcid + ".jsonl"), [
            {"pmid": "1", "label": "included"}, {"pmid": "2", "label": "fulltext_excluded"},
            {"pmid": "3", "label": "abstract_excluded"}])
        path = base / "search_screen_benchmark" / "ris" / (pmcid + ".ris")
        path.parent.mkdir(parents=True)
        path.write_text("TY  - JOUR\nID  - 1\nTI  - Title\ncontinued\nER  - \nTY  - JOUR\nID  - 2\nAB  - Text\nER  - \n", encoding="utf-8")
        dump(base / "gold" / "task1_protocol.jsonl", [{"cochrane_id": rid, "pmcid": pmcid,
            "objectives": " Objective ", "eligibility": {"types_of_studies": "Trials", "types_of_participants": "People",
            "types_of_interventions": "  ", "types_of_outcomes": "Do not use"}}])
        entries.append(dict(cochrane_id=rid, pmcid=pmcid, tier=tier, pub_year="2020", search_cutoff="2019",
                            n_records=3, r_final=1, r_ta=2, sensitivity_evaluable=1))
    for name in ("dev", "val", "random_test", "heart_test", "hiv_test", "manual_search"):
        dump(chan / (name + ".jsonl"), [{"cochrane_id": rid, "selection_criteria": " Short "} for rid in ("A", "B")])
    with open(csv_path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(entries[0]))
        writer.writeheader()
        writer.writerows(entries)
    return root, csv_path, chan, tmp_path / "out"


def test_searchbench(bench):
    data = searchbench.convert(*bench)
    rows = data.records["A"]
    assert [(r["label_ta"], r["label"]) for r in rows] == [(1, 1), (1, 0), (0, 0)]
    assert rows[0]["title"] == "Title continued" and not rows[0]["has_abstract"]
    assert not rows[1]["has_title"] and rows[1]["has_abstract"]
    assert not rows[2]["has_title"] and not rows[2]["has_abstract"]
    assert data.reviews["A"]["criteria"]["long"] == "Objectives: Objective\n\nTypes of studies: Trials\n\nTypes of participants: People"
    assert data.reviews["A"]["criteria_parts_missing"]["long"] == ["Types of interventions"]
    before = {p.name: p.read_bytes() for p in bench[3].iterdir()}
    searchbench.convert(*bench)
    assert before == {p.name: p.read_bytes() for p in bench[3].iterdir()}


@pytest.mark.parametrize("failure", ["extra", "duplicate", "counts", "criteria", "unknown"])
def test_searchbench_rejects(bench, failure):
    root, csv_path, chan, out = bench
    base = root / "data/processed/cc-by/search_screen_benchmark"
    if failure in ("extra", "duplicate"):
        with open(base / "ris/PMC1.ris", "a", encoding="utf-8") as handle:
            handle.write(f"ID  - {'9' if failure == 'extra' else '1'}\nER  - \n")
    elif failure == "counts":
        csv_path.write_text(csv_path.read_text().replace(",3,1,2,1", ",4,1,2,1"), encoding="utf-8")
    elif failure == "criteria":
        dump(chan / "val.jsonl", [{"cochrane_id": "A", "selection_criteria": "different"}])
    else:
        dump(base / "labels/PMC1.jsonl", [{"pmid": "1", "label": "other"}])
    with pytest.raises(ValueError):
        searchbench.convert(*bench)


def test_chan(tmp_path):
    path = tmp_path / "manual.jsonl"
    rows = [dict(cochrane_id=rid, title="T", abstract="", label="included", selection_criteria="C") for rid in ("B", "A", "B")]
    dump(path, rows)
    data = chan_manual.convert(path, tmp_path / "out")
    assert list(data.reviews) == ["A", "B"]
    assert [r["id"] for r in data.records["B"]] == ["B:0", "B:1"]
    rows[-1]["selection_criteria"] = "different"
    dump(path, rows)
    with pytest.raises(ValueError, match="B"):
        chan_manual.convert(path, tmp_path / "bad")


@pytest.mark.parametrize("failure", ["labels", "duplicate", "hash", "count", "flag"])
def test_dataset_validation(tmp_path, failure):
    data = make_data(tmp_path / "data")
    path = data.path / "records.jsonl.gz"
    rows = list(dataset.json_lines(path))
    if failure == "labels":
        rows[0]["label_ta"] = 0
    elif failure == "duplicate":
        rows[1]["id"] = rows[0]["id"]
    elif failure == "count":
        rows.pop()
    elif failure == "flag":
        rows[0]["has_title"] = False
    else:
        rows[0]["title"] = "changed"
    path.write_bytes(dataset.gzip_lines(rows))
    if failure != "hash":
        data.manifest["files"][path.name] = dataset.sha256(path)
        dataset.json_write(data.path / "dataset.json", data.manifest)
    with pytest.raises(ValueError, match="line"):
        dataset.load(data.path)


def test_subset(tmp_path):
    data = make_data(tmp_path / "data", reviews=("A", "B", "C"))
    seed = np.random.SeedSequence(20260719)
    one = subset.freeze(data, "sample", 2, 1, 20260719, np.random.default_rng(seed))
    class NoDraw:
        def choice(self, *args, **kwargs):
            pytest.fail("redraw")
    assert subset.freeze(data, "sample", 2, 1, 20260719, NoDraw()) == one
    with pytest.raises(ValueError):
        subset.freeze(data, "sample", 1, 1, 20260719, NoDraw())
    other = make_data(tmp_path / "other", reviews=("A", "B", "C"))
    assert subset.freeze(other, "sample", 2, 1, 20260719, np.random.default_rng(seed))["reviews"] == one["reviews"]
    empty = make_data(tmp_path / "empty", n=0, reviews=("Z",))
    assert subset.freeze(empty, "none", 0, 1, 20260719, np.random.default_rng(seed))["eligible"] == 0



@pytest.mark.parametrize("fields", [{}, {"title": None}, {"abstract": None}, {"title": None, "abstract": None}])
def test_chan_missing_text(tmp_path, fields):
    path = tmp_path / "manual.jsonl"
    dump(path, [dict(cochrane_id="A", label="included", selection_criteria="C", **fields)])
    row = chan_manual.convert(path, tmp_path / "out").records["A"][0]
    assert row["title"] == row["abstract"] == ""
    assert row["has_title"] is False and row["has_abstract"] is False


@pytest.mark.parametrize("label_ta, label", [(None, 0), (0, 1)])
@pytest.mark.parametrize("flag", [None, False])
def test_strict_labels(tmp_path, label_ta, label, flag):
    data = make_data(tmp_path / "data", n=1, reviews=("A",))
    assert "label_ta_nullable" not in data.manifest
    rows = [dataset.record("A", 0, "title", "abstract", label_ta, label)]
    reviews = [dict(data.reviews["A"], **dataset.counts(rows))]
    options = {} if flag is None else {"label_ta_nullable": flag}
    with pytest.raises(ValueError, match="invalid record"):
        dataset.write(tmp_path / "bad", "tiny", "test", {}, reviews, rows, **options)
    if flag is False:
        data.manifest["label_ta_nullable"] = False
    with pytest.raises(ValueError, match="invalid record"):
        dataset.validate(data.manifest, reviews, rows)


@pytest.mark.parametrize("nullable", [False, True])
def test_nullable_flag_output_difference(tmp_path, nullable):
    data = make_data(tmp_path / "data", n=1, reviews=("A",))
    reviews, records = list(data.reviews.values()), data.records["A"]
    dataset.write(tmp_path / "out", "tiny", "test", {}, reviews, records, label_ta_nullable=nullable)
    with pytest.raises(ValueError, match="non-empty output differs"):
        dataset.write(tmp_path / "out", "tiny", "test", {}, reviews, records, label_ta_nullable=not nullable)


@pytest.mark.parametrize("field, value", [("label", None), ("label", True), ("label_ta", True),
                                         ("label_ta", 1.0), ("label_ta", 2)])
def test_nullable_still_validates_labels(tmp_path, field, value):
    data = make_data(tmp_path / "data", n=1, reviews=("A",))
    rows = data.records["A"]
    rows[0][field] = value
    with pytest.raises(ValueError, match="invalid record"):
        dataset.validate(dict(data.manifest, label_ta_nullable=True), list(data.reviews.values()), rows)

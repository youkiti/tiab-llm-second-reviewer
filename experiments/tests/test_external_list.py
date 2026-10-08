import csv
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from tiab_exp import prompt, run, probe
from tiab_exp.adapters import searchbench
from test_dataset import bench, dump

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from make_external_list import COLUMNS, external_rows, main


def test_missing_short_explicit_and_long_unchanged(bench):
    original = searchbench.convert(*bench)
    for path in bench[2].glob("*.jsonl"):
        dump(path, [dict(cochrane_id="B", selection_criteria=" Short ")])
    bench[1].write_text(bench[1].read_text(encoding="utf-8").replace("2020", ""), encoding="utf-8")
    with pytest.raises(ValueError, match="missing criteria source"):
        searchbench.convert(*bench)
    data = searchbench.convert(*bench[:3], bench[3].parent / "external", allow_missing_short=True)
    assert data.reviews["A"]["criteria"]["short"] == ""
    assert data.reviews["A"]["criteria_parts_missing"]["short"] == ["selection_criteria"]
    assert data.reviews["A"]["meta"]["pub_year"] == ""
    assert data.reviews["A"]["criteria"]["long"] == original.reviews["A"]["criteria"]["long"]
    with pytest.raises(ValueError, match="A: empty short"):
        prompt.require_criteria(data, ["A"], ["short", "long"])
    prompt.require_criteria(data, ["A"], ["long"])
    prompt.require_criteria(data, ["B"], ["short"])


@pytest.mark.parametrize("entry", ["run", "probe"])
def test_request_fails_before_sending(bench, entry):
    data = searchbench.convert(*bench)
    data.reviews["A"]["criteria"]["short"] = ""
    args = SimpleNamespace(criteria="short", subset="all", max_cost=1, concurrency=1,
                           consecutive_failures=1, max_error_retries=1, limit_reviews=None,
                           provider=None, quantization=None)
    config = dict(backend="test", concurrency=1)
    with pytest.raises(ValueError, match="empty short"):
        if entry == "run":
            run._run(args, data, config, "", None, None, None, None)
        else:
            probe._probe(args, data, config, "", None, None, None, None)


@pytest.fixture
def lists(tmp_path):
    root = tmp_path / "bench"
    paths = []
    for tier, ids in (("cc-by", ("Z", "A")), ("cc-by-nc", ("B",))):
        path = root / "data" / "processed" / tier / "search_screen_benchmark" / "reviews.jsonl"
        dump(path, [dict(cochrane_id=rid, pmcid="PMC" + rid, counts=dict(included=int(rid != "B"),
                         fulltext_excluded=2, abstract_excluded=3), n_records=5 + int(rid != "B"),
                         cutoff_date="2026-01-01") for rid in ids])
        paths.append(path)
    exclude = tmp_path / "exclude.csv"
    exclude.write_text("cochrane_id\nA\n", encoding="utf-8")
    return root, exclude, paths


def test_external_list(lists, tmp_path, capsys):
    root, exclude, _ = lists
    rows = external_rows(root, exclude)
    assert [r["cochrane_id"] for r in rows] == ["B", "Z"]
    assert rows[0]["r_ta"] == 2 and rows[0]["sensitivity_evaluable"] == 0
    assert rows[1]["r_final"] == 1 and rows[1]["sensitivity_evaluable"] == 1
    assert all(r["pub_year"] == "" for r in rows)
    out = tmp_path / "out.csv"
    main(["--bench-root", str(root), "--exclude", str(exclude), "--out", str(out)])
    with out.open(encoding="utf-8", newline="") as handle:
        assert tuple(csv.DictReader(handle).fieldnames) == COLUMNS
    assert capsys.readouterr().out == "reviews: 2\ndropped without cochrane_id: none\nn_records: 11\nr_final: 1\nr_ta: 5\n"


@pytest.mark.parametrize("error", ["duplicate", "counts"])
def test_bad_list(lists, error):
    root, exclude, paths = lists
    row = json.loads(paths[0].read_text(encoding="utf-8").splitlines()[0])
    if error == "counts":
        row["cochrane_id"] = "new"
        row["n_records"] += 1
    dump(paths[1], [row])
    with pytest.raises(ValueError, match="duplicate" if error == "duplicate" else "n_records differs"):
        external_rows(root, exclude)


def test_review_without_id_must_be_dropped_by_name(lists):
    root, exclude, paths = lists
    row = json.loads(paths[0].read_text(encoding="utf-8").splitlines()[0])
    dump(paths[1], [dict(row, cochrane_id=None, pmcid="PMCX")])
    with pytest.raises(ValueError, match="without cochrane_id: PMCX"):
        external_rows(root, exclude)
    assert [r["cochrane_id"] for r in external_rows(root, exclude, ["PMCX"])] == ["Z"]
    with pytest.raises(ValueError, match="drop-pmcid"):
        external_rows(root, exclude, ["PMCX", "PMCZ"])

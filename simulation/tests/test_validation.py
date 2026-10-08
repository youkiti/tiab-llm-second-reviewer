"""Hand-built external validation tables."""

import gzip
import json

import pytest

from tiab_sim import validation as v


def scores(path, rows):
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


@pytest.mark.parametrize("failures,expected,passed", [(0, .9528, True), (2, .9019, True), (3, .8797, False)])
def test_clopper_pearson(failures, expected, passed):
    rows = [v.review_row("p", str(i), 1, 1, int(i >= failures), .5) for i in range(62)]
    result = v.judgement(rows, "p", "all")
    assert result["lower95"] == pytest.approx(expected, abs=.00005)
    assert result["pass"] is passed


def test_nonevaluable_effort():
    rows = [v.review_row("p", "a", 2, 1, 1, 0), v.review_row("p", "b", 2, 0, 0, 1)]
    result = v.judgement(rows, "p", "all")
    assert result["evaluable"] == 1 and result["reviews"] == 2
    assert (result["effort_q1"], result["effort_median"], result["effort_q3"]) == (.25, .5, .75)
    assert rows[1]["fail"] is rows[1]["sens_final"] is None
    assert v.judgement([], "p", "all")["lower95"] is None
    assert v.judgement(rows, "p", "r_final<20")["pass"] is None


@pytest.fixture
def inputs(tmp_path):
    records = [dict(id=f"{rid}{i}", review=rid, label=int(rid == "a"), p=p, has_abstract=True)
               for rid in ("a", "b") for i, p in enumerate((.3, None, .1))]
    a, b = tmp_path / "a.gz", tmp_path / "b.gz"
    scores(a, records)
    scores(b, [dict(r, p=.1) for r in reversed(records)])
    args = ["table", "--scores-a", str(a), "--scores-b", str(b), "--out", str(tmp_path / "out")]
    for mode, arms in v.RUN_PROCEDURES.items():
        path = tmp_path / mode
        path.mkdir()
        rows = [dict(config="protocol_v115", arm=arm, scenario_id="replay_" + rid,
                     rep=0, n=3, r_final=3 if rid == "a" else 0, tp_final=2 if rid == "a" else 0,
                     workload_fraction=.5, advanced=2) for arm in arms for rid in ("a", "b")]
        v._write(path / "runs.csv", rows)
        args.extend(["--runs-" + mode, str(path)])
    path = tmp_path / "readdepth.csv"
    v._write(path, [dict(rule="round" + str(i), review=rid, n=3, r_final=3 if rid == "a" else 0,
                         tp_final=2 if rid == "a" else 0, workload=.25)
                    for i in (1, 2, 3) for rid in ("a", "b")])
    args.extend(["--readdepth", str(path)])
    return args, records


def test_table_threshold_missing_alignment(inputs, tmp_path):
    args, _ = inputs
    v.main(args + ["--markdown"])
    rows = v._csv(tmp_path / "out" / "reviews.csv")
    assert len(rows) == 26
    row = next(r for r in rows if r["procedure"] == "s4_either" and r["review"] == "a")
    assert row["tp_final"] == "2" and float(row["advanced_share"]) == pytest.approx(2 / 3)
    manifest = json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["missing_score_records"] == {"a": 2, "b": 0}
    assert len(manifest["input_sha256"]) == 5
    assert len(v._csv(tmp_path / "out" / "judgement.csv")) == 39


@pytest.mark.parametrize("mismatch", ["review", "id", "label"])
def test_score_mismatch(inputs, tmp_path, mismatch):
    args, records = inputs
    records[0][mismatch] = 0 if mismatch == "label" else "different"
    scores(tmp_path / "b.gz", records)
    with pytest.raises(ValueError, match="differ"):
        v.main(args)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("source", ["independent/runs.csv", "readdepth.csv"])
@pytest.mark.parametrize("error", ["duplicate", "missing"])
def test_duplicate_missing(inputs, tmp_path, source, error):
    args, _ = inputs
    path = tmp_path / source
    rows = v._csv(path)
    rows = rows + [rows[0]] if error == "duplicate" else rows[1:]
    v._write(path, rows)
    with pytest.raises(ValueError, match=error):
        v.main(args)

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
    result = v.judgement(rows, "s4_either", "all")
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
    records = [dict(id=f"{rid}{i}", review=rid, label=int(rid == "a"),
                    label_ta=int(rid == "a" or i == 0), p=p, has_abstract=True)
               for rid in ("a", "b") for i, p in enumerate((.3, None, .1))]
    a, b = tmp_path / "a.gz", tmp_path / "b.gz"
    scores(a, records)
    scores(b, [dict(r, p=.1) for r in reversed(records)])
    args = ["table", "--scores-a", str(a), "--scores-b", str(b), "--out", str(tmp_path / "out")]
    path = tmp_path / "reviews.csv"
    v._write(path, [dict(cochrane_id=rid, n_records=3, r_final=3 if rid == "a" else 0,
                         r_ta=3 if rid == "a" else 1) for rid in ("a", "b")])
    args.extend(["--review-list", str(path)])
    for mode, arms in v.RUN_PROCEDURES.items():
        path = tmp_path / mode
        path.mkdir()
        rows = [dict(config="protocol_v115", arm=arm, scenario_id="replay_" + rid,
                     rep=0, n=3, r_final=3 if rid == "a" else 0, tp_final=2 if rid == "a" else 0,
                     workload_fraction=.5, advanced=2, master_seed=v.MASTER_SEED,
                     retest="spend", hybrid_cut=19) for arm in arms for rid in ("a", "b")]
        v._write(path / "runs.csv", rows)
        v._json(path / "manifest.json", dict(source="replay", scores_sha256=v._hash(a),
                threshold=.3, master_seed=v.MASTER_SEED, rep=0, label_ta=True,
                data=dict(missing="as_is", h_se=.87, h_se_ta=.87, h_sp=.8,
                          rho_hl=0 if mode == "independent" else .5,
                          rho_hh=0 if mode == "independent" else .25)))
        args.extend(["--runs-" + mode, str(path)])
    path = tmp_path / "readdepth.csv"
    v._write(path, [dict(rule="round" + str(i), review=rid, n=3, r_final=3 if rid == "a" else 0,
                         tp_final=2 if rid == "a" else 0, workload=.25)
                    for i in (1, 2, 3) for rid in ("a", "b")])
    args.extend(["--readdepth", str(path)])
    return args, records


def test_table_threshold_missing_alignment(inputs, tmp_path, capsys):
    args, _ = inputs
    v.main(args + ["--markdown"])
    rows = v._csv(tmp_path / "out" / "reviews.csv")
    assert len(rows) == 24
    row = next(r for r in rows if r["procedure"] == "s4_either" and r["review"] == "a")
    assert row["tp_final"] == "2" and float(row["advanced_share"]) == pytest.approx(2 / 3)
    manifest = json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["missing_score_records"] == {"a": 2, "b": 0}
    assert len(manifest["input_sha256"]) == 6
    assert manifest["input_sha256"]["review_list"] == v._hash(tmp_path / "reviews.csv")
    assert manifest["master_seed"] == v.MASTER_SEED
    for mode in v.RUN_PROCEDURES:
        assert manifest["run_manifests"][mode] == json.loads(
            (tmp_path / mode / "manifest.json").read_text(encoding="utf-8"))
    summary = v._csv(tmp_path / "out" / "judgement.csv")
    assert len(summary) == 36
    primary = [r for r in summary if r["stratum"] == "all" and r["procedure"].startswith(v.PRIMARY_PREFIXES)]
    assert len(primary) == 8 and all(r["pass"] in ("True", "False") for r in primary)
    assert all(r["pass"] == "" for r in summary if r not in primary)
    assert all(r["reviews_with_fn"] == "1" for r in primary)
    for procedure in ("s2a_hybrid", "s2b_adaptive"):
        assert all(float(r["advanced_share"]) == pytest.approx(2 / 3)
                   for r in rows if r["procedure"] == procedure)
    assert all(r["advanced_share"] == "" for r in rows if r["procedure"].startswith("s3_"))
    printed = capsys.readouterr().out
    assert max(printed.index(r["procedure"]) for r in primary) < printed.index("ref_")


@pytest.mark.parametrize("mismatch", ["review", "id", "label", "label_ta"])
def test_score_mismatch(inputs, tmp_path, mismatch):
    args, records = inputs
    index = 3 if mismatch == "label_ta" else 0
    records[index][mismatch] = 0 if mismatch in ("label", "label_ta") else "different"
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
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("error", ["missing", "extra", "duplicate", "n_records", "r_final", "r_ta"])
def test_review_list_mismatch(inputs, tmp_path, error):
    args, _ = inputs
    path = tmp_path / "reviews.csv"
    rows = v._csv(path)
    if error == "missing":
        rows.pop()
    elif error == "extra":
        rows.append(dict(rows[0], cochrane_id="extra"))
    elif error == "duplicate":
        rows.append(rows[0])
    else:
        rows[0][error] = 2
    v._write(path, rows)
    with pytest.raises(ValueError, match="review list"):
        v.main(args)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("side", ["a", "b"])
def test_missing_label_ta(inputs, tmp_path, side):
    args, records = inputs
    scores(tmp_path / f"{side}.gz", [{k: val for k, val in r.items() if k != "label_ta"} for r in records])
    with pytest.raises(ValueError, match="label_ta"):
        v.main(args)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mode", ["independent", "dependent"])
@pytest.mark.parametrize("field,value", [
    ("manifest", None), ("source", "synthetic"), ("scores_sha256", "wrong"),
    ("threshold", .4), ("master_seed", 123), ("label_ta", False), ("rep", 1),
    ("data.missing", "forced"), ("data.h_se", .9), ("data.h_se_ta", .9),
    ("data.h_sp", .9), ("data.rho_hl", .1), ("data.rho_hh", .1),
])
def test_invalid_manifest(inputs, tmp_path, mode, field, value):
    args, _ = inputs
    path = tmp_path / mode / "manifest.json"
    if field == "manifest":
        path.unlink()
    else:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        target, key = (manifest["data"], field[5:]) if field.startswith("data.") else (manifest, field)
        target[key] = value
        v._json(path, manifest)
    with pytest.raises(ValueError, match=field):
        v.main(args)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("arm,field,value", [
    (arm, "master_seed", 1) for arm in ("human_llm_union", "dual_human", "hybrid_fixed", "adaptive_stratified")
] + [(arm, field, value) for arm in ("hybrid_fixed", "adaptive_stratified")
     for field, value in (("retest", "redraw"), ("hybrid_cut", 50))])
@pytest.mark.parametrize("missing", [False, True])
def test_run_settings(inputs, tmp_path, arm, field, value, missing):
    args, _ = inputs
    path = tmp_path / "independent" / "runs.csv"
    rows = v._csv(path)
    if missing:
        for row in rows:
            del row[field]
    else:
        next(r for r in rows if r["arm"] == arm)[field] = value
    v._write(path, rows)
    with pytest.raises(ValueError, match=field):
        v.main(args)
    assert not (tmp_path / "out").exists()


def test_single_human_ignored(inputs, tmp_path):
    args, _ = inputs
    path = tmp_path / "independent" / "runs.csv"
    rows = v._csv(path)
    ignored = dict(rows[0], arm="single_human", master_seed="invalid", n="invalid")
    v._write(path, rows + [ignored, ignored])
    v.main(args)
    assert not any("single" in r["procedure"] for r in v._csv(tmp_path / "out" / "reviews.csv"))


def test_custom_master_seed(inputs, tmp_path):
    args, _ = inputs
    for mode in v.RUN_PROCEDURES:
        path = tmp_path / mode
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
        manifest["master_seed"] = 42
        v._json(path / "manifest.json", manifest)
        v._write(path / "runs.csv", [dict(r, master_seed=42, hybrid_cut="19.0") for r in v._csv(path / "runs.csv")])
    v.main(args + ["--master-seed", "42"])
    assert json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))["master_seed"] == 42


@pytest.mark.parametrize("field", ["source", "scores_sha256", "threshold", "master_seed", "label_ta", "rep",
                                  "data", "data.missing", "data.h_se", "data.h_se_ta", "data.h_sp",
                                  "data.rho_hl", "data.rho_hh"])
def test_missing_manifest_field(inputs, tmp_path, field):
    args, _ = inputs
    path = tmp_path / "independent" / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    target, key = (manifest["data"], field[5:]) if field.startswith("data.") else (manifest, field)
    del target[key]
    v._json(path, manifest)
    with pytest.raises(ValueError, match=field):
        v.main(args)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("field", ["cochrane_id", "n_records", "r_final", "r_ta"])
def test_missing_review_list_column(inputs, tmp_path, field):
    args, _ = inputs
    path = tmp_path / "reviews.csv"
    v._write(path, [{k: value for k, value in row.items() if k != field} for row in v._csv(path)])
    with pytest.raises(ValueError, match="review list missing"):
        v.main(args)
    assert not (tmp_path / "out").exists()


def test_reviews_with_fn_counts_reviews():
    rows = [v.review_row("s4_either", "a", 10, 10, 8, 0),
            v.review_row("s4_either", "b", 10, 10, 10, 0)]
    result = v.judgement(rows, "s4_either", "all")
    assert result["fn_final"] == 2 and result["reviews_with_fn"] == 1

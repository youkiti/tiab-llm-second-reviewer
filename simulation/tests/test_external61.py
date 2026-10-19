"""Remaining external-validation analyses (docs/experiment_plan_external61.md 7, 8)."""

import csv
import gzip
import json
import os
import shutil
from pathlib import Path

import pytest

from tiab_sim import external61 as e
from tiab_sim import validation as v

REVIEWS = {"a": (10, 4, 6), "b": (20, 0, 2), "c": (30, 20, 25)}  # n, r_final, r_ta
TYPES = {"a": ("intervention", "0"), "b": ("diagnostic", "1"), "c": ("intervention", "1")}
EXPECT = ["--expect-reviews", "3", "--expect-records", "60", "--expect-r", "24"]


def read(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def tp_for(procedure, rid):
    r = REVIEWS[rid][1]
    # one miss in review a for every procedure except 2b; review c misses two for s4
    if rid == "a" and procedure != "s2b_adaptive":
        return r - 1
    if rid == "c" and procedure == "s4_either":
        return r - 2
    return r


@pytest.fixture
def inputs(tmp_path):
    table = tmp_path / "table"
    table.mkdir()
    rows = []
    for procedure in e.PROCEDURES:
        for rid, (n, r, _) in REVIEWS.items():
            advanced = None if procedure.startswith("s3_") else (r + 1) / n
            rows.append(v.review_row(procedure, rid, n, r, tp_for(procedure, rid),
                                     .5 if procedure.startswith("s1_") else .25, advanced))
    v._write(table / "reviews.csv", rows)
    v._write(table / "judgement.csv",
             [v.judgement([r for r in rows if r["procedure"] == p], p, "all") for p in e.PROCEDURES])
    v._json(table / "manifest.json", dict(input_sha256={}, git_revision="x", master_seed=v.MASTER_SEED))
    runs = {"independent": tmp_path / "ind", "dependent": tmp_path / "dep"}
    paths = {"a": "hybrid_spot_stop", "b": "hybrid_all_checked", "c": "hybrid_cut_test"}
    for mode, folder in runs.items():
        folder.mkdir()
        out = []
        for procedure, (m, arm) in e.RUN_SOURCES.items():
            if m != mode:
                continue
            for rid, (n, r, _) in REVIEWS.items():
                out.append(dict(config="protocol_v115", rep=0, arm=arm, scenario_id="replay_" + rid,
                                n=n, r_final=r, tp_final=tp_for(procedure, rid), advanced=r + 1,
                                workload_fraction=.25, sensitivity_final=tp_for(procedure, rid) / r if r else 0,
                                procedure=paths[rid] if arm == "hybrid_fixed" else arm))
        v._write(folder / "runs.csv", out)
    v._write(tmp_path / "types.csv", [dict(review=rid, type=t, cutoff_2023_or_later=c)
                                      for rid, (t, c) in TYPES.items()])
    v._write(tmp_path / "list.csv", [dict(cochrane_id=rid, n_records=n, r_final=r, r_ta=ta)
                                     for rid, (n, r, ta) in REVIEWS.items()])
    args = ["prepare", "--table", str(table), "--runs-independent", str(runs["independent"]),
            "--runs-dependent", str(runs["dependent"]), "--review-types", str(tmp_path / "types.csv"),
            "--review-list", str(tmp_path / "list.csv"), "--out", str(tmp_path / "out")] + EXPECT
    return tmp_path, args


def test_prepare(inputs):
    tmp_path, args = inputs
    e.main(args)
    out = tmp_path / "out"
    model = read(out / "re_input.csv")
    # sensitivity rows skip the review with R = 0; full-text rows are not written for strategy 3
    assert len(model) == 12 * 2 + 9 * 3
    assert not any(r["procedure"].startswith("s3_") and r["measure"] == "fulltext" for r in model)
    desc = {(r["procedure"], r["measure"]): r for r in read(out / "descriptive.csv")}
    s4 = desc["s4_either", "sens_final"]
    assert (int(s4["fn_final"]), int(s4["reviews_with_fn"]), int(s4["total"])) == (3, 2, 24)
    assert float(s4["min_review"]) == pytest.approx(.75) and float(s4["min2_review"]) == pytest.approx(.9)
    assert float(desc["s2a_hybrid", "fulltext"]["pooled"]) == pytest.approx(27 / 60)
    strata = {(r["procedure"], r["stratum"]): r for r in read(out / "strata.csv")}
    assert strata["s1_union_independent", "intervention"]["described_only"] == "True"
    assert strata["s1_union_independent", "intervention"]["lower95"] == ""
    assert (strata["s4_either", "2023_or_later"]["failures"], strata["s4_either", "2023_or_later"]["evaluable"]) == ("1", "1")
    hybrid = {r["path"]: r for r in read(out / "hybrid_paths.csv")}
    assert hybrid["hybrid_spot_test"]["reviews"] == "0"
    assert (hybrid["hybrid_spot_stop"]["reviews"], hybrid["hybrid_spot_stop"]["failures"]) == ("1", "1")
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["reviews"] == 3 and manifest["replay_reps"] == 1


def test_prepare_rejects_totals(inputs):
    _, args = inputs
    with pytest.raises(ValueError, match="expected"):
        e.main(args[:-1] + ["25"])


def test_prepare_rejects_runs_mismatch(inputs):
    tmp_path, args = inputs
    path = tmp_path / "ind" / "runs.csv"
    rows = read(path)
    rows[0]["advanced"] = "0"
    v._write(path, rows)
    with pytest.raises(ValueError, match="runs.csv differs"):
        e.main(args)


def test_withheld():
    base = dict(fitted="TRUE", tau_zero="FALSE", sparse="FALSE", boundary_mass="FALSE", note="")
    assert e.withheld(base) == []
    singular = dict(base, tau_zero="TRUE", note="boundary (singular) fit: see help('isSingular')")
    assert e.withheld(singular) == ["分散 0"]
    assert e.withheld(dict(base, note="Model failed to converge")) == ["警告"]
    assert e.withheld(dict(base, sparse="TRUE")) == ["sparse"]
    assert e.withheld(dict(base, boundary_mass="TRUE")) == ["boundary_mass"]
    # the singular-fit message alone is not a warning; variance 0 comes from tau_zero only
    assert e.withheld(dict(base, note="boundary (singular) fit: see help('isSingular')")) == []
    assert e.withheld(dict(base, fitted="FALSE", note="not fitted")) == ["当てはめなし"]


def test_report(inputs, tmp_path):
    root, args = inputs
    e.main(args)
    out = root / "out"
    fits = []
    for row in read(out / "descriptive.csv"):
        fits.append(dict(procedure=row["procedure"], measure=row["measure"], reviews=row["reviews"],
                         events=row["events"], total=row["total"], re=.9, re_lo=.8, re_hi=.95,
                         fitted="TRUE", tau_zero="FALSE", sparse=str(row["measure"] == "sens_final").upper(),
                         boundary_mass="FALSE", unstable="FALSE", sd_logit=1, note=""))
    v._write(out / "re_fit.csv", fits)
    e.main(["report", "--analysis", str(out)])
    result = read(out / "section7.csv")
    assert all((r["re"] == "") == (r["measure"] == "sens_final") for r in result)
    assert all(r["withheld"] == ("sparse" if r["measure"] == "sens_final" else "") for r in result)


def scores(path, rows):
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def test_d31_list(tmp_path):
    ps = {"x1": (1, .1), "x2": (1, .3), "x3": (1, None), "x4": (0, .1), "y1": (1, .29)}
    records = [dict(id=rid, review=rid[0], label=lab, label_ta=lab, p=p, has_abstract=rid != "y1")
               for rid, (lab, p) in ps.items()]
    scores(tmp_path / "a.gz", records)
    scores(tmp_path / "b.gz", [dict(r, p=None if r["id"] == "y1" else .5) for r in records])
    data = tmp_path / "ds"
    data.mkdir()
    with gzip.open(data / "records.jsonl.gz", "wt", encoding="utf-8") as handle:
        for r in records:
            handle.write(json.dumps(dict(id=r["id"], review=r["review"], label=r["label"],
                                         title="t " + r["id"], abstract="", has_abstract=r["has_abstract"])) + "\n")
    (data / "reviews.jsonl").write_text("".join(
        json.dumps(dict(review=rid, criteria={"long": "c"})) + "\n" for rid in "xy"), encoding="utf-8")
    out = tmp_path / "d31.csv"
    e.main(["d31-list", "--scores-a", str(tmp_path / "a.gz"), "--scores-b", str(tmp_path / "b.gz"),
            "--dataset", str(data), "--out", str(out)])
    rows = read(out)
    # p = 0.3 is positive; a missing output went to the human check (SOP 3.3)
    assert [r["record_id"] for r in rows] == ["x1", "y1"]
    assert rows[0]["r_final"] == "3" and rows[0]["qwen_p"] == "0.5" and rows[1]["qwen_p"] == ""
    assert rows[1]["criteria_ref"] == "ds/reviews.jsonl#y.criteria.long"


def test_d31_list_rejects_record_ids(tmp_path):
    records = [dict(id=rid, review="x", label=1, label_ta=1, p=.1, has_abstract=True)
               for rid in ("x1", "x2")]
    scores(tmp_path / "a.gz", records)
    scores(tmp_path / "b.gz", [records[0], dict(records[1], id="x3")])
    data = tmp_path / "ds"
    data.mkdir()
    (data / "reviews.jsonl").write_text(json.dumps(dict(review="x", criteria={"long": "c"})) + "\n",
                                        encoding="utf-8")
    with pytest.raises(ValueError, match="score record ids differ: x"):
        e.main(["d31-list", "--scores-a", str(tmp_path / "a.gz"), "--scores-b", str(tmp_path / "b.gz"),
                "--dataset", str(data), "--out", str(tmp_path / "d31.csv")])


def test_d31_sensitivity(inputs):
    tmp_path, args = inputs
    base = ["d31-sensitivity", "--table", str(tmp_path / "table"), "--review-list",
            str(tmp_path / "list.csv")] + EXPECT
    empty = tmp_path / "empty.txt"
    empty.write_text("# none\n\n", encoding="utf-8")
    e.main(base + ["--excluded", str(empty), "--out", str(tmp_path / "s0.csv")])
    rows = read(tmp_path / "s0.csv")
    assert len(rows) == 16 and "pass" not in rows[0]
    pairs = {(r["procedure"], r["set"]): r for r in rows}
    for p in e.PRIMARY:
        assert {k: v_ for k, v_ in pairs[p, "all"].items() if k != "set"} == {
            k: v_ for k, v_ in pairs[p, "without_d31"].items() if k != "set"}
    one = tmp_path / "one.txt"
    one.write_text("a\n", encoding="utf-8")
    e.main(base + ["--excluded", str(one), "--out", str(tmp_path / "s1.csv")])
    pairs = {(r["procedure"], r["set"]): r for r in read(tmp_path / "s1.csv")}
    row = pairs["s1_union_independent", "without_d31"]
    assert (row["reviews"], row["evaluable"], row["failures"]) == ("2", "1", "0")
    bad = tmp_path / "bad.txt"
    bad.write_text("zz\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown"):
        e.main(base + ["--excluded", str(bad), "--out", str(tmp_path / "s2.csv")])


RSCRIPT = os.environ.get("TIAB_RSCRIPT") or shutil.which("Rscript")


@pytest.mark.skipif(not RSCRIPT, reason="Rscript not available (set TIAB_RSCRIPT)")
def test_re_glmm_script(tmp_path):
    rows = []
    for i in range(30):
        m = 20 + i
        rows.append(dict(procedure="p", measure="sens_final", review=f"r{i}", y=m - (i % 3), m=m))
        rows.append(dict(procedure="q", measure="fulltext", review=f"r{i}", y=5, m=50))
    v._write(tmp_path / "in.csv", rows)
    import subprocess
    script = Path(e.__file__).resolve().parents[1] / "R" / "re_glmm.R"
    subprocess.run([RSCRIPT, str(script), str(tmp_path / "in.csv"), str(tmp_path / "out.csv")], check=False)
    fits = {r["procedure"]: r for r in read(tmp_path / "out.csv")}
    assert fits["p"]["fitted"] == "TRUE" and fits["p"]["sparse"] == "FALSE"
    assert fits["q"]["fitted"] == "FALSE" and fits["q"]["note"].startswith("not fitted")

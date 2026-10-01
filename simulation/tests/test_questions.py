"""Replay question estimates (PROTOCOL.md 15.5)."""
import gzip
import json
from dataclasses import replace

import numpy as np
import pytest

from tiab_sim import compare, questions as q, runner
from tiab_sim.oracle import Oracle


def scores_file(tmp_path):
    path = tmp_path / "scores.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for review in ("a", "b"):
            for i in range(25):
                handle.write(json.dumps(dict(id=f"{review}{i}", review=review, label=int(i < 2),
                    label_ta=int(i < 5), p=None if i == 24 else (i % 3) / 3,
                    has_abstract=i != 23)) + "\n")
    return path


def args(path, out, chunk=2, workers=1):
    return ["stoprule", "run", "--scores", str(path), "--out", str(out), "--reps", "3",
            "--missing", "forced", "--draws", "20", "--chunk", str(chunk), "--workers", str(workers)]


def aggregate(rows):
    groups = {}
    for row in rows:
        key = row["review"], row["rule"], row["arm"]
        target = groups.setdefault(key, {k: 0 for k in ("reps", "stopped", "premature", "premature_final",
                       "exhausted", "sum_workload", "sum_unique_human", "sum_n_tests")})
        for k in target:
            target[k] += float(row[k])
    return groups


def test_replay_chunk_workers_resume(tmp_path, capsys):
    path = scores_file(tmp_path)
    outputs = []
    for chunk, workers in ((1, 1), (2, 1), (2, 2)):
        out = tmp_path / f"out{chunk}{workers}"
        q.main(args(path, out, chunk, workers))
        outputs.append(aggregate(q.read_cells(out / "cells.csv")))
    assert outputs[0] == outputs[1] == outputs[2]
    replay = tmp_path / "replay"
    compare.main(["replay", "--scores", str(path), "--out", str(replay), "--reps", "3",
                  "--draws", "20", "--configs", ",".join(q.RULES.values()), "--arms", ",".join(q.ARMS)])
    expected = {}
    for row in compare._read_csv(replay / "runs.csv"):
        rule = next(k for k, v in q.RULES.items() if v == row["config"])
        key = row["scenario_id"][7:], rule, row["arm"]
        target = expected.setdefault(key, dict.fromkeys(outputs[0][key], 0))
        target["reps"] += 1
        for k, source in (("stopped", "stopped_by_test"), ("exhausted", "exhausted"),
                          ("sum_workload", "workload_fraction"), ("sum_unique_human", "unique_human"),
                          ("sum_n_tests", "n_tests")):
            target[k] += float(row[source])
        for k, source in (("premature", "y"), ("premature_final", "y_final")):
            target[k] += int(row["stopped_by_test"]) == 1 and int(row[source]) == 0
    assert outputs[0] == expected
    out = tmp_path / "out21"
    before = (out / "cells.csv").read_bytes()
    q.main(args(path, out))
    assert "Nothing to do" in capsys.readouterr().out
    assert (out / "cells.csv").read_bytes() == before
    with (out / "cells.csv").open("ab") as handle:
        handle.write(b"broken,last")
    q.main(args(path, out))
    assert "truncated final line" in capsys.readouterr().out
    assert (out / "cells.csv").read_bytes() == before
    with pytest.raises(ValueError, match="manifest"):
        q.main(args(path, out) + ["--threshold", "0.4"])
    q.stoprule_summarize(out)
    assert json.loads((out / "recommendation.json").read_text())["recommended"] is None
    rows = q.read_cells(out / "cells.csv")
    q._write(out / "cells.csv", [r for r in rows if int(r["chunk_start"]) == 0], columns=q.CELL_COLUMNS)
    with pytest.raises(ValueError, match="lacks"):
        q.stoprule_summarize(out)
    q.stoprule_summarize(out, allow_partial=True)
    for name in ("cells_summary.csv", "rules.csv", "recommendation.json"):
        assert "partial: only present replications used" in (out / name).read_text()
    q._write(out / "cells.csv", rows[:-1], columns=q.CELL_COLUMNS)
    with pytest.raises(ValueError, match="same replications"):
        q.stoprule_summarize(out, allow_partial=True)


def test_resume_after_kill_before_first_unit(tmp_path):
    path = scores_file(tmp_path)
    q.main(args(path, tmp_path / "full"))
    out = tmp_path / "killed"
    q.main(args(path, out))
    (out / "cells.csv").write_bytes(b"")  # killed before the header reached the disk
    q.main(args(path, out))
    assert aggregate(q.read_cells(out / "cells.csv")) == aggregate(q.read_cells(tmp_path / "full" / "cells.csv"))


def test_premature_all_reps_and_undefined(tmp_path, monkeypatch):
    def fake(scenario, rep, seed, arms, dataset):
        return [dict(arm=arm, n=25, r=5 if arm != "low_fixed" else 0, r_final=0,
                     stopped_by_test=int(rep != 1), y=int(rep == 2), y_final="", exhausted=int(rep == 1),
                     workload_fraction=.5, unique_human=12, n_tests=1) for arm in arms]
    monkeypatch.setattr(runner, "run_one", fake)
    cells = q.run_unit(q._scores(scores_file(tmp_path)), "a", 0, 3, .3, "forced", runner.MASTER_SEED, 20)
    for row in cells:
        assert row["reps"] == 3 and row["stopped"] == 2
        assert row["premature"] == ("" if row["arm"] == "low_fixed" else 1)
        assert row["premature_final"] == ""


@pytest.mark.parametrize("n,k", [(1000, 34), (500, 14), (200, 3)])
def test_upper(n, k):
    assert q.upper_limit(k, n) <= .05 < q.upper_limit(k + 1, n)
    assert q.upper_limit(n, n) == 1


def test_recommendation():
    rules = [dict(rule=name, cells_over=over, qualifies=int(over == 0), workload_adaptive=work, mean=mean)
             for name, over, work, mean in (("redraw", 1, .1, .001), ("single", 0, .5, .02),
                                           ("spend", 0, .5, .01))]
    assert q.recommend(rules, 1000, 3)["recommended"] == "spend"
    assert q.recommend(rules[:1], 1000, 3)["recommended"] is None


def test_failing_cell_never_qualifies(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps(dict(review_ids=["a"], reps=1000, chunk=1000)))
    rows = [dict(review="a", chunk_start=0, chunk_reps=1000, rule=rule, arm=arm, n=100, r=5,
                 r_final=2, reps=1000, stopped=1000, premature=35 if rule == "redraw" and arm == q.ARMS[0] else 0,
                 premature_final=0, exhausted=0, sum_workload=100 if rule == "redraw" else 500,
                 sum_unique_human=10000, sum_n_tests=1000, elapsed_s=0) for rule in q.RULES for arm in q.ARMS]
    q._write(tmp_path / "cells.csv", rows, columns=q.CELL_COLUMNS)
    q.stoprule_summarize(tmp_path)
    rules = compare._read_csv(tmp_path / "rules.csv")
    assert rules[0]["cells_over"] == "1" and rules[0]["qualifies"] == "0"
    assert json.loads((tmp_path / "recommendation.json").read_text())["recommended"] != "redraw"


def hand_runs():
    return [dict(config="c", scenario_id=f"replay_{i}", rep="0", arm="adaptive_stratified", n="100",
                 r=str(r), r_final=str(final), est_med=str(med), est_lo=str(lo), est_hi=str(hi),
                 true_cat=str(cat), sel_cat=str(sel), c1="0.1", c2="0.3", workload_fraction=str(work),
                 sensitivity=str(se), sensitivity_final=str(sf), y=str(y), y_final=str(yf))
            for i, (r, final, med, lo, hi, cat, sel, work, se, sf, y, yf) in enumerate([
                (5, 1, .1, .01, .2, 0, 1, .5, 1, .8, 1, 0),
                (20, 10, .1, .01, .15, 1, 3, .7, .8, 1, 0, 1),
                (40, 40, .4, .3, .5, 2, 2, .9, 1, 1, 1, 1)])]


def test_prevalence(tmp_path):
    rows = hand_runs()
    q._write(tmp_path / "runs.csv", rows + [dict(r, arm="adaptive_oracle", workload_fraction="0.4") for r in rows])
    q.main(["prevalence", str(tmp_path), "--markdown"])
    row = compare._read_csv(tmp_path / "prevalence.csv")[0]
    expected = dict(bias=-.05 / 3, mae=.15 / 3, rmse=np.sqrt(.0125 / 3), coverage=2 / 3,
                    mean_width=.53 / 3, median_width=.19, category_accuracy=2 / 3,
                    agreement=1 / 3, danger_rate=1 / 3, safe_side_rate=1 / 3,
                    fallback_rate=1 / 3, mean_workload=.7, extra_workload=.3)
    for key, value in expected.items():
        assert float(row[key]) == pytest.approx(value)
    assert len(compare._read_csv(tmp_path / "prevalence.csv")) == 4
    assert q.prevalence_rows(rows)[0]["extra_workload"] == ""


def test_labels(tmp_path):
    rows = hand_runs()
    scores = q._scores(scores_file(tmp_path))
    arms, model, ratios = q.labels_rows(rows, scores, .3)
    row = arms[0]
    assert row["mean"] == pytest.approx(0)
    assert row["minimum"] == pytest.approx(-.2) and row["maximum"] == pytest.approx(.2)
    assert row["p10"] == pytest.approx(-.16) and row["p90"] == pytest.approx(.16)
    assert row["recall_ok_final_miss"] == row["final_ok_recall_miss"] == 1
    assert model[0]["final_n"] == 2 and model[0]["final_share"] == .5
    assert model[0]["excluded_n"] == 3 and model[0]["excluded_share"] == 2 / 3
    assert model[-2]["final_n"] == 4 and model[-1]["final_share"] == .5
    assert ratios[0]["p50"] == .5 and ratios[0]["share_le_0.2"] == 1 / 3
    assert ratios[0]["share_eq_1"] == 1 / 3
    scores["a"].p[0] = np.nan
    assert q.labels_rows(rows, scores, .3)[1][0]["final_share"] == 1
    with pytest.raises(ValueError, match="one replication"):
        q.labels_rows(rows + [dict(rows[0], rep="1")], scores, .3)
    q._write(tmp_path / "runs.csv", [dict(rows[0], scenario_id="replay_a")])
    (tmp_path / "manifest.json").write_text(json.dumps(dict(reviews_file="selected.txt")))
    q.main(["labels", "--runs", str(tmp_path), "--scores", str(scores_file(tmp_path))])
    assert [r["review"] for r in compare._read_csv(tmp_path / "labels_model.csv")] == ["a", "pooled", "review_mean"]


def test_strata_and_default_bytes(tmp_path):
    population = {(str(i), 0): (200, ta, final) for i, (ta, final) in enumerate(
        ((0, 0), (10, 0), (18, 1), (19, 19), (50, 20), (100, 30)))}
    assert [len(compare._strata_keys(population, s, "final20")) for s in compare._strata_names("final20")] == [6, 2, 2]
    assert [len(compare._strata_keys(population, s, "ta")) for s in compare._strata_names("ta")] == [6, 2, 1, 1, 1]
    compare.run_compare([replace(runner.BASE, n=30, p=.1, draws=20)], tmp_path,
                        ("protocol_v0",), ("low_fixed", "all_human"))
    for command, name in (("summarize", "summary"), ("pairs", "pairs")):
        compare.main([command, str(tmp_path)])
        before = (tmp_path / f"{name}.csv").read_bytes()
        compare.main([command, str(tmp_path), "--strata", "final"])
        assert (tmp_path / f"{name}.csv").read_bytes() == before
        for strata in ("final20", "ta"):
            compare.main([command, str(tmp_path), "--strata", strata, "--markdown"])
            assert (tmp_path / f"{name}_{strata}.csv").exists()
            assert (tmp_path / f"{name}.csv").read_bytes() == before


def test_mask_copy_and_repeated_checks():
    view = Oracle(np.array([True, False, True])).view()
    view.reveal([0, 0, 1])
    mask = view.revealed_mask
    mask[:] = False
    assert view.revealed_mask.tolist() == [True, True, False]
    view.reveal([0, 2])
    assert view.n_revealed == 3 and view.positives_found == 2
    assert len(view.events) == 2

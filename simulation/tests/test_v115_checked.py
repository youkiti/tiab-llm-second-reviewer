"""Protocol defaults, historical configurations, and replay check provenance."""

import csv
import gzip
import json
from dataclasses import asdict, replace

import pytest

from tiab_sim import compare, questions, runner, stoperror
from tiab_sim.checked import CheckedStore, checked_rows, read_checked
from tiab_sim.strategies import StrategyParams


OLD = {
    "protocol_v0": ("redraw", 50),
    "protocol_window": ("redraw", 50),
    "protocol_window_cum": ("cumulative", 50),
    "relaxed_90_05": ("cumulative", 50),
    "relaxed_95_10": ("cumulative", 50),
    "relaxed_90_10": ("cumulative", 50),
    "ranked_window": ("redraw", 50),
    "hybrid_cut_19": ("redraw", 19),
    "hybrid_cut_50": ("redraw", 50),
    "hybrid_cut_100": ("redraw", 100),
    "hybrid_cut_200": ("redraw", 200),
    "protocol_single": ("single", 50),
    "protocol_spend": ("spend", 50),
    "protocol_cumulative": ("cumulative", 50),
    "bounds_0.002_0.02": ("redraw", 50),
    "bounds_0.002_0.05": ("redraw", 50),
    "bounds_0.002_0.1": ("redraw", 50),
    "bounds_0.005_0.02": ("redraw", 50),
    "bounds_0.005_0.1": ("redraw", 50),
    "bounds_0.01_0.02": ("redraw", 50),
    "bounds_0.01_0.05": ("redraw", 50),
    "bounds_0.01_0.1": ("redraw", 50),
    "audit_100": ("redraw", 50),
    "audit_500": ("redraw", 50),
}


def test_defaults_and_historical_configs():
    values = asdict(runner.BASE)
    del values["retest"], values["hybrid_cut"]
    default = runner.Scenario(**values)
    assert (default.retest, default.hybrid_cut) == ("spend", 19)
    assert (StrategyParams().retest, StrategyParams().hybrid_cut) == ("spend", 19)
    assert list(compare.CONFIGS) == [*OLD, "protocol_v115", "protocol_spend_exact",
                                     "protocol_confseq", "protocol_v115_exact",
                                     "protocol_v115_confseq"]
    for name, expected in {**OLD, "protocol_v115": ("spend", 19)}.items():
        resolved = replace(default, **compare.CONFIGS[name])
        assert (resolved.retest, resolved.hybrid_cut) == expected
    for scenario in [*runner.build_grid("smoke"), *runner.build_grid("one_factor"),
                     *runner.build_grid("base"), *stoperror.GRID]:
        assert (scenario.retest, scenario.hybrid_cut) == ("redraw", 50)
    assert questions.RULES == dict(redraw="protocol_v0", cumulative="protocol_cumulative",
                                    single="protocol_single", spend="protocol_spend")


def source_file(tmp_path):
    path = tmp_path / "scores.gz"
    records = [dict(id=f"CD000215:{319991 + i}", review="CD000215", label=int(i < 8),
                    p=.8 if i < 6 else .1, has_abstract=i != 9) for i in range(240)]
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
    return path, records


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize("missing", ["as_is", "forced"])
def test_recording_preserves_csv_and_ids(tmp_path, monkeypatch, missing):
    # The CSV contains wall-clock timing; fix only that nondeterministic field.
    monkeypatch.setattr(runner, "perf_counter", lambda: 0.)
    source, records = source_file(tmp_path)
    args = ["replay", "--scores", str(source), "--configs", "protocol_v115,hybrid_cut_19",
            "--arms", ",".join(("single_human", runner.CALIB_ARMS[0], "adaptive_stratified",
                                "hybrid_fixed", "llm_only_fixed", "all_human")),
            "--draws", "20", "--reps", "2", "--missing", missing]
    plain, saved = tmp_path / "plain", tmp_path / "saved"
    compare.main([*args, "--out", str(plain)])
    compare.main([*args, "--out", str(saved), "--save-checked"])
    assert (plain / "runs.csv").read_bytes() == (saved / "runs.csv").read_bytes()
    assert not (plain / "checked.jsonl.gz").exists()
    entries = read_checked(saved, rows(saved / "runs.csv"))
    assert len(entries) == 16
    for row in entries:
        if row["arm"] == "all_human":
            assert row["checked"] == [r["id"] for r in records]
        elif row["arm"] == "llm_only_fixed":
            assert row["checked"] == [r["id"] for r in records
                                      if r["p"] >= .3 or (missing == "forced" and not r["has_abstract"])]
    before = (saved / "checked.jsonl.gz").read_bytes()
    with monkeypatch.context() as context:
        context.setattr(runner, "run_one", lambda *a, **kw: pytest.fail("completed unit re-run"))
        compare.main([*args, "--out", str(saved), "--save-checked"])
    assert (saved / "checked.jsonl.gz").read_bytes() == before
    with pytest.raises(ValueError, match="cannot enable"):
        compare.main([*args, "--out", str(plain), "--save-checked"])
    with pytest.raises(ValueError, match="requires --save-checked"):
        compare.main([*args, "--out", str(saved)])
    # Remove a CSV unit as if interrupted after the checked member was closed.
    lines = (saved / "runs.csv").read_bytes().splitlines(keepends=True)
    (saved / "runs.csv").write_bytes(b"".join(lines[:-1]))
    compare.main([*args, "--out", str(saved), "--save-checked"])
    assert (plain / "runs.csv").read_bytes() == (saved / "runs.csv").read_bytes()
    assert len(read_checked(saved, rows(saved / "runs.csv"))) == 16


def test_default_missing_matches_as_is(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "perf_counter", lambda: 0.)
    source, _ = source_file(tmp_path)
    args = ["replay", "--scores", str(source), "--configs", "protocol_v115",
            "--arms", "llm_only_fixed", "--draws", "20"]
    compare.main([*args, "--out", str(tmp_path / "default")])
    compare.main([*args, "--out", str(tmp_path / "explicit"), "--missing", "as_is"])
    assert (tmp_path / "default/runs.csv").read_bytes() == (tmp_path / "explicit/runs.csv").read_bytes()
    scores = compare.load_scores(source)
    _, default = compare.build_replay_set(scores, .3)
    _, explicit = compare.build_replay_set(scores, .3, missing="as_is")
    assert default["replay_CD000215"].llm_positive.tolist() == explicit["replay_CD000215"].llm_positive.tolist()


def test_checked_question(tmp_path, capsys):
    store = CheckedStore(tmp_path, {"replay_a": ["a:1", "a:2"], "replay_b": ["b:1"]}, set())
    runs = [dict(config="c", scenario_id=sid, rep=rep, arm=arm, procedure=procedure)
            for rep in (0, 1) for sid, arm, procedure in [
                ("replay_a", "hybrid_fixed", "hybrid_spot_stop"),
                ("replay_b", "hybrid_fixed", "hybrid_all_checked"),
                ("replay_a", "all_human", "all_human"),
                ("replay_b", "all_human", "all_human")]]
    for row in runs:
        store.append("c", row, [0, 1] if row["arm"] == "all_human" and row["scenario_id"] == "replay_a" else [0])
    with (tmp_path / "runs.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)
    ids = ["a:1", "a:2", "b:1", "outside:9"]
    (tmp_path / "ids.json").write_text(json.dumps(ids), encoding="utf-8")
    questions.main(["checked", "--runs", str(tmp_path), "--ids", str(tmp_path / "ids.json"), "--markdown"])
    output = capsys.readouterr().out
    assert "not in this run: 1" in output and "outside:9" in output
    result, absent = checked_rows(tmp_path, runs, ids)
    assert absent == ["outside:9"]
    assert result == [dict(config="c", arm=arm, procedure=procedure, found=found,
                           checked=checked, unchecked=unchecked, reviews=reviews,
                           reviews_unchecked=reviews_unchecked)
                      for arm, procedure, found, checked, unchecked, reviews, reviews_unchecked in [
                          ("all_human", "all", 6, 6, 0, 2, 0),
                          ("hybrid_fixed", "all", 6, 4, 2, 2, 1),
                          ("hybrid_fixed", "hybrid_all_checked", 2, 2, 0, 1, 0),
                          ("hybrid_fixed", "hybrid_spot_stop", 4, 2, 2, 1, 1)]]
    (tmp_path / "checked.jsonl.gz").unlink()
    with pytest.raises(ValueError, match="no checked-file"):
        questions.main(["checked", "--runs", str(tmp_path), "--ids", str(tmp_path / "ids.json")])

"""Frozen reviews, constrained search, and SQLite resume (PROTOCOL.md 10.3, 19)."""

import csv
import json
import pickle
from dataclasses import replace

import pytest

optuna = pytest.importorskip("optuna")

from tiab_sim import optimize, summarize
from tiab_sim.runner import ARMS, BASE

SMALL = {**optimize.DEV_PRIOR, "n": (300, 600)}
PARAMS = {"n_pos": 100, "n_neg": 50, "c1": 0.005,
          "checkpoint_step": 0.05, "plateau_steps": 2, "safety_order": "mid_first"}


def read(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def dev_small():
    return optimize.build_dev_set(6, prior=SMALL, draws=2000)


def test_build_and_write_dev_set(dev_small, tmp_path):
    assert [s.scenario_id for s in dev_small] == [f"dev_{i:04d}" for i in range(6)]
    for scenario in dev_small:
        for name, (lo, hi) in SMALL.items():
            assert lo <= getattr(scenario, name) <= hi
        assert scenario.draws == 2000
    assert dev_small == optimize.build_dev_set(6, prior=SMALL, draws=2000)
    assert dev_small != optimize.build_dev_set(6, master_seed=42, prior=SMALL, draws=2000)
    path = tmp_path / "dev.csv"
    optimize.write_dev_set(dev_small, path)
    rows = read(path)
    assert len(rows) == 6
    assert all(row["safety_order"] == "3|0|1|2" for row in rows)
    assert [int(row["n"]) for row in rows] == [s.n for s in dev_small]


def test_suggest_and_apply():
    params = optimize.suggest_params(optuna.trial.FixedTrial(PARAMS))
    assert "c2" not in optimize.SPACE
    assert params == PARAMS
    scenario = optimize.apply_params(BASE, params)
    assert scenario.safety_order == (3, 1, 0, 2)
    assert scenario.n_pos == 100
    assert scenario.c2 == BASE.c2
    assert optimize.apply_params(replace(BASE, c2=0.1), params).c2 == 0.1


def test_evaluate(dev_small):
    ev = optimize.evaluate(dev_small, PARAMS, rep=0)
    assert set(ev) == {"n_reviews", "mean_workload", "pi_hat", "premature_rate",
                       "lcl95", "mean_sensitivity", "successes", "failures", "feasible", "rows"}
    assert ev["n_reviews"] == 6
    assert 0 <= ev["mean_workload"] <= 1
    assert ev["premature_rate"] == 1 - ev["pi_hat"]
    assert ev["lcl95"] == summarize.lower_limit(round(ev["pi_hat"] * 6), 6)
    again = optimize.evaluate(dev_small, PARAMS, rep=0)
    for evaluation in (ev, again):
        for row in evaluation["rows"]:
            row.pop("elapsed_ms")
    assert ev == again
    assert ev != optimize.evaluate(dev_small, PARAMS, rep=1)


def test_select():
    records = [dict(zip(("number", "state", "mean_workload", "premature_rate", "lcl95"), r))
               for r in [(0, "COMPLETE", 0.30, 0.05, 0.95),
                         (1, "COMPLETE", 0.20, 0.20, 0.70),
                         (2, "COMPLETE", 0.25, 0.04, 0.92),
                         (3, "PRUNED", "", "", "")]]
    for record in records:
        record.update({name: choices[0] for name, choices in optimize.SPACE.items()})
        record["n_pos"] = (50, 100, 200, 300)[record["number"]]
    result = optimize.select(records)
    assert result["feasible"] and result["n_feasible"] == 2
    assert result["record"]["number"] == 2
    fallback = optimize.select(records, guarantee=0.96)
    assert not fallback["feasible"] and fallback["n_feasible"] == 0
    assert fallback["record"]["number"] == 2
    assert optimize.select([])["record"] is None
    assert not optimize.select([records[0]], guarantee=0.95)["feasible"]
    ties = [{**records[2], "number": i} for i in (5, 4)]
    assert optimize.select(ties)["record"]["number"] == 4
    assert optimize.select(ties, guarantee=0.96)["record"]["number"] == 4


def test_trial_record():
    complete = optuna.trial.create_trial(values=[0.3, 0.1], user_attrs={"pi_hat": 0.9})
    record = optimize.trial_record(complete)
    assert record["state"] == "COMPLETE"
    assert record["mean_workload"] == 0.3 and record["premature_rate"] == 0.1
    assert record["pi_hat"] == 0.9
    pruned = optuna.trial.create_trial(state=optuna.trial.TrialState.PRUNED)
    record = optimize.trial_record(pruned)
    assert record["mean_workload"] == record["premature_rate"] == ""


def test_run_study_resume(dev_small, tmp_path):
    path = tmp_path / "opt"
    result = optimize.run_study(dev_small, n_trials=3, holdout=0.5, out_dir=path)
    for filename in ("dev_set.csv", "study.db", "trials.csv", "pareto.csv", "selected.json"):
        assert (path / filename).exists()
    rows = read(path / "trials.csv")
    assert len(rows) == 3
    assert "duplicate_of" in rows[0]
    assert {r["is_pareto"] for r in rows} <= {"0", "1"}
    assert any(r["is_pareto"] == "1" for r in rows)
    saved = json.loads((path / "selected.json").read_text(encoding="utf-8"))
    assert saved["min_train_for_guarantee"] == 29
    assert saved == {key: value for key, value in result.items() if key != "pareto"}
    assert saved["n_train"] == saved["n_holdout"] == 3
    assert saved["holdout"] is not None and saved["train_recheck_streams"] is not None
    assert len(read(path / "pareto.csv")) == len(result["pareto"])
    resumed = optimize.run_study(dev_small, n_trials=2, holdout=0.5, out_dir=path)
    after = read(path / "trials.csv")
    assert len(after) == resumed["n_trials_total"] == 5
    for before, later in zip(rows, after[:3]):
        assert {k: v for k, v in before.items() if k not in ("is_pareto", "duplicate_of")} == {
            k: v for k, v in later.items() if k not in ("is_pareto", "duplicate_of")}


def test_run_study_continuation(dev_small, tmp_path):
    optimize.run_study(dev_small, 5, 0.5, tmp_path / "once")
    optimize.run_study(dev_small, 3, 0.5, tmp_path / "split")
    optimize.run_study(dev_small, 2, 0.5, tmp_path / "split")
    once = read(tmp_path / "once" / "trials.csv")
    split = read(tmp_path / "split" / "trials.csv")
    columns = ("number", *optimize.SPACE, "mean_workload", "premature_rate")
    assert [tuple(row[key] for key in columns) for row in once] == [
        tuple(row[key] for key in columns) for row in split]
    assert (tmp_path / "split" / "sampler-v0.pkl").exists()


def test_run_study_duplicate(dev_small, tmp_path, monkeypatch):
    path = tmp_path / "duplicate"
    optimize.run_study(dev_small, 1, 0.5, path)
    first = read(path / "trials.csv")[0]
    params = {name: type(choices[0])(first[name])
              for name, choices in optimize.SPACE.items()}
    study = optuna.load_study(study_name="v0", storage="sqlite:///" +
                              (path / "study.db").as_posix())
    study.enqueue_trial(params)
    evaluate = optimize.evaluate
    reps = []

    def track_evaluate(dev, params, rep, master_seed, data_rep=None):
        reps.append(rep)
        return evaluate(dev, params, rep, master_seed, data_rep)

    monkeypatch.setattr(optimize, "evaluate", track_evaluate)
    result = optimize.run_study(dev_small, 1, 0.5, path, fresh_sampler=True)
    assert result["n_evaluated"] == 1 and result["n_duplicates"] == 1
    assert len([r for r in read(path / "reviews.csv") if r["phase"] == "train"]) == 3
    assert sum(int(r["multiplicity"]) for r in read(path / "pareto.csv")) == 2
    rows = read(path / "trials.csv")
    assert len(rows) == 2
    assert rows[0]["duplicate_of"] == ""
    assert rows[1]["duplicate_of"] == "0"
    for key in (*optimize.SPACE, "mean_workload", "premature_rate", "pi_hat",
                "lcl95", "mean_sensitivity", "n_reviews"):
        assert rows[1][key] == rows[0][key]
    assert reps == [0, 1, 1]


def test_run_study_saves_sampler_on_error(dev_small, tmp_path):
    def interrupt(study, trial):
        raise RuntimeError("interrupted after trial")

    path = tmp_path / "interrupted"
    with pytest.raises(RuntimeError, match="interrupted after trial"):
        optimize._run_study(dev_small, 2, 0, path, optimize.MASTER_SEED,
                            "v0", optimize.MASTER_SEED, callbacks=(interrupt,))
    assert (path / "sampler-v0.pkl").exists()
    optimize.run_study(dev_small, 1, 0, path, sampler_seed=42)
    optimize.run_study(dev_small, 2, 0, tmp_path / "once")
    assert read(path / "trials.csv") == read(tmp_path / "once" / "trials.csv")


def test_empty_study_and_no_holdout(dev_small, tmp_path):
    result = optimize.run_study(dev_small, 0, 0, tmp_path / "empty")
    assert result["selection"]["record"] is None
    assert result["holdout"] is result["train_recheck_streams"] is None
    assert result["pareto"] == []
    result = optimize.run_study(dev_small, 1, 0, tmp_path / "no_holdout")
    assert result["selection"]["record"] is not None
    assert result["holdout"] is None
    assert result["train_recheck_streams"] is not None
    assert result["train_recheck_data"] is not None


@pytest.mark.parametrize("holdout", [-0.1, 1, 0.01, 0.99])
def test_invalid_split(dev_small, tmp_path, holdout):
    with pytest.raises(ValueError):
        optimize.run_study(dev_small, 0, holdout, tmp_path / "invalid")


def test_main(tmp_path, capsys):
    path = tmp_path / "cli"
    optimize.main(["--k", "6", "--trials", "2", "--holdout", "0.5", "--out", str(path),
                   "--n-min", "300", "--n-max", "600", "--draws", "2000"])
    output = capsys.readouterr().out
    assert optimize.MIN_REVIEWS_FOR_GUARANTEE == 29
    assert "warning: 3 training reviews cannot satisfy" in output
    assert "selected adaptive configuration" in output
    assert "trial 0:" in output and "trial 1:" in output
    assert "train_recheck_streams:" in output and "holdout:" in output
    assert str(path) in output
    for filename in ("dev_set.csv", "study.db", "trials.csv", "pareto.csv", "selected.json"):
        assert (path / filename).exists()


@pytest.mark.parametrize("change", ["dev", "sampler", "seed", "draws", "holdout"])
def test_fingerprint_mismatch(dev_small, tmp_path, change):
    optimize.run_study(dev_small, 1, 0.5, tmp_path)
    before = {name: (tmp_path / name).read_bytes() for name in
              ("dev_set.csv", "manifest.json", "sampler-v0.pkl")}
    kwargs = {"dev": dev_small, "n_trials": 1, "holdout": 0.5, "out_dir": tmp_path}
    if change == "dev":
        kwargs["dev"] = dev_small[:5]
    elif change == "sampler":
        kwargs["sampler"] = "grid"
    elif change == "seed":
        kwargs["master_seed"] = 42
    elif change == "draws":
        kwargs["dev"] = [replace(s, draws=1000) for s in dev_small]
    else:
        kwargs["holdout"] = 0
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        optimize.run_study(**kwargs)
    assert len(read(tmp_path / "dev_set.csv")) == 6
    assert all((tmp_path / name).read_bytes() == data for name, data in before.items())


@pytest.mark.parametrize("field,value", [("n_trials", -1), ("optuna_version", "old")])
def test_sampler_checkpoint(dev_small, tmp_path, field, value):
    optimize.run_study(dev_small, 1, 0.5, tmp_path)
    path = tmp_path / "sampler-v0.pkl"
    saved = pickle.loads(path.read_bytes())
    assert saved["n_trials"] == 1
    assert saved["optuna_version"] == optuna.__version__
    saved[field] = value
    path.write_bytes(pickle.dumps(saved))
    with pytest.raises(ValueError, match="fresh_sampler"):
        optimize.run_study(dev_small, 1, 0.5, tmp_path)
    result = optimize.run_study(dev_small, 1, 0.5, tmp_path, fresh_sampler=True)
    assert result["provenance"]["fresh_sampler"] is True


def test_grid_and_exports(dev_small, tmp_path):
    sequences = []
    for dirname in ("first", "second"):
        path = tmp_path / dirname
        result = optimize.run_study(dev_small, 6, 0.5, path, sampler="grid")
        trials = read(path / "trials.csv")
        assert all(not r["duplicate_of"] for r in trials)
        assert all(r["c2"] == str(BASE.c2) for r in trials)
        sequences.append([tuple(r[k] for k in optimize.SPACE) for r in trials])
        assert result["n_requested"] == result["n_new_trials"] == 6
        assert result["n_evaluated"] + result["n_duplicates"] == result["n_complete"]
        assert result["n_unique_configs"] <= result["n_complete"]
        assert result["n_feasible_unique"] == result["selection"]["n_feasible"]
        reviews = read(path / "reviews.csv")
        assert {r["phase"] for r in reviews} == {
            "train", "holdout", "train_recheck_streams", "train_recheck_data", "holdout_arms"}
        assert sum(r["phase"] == "train" for r in reviews) == result["n_evaluated"] * 3
        assert all(r["rep"] == "0" for r in reviews if r["phase"] == "holdout")
        assert all(r["rep"] == "1" and r["data_rep"] == "0"
                   for r in reviews if r["phase"] == "train_recheck_streams")
        assert len(result["holdout_arms"]) == len(ARMS)
        adaptive = next(r for r in result["holdout_arms"] if r["arm"] == "adaptive_stratified")
        assert all(result["holdout"][k] == v for k, v in adaptive.items() if k != "arm")
        assert "rows" not in json.dumps(result)
        manifest = json.loads((path / "manifest.json").read_text())
        assert manifest == result["provenance"]
        for row in trials:
            assert int(row["train_feasible"]) == int(float(row["lcl95"]) > optimize.GUARANTEE)
    assert sequences[0] == sequences[1]

"""Synthetic external application of the existing read-depth rules."""

import gzip
import json
from types import SimpleNamespace

import numpy as np
import pytest

from tiab_sim import readdepth as rd
from test_readdepth import files


def frozen(files, tmp_path, fit=False):
    args, criteria, out, records = files
    rd.main(["depth", *args, "--criteria-lengths", str(criteria)])
    if fit:
        rd.main(["fit", *args, "--boot", "10"])
    rules = tmp_path / "rules.json"
    command = ["freeze", "--scores", args[1], "--out", str(out), "--rules", str(rules)]
    rd.main(command)
    return command, rules, json.loads(rules.read_text(encoding="utf-8"))


def test_freeze_matches_fit_and_refuses_changes(files, tmp_path):
    command, path, doc = frozen(files, tmp_path, fit=True)
    rows = [r for r in rd._csv(files[2] / "rounds.csv") if r["split"] == r["window"] == "0"]
    assert doc["matches_rounds_csv"] is True
    assert doc["review_ids"] == sorted({r["review"] for r in files[3]})
    for rule, row in zip(doc["rules"], rows):
        assert rule["candidate"] == row["candidate"]
        assert str(rule["value"]) == row["value"]
        assert rule["model"] is not None
    before = path.read_bytes()
    rd.main(command)
    assert path.read_bytes() == before
    doc["threshold"] = .4
    rd._json(path, doc)
    with pytest.raises(ValueError, match="rules file differs"):
        rd.main(command)
    rounds = rd._csv(files[2] / "rounds.csv")
    rounds[0]["candidate"] = "different"
    rd._write(files[2] / "rounds.csv", rounds)
    target = tmp_path / "not-written.json"
    with pytest.raises(ValueError, match="rounds.csv"):
        rd.main(command[:-1] + [str(target)])
    assert not target.exists()


@pytest.mark.parametrize("field", ["threshold", "master_seed"])
def test_apply_identity_refusal(files, tmp_path, field):
    _, path, doc = frozen(files, tmp_path)
    doc[field] += 1
    rd._json(path, doc)
    with pytest.raises(ValueError, match="differs"):
        rd.main(["apply", "--rules", str(path), "--scores", files[0][1],
                 "--criteria-lengths", str(files[1]), "--out", str(tmp_path / "apply")])


def test_apply_frozen_model_label_independence_and_overlap(files, tmp_path):
    _, path, doc = frozen(files, tmp_path)
    assert doc["matches_rounds_csv"] is None
    command = ["apply", "--rules", str(path), "--scores", files[0][1],
               "--criteria-lengths", str(files[1]), "--out", str(tmp_path / "apply")]
    with pytest.raises(ValueError, match="overlap"):
        rd.main(command)
    # Exercise coefficients at an interior depth, independent of calibration sample size.
    for rule in doc["rules"]:
        rule.update(candidate="A2", value=0., model=dict(mean=[0.] * 6, scale=[1.] * 6,
                                                       coef=[0.] * 7))
    rd._json(path, doc)
    score_path, criteria = tmp_path / "new.gz", tmp_path / "new.csv"
    criteria.write_text("review,chars\n" + "".join(f"new_r{i},100\n" for i in range(12)), encoding="utf-8")
    command[command.index("--scores") + 1] = str(score_path)
    command[command.index("--criteria-lengths") + 1] = str(criteria)
    observed = []
    for change_labels in (False, True):
        with gzip.open(score_path, "wt", encoding="utf-8") as handle:
            for original in files[3]:
                row = dict(original, review="new_" + original["review"])
                if change_labels:
                    row["label"] = 0
                handle.write(json.dumps(row) + "\n")
        rd.main(command)
        rows = rd._csv(tmp_path / "apply" / "reviews.csv")
        observed.append([r["read_n"] for r in rows])
        scores = rd._scores(score_path)
        ds = rd._datasets(scores, SimpleNamespace(threshold=.3, master_seed=rd.MASTER_SEED))
        features = {r["review"]: r for r in rd.depth_rows(scores, ds, {r: 100 for r in scores})}
        model = rd.QuantileFit(np.zeros(6), np.ones(6), np.zeros(7))
        for row in rows:
            assert int(row["read_n"]) == rd.candidate_depth("A2", 0., features[row["review"]],
                                                         scores[row["review"]], model)
    assert observed[0] == observed[1]
    assert "4" in observed[0]


@pytest.mark.parametrize("field", ["scores_sha256", "criteria_lengths_sha256", "threshold"])
def test_freeze_gate_checks(files, tmp_path, field):
    command, _, _ = frozen(files, tmp_path)
    gate_path = files[2] / "gate.json"
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    gate[field] = "different"
    rd._json(gate_path, gate)
    extra = ["--criteria-lengths", str(files[1])] if field == "criteria_lengths_sha256" else []
    with pytest.raises(ValueError, match="differs|differ"):
        rd.main(command + extra)

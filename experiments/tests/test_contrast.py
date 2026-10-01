import csv
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from tiab_exp import contrast, dataset


def record(review, key, label, label_ta, p, has_abstract=True):
    return dict(id=f"{review}:{key}", review=review, label=label, label_ta=label_ta,
                p=p, has_abstract=has_abstract, status="no_output" if p is None else "ok")


def files(tmp_path, a, b):
    paths = tmp_path / "a.jsonl.gz", tmp_path / "b.jsonl.gz"
    for path, rows in zip(paths, (a, b)):
        path.write_bytes(dataset.gzip_lines(rows))
    return paths


def run(tmp_path, a, b, name="out", **kwargs):
    paths = files(tmp_path, a, b)
    return contrast.contrast(*paths, "A", "B", tmp_path / name, **kwargs)


def select(rows, **keys):
    return next(row for row in rows if all(row[key] == value for key, value in keys.items()))


def example():
    # Final positives per review: 1,2,1; TA positives: 2,3,1; sizes: 3,4,2.
    # A finds final 1,1,0 / TA 2,1,0; B finds final 0,2,1 / TA 1,3,1.
    a, b = [], []
    specs = [([1, 0, 0], [1, 1, 0], [1, 1, 0], [0, 1, 0]),
             ([1, 1, 0, 0], [1, 1, 1, 0], [1, 0, 0, 0], [1, 1, 1, 0]),
             ([1, 0], [1, 0], [0, 0], [1, 1])]
    for rid, (labels, ta, pa, pb) in enumerate(specs):
        for i, (label, label_ta, x, y) in enumerate(zip(labels, ta, pa, pb)):
            a.append(record(str(rid), i, label, label_ta, x))
            b.append(record(str(rid), i, label, label_ta, y))
    return a, b


def test_hand_computed(tmp_path):
    per, summary, _ = run(tmp_path, *example())
    for target, expected in (("final", (.5, .75, .25, .5, 2 / 3, 1 / 6, 2, 1, -1)),
                             ("ta", (.5, 5 / 6, 1 / 3, 4 / 9, 5 / 6, 7 / 18, 3, 1, -2))):
        # Pooled TP/R: final A=2/4,B=3/4; TA A=3/6,B=5/6.
        # Review means: final A=(1+.5+0)/3,B=(0+1+1)/3;
        # TA A=(1+1/3+0)/3,B=(.5+1+1)/3. A loses one success; B gains two.
        row = select(summary, stratum="all", view="model", target=target)
        fields = ("pooled_sensitivity_a", "pooled_sensitivity_b", "pooled_sensitivity_diff",
                  "mean_sensitivity_a", "mean_sensitivity_b", "mean_sensitivity_diff", "fn_a", "fn_b", "fn_diff")
        assert [row[field] for field in fields] == pytest.approx(expected)
        assert row["pi95_a"] == pytest.approx(1 / 3)
        assert row["pi95_b"] == pytest.approx(2 / 3)
        assert row["flips_a95_below_b"] == 1
        assert row["flips_b95_below_a"] == 2
        assert row["n_reviews"] == row["n_evaluable"] == 3
        # A sends 3/9, B 6/9: ratio 2, difference 1/3.
        # Review means are 11/36 and 25/36: ratio 25/11, difference 7/18.
        assert row["positives_a"] == 3 and row["positives_b"] == 6
        assert row["pooled_positive_share_ratio"] == 2
        assert row["pooled_positive_share_diff"] == pytest.approx(1 / 3)
        assert row["mean_positive_share_a"] == pytest.approx(11 / 36)
        assert row["mean_positive_share_b"] == pytest.approx(25 / 36)
        assert row["mean_positive_share_ratio"] == pytest.approx(25 / 11)
        assert row["mean_positive_share_diff"] == pytest.approx(7 / 18)
    assert select(per, review="1", view="model", target="final")["sensitivity_a"] == .5
    assert select(per, review="1", view="model", target="ta")["sensitivity_a"] == pytest.approx(1 / 3)


def test_views_and_paired_restriction(tmp_path):
    a = [record("r", 0, 1, 1, None), record("r", 1, 1, 1, .1, False),
         record("r", 2, 0, 1, .8), record("r", 3, 0, 0, .2)]
    b = [dict(row, p=.9 if i == 0 else None if i == 2 else row["p"]) for i, row in enumerate(a)]
    per, summary, manifest = run(tmp_path, a, b)
    model = select(per, view="model", target="final")
    assert model["n_a"] == model["n_b"] == 3
    assert model["excluded_a"] == model["excluded_b"] == 1
    assert model["paired_lost_a"] == model["paired_lost_b"] == 1
    assert model["paired_n"] == 2
    assert model["sensitivity_a"] == 0 and model["sensitivity_b"] == .5
    assert model["paired_sensitivity_a"] == model["paired_sensitivity_b"] == model["sensitivity_diff"] == 0
    assert select(summary, stratum="all", view="model", target="final")["pooled_sensitivity_diff"] == 0
    forced = select(per, view="forced_no_output", target="final")
    assert forced["n_a"] == 4 and forced["tp_a"] == 1 and forced["sensitivity_a"] == .5
    all_forced = select(per, view="forced_all", target="final")
    assert all_forced["tp_a"] == 2 and all_forced["sensitivity_a"] == 1
    assert all_forced["paired_lost_a"] == all_forced["excluded_a"] == 0
    assert manifest["no_output_a"] == manifest["no_output_b"] == 1


def test_auc_ties(tmp_path):
    a = [record("r", i, label, label, .5) for i, label in enumerate([1, 1, 0, 0])]
    b = [dict(row, p=p) for row, p in zip(a, [.9, .5, .5, .1])]
    # Four positive-negative pairs: wins 1+1+0.5+1 = 3.5; AUC=3.5/4.
    per, summary, _ = run(tmp_path, a, b)
    assert all(row["auc_a"] == row["auc_ta_a"] == .5 for row in per)
    assert all(row["auc_b"] == row["auc_ta_b"] == .875 for row in per)
    assert select(summary, stratum="all", view="model", target="ta")["median_auc_diff"] == .375


def test_kappa(tmp_path):
    # nn=2,np=1,pn=1,pp=2: observed=4/6, expected=1/2; kappa=1/3.
    a = [record("r", i, 0, 0, p) for i, p in enumerate([0, 0, 0, 1, 1, 1])]
    b = [dict(row, p=p) for row, p in zip(a, [0, 0, 1, 0, 1, 1])]
    per, summary, _ = run(tmp_path, a, b)
    assert per[0]["kappa"] == pytest.approx(1 / 3)
    assert per[0]["discordant"] == 2
    assert summary[0]["pooled_kappa"] == pytest.approx(1 / 3)
    identical, _, _ = run(tmp_path, a, a, name="identical")
    assert identical[0]["kappa"] == 1


def test_undefined_blank(tmp_path, capsys):
    a = [record("r", 0, 0, 0, .1), record("empty", 0, 0, 1, None)]
    per, summary, _ = run(tmp_path, a, a)
    assert select(per, review="r", view="model", target="final")["sensitivity_a"] is None
    assert select(per, review="empty", view="model", target="ta")["positive_share_a"] is None
    row = select(summary, stratum="all", view="model", target="final")
    for field in ("pooled_sensitivity_a", "mean_sensitivity_diff", "pi95_a", "pi95_lower_a",
                  "pooled_sensitivity_diff_low", "mean_sensitivity_diff_high", "pooled_positive_share_ratio", "pooled_kappa"):
        assert row[field] is None
    for filename, expected in (("per_review.csv", per), ("summary.csv", summary)):
        with open(tmp_path / "out" / filename, encoding="utf-8", newline="") as handle:
            actual = list(csv.DictReader(handle))
        for got, wanted in zip(actual, expected):
            for field, value in wanted.items():
                if value is None:
                    assert got[field] == ""
    md = (tmp_path / "out/summary.md").read_text(encoding="utf-8")
    fields = [field for field in summary[0] if field != "stratum"]
    md_rows = [line.split(" | ") for line in md.splitlines() if line.startswith("| model |")]
    first = md_rows[0]
    for i, field in enumerate(fields):
        if row[field] is None:
            assert first[i].strip(" |") == ""
    for path in (tmp_path / "out").iterdir():
        assert "nan" not in path.read_text(encoding="utf-8").lower()
    stdout = capsys.readouterr().out
    assert "## all" in stdout and "## r_final" not in stdout


def test_bootstrap_seed_and_pairing(tmp_path):
    # Vary denominators so percentile endpoints are sensitive to the draw.
    a, b = [], []
    for i in range(17):
        for j in range(i + 1):
            a.append(record(str(i), j, 1, 1, int(j < i // 2)))
            b.append(record(str(i), j, 1, 1, int(j >= i // 3)))
    _, one, _ = run(tmp_path, a, b, master_seed=13)
    _, again, _ = run(tmp_path, a, b, name="again", master_seed=13)
    _, other, _ = run(tmp_path, a, b, name="other", master_seed=14)
    assert one == again
    fields = [f"{kind}_sensitivity_diff_{end}" for kind in ("pooled", "mean") for end in ("low", "high")]
    assert any(one[0][field] != other[0][field] for field in fields)
    _, identical, _ = run(tmp_path, a, a, name="identical")
    assert all(identical[0][field] == 0 for field in fields)


def test_bootstrap_draw_reused(tmp_path, monkeypatch):
    original = np.random.default_rng
    calls = []

    class RecordingRng:
        def integers(self, high, size):
            calls.append((high, size))
            return original(9).integers(high, size=size)

    def factory(seed):
        assert seed.entropy == 20260719
        assert seed.spawn_key == (contrast.zlib.crc32(b"contrast"),)
        return RecordingRng()

    monkeypatch.setattr(contrast.np.random, "default_rng", factory)
    run(tmp_path, *example())
    assert calls == [(3, (2000, 3)), (3, (2000, 3)), (0, (2000, 0))]


@pytest.mark.parametrize("field,value", [("id", "changed"), ("label", 0), ("label_ta", 0), ("has_abstract", False)])
def test_mismatch(tmp_path, field, value):
    a = [record("r", 0, 1 if field != "label_ta" else 0, 1, .5)]
    b = [dict(a[0], **{field: value})]
    with pytest.raises(ValueError, match="review r"):
        run(tmp_path, a, b)


def test_groups_and_unmatched_reviews(tmp_path):
    a, b = example()
    a += [record("only_a", 0, 1, 1, None)]
    b += [record("only_b", 0, 1, 1, None)]
    groups = tmp_path / "groups.csv"
    groups.write_text("review,group\n0,Z\n1,A\n2,A\n", encoding="utf-8")
    per, summary, manifest = run(tmp_path, a, b, groups=groups)
    assert manifest["reviews_only_a"] == ["only_a"] and manifest["reviews_only_b"] == ["only_b"]
    assert manifest["n_reviews"] == 3
    assert manifest["no_output_a"] == 1 and manifest["compared_no_output_a"] == 0
    assert manifest["inputs"]["groups"]["sha256"] == dataset.sha256(groups)
    assert {row["review"] for row in per} == {"0", "1", "2"}
    assert list(dict.fromkeys(row["stratum"] for row in summary)) == ["all", "r_final<20", "r_final>=20", "group:A", "group:Z"]
    assert select(summary, stratum="group:A", view="model", target="final")["n_reviews"] == 2
    groups.write_text("review,group\n0,Z\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing groups"):
        run(tmp_path, a, b, name="missing", groups=groups)


def test_cp_all_success_and_r_strata(tmp_path):
    a = [record(str(i), j, 1, 1, 1) for i in range(4) for j in range(20 if i == 0 else 1)]
    _, summary, _ = run(tmp_path, a, a)
    assert summary[0]["pi95_lower_a"] == pytest.approx(.05 ** (1 / 4))
    assert select(summary, stratum="r_final>=20", view="model", target="final")["n_reviews"] == 1
    assert select(summary, stratum="r_final<20", view="model", target="final")["n_reviews"] == 3


@pytest.mark.parametrize("field,value", [("id", 1), ("review", None), ("status", False),
    ("label", True), ("label_ta", 2), ("label_ta", 0), ("p", True), ("p", "0.3"),
    ("p", -1), ("p", 1.1), ("p", float("nan")), ("p", float("inf")), ("has_abstract", 1)])
def test_input_validation(tmp_path, field, value):
    path = tmp_path / "bad.gz"
    row = dict(record("r", 0, 1, 1, .5), **{field: value})
    path.write_bytes(gzip.compress((json.dumps(row) + "\n").encode()))
    with pytest.raises(ValueError, match=r"bad.gz line 1"):
        contrast.read_scores(path)


@pytest.mark.parametrize("bad_line", ["{}", "[]", "not json", None])
def test_missing_malformed_duplicate(tmp_path, bad_line):
    path = tmp_path / "bad.gz"
    line = json.dumps(record("r", 0, 1, 1, .5))
    path.write_bytes(gzip.compress((line + "\n" + (line if bad_line is None else bad_line) + "\n").encode()))
    with pytest.raises(ValueError, match=r"bad.gz line 2"):
        contrast.read_scores(path)


def test_empty_inputs_and_nonempty_output(tmp_path):
    per, summary, _ = run(tmp_path, [], [])
    assert per == [] and summary[0]["n_reviews"] == 0
    assert summary[0]["pi95_lower_a"] is None
    with pytest.raises(ValueError, match="must be empty"):
        run(tmp_path, [], [])


def test_cli(tmp_path):
    paths = files(tmp_path, *example())
    result = subprocess.run([sys.executable, "-m", "tiab_exp.contrast", "--a", str(paths[0]),
        "--b", str(paths[1]), "--label-a", "short", "--label-b", "long", "--out", str(tmp_path / "cli"),
        "--threshold", "0.5", "--master-seed", "10"], cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "PYTHONUTF8": "1"}, capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    assert "## all" in result.stdout
    manifest = json.loads((tmp_path / "cli/manifest.json").read_text(encoding="utf-8"))
    assert manifest["label_a"] == "short" and manifest["label_b"] == "long"
    assert manifest["threshold"] == .5 and manifest["master_seed"] == 10
    assert manifest["inputs"]["a"]["sha256"] == dataset.sha256(paths[0])
    assert manifest["git_revision"] and set(manifest["versions"]) == {"numpy", "scipy", "Python"}

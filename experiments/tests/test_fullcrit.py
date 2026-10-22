"""Synthetic build, freeze and ledger checks for full criteria."""

import json

import pytest

from tiab_exp import dataset, fullcrit, prompt


def make_inputs(tmp_path):
    root = tmp_path / "results"
    p = fullcrit.paths(root)
    reviews, records, prompts, scores = [], [], [], []
    for rid in ("a", "b"):
        rows = [dataset.record(rid, str(i), "title", "abstract", ta, label)
                for i, (ta, label) in enumerate([(1, 1), (1, 1), (1, 0), (0, 0), (None, 0)])]
        long = "Objectives: Test\n\nTypes of studies: Trials" if rid == "a" else "Types of studies: Trials"
        reviews.append(dict(review=rid, criteria=dict(long=long), criteria_parts_missing=dict(long=["missing"]),
                            meta={}, **dataset.counts(rows)))
        records.extend(rows)
        text = prompt.instruction("v1.13", long)
        prompts.append(dict(review=rid, variant="long", prompt_version="v1.13", instruction=text,
                            instruction_sha256=dataset.text_hash(text)))
        scores.extend(dict(r, status="ok", p=0.1 if r["id"] != "a:1" else 0.9) for r in rows)
    dataset.write(p["data"], "external61", "test", {}, reviews, records, label_ta_nullable=True)
    for key, rows in (("prompts", prompts), ("scores", scores),
                      ("p4e", [dict(review=r, text="Full criteria " + r) for r in ("a", "b")]),
                      ("judgments", [dict(review=r, applies=r == "a") for r in ("a", "b")])):
        p[key].parent.mkdir(parents=True, exist_ok=True)
        if str(p[key]).endswith(".gz"):
            p[key].write_bytes(dataset.gzip_lines(rows))
        else:
            p[key].write_text("".join(dataset.encode(r) + "\n" for r in rows), encoding="utf-8")
    return root, p


def build_fixture(tmp_path):
    root, p = make_inputs(tmp_path)
    data, member, sample = fullcrit.build(tmp_path / "data", tmp_path / "frozen", root, total=2)
    return data, member, sample, root, p


def test_full_keeps_only_objectives_and_appends_xml():
    long = "Types of studies: Trials\n\nObjectives: Test\ncontinued\n\nTypes of participants: Adults"
    assert fullcrit.with_full(long, "XML") == "Objectives: Test\ncontinued\n\nXML"
    assert fullcrit.with_full("Types of studies: Trials", "XML") == "XML"


def test_build_disjoint_sets_variants_and_reuse(tmp_path):
    data, member, sample, root, p = build_fixture(tmp_path)
    assert data.manifest["counts"]["records"] == 8
    assert data.manifest["criteria_variants"] == ["long", "long_full"]
    t1 = {rid for rid, m in member.items() if m["set"] == "T1"}
    t2 = {rid for rid, m in member.items() if m["set"] == "T2"}
    assert len(t1) == len(t2) == 4
    assert not t1 & t2
    assert all(rid.endswith((":0", ":1")) for rid in t1)
    assert data.reviews["a"]["criteria"]["long_full"] == "Objectives: Test\n\nFull criteria a"
    assert data.reviews["b"]["criteria"]["long_full"] == "Full criteria b"
    source = data.manifest["source"]
    assert source["no_objectives"] == ["b"]
    assert source["p4e_sha256"] == dataset.sha256(p["p4e"])
    for rid, review in data.reviews.items():
        assert source["long_full_sha256"][rid] == dataset.text_hash(review["criteria"]["long_full"])
        assert review["criteria_parts_missing"] == dict(long=["missing"], long_full=["missing"])
    again = fullcrit.build(data.path, tmp_path / "frozen", root, total=2)
    assert again[1:] == (member, sample)
    assert (tmp_path / "frozen/t2_sample.json").exists()


def frame():
    return {s: {"a": [f"a:{s}{i}" for i in range(30)], "b": [f"b:{s}{i}" for i in range(10)]}
            for s in fullcrit.STRATA}


def test_t2_draw_and_freezing(tmp_path):
    allocation, ids = fullcrit.draw_t2(frame(), 20)
    assert (allocation, ids) == fullcrit.draw_t2(frame(), 20)
    assert allocation["ta_pos"] == {"a": 15, "b": 5}
    path = tmp_path / "t2_sample.json"
    saved = fullcrit.frozen_t2(path, frame(), {"source": "hash"}, 20)
    stamp = path.read_bytes()
    assert fullcrit.frozen_t2(path, frame(), {"source": "hash"}, 20) == saved
    assert path.read_bytes() == stamp
    with pytest.raises(ValueError, match="different size"):
        fullcrit.frozen_t2(path, frame(), {"source": "hash"}, 21)
    with pytest.raises(ValueError, match="different source"):
        fullcrit.frozen_t2(path, frame(), {"source": "changed"}, 20)
    larger = frame()
    larger["ta_pos"]["b"] += [f"b:extra{i}" for i in range(40)]
    with pytest.raises(ValueError, match="allocation differs"):
        fullcrit.frozen_t2(path, larger, {"source": "hash"}, 20)
    saved["ids"]["ta_pos"]["a"][0] = "unknown"
    dataset.json_write(path, saved)
    with pytest.raises(ValueError, match="outside"):
        fullcrit.frozen_t2(path, frame(), {"source": "hash"}, 20)


def test_membership_refuses_changes(tmp_path):
    data, member, _, _, _ = build_fixture(tmp_path)
    path = tmp_path / "frozen/membership.json"
    stamp = path.read_bytes()
    member["a:0"]["applies"] = False
    with pytest.raises(ValueError, match="differs"):
        fullcrit.write_membership(path, member, data.path)
    assert path.read_bytes() == stamp


@pytest.mark.parametrize("kind", ["missing", "outside", "empty"])
def test_build_refuses_invalid_p4e(tmp_path, kind):
    root, p = make_inputs(tmp_path)
    rows = [dict(review="a", text="text"), dict(review="b", text="text")]
    if kind == "missing":
        rows.pop()
    elif kind == "outside":
        rows.append(dict(review="outside", text="text"))
    else:
        rows[0]["text"] = ""
    p["p4e"].write_text("".join(dataset.encode(r) + "\n" for r in rows), encoding="utf-8")
    with pytest.raises(ValueError):
        fullcrit.build(tmp_path / "data", tmp_path / "frozen", root, total=2)
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("kind", ["missing", "label"])
def test_build_requires_stored_final_scores(tmp_path, kind):
    root, p = make_inputs(tmp_path)
    rows = list(dataset.json_lines(p["scores"]))
    if kind == "missing":
        rows.pop(0)
    else:
        rows[0]["label"] = 0
    p["scores"].write_bytes(dataset.gzip_lines(rows))
    with pytest.raises(ValueError, match="T1"):
        fullcrit.build(tmp_path / "data", tmp_path / "frozen", root, total=2)


def ledgers(tmp_path, data):
    a = {"a:0": ("ok", 0.1), "a:1": ("ok", 0.6), "b:0": ("failed", None), "b:1": ("ok", 0.1),
         "a:2": ("ok", 0.1), "b:2": ("ok", 0.5), "a:3": ("ok", 0.1), "b:3": ("ok", 0.1)}
    c = {"a:0": ("ok", 0.6), "a:1": ("ok", 0.1), "b:0": ("ok", 0.9), "b:1": ("no_output", None),
         "a:2": ("ok", 0.6), "b:2": ("ok", 0.5), "a:3": ("failed", None), "b:3": ("ok", 0.1)}
    runs = tmp_path / "runs"
    for variant, values in (("long", a), ("long_full", c)):
        path = runs / fullcrit.NAME / "m/direct" / variant / "ledger.jsonl"
        path.parent.mkdir(parents=True)
        rows = []
        for rid, (status, p) in values.items():
            review = rid.split(":")[0]
            instruction = prompt.instruction("v1.13", data.reviews[review]["criteria"][variant])
            rows.append(dict(key=rid, review=review, status=status, p=p, criteria=variant,
                             prompt_version="v1.13", instruction_sha256=dataset.text_hash(instruction)))
        path.write_text("".join(dataset.encode(r) + "\n" for r in rows), encoding="utf-8")
    return runs


def test_summary_counts_and_outputs(tmp_path, capsys):
    data, _, _, _, _ = build_fixture(tmp_path)
    runs = ledgers(tmp_path, data)
    tables = fullcrit.summarize(data.path, runs, tmp_path / "frozen", tmp_path / "out", True, reps=100)
    groups = {r["group"]: r for r in tables["t1_groups.csv"][1]}
    all_rows = groups["all"]
    assert (all_rows["n"], all_rows["a_ok"], all_rows["c_ok"]) == (4, 3, 3)
    assert (all_rows["a_pos"], all_rows["c_pos"], all_rows["rescued"], all_rows["lost"]) == (1, 2, 1, 1)
    assert (all_rows["a_novalue"], all_rows["c_novalue"]) == (1, 1)
    assert groups["applies=false"]["c_neg"] == 0
    neg = tables["t1_stored_negative.csv"][1][0]
    assert (neg["n"], neg["a_pos"], neg["c_pos"]) == (3, 0, 2)
    noise = tables["flips.csv"][1]
    assert (noise[0]["compared"], noise[0]["flips"], noise[0]["a_novalue"]) == (3, 0, 1)
    assert noise[1]["compared"] == 2
    strata = tables["t2_strata.csv"][1]
    assert strata[0]["diff"] == 0.5
    assert strata[0]["diff_low"] <= strata[0]["diff_high"]
    assert strata[1]["paired"] == 1
    assert strata[1]["c_novalue"] == 1
    assert len(tables["status_counts.csv"][1]) == 7
    manifest = json.loads((tmp_path / "out/manifest.json").read_text(encoding="utf-8"))
    assert manifest["bootstrap"]["spawn_name"] == "posthoc-fullcrit-boot"
    assert manifest["ledgers"]["long"]["sha256"]
    assert "t1_groups.csv" in capsys.readouterr().out
    assert all((tmp_path / "out" / name).exists() for name in tables)


def test_summary_refuses_wrong_prompt_hash(tmp_path):
    data, _, _, _, _ = build_fixture(tmp_path)
    runs = ledgers(tmp_path, data)
    path = runs / fullcrit.NAME / "m/direct/long/ledger.jsonl"
    rows = list(dataset.json_lines(path))
    rows[0]["instruction_sha256"] = "0" * 64
    path.write_text("".join(dataset.encode(r) + "\n" for r in rows), encoding="utf-8")
    with pytest.raises(ValueError, match="instruction hash"):
        fullcrit.summarize(data.path, runs, tmp_path / "frozen", tmp_path / "out", reps=10)

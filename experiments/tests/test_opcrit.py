"""Synthetic checks for the post hoc operational-criteria experiment (build helpers and summarize)."""

import json
import re
from pathlib import Path

import pytest

from tiab_exp import dataset, opcrit, prompt

PLAN = Path(__file__).resolve().parents[2] / "docs" / "posthoc_operational_criteria_plan.md"


def test_rule_is_the_fenced_sentence_of_the_plan():
    section = PLAN.read_text(encoding="utf-8").split("## 3.", 1)[1].split("## 4.", 1)[0]
    fenced = re.findall(r"```\n(.*?)\n```", section, re.S)
    assert fenced == [opcrit.RULE]
    assert "\n" not in opcrit.RULE
    assert opcrit.RULE_SHA256 == dataset.text_hash(opcrit.RULE)


def test_oprule_variant_is_long_plus_blank_line_and_rule():
    assert opcrit.with_rule("LONG") == "LONG\n\n" + opcrit.RULE


def test_criteria_recovery_round_trips():
    criteria = "### Objectives\nTo test\n\n### Participants\nAdults"
    instruction = prompt.instruction("v1.13", criteria)
    assert opcrit.recover_criteria(instruction) == criteria
    prompts = {"r1": (instruction, dataset.text_hash(instruction))}
    assert opcrit.recovered_criteria(prompts, ["r1"]) == {"r1": criteria}


def test_tampered_instruction_hash_raises():
    instruction = prompt.instruction("v1.13", "criteria")
    with pytest.raises(ValueError, match="own hash"):
        opcrit.recovered_criteria({"r1": (instruction, "0" * 64)}, ["r1"])
    with pytest.raises(ValueError, match="re-render"):
        opcrit.check_rendered("r1", "criteria changed", dataset.text_hash(instruction))
    with pytest.raises(ValueError, match="template"):
        opcrit.recover_criteria("not a rendered instruction")
    with pytest.raises(ValueError, match="no stored prompt"):
        opcrit.recovered_criteria({}, ["r1"])


def test_vembye_criteria_check_uses_the_stored_hash():
    reviews = {"r1": {"criteria": {"long": "abc"}}}
    good = {"r1": (None, dataset.text_hash(prompt.instruction("v1.13", "abc")))}
    opcrit.check_vembye_criteria(reviews, good)
    with pytest.raises(ValueError):
        opcrit.check_vembye_criteria(reviews, {"r1": (None, "1" * 64)})


def test_allocation_is_exact_proportional_and_capped():
    sizes = {"a": 1000, "b": 300, "c": 5, "d": 0}
    result = opcrit.allocate(sizes, 100)
    assert sum(result.values()) == 100
    assert all(result[r] <= sizes[r] for r in sizes)
    assert result["d"] == 0
    assert abs(result["a"] - 100 * 1000 / 1305) < 1
    assert abs(result["b"] - 100 * 300 / 1305) < 1
    assert opcrit.allocate({"a": 3, "b": 3}, 6) == {"a": 3, "b": 3}
    with pytest.raises(ValueError):
        opcrit.allocate({"a": 3}, 4)


def make_frame():
    return {"ta_pos": {"a": [f"a:p{i}" for i in range(30)], "b": [f"b:p{i}" for i in range(10)]},
            "ta_neg": {"a": [f"a:n{i}" for i in range(50)], "b": [f"b:n{i}" for i in range(50)]}}


def test_draw_is_deterministic_without_replacement_and_in_stratum():
    first = opcrit.draw_s3(make_frame(), 20)
    second = opcrit.draw_s3(make_frame(), 20)
    assert first == second
    allocation, chosen = first
    for stratum in opcrit.STRATA:
        assert sum(allocation[stratum].values()) == 20
        flat = [i for ids in chosen[stratum].values() for i in ids]
        assert len(flat) == len(set(flat)) == 20
        assert set(flat) <= {i for ids in make_frame()[stratum].values() for i in ids}
        assert all(len(chosen[stratum][r]) == allocation[stratum][r] for r in allocation[stratum])
    assert allocation["ta_pos"] == {"a": 15, "b": 5}


def test_frame_excludes_finals_and_missing_ta():
    rows = [dict(id="a:1", review="a", label=0, label_ta=1), dict(id="a:2", review="a", label=0, label_ta=0),
            dict(id="a:3", review="a", label=0, label_ta=None), dict(id="a:4", review="a", label=1, label_ta=1)]
    assert opcrit.s3_frame(rows) == {"ta_pos": {"a": ["a:1"]}, "ta_neg": {"a": ["a:2"]}}


def test_frozen_sample_is_reused_and_source_mismatch_raises(tmp_path):
    path = tmp_path / "s3_sample.json"
    files = {"records.jsonl.gz": "x" * 64}
    saved = opcrit.frozen_s3(path, make_frame(), files, 20)
    assert path.exists()
    stamp = path.read_bytes()
    # a larger frame would draw differently; the saved sample must be returned untouched
    other = {s: {r: ids + [r + ":extra"] for r, ids in by.items()} for s, by in make_frame().items()}
    again = opcrit.frozen_s3(path, other, files, 20)
    assert again == saved
    assert path.read_bytes() == stamp
    with pytest.raises(ValueError, match="different source files"):
        opcrit.frozen_s3(path, make_frame(), {"records.jsonl.gz": "y" * 64}, 20)


@pytest.mark.parametrize("count,expected", [(4, "le5"), (5, "le5"), (6, "between"), (14, "between"), (15, "ge15")])
def test_reading_guide_bands(count, expected):
    assert opcrit.band(count) == expected


def test_decision_treats_non_ok_as_no_value():
    assert opcrit.decision(None) is None
    assert opcrit.decision(dict(status="failed", p=None)) is None
    assert opcrit.decision(dict(status="no_output", p=None)) is None
    assert opcrit.decision(dict(status="ok", p=0.29)) == 0
    assert opcrit.decision(dict(status="ok", p=0.3)) == 1


def rec(rid, **member):
    return dict(id=rid, review=member.pop("review", "r1"), a=member.pop("a"), b=member.pop("b"),
                a_status="ok", b_status="ok", a_p=0.0, m=member)


def test_group_row_counts_rescued_lost_and_no_value_separately():
    recs = [rec("1", a=0, b=1), rec("2", a=1, b=0), rec("3", a=1, b=1), rec("4", a=0, b=0),
            rec("5", a=None, b=1), rec("6", a=0, b=None)]
    row = opcrit.group_row("g", recs, reps=50)
    assert (row["n"], row["a_ok"], row["b_ok"]) == (6, 5, 5)
    assert (row["a_pos"], row["b_pos"], row["b_neg"]) == (2, 3, 2)
    assert (row["a_novalue"], row["b_novalue"], row["paired"]) == (1, 1, 4)
    assert (row["rescued"], row["lost"]) == (1, 1)
    assert row["share_a"] == row["share_b"] == 0.5
    assert row["diff"] == 0


def test_bootstrap_returns_an_ordered_interval_and_is_reproducible():
    per_review = {f"r{i}": (10, 3, 3 + i % 4) for i in range(12)}
    low, high = opcrit.bootstrap_diff(per_review, 500)
    assert low <= high
    assert (low, high) == opcrit.bootstrap_diff(per_review, 500)
    assert opcrit.bootstrap_diff({}, 10) == (None, None)
    assert opcrit.bootstrap_diff({"r": (0, 0, 0)}, 10) == (None, None)


def test_flips_compare_a_with_the_stored_p():
    recs = [rec("1", a=1, b=1, set="S1", orig_p=0.1, orig_status="ok"),
            rec("2", a=0, b=1, set="S1", orig_p=0.1, orig_status="ok"),
            rec("3", a=0, b=1, set="S2", orig_p=0.9, orig_status="ok"),
            rec("4", a=1, b=1, set="S2", orig_p=None, orig_status="failed"),
            rec("5", a=None, b=1, set="S2", orig_p=0.9, orig_status="ok")]
    summary, listing = opcrit.flips(recs)
    s1, s2 = summary
    assert (s1["compared"], s1["flips"], s1["stored_neg_a_pos"]) == (2, 1, 1)
    assert (s2["compared"], s2["flips"], s2["stored_pos_a_neg"]) == (1, 1, 1)
    assert (s2["stored_novalue"], s2["a_novalue"]) == (1, 1)
    assert [r["id"] for r in listing] == ["1", "3"]


def make_fixture(tmp_path, a_rows, b_rows):
    """Dataset with two reviews, a membership file and A/B ledgers (rows: id -> (status, p))."""
    reviews, records, member = [], [], {}
    layout = {"r1": [("1", "S1", "count"), ("2", "S1", "count"), ("3", "S1", "not")],
              "r2": [("1", "S1", "count"), ("2", "S1", "not")]}
    for review, items in layout.items():
        recs = [dataset.record(review, key, "title", "abstract", 1, 1) for key, _, _ in items]
        long = f"criteria of {review}"
        reviews.append(dict(review=review, criteria=dict(long=long, long_oprule=opcrit.with_rule(long)),
                            criteria_parts_missing=dict(long=[], long_oprule=[]), meta={},
                            **dataset.counts(recs)))
        records.extend(recs)
        for (key, kind, final), r in zip(items, recs):
            member[r["id"]] = dict(set=kind, review=review, final=final, subtype="condition" if final == "count" else None,
                                   orig_p=0.1, orig_status="ok")
    frozen = tmp_path / "frozen"
    frozen.mkdir()
    dataset.json_write(frozen / "membership.json", member)
    source = dict(files=[], membership=dict(path="m", sha256=dataset.sha256(frozen / "membership.json")))
    data = dataset.write(tmp_path / "data", opcrit.NAME, opcrit.ADAPTER, source, reviews, records,
                         label_ta_nullable=True)
    runs = tmp_path / "runs"
    for variant, rows in (("long", a_rows), ("long_oprule", b_rows)):
        folder = runs / opcrit.NAME / "m" / "direct" / variant
        folder.mkdir(parents=True)
        with open(folder / "ledger.jsonl", "w", encoding="utf-8") as handle:
            for rid, (status, p) in rows.items():
                review = rid.split(":")[0]
                text = prompt.instruction("v1.13", data.reviews[review]["criteria"][variant])
                handle.write(dataset.encode(dict(key=rid, review=review, status=status, p=p, criteria=variant,
                                                 prompt_version="v1.13",
                                                 instruction_sha256=dataset.text_hash(text))) + "\n")
    return data, runs, frozen


def test_summarize_end_to_end(tmp_path):
    a = {"r1:1": ("ok", 0.1), "r1:2": ("ok", 0.5), "r1:3": ("ok", 0.1), "r2:1": ("failed", None),
         "r2:2": ("ok", 0.1)}
    b = {"r1:1": ("ok", 0.6), "r1:2": ("ok", 0.2), "r1:3": ("ok", 0.1), "r2:1": ("ok", 0.9),
         "r2:2": ("no_output", None)}
    data, runs, frozen = make_fixture(tmp_path, a, b)
    out = tmp_path / "out"
    tables = opcrit.summarize(data.path, runs, frozen, out, reps=100)
    count = next(r for r in tables["s1_groups.csv"][1] if r["group"] == "count")
    assert (count["n"], count["a_pos"], count["b_pos"]) == (3, 1, 2)
    assert (count["rescued"], count["lost"], count["a_novalue"], count["b_novalue"]) == (1, 1, 1, 0)
    other = next(r for r in tables["s1_groups.csv"][1] if r["group"] == "not")
    assert (other["a_pos"], other["b_novalue"], other["b_neg"]) == (0, 1, 1)
    assert (out / "s1_groups.csv").exists()
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["threshold"] == 0.3
    assert manifest["ledgers"]["long"]["sha256"]
    failed = [r for r in tables["status_counts.csv"][1]
              if r["variant"] == "long" and r["status"] == "failed"]
    assert [r["count"] for r in failed] == [1]
    measures = {r["measure"]: r for r in tables["bands.csv"][1]}
    assert measures["b_positive"]["count"] == 2
    assert measures["rescued_vs_a"]["count"] == 1
    assert measures["rescued_vs_stored"]["count"] == 2


def test_summarize_refuses_a_ledger_with_another_instruction_hash(tmp_path):
    a = {"r1:1": ("ok", 0.1)}
    data, runs, frozen = make_fixture(tmp_path, a, {})
    path = runs / opcrit.NAME / "m" / "direct" / "long" / "ledger.jsonl"
    row = json.loads(path.read_text(encoding="utf-8"))
    row["instruction_sha256"] = "0" * 64
    path.write_text(dataset.encode(row) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="instruction hash"):
        opcrit.summarize(data.path, runs, frozen, tmp_path / "out", reps=10)


def test_frozen_sample_requires_the_same_size_per_stratum(tmp_path):
    path = tmp_path / "s3_sample.json"
    files = {"records.jsonl.gz": "x" * 64}
    opcrit.frozen_s3(path, make_frame(), files, 20)
    stamp = path.read_bytes()
    with pytest.raises(ValueError, match="different size"):
        opcrit.frozen_s3(path, make_frame(), files, 30)
    assert path.read_bytes() == stamp


def test_frozen_sample_allocation_must_match_current_stratum_sizes(tmp_path):
    path = tmp_path / "s3_sample.json"
    files = {"records.jsonl.gz": "x" * 64}
    opcrit.frozen_s3(path, make_frame(), files, 20)
    larger = make_frame()
    larger["ta_pos"]["b"] = larger["ta_pos"]["b"] + [f"b:extra{i}" for i in range(30)]
    with pytest.raises(ValueError, match="allocation differs"):
        opcrit.frozen_s3(path, larger, files, 20)


def test_membership_is_written_once_and_never_overwritten(tmp_path):
    path = tmp_path / "frozen" / "membership.json"
    out = tmp_path / "out"
    first = {"r1:1": dict(set="S1", review="r1", final="count")}
    opcrit.write_membership(path, first, out)
    original = path.read_bytes()
    opcrit.write_membership(path, first, out)
    assert path.read_bytes() == original
    changed = {"r1:1": dict(set="S1", review="r1", final="not")}
    with pytest.raises(ValueError, match="differs"):
        opcrit.write_membership(path, changed, out)
    assert path.read_bytes() == original


def test_membership_refuses_an_existing_dataset_without_it(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "dataset.json").write_text("{}", encoding="utf-8")
    path = tmp_path / "frozen" / "membership.json"
    with pytest.raises(ValueError, match="without membership"):
        opcrit.write_membership(path, {}, out)
    assert not path.exists()


def test_bands_are_incomplete_while_decisions_are_missing(tmp_path):
    a = {"r1:1": ("ok", 0.1), "r1:2": ("ok", 0.5), "r1:3": ("ok", 0.1), "r2:1": ("ok", 0.1), "r2:2": ("ok", 0.1)}
    data, runs, frozen = make_fixture(tmp_path, a, {})
    tables = opcrit.summarize(data.path, runs, frozen, tmp_path / "out", reps=10)
    rows = tables["bands.csv"][1]
    assert [r["band"] for r in rows] == ["incomplete"] * 3
    assert [r["missing"] for r in rows] == [3, 3, 3]


def test_bands_with_complete_rows_keep_their_reading_guide_band(tmp_path):
    a = {"r1:1": ("ok", 0.1), "r1:2": ("ok", 0.5), "r1:3": ("ok", 0.1), "r2:1": ("ok", 0.1), "r2:2": ("ok", 0.1)}
    b = {k: ("ok", 0.6) for k in a}
    data, runs, frozen = make_fixture(tmp_path, a, b)
    tables = opcrit.summarize(data.path, runs, frozen, tmp_path / "out", reps=10)
    rows = tables["bands.csv"][1]
    assert [r["missing"] for r in rows] == [0, 0, 0]
    assert [r["band"] for r in rows] == ["le5"] * 3

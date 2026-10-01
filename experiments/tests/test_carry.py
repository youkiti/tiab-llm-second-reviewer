import copy
import json
from pathlib import Path

import pytest

from tiab_exp import carry, dataset, export, run
from test_backends import Response, oss, ts
from test_run import Sessions, run_experiment, setup


def converted(data, path, name="corrected", changes=None, review_changes=None, order=None):
    records = [copy.deepcopy(r) for group in data.records.values() for r in group]
    if changes:
        changes(records)
    if order:
        records.sort(key=order)
    reviews = copy.deepcopy(list(data.reviews.values()))
    if review_changes:
        review_changes(reviews)
    for review in reviews:
        review.update(dataset.counts([r for r in records if r["review"] == review["review"]]))
    return dataset.write(path, name, "test", {}, reviews, records)


def arguments(data, new, args, root, slot="direct", variant="short"):
    return carry.parser().parse_args([
        "--from-run", str(root / slot / variant), "--from-dataset", str(data.path),
        "--to-dataset", str(new.path), "--out", args.out, "--registry", args.registry,
        "--model", args.model])


def target(args, name="corrected", slot="direct", variant="short"):
    return Path(args.out) / name / args.model / slot / variant


def manifest(folder):
    return json.loads((folder / "manifest.json").read_text(encoding="utf-8"))


def test_unchanged_order_last_line_and_provenance(tmp_path, capsys):
    data, args, root = setup(tmp_path)
    assert run_experiment(args, Sessions(Response(payload=ts(cost=.2))), lambda _: None) == 0
    source = root / "direct/short/ledger.jsonl"
    old_rows = run.read_ledger(source)
    run.append(source, dict(old_rows["A:0"], status="no_output", p=None, extra="preserved"))
    old_bytes = source.read_bytes()
    new = converted(data, tmp_path / "new", order=lambda r: (r["review"], -int(r["id"].split(":")[1])))
    capsys.readouterr()
    assert carry.carry(arguments(data, new, args, root)) == 0
    folder = target(args)
    rows = run.read_ledger(folder / "ledger.jsonl")
    assert list(rows) == ["A:2", "A:1", "A:0", "B:2", "B:1", "B:0"]
    originals = {json.loads(line)["key"]: line for line in old_bytes.splitlines()}
    for key, row in rows.items():
        assert row.pop("carried_from") == dataset.sha256(source)
        assert dataset.encode(row).encode("utf-8") == originals[key]
    result = manifest(folder)
    assert result["invocations"] == []
    note = result["carried"]
    assert note["from_run"] == str(source.parent.resolve())
    assert note["old_ledger_sha256"] == dataset.sha256(source)
    for prefix, value in (("old", data), ("new", new)):
        assert note[prefix + "_dataset_name"] == value.manifest["name"]
        assert note[prefix + "_dataset_files"] == value.manifest["files"]
    assert note["at"].endswith("+00:00")
    assert note["git_revision"] == run.git_revision()
    assert note["counts"] == dict(old_rows=6, carried=6, **dict.fromkeys(carry.DROP_REASONS, 0),
                                   labels_changed=0, new_records=0)
    assert sorted(capsys.readouterr().out.splitlines()) == sorted(f"{k}: {v}" for k, v in note["counts"].items())
    assert source.read_bytes() == old_bytes
    assert not (folder.parent.parent / "prompts.jsonl").exists()
    assert not (folder.parent.parent / "events.jsonl").exists()


def test_drop_reasons_and_precedence(tmp_path):
    data, args, root = setup(tmp_path, n=8)
    def missing_titles(records):
        for record in records:
            if record["id"] in ("A:5", "A:6"):
                record.update(title="", has_title=False)
    data = converted(data, tmp_path / "old", name="tiny", changes=missing_titles)
    args.dataset = str(data.path)
    assert run_experiment(args, Sessions(), lambda _: None) == 0
    ledger = root / "direct/short/ledger.jsonl"
    rows = run.read_ledger(ledger)
    for key, status in (("A:1", "failed"), ("A:4", "failed"), ("A:7", "not_sent"), ("B:0", "failed")):
        run.append(ledger, dict(rows[key], status=status, p=None))
    def changes(records):
        records[:] = [r for r in records if r["id"] != "A:0"]
        for record in records:
            if record["id"] == "A:1":
                record["abstract"] += " changed"
            if record["id"] in ("A:2", "A:5"):
                record.update(title="restored title", has_title=True)
        records.append(dataset.record("A", "new", "new", "abstract", 0, 0))
    def criteria(reviews):
        reviews[1]["criteria"]["short"] += " changed"
    new = converted(data, tmp_path / "new", changes=changes, review_changes=criteria)
    assert carry.carry(arguments(data, new, args, root)) == 0
    folder = target(args)
    assert list(run.read_ledger(folder / "ledger.jsonl")) == ["A:3", "A:6"]
    assert manifest(folder)["carried"]["counts"] == dict(
        old_rows=16, carried=2, absent_in_new=1, text_changed=3, instruction_changed=8,
        failed_status=1, not_sent_now_has_title=1, labels_changed=0, new_records=1)


@pytest.mark.parametrize("field", ["label", "label_ta"])
def test_labels_are_carried(tmp_path, field):
    data, args, root = setup(tmp_path)
    assert run_experiment(args, Sessions(), lambda _: None) == 0
    def changes(records):
        if field == "label":
            records[0][field] = 0
        else:
            records[1][field] = 1
    new = converted(data, tmp_path / "new", changes=changes)
    assert carry.carry(arguments(data, new, args, root)) == 0
    counts = manifest(target(args))["carried"]["counts"]
    assert counts["carried"] == 6 and counts["labels_changed"] == 1


@pytest.mark.parametrize("problem", ["wrong_dataset", "wrong_name", "same_name", "nonempty", "provider",
                                     "model_path", "criteria_path", "slot_path", "model_id", "backend",
                                     "ledger_version", "prompt_version"])
def test_refusals_write_nothing(tmp_path, problem):
    data, args, root = setup(tmp_path, backend="openrouter", secondary=True)
    assert run_experiment(args, Sessions(Response(payload=oss())), lambda _: None) == 0
    new = converted(data, tmp_path / "new", name="tiny" if problem == "same_name" else "corrected")
    request = arguments(data, new, args, root, slot="primary")
    folder = target(args, name=new.manifest["name"], slot="primary")
    if problem in ("wrong_dataset", "wrong_name"):
        wrong = converted(data, tmp_path / "wrong", name="other" if problem == "wrong_name" else "tiny",
                          changes=lambda records: records[0].update(abstract="different"))
        request.from_dataset = str(wrong.path)
    elif problem == "nonempty":
        folder.mkdir(parents=True)
        (folder / "keep.txt").write_text("keep", encoding="utf-8")
    elif problem in ("provider", "model_id", "backend"):
        registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
        config = registry["model"]
        if problem == "provider":
            config["providers"]["primary"]["name"] = "Changed"
        else:
            config[problem] = "changed-model" if problem == "model_id" else "typesafe"
        dataset.json_write(args.registry, registry)
    elif problem.endswith("_path"):
        source = Path(request.from_run)
        parts = {"model_path": ("other", "primary", "short"),
                 "criteria_path": ("model", "primary", "long"),
                 "slot_path": ("model", "direct", "short")}[problem]
        moved = tmp_path / "bad" / Path(*parts)
        moved.mkdir(parents=True)
        for filename in ("manifest.json", "ledger.jsonl"):
            (moved / filename).write_bytes((source / filename).read_bytes())
        request.from_run = str(moved)
    elif problem in ("ledger_version", "prompt_version"):
        old_manifest = manifest(Path(request.from_run))
        old_manifest["identity"][problem] = 99 if problem == "ledger_version" else "unknown"
        dataset.json_write(Path(request.from_run) / "manifest.json", old_manifest)
    before = {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    with pytest.raises(ValueError):
        carry.carry(request)
    assert {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before
    if problem not in ("same_name", "nonempty"):
        assert not folder.exists()


def test_resume_export_and_cumulative_cost(tmp_path, capsys):
    data, args, root = setup(tmp_path, n=4, reviews=("A",))
    data = converted(data, tmp_path / "old", name="tiny",
                     changes=lambda records: records[0].update(title="", has_title=False))
    args.dataset = str(data.path)
    assert run_experiment(args, Sessions(Response(payload=ts(cost=.2))), lambda _: None) == 0
    def changes(records):
        records[0].update(title="restored", has_title=True)
        records[1]["abstract"] = "corrected abstract"
    new = converted(data, tmp_path / "new", changes=changes)
    request = arguments(data, new, args, root)
    assert carry.carry(request) == 0
    assert manifest(target(args))["carried"]["counts"]["carried"] == 2
    args.dataset = str(new.path)
    args.max_cost = .3
    session = Sessions(Response(payload=ts(cost=.2)))
    assert run_experiment(args, session, lambda _: None) == 5
    assert not session.calls
    args.max_cost = 100
    capsys.readouterr()
    assert run_experiment(args, session, lambda _: None) == 0
    assert len(session.calls) == 2
    records = {r["id"]: r for r in new.records["A"]}
    sent_keys = [next(key for key, record in records.items() if body["state"] == {
        "title": record["title"], "abstract": record["abstract"]}) for body in session.calls]
    assert sent_keys == ["A:0", "A:1"]
    assert "cumulative cost 0.800000" in capsys.readouterr().out
    rows = run.read_ledger(target(args) / "ledger.jsonl")
    assert set(rows) == set(records)
    assert all(row["status"] in run.TERMINAL for row in rows.values())
    assert sum(row["cost"] for row in rows.values()) == pytest.approx(.8)
    assert "carried" in manifest(target(args))
    out = tmp_path / "scores.jsonl.gz"
    assert export.export(target(args), new.path, out)["counts"] == {"ok": 4}
    assert [row["id"] for row in dataset.json_lines(out)] == list(records)


@pytest.mark.parametrize("slot", ["primary", "secondary"])
def test_provider_slot_and_switch_once(tmp_path, slot):
    data, args, root = setup(tmp_path, backend="openrouter", secondary=True, criteria="short,long")
    if slot == "secondary":
        root.mkdir(parents=True)
        run.append(root / "events.jsonl", dict(event="switch", target="secondary"))
    assert run_experiment(args, Sessions(Response(payload=oss())), lambda _: None) == 0
    new = converted(data, tmp_path / "new")
    for variant in ("short", "long"):
        assert carry.carry(arguments(data, new, args, root, slot, variant)) == 0
    events_path = target(args, slot=slot).parent.parent / "events.jsonl"
    if slot == "primary":
        assert not events_path.exists()
    else:
        events = run.read_rows(events_path)
        assert len(events) == 1
        assert events[0]["event"] == "switch" and events[0]["target"] == "secondary"
        assert events[0]["note"] == "carried"
        args.dataset = str(new.path)
        session = Sessions(Response(payload=oss()))
        assert run_experiment(args, session, lambda _: None) == 0
        assert not session.calls


def test_cli_success_and_refusal(tmp_path, monkeypatch, capsys):
    data, args, root = setup(tmp_path)
    assert run_experiment(args, Sessions(), lambda _: None) == 0
    new = converted(data, tmp_path / "new")
    request = arguments(data, new, args, root)
    monkeypatch.setattr(carry.argparse.ArgumentParser, "parse_args", lambda self: request)
    with pytest.raises(SystemExit) as exc:
        carry.main()
    assert exc.value.code == 0
    with pytest.raises(SystemExit) as exc:
        carry.main()
    assert exc.value.code == 1
    assert "Carry refused: ValueError: non-empty target" in capsys.readouterr().out

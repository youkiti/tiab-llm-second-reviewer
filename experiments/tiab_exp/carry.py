"""Carry unchanged terminal outcomes to a corrected dataset without requests."""

import argparse
import json
from pathlib import Path

from . import backends, dataset, prompt, run, subset

DROP_REASONS = ("absent_in_new", "text_changed", "instruction_changed", "failed_status",
                "not_sent_now_has_title")
REQUEST_FIELDS = ("title", "abstract", "has_title", "has_abstract")


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    for name in ("from-run", "from-dataset", "to-dataset", "out", "model"):
        result.add_argument("--" + name, required=True)
    result.add_argument("--registry", default=str(backends.DEFAULT_REGISTRY))
    return result


def carry(args):
    old, new = dataset.load(args.from_dataset), dataset.load(args.to_dataset)
    source = Path(args.from_run).resolve()
    old_identity = json.loads((source / "manifest.json").read_text(encoding="utf-8"))["identity"]
    if (old_identity.get("dataset_name") != old.manifest["name"] or
            old_identity.get("dataset_files") != old.manifest["files"]):
        raise ValueError("from-dataset does not match old manifest")
    if new.manifest["name"] == old.manifest["name"]:
        raise ValueError("new dataset must have a different name")
    model, slot, variant = source.parts[-3:]
    if model != args.model or variant != old_identity.get("criteria"):
        raise ValueError("old run path model or criteria mismatch")
    config = backends.load_registry(args.registry)[args.model]
    providers = config.get("providers") if config["backend"] == "openrouter" else None
    slots = {s: p for s, p in providers.items() if p} if providers else {"direct": None}
    if slot not in slots:
        raise ValueError("old run path provider slot mismatch")
    if variant not in new.manifest["criteria_variants"] or variant not in old.manifest["criteria_variants"]:
        raise ValueError("unknown criteria variant")
    new_identity = run.identity(new, config, slots[slot], variant, old_identity["prompt_version"])
    expected = dict(old_identity, dataset_name=new.manifest["name"], dataset_files=new.manifest["files"])
    if new_identity != expected:
        raise ValueError("manifest identity mismatch beyond dataset")
    root = Path(args.out) / subset.safe_name(new.manifest["name"]) / subset.safe_name(model)
    target = root / slot / subset.safe_name(variant)
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError("non-empty target run directory")

    ledger_path = source / "ledger.jsonl"
    ledger_hash = dataset.sha256(ledger_path)
    rows = run.read_ledger(ledger_path)
    old_records = {r["id"]: r for group in old.records.values() for r in group}
    new_records = {r["id"]: r for group in new.records.values() for r in group}
    instructions = {rid: dataset.text_hash(prompt.instruction(new_identity["prompt_version"],
                    review["criteria"][variant])) for rid, review in new.reviews.items()}
    counts = dict(old_rows=len(rows), carried=0, **dict.fromkeys(DROP_REASONS, 0),
                  labels_changed=0, new_records=sum(key not in rows for key in new_records))
    carried = set()
    for key, row in rows.items():
        before, after = old_records.get(key), new_records.get(key)
        if before is None or before["review"] != row.get("review"):
            raise ValueError("old ledger record does not match from-dataset")
        if after is None or after["review"] != before["review"]:
            reason = "absent_in_new"
        elif any(before[field] != after[field] for field in REQUEST_FIELDS):
            reason = "text_changed"
        elif row.get("instruction_sha256") != instructions[after["review"]]:
            reason = "instruction_changed"
        elif row["status"] not in run.TERMINAL:
            reason = "failed_status"
        elif row["status"] == "not_sent" and after["has_title"]:
            reason = "not_sent_now_has_title"
        else:
            carried.add(key)
            counts["carried"] += 1
            counts["labels_changed"] += any(before[field] != after[field] for field in ("label", "label_ta"))
            continue
        counts[reason] += 1

    events_path = root / "events.jsonl"
    events = run.read_rows(events_path) if slot == "secondary" else []
    note = dict(from_run=str(source), old_ledger_sha256=ledger_hash,
                old_dataset_name=old.manifest["name"], old_dataset_files=old.manifest["files"],
                new_dataset_name=new.manifest["name"], new_dataset_files=new.manifest["files"],
                counts=counts, at=dataset.utc_now(), git_revision=run.git_revision())
    target.mkdir(parents=True, exist_ok=True)
    with open(target / "ledger.jsonl", "w", encoding="utf-8", newline="\n") as handle:
        for key in new_records:
            if key in carried:
                handle.write(dataset.encode(dict(rows[key], carried_from=ledger_hash)) + "\n")
    dataset.json_write(target / "manifest.json", dict(identity=new_identity, invocations=[], carried=note))
    if slot == "secondary" and not any(e.get("event") == "switch" and e.get("target") == "secondary"
                                       for e in events):
        run.read_rows(events_path, repair=True)
        run.append(events_path, dict(event="switch", target="secondary", slot="secondary",
                                     note="carried", at=note["at"]))
    for name, count in counts.items():
        print(f"{name}: {count}")
    return 0


def main():
    args = parser().parse_args()
    try:
        code = carry(args)
    except Exception as exc:
        print(f"Carry refused: {type(exc).__name__}: {exc}")
        code = 1
    raise SystemExit(code)


if __name__ == "__main__":
    main()

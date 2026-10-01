"""Export complete reviews to deterministic replay score files."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import dataset
from .run import read_ledger


def export(run, data_path, out, allow_partial=False):
    data, folder, out = dataset.load(data_path), Path(run), Path(out)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    identity = manifest["identity"]
    if identity["dataset_name"] != data.manifest["name"] or identity["dataset_files"] != data.manifest["files"]:
        raise ValueError("dataset does not match run manifest")
    rows = read_ledger(folder / "ledger.jsonl")
    known = {r["id"]: r for group in data.records.values() for r in group}
    for key, row in rows.items():
        if key not in known or row["review"] != known[key]["review"]:
            raise ValueError("ledger record does not match dataset")
    present = {r["review"] for r in rows.values()}
    included, output, per_review, histogram = [], [], {}, Counter()
    for rid, records in data.records.items():
        if rid not in present:
            continue
        if any(r["id"] not in rows for r in records):
            if not allow_partial:
                raise ValueError(f"review {rid}: partial ledger")
            print(f"Omitted partial review {rid}")
            continue
        included.append(rid)
        per_review[rid] = dict(Counter(rows[r["id"]]["status"] for r in records))
        for record in records:
            row = rows[record["id"]]
            output.append(dict(id=record["id"], review=rid, label=record["label"], label_ta=record["label_ta"],
                               p=row["p"] if row["status"] == "ok" else None,
                               has_abstract=record["has_abstract"], status=row["status"]))
            histogram[f"{row['error_retries']},{row['unreadable_retries']}"] += 1
    meta = dict(dataset_sha256=dataset.sha256(data.path / "dataset.json"), dataset_files=data.manifest["files"],
                ledger_sha256=dataset.sha256(folder / "ledger.jsonl"), reviews=included,
                counts=dict(Counter(r["status"] for r in output)), counts_per_review=per_review,
                model=identity["model_id"], provider=identity["provider"], criteria=identity["criteria"],
                prompt_version=identity["prompt_version"], retries_histogram=dict(histogram))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(dataset.gzip_lines(output))
    dataset.json_write(str(out) + ".meta.json", meta)
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "dataset", "out"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    export(args.run, args.dataset, args.out, args.allow_partial)


if __name__ == "__main__":
    main()

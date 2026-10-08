"""Convert human-votes reviews with eligibility criteria to standard datasets."""

import argparse
from pathlib import Path

from .. import dataset


def criteria_text(rid, items):
    blocks = []
    for item in items:
        if not isinstance(item, dict) or set(item) != {"field", "heading", "text"}:
            raise ValueError(f"review {rid}: invalid criteria keys")
        field, heading, text = item["field"], item["heading"], item["text"]
        if (not isinstance(field, str) or not field or
                not isinstance(text, str) or not text.strip() or
                heading is not None and not isinstance(heading, str)):
            raise ValueError(f"review {rid}: invalid criteria item")
        label = field.replace("_", " ")
        lines = ["### " + label[:1].upper() + label[1:]]
        if heading is not None and heading.strip():
            lines.append(heading)
        lines.append(text.strip())
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def convert(bench, out, name="humanvotes-vembye10"):
    bench = Path(bench)
    selected = {r["review_id"]: r for r in dataset.json_lines(bench / "reviews.jsonl")
                if isinstance(r.get("criteria"), list) and r["criteria"]}
    if not selected:
        raise ValueError("no reviews with criteria")
    labels = {}
    for row in dataset.json_lines(bench / "labels.jsonl.gz"):
        rid, key = row["review_id"], row["record_id"]
        if rid not in selected:
            continue
        context = f"review {rid}, record {key}"
        if (rid, key) in labels:
            raise ValueError(f"{context}: duplicate label row")
        for field in ("label_final", "label_ta"):
            value = row.get(field)
            if field == "label_ta" and field in row and value is None:
                continue
            if type(value) is not int or value not in (0, 1):
                raise ValueError(f"{context}: invalid {field}")
        labels[rid, key] = row
    groups, seen = {rid: [] for rid in selected}, set()
    for row in dataset.json_lines(bench / "records.jsonl.gz"):
        rid, key = row["review_id"], row["record_id"]
        if rid not in selected:
            continue
        context = f"review {rid}, record {key}"
        if (rid, key) in seen:
            raise ValueError(f"{context}: duplicate record id")
        seen.add((rid, key))
        if (rid, key) not in labels:
            raise ValueError(f"{context}: missing label row")
        label = labels[rid, key]
        groups[rid].append(dataset.record(rid, key, row["title"] or "", row["abstract"] or "",
                                          label["label_ta"], label["label_final"]))
    for rid, key in labels.keys() - seen:
        raise ValueError(f"review {rid}, record {key}: label row without record")
    reviews = []
    for rid, review in selected.items():
        if len(groups[rid]) != review["n_records"]:
            raise ValueError(f"review {rid}: n_records mismatch")
        meta = {key: review[key] for key in ("title", "group", "criteria_source",
                                            "final_inclusion_source", "n_included_reports")}
        text = criteria_text(rid, review["criteria"])
        meta["criteria_fields"] = [item["field"] for item in review["criteria"]]
        reviews.append(dict(review=rid, **dataset.counts(groups[rid]), criteria={"long": text},
                            criteria_parts_missing={"long": []}, meta=meta))
    records = [row for rows in groups.values() for row in rows]
    if not records:
        raise ValueError("selected reviews contain zero records")
    source = dataset.source_info([bench / filename for filename in
                                  ("reviews.jsonl", "records.jsonl.gz", "labels.jsonl.gz", "benchmark.json")])
    return dataset.write(out, name, "humanvotes", source, reviews, records, label_ta_nullable=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--name", default="humanvotes-vembye10")
    args = parser.parse_args()
    result = convert(args.bench, args.out, args.name)
    for key, value in result.manifest["counts"].items():
        print(f"{key}: {value}")
    records = [row for rows in result.records.values() for row in rows]
    print(f"label_ta_null: {sum(r['label_ta'] is None for r in records)}")
    print(f"label_final_positive_without_ta: {sum(r['label'] == 1 and r['label_ta'] != 1 for r in records)}")


if __name__ == "__main__":
    main()

"""Convert Chan manual-search records without changing their within-review keys."""

import argparse
from collections import defaultdict

from .. import dataset


def convert(input_path, out, name="chan_manual"):
    groups, criteria = defaultdict(list), {}
    for number, row in enumerate(dataset.json_lines(input_path), 1):
        rid = row["cochrane_id"]
        text = row["selection_criteria"]
        if rid in criteria and criteria[rid] != text:
            raise ValueError(f"review {rid}, line {number}: inconsistent criteria")
        criteria[rid] = text
        if row["label"] not in ("included", "excluded"):
            raise ValueError(f"review {rid}, line {number}: unknown label")
        label = int(row["label"] == "included")
        groups[rid].append(dataset.record(rid, len(groups[rid]), row.get("title") or "",
                                          row.get("abstract") or "", label, label))
    reviews = [dict(review=rid, **dataset.counts(rows), criteria={"short": criteria[rid]},
                    criteria_parts_missing={"short": []}, meta={}) for rid, rows in groups.items()]
    return dataset.write(out, name, "chan_manual", dataset.source_info([input_path]),
                         reviews, [r for rows in groups.values() for r in rows])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--name", default="chan_manual")
    args = parser.parse_args()
    result = convert(args.input, args.out, args.name)
    for key, value in result.manifest["counts"].items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()

"""Convert Cochrane-bench labels, RIS and protocol criteria."""

import argparse
import csv
import re
from pathlib import Path

from .. import dataset


def read_ris(path):
    records, fields, previous = {}, {}, None
    with open(path, encoding="utf-8") as handle:
        for number, raw in enumerate(handle, 1):
            line = raw.rstrip("\r\n")
            if line.startswith("ER  -"):
                key = fields.get("ID")
                if not key or key in records:
                    raise ValueError(f"{path.name} line {number}: missing/duplicate PMID")
                records[key] = fields
                fields, previous = {}, None
            elif re.match(r"^[A-Z][A-Z0-9]  - ", line):
                previous = line[:2]
                text = line[6:]
                fields[previous] = (fields[previous] + " " + text
                                    if previous in fields else text)
            elif line.strip():
                if previous is None:
                    raise ValueError(f"{path.name} line {number}: orphan continuation")
                fields[previous] += " " + line.strip()
    if fields:
        raise ValueError(f"{path.name}: unterminated RIS record")
    return records


def convert(bench_root, review_list, chan_dir, out, name="searchbench", revision=None, allow_missing_short=False):
    root, chan_dir = Path(bench_root), Path(chan_dir)
    paths = [Path(review_list)]
    with open(review_list, encoding="utf-8", newline="") as handle:
        selected = list(csv.DictReader(handle))
    wanted = {r["cochrane_id"] for r in selected}
    if len(wanted) != len(selected):
        raise ValueError("review list: duplicate review")
    short, gold = {}, {}
    for filename in ("dev", "val", "random_test", "heart_test", "hiv_test", "manual_search"):
        path = chan_dir / (filename + ".jsonl")
        paths.append(path)
        for number, row in enumerate(dataset.json_lines(path), 1):
            rid = row["cochrane_id"]
            if rid in wanted:
                text = row["selection_criteria"]
                if rid in short and short[rid] != text:
                    raise ValueError(f"review {rid}, {filename} line {number}: inconsistent criteria")
                short[rid] = text
    for tier in sorted({r["tier"] for r in selected}):
        if tier not in ("cc-by", "cc-by-nc"):
            raise ValueError(f"unknown tier {tier}")
        path = root / "data" / "processed" / tier / "gold" / "task1_protocol.jsonl"
        paths.append(path)
        for row in dataset.json_lines(path):
            if row["cochrane_id"] in wanted:
                key = (tier, row["pmcid"])
                if key in gold:
                    raise ValueError(f"review {row['cochrane_id']}: duplicate protocol")
                gold[key] = row
    reviews, records = [], []
    mapping = {"included": (1, 1), "fulltext_excluded": (1, 0), "abstract_excluded": (0, 0)}
    for entry in selected:
        rid, pmcid, tier = (entry[k] for k in ("cochrane_id", "pmcid", "tier"))
        base = root / "data" / "processed" / tier / "search_screen_benchmark"
        label_path, ris_path = base / "labels" / (pmcid + ".jsonl"), base / "ris" / (pmcid + ".ris")
        paths.extend([label_path, ris_path])
        ris, seen, rows = read_ris(ris_path), set(), []
        for number, label in enumerate(dataset.json_lines(label_path), 1):
            pmid = label["pmid"]
            if not isinstance(pmid, str) or pmid in seen or label["label"] not in mapping:
                raise ValueError(f"review {rid}, labels line {number}: duplicate PMID/invalid label")
            seen.add(pmid)
            fields = ris.get(pmid, {})
            rows.append(dataset.record(rid, pmid, fields.get("TI", ""), fields.get("AB", ""),
                                       *mapping[label["label"]]))
        if set(ris) - seen:
            raise ValueError(f"review {rid}: RIS PMID absent from labels")
        totals = dataset.counts(rows)
        if any(totals[k] != int(entry[k]) for k in totals):
            raise ValueError(f"review {rid}: CSV count mismatch")
        if (rid not in short and not allow_missing_short) or (tier, pmcid) not in gold:
            raise ValueError(f"review {rid}: missing criteria source")
        protocol = gold[tier, pmcid]
        if protocol["cochrane_id"] != rid:
            raise ValueError(f"review {rid}: protocol id mismatch")
        parts = [("Objectives", protocol.get("objectives", ""))] + [
            (heading, protocol.get("eligibility", {}).get(key, "")) for heading, key in (
                ("Types of studies", "types_of_studies"),
                ("Types of participants", "types_of_participants"),
                ("Types of interventions", "types_of_interventions"))]
        long = "\n\n".join(f"{heading}: {text.strip()}" for heading, text in parts if text.strip())
        reviews.append(dict(review=rid, **totals, criteria={"short": short.get(rid, "").strip(), "long": long},
                            criteria_parts_missing={"short": [] if rid in short else ["selection_criteria"], "long": [h for h, t in parts if not t.strip()]},
                            meta={k: entry[k] for k in ("pmcid", "tier", "pub_year", "search_cutoff")}))
        records.extend(rows)
    result = dataset.write(out, name, "searchbench", dataset.source_info(paths, revision), reviews, records)
    for key, value in result.manifest["counts"].items():
        print(f"{key}: {value}")
    for label in ("label_ta", "label"):
        print(f"no_abstract {label}=1: {sum(not r['has_abstract'] and r[label] == 1 for r in records)}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("bench-root", "review-list", "chan-dir", "out"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--name", default="searchbench")
    parser.add_argument("--source-git-revision")
    parser.add_argument("--allow-missing-short", action="store_true")
    args = parser.parse_args()
    convert(args.bench_root, args.review_list, args.chan_dir, args.out, args.name, args.source_git_revision,
            args.allow_missing_short)


if __name__ == "__main__":
    main()

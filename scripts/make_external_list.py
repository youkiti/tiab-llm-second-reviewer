"""Build the external review list (docs/experiment_plan_external61.md, review list)."""

import argparse
import csv
import json
from pathlib import Path


COLUMNS = ("cochrane_id", "pmcid", "tier", "pub_year", "search_cutoff", "n_records",
           "r_final", "r_ta", "sensitivity_evaluable")


def external_rows(bench_root, exclude, drop_pmcids=()):
    """Reviews absent from the exclusion list; a review without an id must be dropped by name.

    The id decides membership, so a review with no id cannot be shown to be absent.
    """
    with Path(exclude).open(encoding="utf-8", newline="") as handle:
        excluded = {r["cochrane_id"] for r in csv.DictReader(handle)}
    rows, seen, dropped = [], set(), set()
    for tier in ("cc-by", "cc-by-nc"):
        path = Path(bench_root) / "data" / "processed" / tier / "search_screen_benchmark" / "reviews.jsonl"
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                entry = json.loads(line)
                rid, counts = entry["cochrane_id"], entry["counts"]
                if not rid:
                    if entry["pmcid"] not in drop_pmcids:
                        raise ValueError(f"review without cochrane_id: {entry['pmcid']}")
                    dropped.add(entry["pmcid"])
                    continue
                if rid in seen:
                    raise ValueError(f"duplicate review id: {rid}")
                seen.add(rid)
                n = entry["n_records"]
                if n != sum(counts[k] for k in ("included", "fulltext_excluded", "abstract_excluded")):
                    raise ValueError(f"n_records differs from counts: {rid}")
                if rid in excluded:
                    continue
                r = counts["included"]
                rows.append(dict(cochrane_id=rid, pmcid=entry["pmcid"], tier=tier, pub_year="",
                                 search_cutoff=entry["cutoff_date"], n_records=n, r_final=r,
                                 r_ta=r + counts["fulltext_excluded"], sensitivity_evaluable=int(r >= 1)))
    if dropped != set(drop_pmcids):
        raise ValueError("drop-pmcid names a review that has an id or is not in the benchmark")
    return sorted(rows, key=lambda r: r["cochrane_id"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bench-root", "exclude", "out"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--drop-pmcid", action="append", default=[])
    args = parser.parse_args(argv)
    rows = external_rows(args.bench_root, args.exclude, args.drop_pmcid)
    with Path(args.out).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"reviews: {len(rows)}")
    print(f"dropped without cochrane_id: {','.join(sorted(args.drop_pmcid)) or 'none'}")
    for key in ("n_records", "r_final", "r_ta"):
        print(f"{key}: {sum(r[key] for r in rows)}")


if __name__ == "__main__":
    main()

"""Build the external review list (docs/experiment_plan_external62.md, review list)."""

import argparse
import csv
import json
from pathlib import Path


COLUMNS = ("cochrane_id", "pmcid", "tier", "pub_year", "search_cutoff", "n_records",
           "r_final", "r_ta", "sensitivity_evaluable")


def external_rows(bench_root, exclude):
    with Path(exclude).open(encoding="utf-8", newline="") as handle:
        excluded = {r["cochrane_id"] for r in csv.DictReader(handle)}
    rows, seen = [], set()
    for tier in ("cc-by", "cc-by-nc"):
        path = Path(bench_root) / "data" / "processed" / tier / "search_screen_benchmark" / "reviews.jsonl"
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                entry = json.loads(line)
                rid, counts = entry["cochrane_id"], entry["counts"]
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
    return sorted(rows, key=lambda r: r["cochrane_id"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bench-root", "exclude", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    rows = external_rows(args.bench_root, args.exclude)
    with Path(args.out).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"reviews: {len(rows)}")
    for key in ("n_records", "r_final", "r_ta"):
        print(f"{key}: {sum(r[key] for r in rows)}")


if __name__ == "__main__":
    main()

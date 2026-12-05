"""Count the language field of the records of the benchmark reviews (RIS files of Cochrane-bench).

The manuscript states the share of records in English in the development and test reviews
(Discussion, limitations). This script counts it from the RIS files that the datasets were built from.

A record is one RIS entry (it starts at a "TY  - " line). Its languages are the values of its "LA  - " lines
(PubMed language codes, for example eng). A record is counted as English when "eng" is among them.

Usage:
    python scripts/count_record_languages.py --bench-root <Cochrane-bench> \
        --set development=docs/searchbench_reviews.csv --exclude CD014513 \
        --set test=docs/external61_reviews.csv --out <summary.csv>

Each review list needs the columns cochrane_id, pmcid, tier, n_records and sensitivity_evaluable. Reviews with
sensitivity_evaluable other than 1 are left out, as in the analyses of sensitivity. The number of RIS entries
of every review must equal n_records in the list, otherwise the script writes no summary file and ends with
exit code 1. Blank language lines are ignored.
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path


def read_languages(path):
    """Return one set of language codes per RIS entry."""
    records = []
    with path.open(encoding="utf-8", errors="strict", newline="") as handle:
        for line in handle:
            if line.startswith("TY  - "):
                records.append(set())
            elif line.startswith("LA  - "):
                if not records:
                    raise ValueError(f"{path}: a language line comes before the first entry")
                code = line[6:].strip().lower()
                if code:
                    records[-1].add(code)
    return records


def count_set(bench_root, review_list, exclude):
    rows = list(csv.DictReader(review_list.open(encoding="utf-8-sig", newline="")))
    kept = [r for r in rows if r["sensitivity_evaluable"] == "1" and r["cochrane_id"] not in exclude]
    totals = Counter()
    other = Counter()
    mismatches = []
    for row in kept:
        ris = bench_root / "data" / "processed" / row["tier"] / "search_screen_benchmark" / "ris" / (row["pmcid"] + ".ris")
        records = read_languages(ris)
        if len(records) != int(row["n_records"]):
            mismatches.append((row["cochrane_id"], len(records), int(row["n_records"])))
        totals["reviews"] += 1
        totals["records"] += len(records)
        for languages in records:
            if not languages:
                totals["no_language_field"] += 1
            elif "eng" in languages:
                totals["english"] += 1
                if languages == {"eng"}:
                    totals["english_only"] += 1
            else:
                totals["not_english"] += 1
                for code in languages:
                    other[code] += 1
    return totals, other, mismatches


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bench-root", type=Path, required=True)
    parser.add_argument("--set", action="append", required=True, metavar="NAME=REVIEW_LIST.csv")
    parser.add_argument("--exclude", action="append", default=[], metavar="COCHRANE_ID")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    fields = ["set", "reviews", "records", "english", "english_share", "english_only", "not_english", "no_language_field"]
    lines = []
    failed = False
    for item in args.set:
        name, _, path = item.partition("=")
        if not path:
            parser.error(f"--set needs NAME=PATH, got {item!r}")
        totals, other, mismatches = count_set(args.bench_root, Path(path), set(args.exclude))
        for cochrane_id, found, expected in mismatches:
            print(f"{name}: {cochrane_id} has {found} RIS entries, the review list says {expected}", file=sys.stderr)
            failed = True
        parts = totals["english"] + totals["not_english"] + totals["no_language_field"]
        assert parts == totals["records"], (name, parts, totals["records"])
        share = totals["english"] / totals["records"] if totals["records"] else float("nan")
        lines.append({"set": name, "reviews": totals["reviews"], "records": totals["records"], "english": totals["english"],
                      "english_share": f"{share:.4f}", "english_only": totals["english_only"],
                      "not_english": totals["not_english"], "no_language_field": totals["no_language_field"]})
        top = ", ".join(f"{code} {n}" for code, n in other.most_common(5))
        print(f"{name}: {totals['reviews']} reviews, {totals['records']:,} records, English {totals['english']:,} "
              f"({100 * share:.1f}%), English only {totals['english_only']:,}, not English {totals['not_english']:,}, "
              f"no language field {totals['no_language_field']:,}. Most frequent other codes: {top}")
    if failed:
        print("The counts do not match the review lists: no summary file was written.", file=sys.stderr)
        return 1
    if args.out:
        with args.out.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(lines)
    return 0


if __name__ == "__main__":
    sys.exit(main())

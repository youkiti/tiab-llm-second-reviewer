"""Verify raw files and build per-rater benchmarks without running models."""

import argparse
from pathlib import Path

from ..dataset import sha256
from . import common, haq, mortensen, vallamchetla, vembye
from .fetch import sources

PARSERS = {"mortensen2017": mortensen, "vallamchetla2025": vallamchetla, "haq2026": haq, "vembye2025": vembye}


def build_source(source, raw_dir, out_dir):
    module = PARSERS[source["id"]]
    needed = module.FILES
    root = Path(raw_dir) / source["id"]
    manifest_files = {item["path"]: item for item in source["files"]}
    raw_files = []
    for filename in needed:
        path = root / filename
        if not path.is_file():
            raise ValueError(f"{filename}: missing raw file")
        digest = sha256(path)
        if digest != manifest_files[filename]["sha256"]:
            raise ValueError(f"{filename}: hash mismatch")
        raw_files.append(dict(path=filename, sha256=digest))
    reviews, records, votes, labels, audit = module.parse(root)
    summaries = common.write_benchmark(Path(out_dir) / source["id"], source, reviews,
                                       records, votes, labels, audit, raw_files)
    for r in summaries:
        decisions = common.tally([v for v in votes if v["review_id"] == r["review_id"]])
        print(f"{r['review_id']}: {r['n_records']} records, {r['n_records_with_votes']} with votes, "
              f"{r['n_raters']} raters, ta={r['n_label_ta_pos']} final={r['n_label_final_pos']} "
              f"reference={r['n_label_reference_pos']}, decisions={decisions}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=["all", *PARSERS], required=True)
    parser.add_argument("--raw", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    failed = False
    for source in sources():
        if args.source not in ("all", source["id"]):
            continue
        try:
            build_source(source, args.raw, args.out)
        except (ValueError, OSError) as exc:
            print(f"{source['id']}: {str(exc).replace(chr(10), ' ').replace(chr(13), ' ')}")
            failed = True
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()

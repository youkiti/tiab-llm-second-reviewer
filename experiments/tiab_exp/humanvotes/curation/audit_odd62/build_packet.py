"""Build the audit packet for the 62 reports whose linked record did not pass the abstract stage.

Usage: python build_packet.py <humanvotes root> <out dir>
Writes <out>/<auditor>/<part>/{items.jsonl,pdf_text/*.txt} for two auditors and two parts.
"""
import gzip
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

root = Path(sys.argv[1])
out = Path(sys.argv[2])
REPO = root.parents[2]
config = {r["review_id"]: r for r in json.loads(
    (REPO / "experiments/tiab_exp/humanvotes/vembye_reviews.json").read_text(encoding="utf-8"))["reviews"]}

items = [it for it in json.loads((root / "final_draft/page/items.json").read_text(encoding="utf-8"))
         if it["queue"] == "odd"]
assert len(items) == 62, len(items)
keys = {(it["review"], c["rid"]) for it in items for c in it["cands"]}
reviews = sorted({it["review"] for it in items})


def read_gz(name):
    with gzip.open(root / "bench/vembye2025" / name, "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


records = {(r["review_id"], r["record_id"]): r for r in read_gz("records.jsonl.gz")
           if (r["review_id"], r["record_id"]) in keys}
labels = {(r["review_id"], r["record_id"]): r for r in read_gz("labels.jsonl.gz")
          if (r["review_id"], r["record_id"]) in keys}
votes = defaultdict(list)
for r in read_gz("votes.jsonl.gz"):
    if (r["review_id"], r["record_id"]) in keys:
        votes[r["review_id"], r["record_id"]].append(r)
assert set(records) == keys and set(labels) == keys

# Raw RIS entries (authors, year, journal), without the abstract and keywords.
ris = {}
for review in reviews:
    folder = root / "raw/vembye2025" / config[review]["folder"]
    for filename in config[review]["ris"]:
        text = (folder / filename).read_text(encoding="utf-8-sig", errors="replace")
        for entry in text.split("\nER  -"):
            lines = [ln for ln in entry.splitlines() if ln.strip()]
            ids = [ln[6:].strip() for ln in lines if ln.startswith("U1  -")]
            for rid in ids:
                if (review, rid) in keys:
                    kept = [ln for ln in lines if ln[:2] not in ("AB", "KW", "N1", "N2")]
                    ris.setdefault((review, rid), []).append({"file": filename, "entry": "\n".join(kept)})
missing_ris = sorted(keys - set(ris))

rows = []
for it in items:
    cands = []
    for c in it["cands"]:
        key = (it["review"], c["rid"])
        lab = labels[key]
        cands.append({
            "record_id": c["rid"],
            "match_method": c["method"],
            "record_title": records[key]["title"],
            "record_abstract": records[key]["abstract"],
            "label_ta": lab["label_ta"],
            "ris_files": lab["raw"]["ris_files"],
            "eppi_item_flag": lab["raw"]["item_flag"],
            "votes": [{"rater": v["rater_id"], "decision": v["decision"], "columns": v["raw"]["columns"],
                       "flags": v["flags"], "undetermined_reason": v["undetermined_reason"]}
                      for v in votes[key]],
            "raw_ris": ris.get(key, []),
        })
    rows.append({
        "id": it["id"], "review": it["review"], "report": it["report"],
        "citation": {"first_author": it["author"], "year": it["year"], "title": it["title"],
                     "source": it["source"], "verbatim_from_extraction": it["verbatim"],
                     "pdf_pages_from_extraction": it["pages"]},
        "candidates": cands,
    })

parts = {"voluntary": ["campbell_voluntary"],
         "others": [r for r in reviews if r != "campbell_voluntary"]}
for auditor in ("opus", "astra"):
    for part, part_reviews in parts.items():
        folder = out / auditor / part
        (folder / "pdf_text").mkdir(parents=True, exist_ok=True)
        part_rows = [r for r in rows if r["review"] in part_reviews]
        with open(folder / "items.jsonl", "w", encoding="utf-8", newline="\n") as stream:
            for r in part_rows:
                stream.write(json.dumps(r, ensure_ascii=False) + "\n")
        for review in part_reviews:
            shutil.copyfile(root / "review_pdfs/_criteria" / f"{review}.txt", folder / "pdf_text" / f"{review}.txt")
        (folder / "ris_config.json").write_text(json.dumps(
            {r: {"vote_columns": config[r]["columns"], "ris_file_roles": config[r]["ris"]} for r in part_reviews},
            ensure_ascii=False, indent=1), encoding="utf-8")
        shutil.copyfile(out / "BRIEF.md", folder / "BRIEF.md")
        print(auditor, part, len(part_rows), "items", (folder / "items.jsonl").stat().st_size, "bytes")
print("records", len(keys), "without raw RIS entry", missing_ris)

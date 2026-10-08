"""Resolver's own checks on the merged audit.

1. For reports whose verdict rests on "no other record of this publication passed", search ALL records of
   the review (not only the linked candidates) for near-identical titles.
2. Show where each report's title sits in the PDF text relative to the reference-list headings.
3. Voluntary: how the final-inclusion links distribute over the RIS files.
"""
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

root = Path(sys.argv[1])
base = Path(__file__).parent
merged = [json.loads(x) for x in (base / "merged.jsonl").read_text(encoding="utf-8").splitlines()]


def norm(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


records = defaultdict(list)
with gzip.open(root / "bench/vembye2025/records.jsonl.gz", "rt", encoding="utf-8") as stream:
    for line in stream:
        r = json.loads(line)
        records[r["review_id"]].append((r["record_id"], norm(r["title"]), r["title"]))
labels = {}
with gzip.open(root / "bench/vembye2025/labels.jsonl.gz", "rt", encoding="utf-8") as stream:
    for line in stream:
        r = json.loads(line)
        labels[r["review_id"], r["record_id"]] = r

print("== 1. other records with a similar title (all records of the review) ==")
focus = [m for m in merged if m["verdict"] in ("HUMAN_EXCLUDED", "WRONG_LINK", "UNCLEAR")]
for m in focus:
    target = norm(m["title"])
    words = set(target.split())
    linked = {c["record_id"] for c in m["records"]}
    hits = []
    for rid, ntitle, title in records[m["review"]]:
        if rid in linked:
            continue
        other = set(ntitle.split())
        if not other or len(words & other) / max(1, len(words)) < 0.5:
            continue
        ratio = SequenceMatcher(None, target, ntitle).ratio()
        if ratio >= 0.7:
            lab = labels[m["review"], rid]
            hits.append((round(ratio, 2), rid, lab["label_ta"], lab["raw"]["ris_files"], title[:110]))
    hits.sort(reverse=True)
    print(m["id"], m["verdict"], "| n records in review", len(records[m["review"]]), "| similar unlinked:", len(hits))
    for h in hits[:4]:
        print("    ", h)

print("\n== 2. position of each title in the PDF text ==")
for review in sorted({m["review"] for m in merged}):
    lines = (root / "review_pdfs/_criteria" / f"{review}.txt").read_text(encoding="utf-8").splitlines()
    heads = [(i + 1, ln.strip()[:90]) for i, ln in enumerate(lines)
             if re.search(r"references to|other references|additional references|studies awaiting|ongoing studies", ln, re.I) and len(ln.strip()) < 90]
    print(review, "headings:", heads)
    flat = [norm(ln) for ln in lines]
    for m in [x for x in merged if x["review"] == review]:
        key = " ".join(norm(m["title"]).split()[:5])
        where = [i + 1 for i in range(len(flat)) if key and key in (flat[i] + " " + (flat[i + 1] if i + 1 < len(flat) else ""))]
        print("   ", m["report"], m["verdict"][:14], "lines", where[:8])

print("\n== 3. voluntary: final-inclusion links by RIS file ==")
by_file = Counter()
reports_by_file = defaultdict(set)
for (review, rid), lab in labels.items():
    if review == "campbell_voluntary" and lab["label_final"] == 1:
        key = ",".join(lab["raw"]["ris_files"])
        by_file[key] += 1
        reports_by_file[key].update(lab["raw"]["final_reports"])
print("records with label_final 1 by file:", dict(by_file))
print("distinct reports by file:", {k: len(v) for k, v in reports_by_file.items()})
n_file = Counter()
for (review, rid), lab in labels.items():
    if review == "campbell_voluntary":
        n_file[",".join(lab["raw"]["ris_files"])] += 1
print("all records by file:", dict(n_file))

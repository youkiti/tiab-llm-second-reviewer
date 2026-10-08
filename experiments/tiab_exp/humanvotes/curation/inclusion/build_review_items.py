"""Build the item list for the confirmation page from the draft links (10 reviews)."""
import gzip
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
REVIEWS = {
    "niph_who_qes_chronic_pain": "WHO QES chronic pain (BMC)",
    "campbell_adult_child_ratio": "Adult/child ratio",
    "campbell_asylum": "Asylum",
    "campbell_class_size": "Class size",
    "campbell_class_size_special_edu": "Class size, special education",
    "campbell_foster_adoptive": "Foster/adoptive",
    "campbell_inclusion": "Inclusion",
    "campbell_outreach": "Outreach",
    "campbell_service_learning": "Service learning",
    "campbell_voluntary": "Voluntary work",
}
abstracts = {}
with gzip.open(root / "bench" / "vembye2025" / "records.jsonl.gz", "rt", encoding="utf-8") as stream:
    for line in stream:
        row = json.loads(line)
        if row["review_id"] in REVIEWS:
            abstracts[row["review_id"], row["record_id"]] = (row["abstract"] or "")
items = []
for review_id, name in REVIEWS.items():
    for line in (root / "final_draft" / f"{review_id}.matches.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        settled = row["status"] in ("doi", "title_exact")
        if row["needs_confirmation"]:
            queue = "confirm"
        elif settled and any(m["label_ta"] != 1 for m in row["matches"]):
            queue = "odd"
        elif settled:
            queue = "settled"
        else:
            queue = "nolink"
        pages = sorted({e["page"] for e in row.get("evidence") or [] if isinstance(e.get("page"), int)})
        items.append(dict(
            id=f"{review_id}__{row['report_id']}", review=review_id, reviewName=name, report=row["report_id"],
            queue=queue, status=row["status"], author=row["first_author"], year=row["year"], title=row["title"],
            source=row["source"], verbatim=row["verbatim"], pages=pages, conf=row["extract_confidence"],
            cands=[dict(rid=m["record_id"], score=m["score"], method=m["method"], ta=m["label_ta"],
                        title=m["record_title"], abstract=abstracts[review_id, m["record_id"]][:1800])
                   for m in row["matches"]]))
order = {"confirm": 0, "odd": 1, "nolink": 2, "settled": 3}
items.sort(key=lambda it: (order[it["queue"]], list(REVIEWS).index(it["review"]), it["report"]))
out = root / "final_draft" / "page" / "items.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(items, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
counts = {}
for it in items:
    counts[it["queue"]] = counts.get(it["queue"], 0) + 1
print(len(items), counts, out.stat().st_size, "bytes")

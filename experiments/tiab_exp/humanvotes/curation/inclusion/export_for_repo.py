"""Write the two curated data files that the benchmark build reads (criteria and final inclusion).

Usage: python -I -X utf8 export_for_repo.py <humanvotes dir> <output dir>
"""
import json
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
draft = root / "final_draft"
REVIEWS = ["niph_who_qes_chronic_pain", "campbell_adult_child_ratio", "campbell_asylum", "campbell_class_size",
           "campbell_class_size_special_edu", "campbell_foster_adoptive", "campbell_inclusion", "campbell_outreach",
           "campbell_service_learning", "campbell_voluntary"]
decisions = {}
for path in (draft / "decisions_raw" / "decisions").glob("*.json"):
    doc = json.loads(path.read_text(encoding="utf-8"))
    decisions[path.stem] = doc.get("data", doc)
pdfs = {e["review_id"]: e for e in json.loads((root / "review_pdfs" / "manifest.json").read_text(encoding="utf-8"))
        if not e["file"].startswith("dietrichson-et-al-2017")}
final = []
for review in REVIEWS:
    reports = []
    for line in (draft / f"{review}.matches.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        d = decisions.get(f"{review}__{row['report_id']}")
        candidates = [m["record_id"] for m in row["matches"]]
        if d:
            status = {"link": "human_link", "none": "human_none", "hold": "human_hold"}[d["choice"]]
            records = list(d.get("records", [])) if d["choice"] == "link" else []
            decided_at = d["at"]
        elif row["status"] in ("doi", "title_exact"):
            status, records, decided_at = "exact_unreviewed", candidates, None
        else:
            status, records, decided_at = ("undecided_candidates" if candidates else "no_candidate"), [], None
        pages = sorted({e["page"] for e in row.get("evidence") or [] if isinstance(e.get("page"), int)})
        reports.append(dict(report_id=row["report_id"], study_label=row["study_label"], first_author=row["first_author"],
                            year=row["year"], title=row["title"], source=row["source"], pdf_pages=pages,
                            extract_confidence=row["extract_confidence"], match=row["status"], status=status,
                            records=records, decided_at=decided_at))
    final.append(dict(review_id=review, review_pdf=dict(file=pdfs[review]["file"], sha256=pdfs[review]["sha256"],
                                                        source=pdfs[review]["source"]), reports=reports))
criteria = json.loads((root / "review_pdfs" / "_criteria" / "criteria_confirmed.json").read_text(encoding="utf-8"))
criteria.sort(key=lambda r: REVIEWS.index(r["review_id"]))
for r in criteria:
    r["review_pdf"] = dict(file=pdfs[r["review_id"]]["file"], sha256=pdfs[r["review_id"]]["sha256"])
    del r["pdf"]
out.mkdir(parents=True, exist_ok=True)
(out / "vembye_final_inclusion.json").write_text(json.dumps(dict(format=1, curated="2026-10-08", reviews=final), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
(out / "vembye_criteria.json").write_text(json.dumps(dict(format=1, curated="2026-10-08", reviews=criteria), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
for r in final:
    linked = {x for rep in r["reports"] for x in rep["records"]}
    tally = {}
    for rep in r["reports"]:
        tally[rep["status"]] = tally.get(rep["status"], 0) + 1
    print(r["review_id"], len(r["reports"]), "reports", tally, "| records", len(linked))
print("total records", sum(len({x for rep in r["reports"] for x in rep["records"]}) for r in final),
      "| criteria fields", sum(len(r["fields"]) for r in criteria),
      "| replacement chars in criteria:", sum(f["text"].count("�") for r in criteria for f in r["fields"]))

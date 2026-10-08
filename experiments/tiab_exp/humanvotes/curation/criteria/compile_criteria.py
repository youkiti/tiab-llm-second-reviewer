"""Write the human-confirmed objectives and eligibility criteria, one file for all reviews.

Usage: python -I -X utf8 compile_criteria.py <_criteria dir>

Only passages the human marked "ok" on the confirmation page are written, and only if the decision was
made on the same extract file that is current now. The second reader's summaries are not PDF text and
are never written.
"""
import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
ORDER = ["objectives", "types_of_studies", "types_of_participants", "types_of_interventions", "types_of_comparisons",
         "types_of_outcomes", "settings_and_other", "exclusion_criteria", "eligibility_other"]
decisions = {}
for path in (root / "decisions_raw" / "criteria").glob("*.json"):
    doc = json.loads(path.read_text(encoding="utf-8"))
    decisions[path.stem] = doc.get("data", doc)
index = {e["review_id"]: e for e in json.loads((root / "index.json").read_text(encoding="utf-8"))}
out, skipped = [], []
for review in index:
    verdict = json.loads((root / f"{review}.verdict.json").read_text(encoding="utf-8"))
    data = json.loads((root / verdict["final_extracted"]).read_text(encoding="utf-8"))
    fields = []
    for f in sorted(data["fields"], key=lambda f: ORDER.index(f["field"])):
        d = decisions.get(f"{review}__{f['field']}")
        if not d or d["choice"] != "ok" or d.get("source") != verdict["final_extracted"]:
            skipped.append((review, f["field"], None if not d else d["choice"], None if not d else d.get("source")))
            continue
        fields.append(dict(field=f["field"], heading=f["heading"], text=f["text"],
                           segments=[dict(start_line=s["start_line"], end_line=s["end_line"],
                                          first_page=s["first_page"], last_page=s["last_page"]) for s in f["segments"]],
                           replacement_chars=f["checks"]["replacement_chars"],
                           second_reader=next((v["verdict"] for v in verdict["fields"] if v["field"] == f["field"]), None),
                           confirmed_by_human_at=d["at"], human_note=d.get("note", "")))
    text_file = root / f"{review}.txt"
    out.append(dict(review_id=review, pdf=index[review]["pdf"], text_file=text_file.name,
                    text_sha256=hashlib.sha256(text_file.read_bytes()).hexdigest(),
                    extract_file=verdict["final_extracted"], fields=fields,
                    no_separate_passage=[m["field"] for m in verdict.get("missing_confirmed", [])]))
(root / "criteria_confirmed.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
for r in out:
    print(r["review_id"], "|", len(r["fields"]), "fields |", sum(len(f["text"]) for f in r["fields"]), "chars |",
          ",".join(f["field"] for f in r["fields"]))
print("written:", sum(len(r["fields"]) for r in out), "fields; skipped:", skipped)

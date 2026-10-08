"""Combine the draft links with the human decisions into one list of record links per review.

Usage: python -I -X utf8 compile_links.py <humanvotes dir>

A link's basis is "human" when the report has a decision of choice "link" saved from the confirmation
page, and "exact_unreviewed" when it is a DOI or exact-title match that nobody has looked at. Reports
decided "none" or "hold", prefix/fuzzy candidates without a decision, and reports without any
candidate produce no link.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

root = Path(sys.argv[1]) / "final_draft"
REVIEWS = ["niph_who_qes_chronic_pain", "campbell_adult_child_ratio", "campbell_asylum", "campbell_class_size",
           "campbell_class_size_special_edu", "campbell_foster_adoptive", "campbell_inclusion", "campbell_outreach",
           "campbell_service_learning", "campbell_voluntary"]
decisions = {}
for path in sorted((root / "decisions_raw" / "decisions").glob("*.json")):
    doc = json.loads(path.read_text(encoding="utf-8"))
    decisions[path.stem] = doc.get("data", doc)
used = set()
links, summary = [], {}
for review in REVIEWS:
    rows = [json.loads(line) for line in (root / f"{review}.matches.jsonl").read_text(encoding="utf-8").splitlines()]
    outcome = Counter()
    per_record = defaultdict(lambda: dict(reports=[], basis=set(), label_ta=None))
    for row in rows:
        key = f"{review}__{row['report_id']}"
        known = {m["record_id"]: m["label_ta"] for m in row["matches"]}
        decision = decisions.get(key)
        if decision:
            used.add(key)
            choice = decision["choice"]
            if choice not in ("link", "none", "hold"):
                raise SystemExit(f"{key}: unknown choice {choice!r}")
            outcome["human_" + choice] += 1
            picked = decision.get("records", []) if choice == "link" else []
            unknown = [r for r in picked if r not in known]
            if unknown or (choice == "link" and not picked):
                raise SystemExit(f"{key}: decision names records that are not candidates, or none: {unknown}")
            basis = "human"
        elif row["status"] in ("doi", "title_exact"):
            outcome["exact_unreviewed"] += 1
            picked, basis = list(known), "exact_unreviewed"
        else:
            outcome["undecided_candidates" if row["matches"] else "no_candidate"] += 1
            picked, basis = [], None
        for record_id in picked:
            entry = per_record[record_id]
            entry["reports"].append(row["report_id"])
            entry["basis"].add(basis)
            entry["label_ta"] = known[record_id]
    for record_id, entry in per_record.items():
        links.append(dict(review_id=review, record_id=record_id, reports=entry["reports"],
                          basis="human" if entry["basis"] == {"human"} else
                          "exact_unreviewed" if entry["basis"] == {"exact_unreviewed"} else "both",
                          label_ta=entry["label_ta"]))
    summary[review] = dict(n_reports=len(rows), reports=dict(outcome), n_records_linked=len(per_record),
                           records_by_basis=dict(Counter(l["basis"] for l in links if l["review_id"] == review)),
                           records_by_label_ta={str(k): v for k, v in sorted(Counter(e["label_ta"] for e in per_record.values()).items(), key=str)})
unused = sorted(set(decisions) - used)
if unused:
    raise SystemExit(f"decisions that match no report: {unused}")
with open(root / "record_links.jsonl", "w", encoding="utf-8", newline="\n") as stream:
    for link in links:
        stream.write(json.dumps(link, ensure_ascii=False, sort_keys=True) + "\n")
(root / "record_links_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("decisions read:", len(decisions), dict(Counter(d["choice"] for d in decisions.values())))
for review, s in summary.items():
    print(review, json.dumps(s, ensure_ascii=False))
print("total records linked:", len(links), dict(Counter(l["basis"] for l in links)))

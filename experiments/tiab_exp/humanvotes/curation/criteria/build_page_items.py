"""Build the item list for the criteria confirmation page from the verified extracts."""
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
out = Path(sys.argv[2])
NAMES = {
    "niph_who_qes_chronic_pain": "WHO QES chronic pain (BMC)", "campbell_adult_child_ratio": "Adult/child ratio",
    "campbell_asylum": "Asylum", "campbell_class_size": "Class size",
    "campbell_class_size_special_edu": "Class size, special education", "campbell_foster_adoptive": "Foster/adoptive",
    "campbell_inclusion": "Inclusion", "campbell_outreach": "Outreach",
    "campbell_service_learning": "Service learning", "campbell_voluntary": "Voluntary work",
}
LABELS = {
    "objectives": "目的", "types_of_studies": "研究の種類", "types_of_participants": "参加者",
    "types_of_interventions": "介入", "types_of_comparisons": "比較", "types_of_outcomes": "アウトカム",
    "settings_and_other": "設定・その他", "exclusion_criteria": "除外基準", "eligibility_other": "適格基準（まとめ）",
}
ORDER = list(LABELS)
CONTEXT = 3
items, table = [], []
for review, name in NAMES.items():
    verdict = json.loads((root / f"{review}.verdict.json").read_text(encoding="utf-8"))
    final = root / verdict["final_extracted"]
    data = json.loads(final.read_text(encoding="utf-8"))
    lines = (root / f"{review}.txt").read_text(encoding="utf-8").split("\n")
    by_field = {f["field"]: f for f in verdict["fields"]}
    row = dict(review=review, corrected=verdict["corrected"], problems=data["problems"], fields={})
    for f in sorted(data["fields"], key=lambda f: ORDER.index(f["field"])):
        v = by_field.get(f["field"], {})
        first, last = f["segments"][0], f["segments"][-1]
        before = [l for l in lines[max(0, first["start_line"] - 1 - CONTEXT):first["start_line"] - 1]]
        after = [l for l in lines[last["end_line"]:last["end_line"] + CONTEXT]]
        segs = [dict(a=s["start_line"], b=s["end_line"], p1=s["first_page"], p2=s["last_page"],
                     text="\n".join(s["lines"]).replace("�", "□")) for s in f["segments"]]
        gaps = []
        for s, t in zip(f["segments"], f["segments"][1:]):
            gaps.append("\n".join(lines[s["end_line"]:t["start_line"] - 1]).replace("�", "□"))
        items.append(dict(
            id=f"{review}__{f['field']}", review=review, reviewName=name, field=f["field"], label=LABELS[f["field"]],
            heading=f["heading"], pages=sorted({p for s in f["segments"] for p in (s["first_page"], s["last_page"])}),
            segs=segs, gaps=gaps, before="\n".join(before).replace("�", "□"), after="\n".join(after).replace("�", "□"),
            chars=f["n_chars"], badChars=f["checks"]["replacement_chars"],
            firstOk=f["checks"]["first_words_match"], lastOk=f["checks"]["last_words_match"],
            verdict=v.get("verdict", "unchecked"), checked=v.get("checked", ""), issue=v.get("issue", ""),
            readerNote=f.get("note", ""), source=verdict["final_extracted"]))
        row["fields"][f["field"]] = (v.get("verdict", "unchecked"), f["n_chars"])
    missing = [dict(field=m["field"], label=LABELS.get(m["field"], m["field"]), reason=m.get("reason", ""))
               for m in verdict.get("missing_confirmed", [])]
    items.append(dict(id=f"{review}__summary", review=review, reviewName=name, field="summary", label="まとめと見つからなかった項目",
                      summary=verdict.get("summary", ""), missing=missing, verdict="summary", segs=[], gaps=[], pages=[]))
    row["missing"] = [m["field"] for m in missing]
    table.append(row)
out.parent.mkdir(parents=True, exist_ok=True)
text = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
assert "�" not in text
out.write_text(text, encoding="utf-8")
print(len(items), "items", out.stat().st_size, "bytes")
for row in table:
    print(row["review"], "| corrected" if row["corrected"] else "| as located", "|",
          ", ".join(f"{k}:{v[0]}({v[1]})" for k, v in row["fields"].items()), "| missing:", ",".join(row["missing"]),
          "| problems:", row["problems"])

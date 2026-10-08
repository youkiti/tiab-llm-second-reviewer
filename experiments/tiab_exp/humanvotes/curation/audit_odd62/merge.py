"""Merge the two audits into one table (merged.jsonl) and print it. Both auditors must agree on every compared field."""
import json
from pathlib import Path

base = Path(__file__).parent
rows = []
for part in ("others", "voluntary"):
    items = [json.loads(x) for x in (base / "opus" / part / "items.jsonl").read_text(encoding="utf-8").splitlines()]
    aud = {}
    for auditor in ("opus", "astra"):
        aud[auditor] = {r["id"]: r for r in map(json.loads, (base / auditor / part / "audit.jsonl").read_text(encoding="utf-8").splitlines())}
    for it in items:
        o, a = aud["opus"][it["id"]], aud["astra"][it["id"]]
        assert o["verdict"] == a["verdict"] and o["included_in_review"] == a["included_in_review"], it["id"]
        recs = []
        ar = {r["record_id"]: r for r in a["records"]}
        for c, r in zip(it["candidates"], o["records"]):
            assert c["record_id"] == r["record_id"]
            assert (r["same_publication"], r["ta_outcome"]) == (ar[r["record_id"]]["same_publication"], ar[r["record_id"]]["ta_outcome"])
            recs.append({"record_id": c["record_id"], "label_ta": c["label_ta"], "ris_files": c["ris_files"],
                         "votes": [(v["rater"], v["decision"], v["columns"]) for v in c["votes"]],
                         "same_publication": r["same_publication"], "ta_outcome": r["ta_outcome"],
                         "reason_opus": r["same_publication_reason"], "reason_astra": ar[r["record_id"]]["same_publication_reason"]})
        rows.append({"id": it["id"], "review": it["review"], "report": it["report"],
                     "author": it["citation"]["first_author"], "year": it["citation"]["year"], "title": it["citation"]["title"],
                     "verdict": o["verdict"], "included_in_review": o["included_in_review"],
                     "page_opus": o["included_evidence"]["page"], "page_astra": a["included_evidence"]["page"],
                     "group_opus": o["included_group"], "group_astra": a["included_group"],
                     "conf_opus": o["confidence"], "conf_astra": a["confidence"],
                     "note_opus": o["note"], "note_astra": a["note"], "records": recs})
with open(base / "merged.jsonl", "w", encoding="utf-8", newline="\n") as stream:
    for r in rows:
        stream.write(json.dumps(r, ensure_ascii=False) + "\n")
for r in rows:
    print(f"\n{r['id']} | {r['author']} {r['year']} | {r['verdict']} | conf {r['conf_opus']}/{r['conf_astra']} | p{r['page_opus']}/{r['page_astra']}")
    print("   title:", r["title"][:110])
    for c in r["records"]:
        votes = " ".join(f"{d}[{'+'.join(cols)}]" for _, d, cols in c["votes"])
        print(f"   rec {c['record_id']} ta={c['label_ta']} {','.join(c['ris_files'])} same={c['same_publication']} {c['ta_outcome']} | {votes}")
    if r["verdict"] not in ("PASSED_VIA_OTHER_RECORD", "SET_ASIDE_NOT_EXCLUDED") or "medium" in (r["conf_opus"], r["conf_astra"]) or "low" in (r["conf_opus"], r["conf_astra"]):
        print("   O:", r["note_opus"][:400])
        print("   A:", r["note_astra"][:400])

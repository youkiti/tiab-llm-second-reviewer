"""Counts and the per-report appendix table for the report. Reads merged.jsonl only."""
import json
from collections import Counter
from pathlib import Path

base = Path(__file__).parent
merged = [json.loads(x) for x in (base / "merged.jsonl").read_text(encoding="utf-8").splitlines()]
JA = {"HUMAN_EXCLUDED": "抄録で除外", "PASSED_VIA_OTHER_RECORD": "別レコードが通過", "SET_ASIDE_NOT_EXCLUDED": "保留（除外ではない）",
      "WRONG_LINK": "対応づけの誤り", "UNCLEAR": "判定不能"}
print(len(merged), Counter(m["verdict"] for m in merged))
print(sorted(Counter((m["review"], m["verdict"]) for m in merged).items()))
print("records:", sum(len(m["records"]) for m in merged), "distinct:", len({(m["review"], c["record_id"]) for m in merged for c in m["records"]}))
print("records by same_publication:", Counter(c["same_publication"] for m in merged for c in m["records"]))
print("non-pass records by same_publication:", Counter(c["same_publication"] for m in merged for c in m["records"] if c["label_ta"] != 1))
print("distinct non-pass records that are not the same publication:",
      sorted({(m["review"], c["record_id"]) for m in merged for c in m["records"] if c["label_ta"] != 1 and c["same_publication"] != "yes"}))
print("distinct passed records that are not the same publication:",
      sorted({(m["review"], c["record_id"], m["report"]) for m in merged for c in m["records"] if c["label_ta"] == 1 and c["same_publication"] != "yes"}))
print("excluded same-publication records in PASSED reports:",
      len({(m["review"], c["record_id"]) for m in merged if m["verdict"] == "PASSED_VIA_OTHER_RECORD" for c in m["records"]
           if c["label_ta"] == 0 and c["same_publication"] == "yes"}))
print("\nHUMAN_EXCLUDED by vote pattern:")
pat = Counter()
for m in merged:
    if m["verdict"] == "HUMAN_EXCLUDED":
        same = [c for c in m["records"] if c["same_publication"] == "yes"]
        key = tuple(sorted(tuple(sorted(str(d) + ("/uncertain" if "Uncertain" in cols else "") for _, d, cols in c["votes"])) for c in same))
        pat[m["review"], key] += 1
for k, n in sorted(pat.items(), key=str):
    print("  ", n, k)
print("\nSET_ASIDE by vote pattern:", Counter(
    tuple(sorted("uncertain" if "Uncertain" in cols else str(d) for _, d, cols in c["votes"]))
    for m in merged if m["verdict"] == "SET_ASIDE_NOT_EXCLUDED" for c in m["records"] if c["ta_outcome"] == "set_aside"))

lines = ["| レビュー | 報告 | 著者・年 | 結論 | レコード（RIS の区分／票） |", "|---|---|---|---|---|"]
for m in merged:
    recs = []
    for c in m["records"]:
        votes = "・".join("保留" if "Uncertain" in cols and d is None else ("両方に印" if d is None else {"include": "通過", "exclude": "除外"}[d]) for _, d, cols in c["votes"])
        role = {1: "通過", 0: "除外"}.get(c["label_ta"], "保留" if "uncertainTA.ris" in c["ris_files"] else "両方のファイル")
        same = {"yes": "", "no": "、別の文献", "unclear": "、同一か不明"}[c["same_publication"]]
        recs.append(f"`{c['record_id']}` {role}（{votes}）{same}")
    lines.append(f"| {m['review'].replace('campbell_', '')} | {m['report']} | {m['author']} {m['year']} | {JA[m['verdict']]} | {'<br>'.join(recs)} |")
(base / "appendix_table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\nappendix rows", len(lines) - 2)

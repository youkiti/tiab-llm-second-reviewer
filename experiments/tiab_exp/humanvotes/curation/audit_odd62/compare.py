"""Compare the two auditors' audit.jsonl for one part. Usage: python compare.py <part>"""
import json
import sys
from collections import Counter
from pathlib import Path

part = sys.argv[1]
base = Path(__file__).parent


def load(auditor):
    rows = [json.loads(line) for line in (base / auditor / part / "audit.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    return {r["id"]: r for r in rows}


items = [json.loads(line) for line in (base / "opus" / part / "items.jsonl").read_text(encoding="utf-8").splitlines()]
a, b = load("opus"), load("astra")
ids = [it["id"] for it in items]
print("items", len(ids), "opus", len(a), "astra", len(b), "missing opus", [i for i in ids if i not in a], "missing astra", [i for i in ids if i not in b])
print("opus ", sorted(Counter(r["verdict"] for r in a.values()).items()))
print("astra", sorted(Counter(r["verdict"] for r in b.values()).items()))
n_diff = 0
for it in items:
    i = it["id"]
    x, y = a.get(i), b.get(i)
    if not x or not y:
        continue
    diffs = []
    if x["verdict"] != y["verdict"]:
        diffs.append(f"verdict {x['verdict']} / {y['verdict']}")
    if x["included_in_review"] != y["included_in_review"]:
        diffs.append(f"included {x['included_in_review']} / {y['included_in_review']}")
    rx = {r["record_id"]: r for r in x["records"]}
    ry = {r["record_id"]: r for r in y["records"]}
    for c in it["candidates"]:
        rid = c["record_id"]
        if rid not in rx or rid not in ry:
            diffs.append(f"record {rid} missing")
            continue
        for key in ("same_publication", "ta_outcome"):
            if rx[rid][key] != ry[rid][key]:
                diffs.append(f"{rid} {key} {rx[rid][key]} / {ry[rid][key]}")
    if diffs:
        n_diff += 1
        print("\n##", i, "|", it["citation"]["first_author"], it["citation"]["year"])
        for d in diffs:
            print("  -", d)
        print("  opus :", x["confidence"], "|", x["note"])
        print("  astra:", y["confidence"], "|", y["note"])
        for rid in rx:
            print("  opus  rec", rid, rx[rid]["same_publication"], rx[rid]["ta_outcome"], "|", rx[rid]["same_publication_reason"][:200])
            if rid in ry:
                print("  astra rec", rid, ry[rid]["same_publication"], ry[rid]["ta_outcome"], "|", ry[rid]["same_publication_reason"][:200])
print("\nreports with any difference (opus / astra):", n_diff)

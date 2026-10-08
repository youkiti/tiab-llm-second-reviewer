"""Resolver checks, part 2: non-passing final-positive records outside the 62 reports, and Endsley 1976."""
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])
base = Path(__file__).parent
merged = [json.loads(x) for x in (base / "merged.jsonl").read_text(encoding="utf-8").splitlines()]
audited = {(m["review"], c["record_id"]) for m in merged for c in m["records"]}
audited_reports = {(m["review"], m["report"]) for m in merged}


def read(name):
    with gzip.open(root / "bench/vembye2025" / name, "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


labels = {(r["review_id"], r["record_id"]): r for r in read("labels.jsonl.gz")}
pos = {k: v for k, v in labels.items() if v["label_final"] == 1}
print("records with label_final 1:", len(pos), "by label_ta:", Counter(str(v["label_ta"]) for v in pos.values()))
nonpass = {k: v for k, v in pos.items() if v["label_ta"] != 1}
print("non-passing final-positive records:", len(nonpass), "| in the 62-report audit:", len(set(nonpass) & audited))
outside = {k: v for k, v in nonpass.items() if k not in audited}
want = set(outside) | {("campbell_adult_child_ratio", r) for r in ("46105067", "46102621", "46104386", "46101744")}
recs = {(r["review_id"], r["record_id"]): r for r in read("records.jsonl.gz") if (r["review_id"], r["record_id"]) in want}
votes = {}
for v in read("votes.jsonl.gz"):
    k = (v["review_id"], v["record_id"])
    if k in want:
        votes.setdefault(k, []).append((v["rater_id"], v["decision"], v["raw"]["columns"]))
final = json.loads((root.parents[2] / "experiments/tiab_exp/humanvotes/vembye_final_inclusion.json").read_text(encoding="utf-8"))
print("final inclusion file top-level keys:", list(final)[:6] if isinstance(final, dict) else type(final))
for k in sorted(want):
    lab = labels[k]
    print("\n", k, "ta", lab["label_ta"], lab["raw"]["ris_files"], "final", lab["label_final"], lab["raw"]["final_basis"], lab["raw"]["final_reports"],
          "| in audit" if k in audited else "| NOT in audit")
    print("   title:", recs[k]["title"])
    print("   votes:", votes.get(k))
    print("   abstract:", (recs[k]["abstract"] or "")[:500])

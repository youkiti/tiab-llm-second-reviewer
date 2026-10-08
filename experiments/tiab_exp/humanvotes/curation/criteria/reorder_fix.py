"""Apply reading-order corrections that the second reader described but could not express (2026-10-08).

Each entry replaces one field's segments and first/last words in the review's current spans file and
writes <review>.spans.v2.json; the verdict file is updated to point at the re-cut extract.
"""
import json
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
FIXES = {
    "campbell_foster_adoptive": {"types_of_interventions": [(169, 169), (149, 151)]},
    "campbell_inclusion": {"types_of_outcomes": [(219, 220), (205, 212)]},
    "campbell_outreach": {"types_of_studies": [(160, 164), (152, 152)]},
    "campbell_service_learning": {"types_of_outcomes": [(192, 192), (183, 183), (194, 200), (210, 212)],
                                  "objectives": [(161, 161), (153, 153)]},
}
NOTE = "読む順に合わせて行の並びを入れ替えた（Opus の指摘に基づき Claude が適用）。"
for review, fields in FIXES.items():
    verdict_path = root / f"{review}.verdict.json"
    verdict = json.loads(verdict_path.read_text(encoding="utf-8"))
    base = root / (f"{review}.spans.v2.json" if verdict["corrected"] else f"{review}.spans.json")
    spans = json.loads(base.read_text(encoding="utf-8"))
    lines = (root / f"{review}.txt").read_text(encoding="utf-8").split("\n")
    for item in spans["fields"]:
        if item["field"] in fields:
            segs = fields[item["field"]]
            item["segments"] = [dict(start_line=a, end_line=b) for a, b in segs]
            body = " ".join(line for a, b in segs for line in lines[a - 1:b]).split()
            item["first_words"], item["last_words"] = " ".join(body[:8]), " ".join(body[-8:])
    out_spans, out_cut = root / f"{review}.spans.v2.json", root / f"{review}.extracted.v2.json"
    out_spans.write_text(json.dumps(spans, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    run = subprocess.run([sys.executable, "-I", "-X", "utf8", str(root / "slice_spans.py"), str(root / f"{review}.txt"),
                          str(out_spans), str(out_cut)], capture_output=True, text=True, encoding="utf-8")
    print(review, "exit", run.returncode)
    print(run.stdout.strip())
    if run.returncode:
        raise SystemExit(run.stderr)
    verdict["corrected"], verdict["final_extracted"] = True, out_cut.name
    for v in verdict["fields"]:
        if v["field"] in fields and NOTE not in v.get("issue", ""):
            v["issue"] = (v.get("issue", "") + " " + NOTE).strip()
            if v["verdict"] == "ok":
                v["verdict"] = "corrected"
    verdict_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

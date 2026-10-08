"""Write each review PDF as reading-order text (pdftotext without -layout), one marker line per page."""
import json
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
REVIEWS = ["niph_who_qes_chronic_pain", "campbell_adult_child_ratio", "campbell_asylum", "campbell_class_size",
           "campbell_class_size_special_edu", "campbell_foster_adoptive", "campbell_inclusion", "campbell_outreach",
           "campbell_service_learning", "campbell_voluntary"]
out = root / "_criteria"
index = []
for entry in json.loads((root / "manifest.json").read_text(encoding="utf-8")):
    if entry["review_id"] not in REVIEWS:
        continue
    pdf = root / entry["review_id"] / entry["file"]
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    pages = int(next(line.split()[1] for line in info.splitlines() if line.startswith("Pages:")))
    lines = []
    for page in range(1, pages + 1):
        text = subprocess.run(["pdftotext", "-enc", "UTF-8", "-f", str(page), "-l", str(page), str(pdf), "-"],
                              capture_output=True).stdout.decode("utf-8", "replace").replace("\f", "")
        lines.append(f"===== PDF page {page} of {pages} =====")
        lines.extend(line.rstrip() for line in text.replace("\r\n", "\n").split("\n"))
    target = out / f"{entry['review_id']}.txt"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    index.append(dict(review_id=entry["review_id"], pdf=entry["file"], pages=pages, text=target.as_posix(), lines=len(lines)))
    print(entry["review_id"], pages, "pages", len(lines), "lines")
(out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

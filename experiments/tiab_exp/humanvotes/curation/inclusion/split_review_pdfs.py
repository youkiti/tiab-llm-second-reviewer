"""Split each review PDF into text chunks of at most 40 pages, with a marker line before every page."""
import json
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
size = int(sys.argv[2])
max_chars = int(sys.argv[3])
skip = {"dietrichson-et-al-2017-academic-interventions-for-elementary-and-middle-school-students-with-low-socioeconomic-status-a-1.pdf"}
out_root = root / "_chunks"
chunks = []
for entry in json.loads((root / "manifest.json").read_text(encoding="utf-8")):
    if entry["file"] in skip:
        continue
    pdf = root / entry["review_id"] / entry["file"]
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    pages = int(next(line.split()[1] for line in info.splitlines() if line.startswith("Pages:")))
    stem = "".join(ch if ch.isalnum() else "_" for ch in pdf.stem)[:40].strip("_")
    texts = []
    for page in range(1, pages + 1):
        text = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", "-f", str(page), "-l", str(page), str(pdf), "-"],
                              capture_output=True).stdout.decode("utf-8", "replace").replace("\f", "")
        texts.append((not text.strip(), f"\n===== PDF page {page} of {pages} =====\n{text}"))
    groups, current = [], []
    for page, item in enumerate(texts, 1):
        if current and (len(current) >= size or sum(len(t[1][1]) for t in current) + len(item[1]) > max_chars):
            groups.append(current)
            current = []
        current.append((page, item))
    groups.append(current)
    for group in groups:
        start, end = group[0][0], group[-1][0]
        parts, empty = [t[1][1] for t in group], sum(t[1][0] for t in group)
        target = out_root / entry["review_id"] / f"{stem}_p{start:03d}-{end:03d}.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("".join(parts), encoding="utf-8")
        chunks.append(dict(review_id=entry["review_id"], pdf=entry["file"], pdf_path=pdf.as_posix(), pages=pages,
                           first_page=start, last_page=end, text_path=target.as_posix(),
                           chars=sum(map(len, parts)), lines=sum(p.count("\n") for p in parts) + 1, empty_pages=empty))
        print(f"{entry['review_id']} p{start}-{end}/{pages}: {chunks[-1]['chars']} chars, {empty} empty pages")
(out_root / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(len(chunks), "chunks,", len({c["pdf"] for c in chunks}), "pdfs,", len({c["review_id"] for c in chunks}), "reviews,",
      sum(c["empty_pages"] for c in chunks), "empty pages, max chars", max(c["chars"] for c in chunks))

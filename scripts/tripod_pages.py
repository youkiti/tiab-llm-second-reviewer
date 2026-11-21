"""Check and record the manuscript behind the TRIPOD-LLM checklist pages.

Usage:
    python scripts/tripod_pages.py status
    python scripts/tripod_pages.py compare --pdf-1.5 manuscript.pdf --out pages.md
    python scripts/tripod_pages.py record --spacing 1.5 --pdf manuscript.pdf
"""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

import build_final_docx as build

VERDICTS = ("no page", "no section named", "section start", "inside section", "OUTSIDE", "anchor not found")
NOTE = "scripts/tripod_pages.py record writes this file, which describes the manuscript from which the page numbers in docs/tripod_llm_checklist.md were drawn."


def squeeze(text):
    """Normalize text for comparison with PDF extraction."""
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def normalize_heading(text):
    """Normalize Unicode and whitespace while preserving case and punctuation."""
    return " ".join(unicodedata.normalize("NFKC", text).split())


def plain_blocks(out):
    """Convert the manuscript body to plain-text blocks with pandoc."""
    result = subprocess.run(["pandoc", "-f", "markdown", "-t", "plain", "--wrap=none"], input=build.manuscript_body(out).encode("utf-8"), stdout=subprocess.PIPE, check=True)
    text = result.stdout.decode("utf-8").replace("\r\n", "\n")
    return [b.strip() for b in re.split(r"\n\s*\n", text) if squeeze(b)]


def manuscript_anchors(out):
    """Collect title, headings, captions, and the References end marker."""
    lines = build.manuscript_body(out).splitlines()
    anchors = [{"name": "Title", "text": lines[0].strip("# *"), "kind": "title", "level": 1, "parent": None}]
    parent = None
    for line in lines[1:]:
        heading = re.match(r"^(#{2,4}) (.+)$", line)
        caption = re.match(r"^\*\*((Table|Figure) \d+)\.", line)
        if heading:
            level, name = len(heading[1]), heading[2].strip()
            if level == 2:
                parent = len(anchors)
            anchors.append({"name": name, "text": name, "kind": "heading", "level": level, "parent": parent if level > 2 else None})
        elif caption:
            anchors.append({"name": caption[1], "text": caption[1] + ".", "kind": "caption", "level": None, "parent": None})
    anchors.append({"name": "References", "text": "References", "kind": "heading", "level": 2, "parent": None})
    return anchors


def locate_anchors(out, pages):
    """Find anchors in document order using up to three complete PDF lines."""
    anchors = manuscript_anchors(out)
    position = (0, 0)
    for anchor in anchors:
        anchor["start"] = None
        target = squeeze(anchor["text"]) if anchor["kind"] == "caption" else normalize_heading(anchor["text"])
        for p in range(position[0], len(pages)):
            lines = pages[p].splitlines()
            for line in range(position[1] if p == position[0] else 0, len(lines)):
                if anchor["kind"] == "caption":
                    found = squeeze(lines[line]).startswith(target)
                else:
                    found = any(normalize_heading(" ".join(lines[line:line + n])) == target for n in (1, 2, 3))
                if found:
                    anchor["start"] = p + 1
                    position = (p, line + 1)
                    break
            if anchor["start"] is not None:
                break
    for i, anchor in enumerate(anchors):
        if anchor["kind"] == "title":
            anchor["end"] = 1 if anchor["start"] is not None else None
            continue
        following = anchors[i + 1:]
        if anchor["kind"] == "heading":
            following = [a for a in following if a["kind"] == "heading" and a["level"] <= anchor["level"]]
        anchor["end"] = following[0]["start"] if following else len(pages)
    return anchors


def reported_matches(reported, anchors):
    """Match whole section phrases, consuming longer names before shorter ones."""
    matches, consumed = [], []
    candidates = sorted(enumerate(anchors), key=lambda pair: -len(pair[1]["name"]))
    for i, anchor in candidates:
        if anchor["name"] == "References":
            continue
        name = anchor["name"]
        pattern = r"^Title\b" if anchor["kind"] == "title" else r"(?<!\w)" + re.escape(name) + r"(?!\w)"
        flags = re.I if anchor["kind"] == "heading" and anchor["level"] == 2 else 0
        for match in re.finditer(pattern, reported, flags):
            if not any(match.start() < end and match.end() > start and name != consumed_name for start, end, consumed_name in consumed):
                matches.append(i)
                consumed.append((*match.span(), name))
    parents = {anchors[i]["parent"] for i in matches if anchors[i]["parent"] is not None}
    return [anchors[i] for i in sorted(set(matches) - parents)]


def checklist_rows(checklist_text, spacing, anchors):
    """Assess the typed page in each checklist row against matched ranges."""
    rows = []
    for line in checklist_text.replace("\r\n", "\n").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells[0] == "Section" or re.fullmatch(r"[-: ]+", cells[0]):
            continue
        reported, page = cells[3], cells[4 if spacing == "1.5" else 5]
        matches = reported_matches(reported, anchors)
        number = int(page) if page.isdigit() else None
        if not page:
            verdict = "no page"
        elif not matches:
            verdict = "no section named"
        elif any(a["start"] is None or a["end"] is None for a in matches):
            verdict = "anchor not found"
        elif any(number == a["start"] for a in matches):
            verdict = "section start"
        elif number is not None and any(a["start"] <= number <= a["end"] for a in matches):
            verdict = "inside section"
        else:
            verdict = "OUTSIDE"
        rows.append({"item": cells[1], "reported": reported, "page": page, "matches": matches, "verdict": verdict})
    return rows


def analyze_pdf(out, checklist_text, spacing, pdf):
    """Read a PDF and compare its text, anchors, and checklist pages."""
    import pymupdf

    with pymupdf.open(pdf) as document:
        pages = [page.get_text() for page in document]
    blocks = plain_blocks(out)
    text = squeeze("".join(pages))
    missing = [block for block in blocks if squeeze(block) not in text]
    anchors = locate_anchors(out, pages)
    return {"blocks": len(blocks), "missing": missing, "anchors": anchors, "rows": checklist_rows(checklist_text, spacing, anchors)}


def anchor_range(anchor):
    """Format an anchor and its inclusive page range."""
    if anchor["start"] is None:
        return anchor["name"] + " not found"
    end = anchor["end"] if anchor["end"] is not None else "?"
    return f"{anchor['name']} p.{anchor['start']}-{end}"


def markdown_report(result, spacing):
    """Render the comparison as Markdown."""
    lines = [f"## Spacing {spacing}", "", f"PDF matches the current manuscript: {'yes' if not result['missing'] else 'no'}. Blocks: {result['blocks']}; missing: {len(result['missing'])}."]
    lines += ["- Missing: " + block[:80].replace("\n", " ") for block in result["missing"][:10]]
    lines += ["", "| Anchor | Start page | Range |", "| --- | --- | --- |"]
    lines += [f"| {a['name']} | {a['start'] or 'not found'} | {anchor_range(a)} |" for a in result["anchors"]]
    lines += ["", "| Item | Reported | Sections found in the PDF | Page now | Verdict |", "| --- | --- | --- | --- | --- |"]
    for row in result["rows"]:
        sections = "; ".join(anchor_range(a) for a in row["matches"])
        lines.append(f"| {row['item']} | {row['reported']} | {sections} | {row['page']} | {row['verdict']} |")
    counts = Counter(row["verdict"] for row in result["rows"])
    lines += ["", "Summary: " + "; ".join(f"{v}: {counts[v]}" for v in VERDICTS) + ".", ""]
    return "\n".join(lines)


def status(out, record_path):
    """Print the currency of both spacing records."""
    record, current = build.read_page_record(record_path), build.page_fingerprint(out)
    stale = False
    for spacing in ("1.5", "1"):
        entry = record.get(spacing)
        reasons = build.page_reasons(entry, current)
        recorded = entry.get("recorded_on", "none") if isinstance(entry, dict) else "none"
        print(f"Spacing {spacing}: recorded_on {recorded}; " + ("out of date: " + "; ".join(reasons) if reasons else "current"))
        stale = stale or bool(reasons)
    return int(stale)


def record_pages(out, checklist_text, spacing, pdf, record_path, force=False):
    """Record one spacing only after checking its PDF and checklist pages."""
    result = analyze_pdf(out, checklist_text, spacing, pdf)
    failures = []
    if result["missing"]:
        failures.append(f"PDF lacks {len(result['missing'])} manuscript blocks")
    bad = [r for r in result["rows"] if r["verdict"] in ("OUTSIDE", "anchor not found")]
    if bad:
        failures.append("checklist rows: " + ", ".join(f"{r['item']} {r['verdict']}" for r in bad))
    if failures:
        print(("WARNING: --force overrides: " if force else "Record refused: ") + "; ".join(failures), file=sys.stderr)
        if not force:
            return 1
    record = build.read_page_record(record_path)
    record.setdefault("note", NOTE)
    record.setdefault("1.5", None)
    record.setdefault("1", None)
    record[spacing] = dict(build.page_fingerprint(out), recorded_on=date.today().isoformat())
    Path(record_path).write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "compare", "record"):
        command = commands.add_parser(name)
        command.add_argument("--record", type=Path, default=build.PAGES_RECORD)
        if name == "compare":
            command.add_argument("--pdf-1.5", dest="pdf15", type=Path)
            command.add_argument("--pdf-1", dest="pdf1", type=Path)
            command.add_argument("--out", type=Path)
        if name == "record":
            command.add_argument("--spacing", choices=["1.5", "1"], required=True)
            command.add_argument("--pdf", type=Path, required=True)
            command.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.command == "compare" and not (args.pdf15 or args.pdf1):
        parser.error("compare requires at least one of --pdf-1.5 or --pdf-1")
    try:
        out, _ = build.manuscript_markdown()
        if args.command == "status":
            return status(out, args.record)
        checklist_text = (build.ROOT / "docs" / "tripod_llm_checklist.md").read_text(encoding="utf-8").replace("\r\n", "\n")
        if args.command == "record":
            return record_pages(out, checklist_text, args.spacing, args.pdf, args.record, args.force)
        report = "\n".join(markdown_report(analyze_pdf(out, checklist_text, spacing, pdf), spacing) for spacing, pdf in (("1.5", args.pdf15), ("1", args.pdf1)) if pdf)
        print(report, end="")
        if args.out:
            args.out.write_text(report, encoding="utf-8", newline="\n")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

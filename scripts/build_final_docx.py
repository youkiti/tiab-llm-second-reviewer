"""Build the final manuscript as Markdown for pandoc, with no tracked changes.

Figures and tables are placed right after the paragraph that first cites them.
Citations [Author year] become superscript numbers in order of first citation.

Usage:
    python scripts/build_final_docx.py --out-dir final --stem "LLM second reviewer" --date 2026-11-02
    python scripts/build_final_docx.py --out-dir final --date 2026-11-02 --spacing 1  # single-spaced, for arXiv
    python scripts/build_final_docx.py --out-dir draft --date 2026-11-02 --allow-stale-pages  # draft, TRIPOD-LLM page numbers not checked
"""
import argparse
import hashlib
import inspect
import json
import re
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIGURE_FILES = ("strategies_figure1.png", "external61_figure1.png", "posthoc_p1a.png")
PAGES_RECORD = ROOT / "docs" / "tripod_llm_checklist_pages.json"
CITATION = re.compile(r"\s*\[((?:[A-Z][^\]\[]*?\d{4}|Cochrane Handbook)(?:; (?:[A-Z][^\]\[]*?\d{4}|[a-z][^\]\[]*?\d{4}|Cochrane Handbook))*|van de Schoot 2021)\]([.,:]?)")


def read_references():
    refs = {}
    for line in (ROOT / "docs" / "references.md").read_text(encoding="utf-8").splitlines():
        if " | " in line and not line.startswith("Each line"):
            key, text = line.split(" | ", 1)
            refs[key.strip()] = text.strip()
    return refs


def compress(numbers):
    """Write sorted numbers as Nature does: 1,2 and 4-6 with an en dash."""
    numbers = sorted(numbers)
    parts = []
    start = previous = numbers[0]
    for n in numbers[1:] + [None]:
        if n is not None and n == previous + 1:
            previous = n
            continue
        if previous - start >= 2:
            parts.append(f"{start}–{previous}")
        elif previous == start:
            parts.append(str(start))
        else:
            parts.append(f"{start},{previous}")
        start = previous = n
    return ",".join(parts)


def number_citations(body, refs):
    order = []

    def replace(match):
        keys = [k.strip() for k in match.group(1).split(";")]
        for key in keys:
            if key not in refs:
                raise KeyError(f"no reference for {key}")
            if key not in order:
                order.append(key)
        return f"{match.group(2)}^{compress([order.index(k) + 1 for k in keys])}^"

    body = CITATION.sub(replace, body)
    left = re.findall(r"\[[A-Z][^\]]*\d{4}\]", body)
    if left:
        raise ValueError(f"citations left: {left}")
    unused = [k for k in refs if k not in order]
    if unused:
        raise ValueError(f"references not cited: {unused}")
    return body, [f"{i}. {refs[k]}" for i, k in enumerate(order, 1)]


def widen(block):
    """Set pandoc's relative column widths from the cell lengths."""
    lines = block.split("\n")
    rows = [i for i, line in enumerate(lines) if line.startswith("|")]
    cells = [[c.strip() for c in lines[i].strip("|").split("|")] for i in rows]
    separator = rows[1]
    body = [c for i, c in zip(rows, cells) if i != separator]
    widths = []
    for j in range(len(cells[0])):
        header_word = max((len(w) for w in body[0][j].split()), default=3)
        longest = max(len(r[j]) for r in body[1:])
        widths.append(max(header_word + 3, min(longest, 22), 11))
    lines[separator] = "|" + "|".join("-" * w for w in widths) + "|"
    return "\n".join(lines)


def insert_after(body, anchor, addition):
    paragraphs = body.split("\n\n")
    matches = [i for i, paragraph in enumerate(paragraphs) if paragraph.startswith(anchor)]
    if len(matches) != 1:
        raise ValueError(f"expected one paragraph for anchor {anchor!r}, found {len(matches)}")
    paragraphs.insert(matches[0] + 1, addition)
    return "\n\n".join(paragraphs)


def to_docx(markdown, docx, landscape, single):
    """Run pandoc, scale every table to the text width, and set the line spacing."""
    subprocess.run(["pandoc", str(markdown), "-f", "markdown", "-t", "docx", f"--reference-doc={ROOT / 'docs' / 'reference.docx'}", "--syntax-highlighting=none", f"--resource-path={ROOT}", "-o", str(docx)], check=True)
    width = 12900 if landscape else 9000
    temporary = docx.with_suffix(".tmp")

    def grid(match):
        columns = [int(x) for x in re.findall(r'w:w="(\d+)"', match.group(0))]
        return "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{round(x * width / sum(columns))}" />' for x in columns) + "</w:tblGrid>"

    with zipfile.ZipFile(docx) as source, zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "word/document.xml":
                xml = re.sub(r"<w:tblGrid>.*?</w:tblGrid>", grid, data.decode("utf-8"), flags=re.S)
                # Keep each table row on one page, and each header row with the row after it.
                xml = re.sub(r"<w:tr>(?!<w:trPr>)", "<w:tr><w:trPr><w:cantSplit /></w:trPr>", xml).replace("<w:tr><w:trPr><w:tblHeader", "<w:tr><w:trPr><w:cantSplit /><w:tblHeader")
                xml = re.sub(r"<w:tr><w:trPr><w:cantSplit /><w:tblHeader.*?</w:tr>", lambda m: m.group(0).replace('<w:pStyle w:val="Compact" />', '<w:pStyle w:val="Compact" /><w:keepNext />'), xml, flags=re.S)
                if landscape:
                    xml, n = re.subn(r"<w:pgSz [^>]*/>", '<w:pgSz w:w="15840" w:h="12240" w:orient="landscape" />', xml)
                    if n == 0:
                        xml = xml.replace("</w:body>", '<w:sectPr><w:pgSz w:w="15840" w:h="12240" w:orient="landscape" /><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0" /></w:sectPr></w:body>')
                data = xml.encode("utf-8")
            if item.filename == "word/styles.xml" and single:
                data = data.replace(b'w:line="360"', b'w:line="240"')
            target.writestr(item, data)
    temporary.replace(docx)
    with zipfile.ZipFile(docx) as check:
        if check.testzip() is not None:
            raise ValueError("damaged docx")


def checklist(single):
    """Keep the page column of the chosen line spacing."""
    lines = []
    for line in (ROOT / "docs" / "tripod_llm_checklist.md").read_text(encoding="utf-8").replace("\r\n", "\n").split("\n"):
        if line.startswith("|"):
            cells = line.strip("|").split("|")
            line = "|" + "|".join(cells[:4] + [cells[5 if single else 4].replace("Page, single-spaced", "Page")]) + "|"
        lines.append(line)
    return "\n".join(lines)


def supplement_markdown(single):
    text = (ROOT / "docs" / "supplement.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    text += "\n" + checklist(single)
    blocks = [widen(b) if b.startswith("|") else b for b in text.split("\n\n")]
    return "\n\n".join(blocks)


def manuscript_markdown():
    """Assemble the manuscript and its numbered references."""
    text = (ROOT / "docs" / "manuscript_draft.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    text = re.sub(r"[ \t]*<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    def between(start, end):
        i = text.index(start)
        return text[i:text.index(end, i)].strip()

    title = text.splitlines()[0]
    title_page = re.sub(r"\n(?=\d+\. )", "\n\n", between("**Authors:**", "## Abstract"))
    body = between("## Abstract", "## References")
    body = re.sub(r"## Author contributions\s+## Competing interests", "## Author contributions\n\n[To be added by the authors.]\n\n## Competing interests", body)
    if body.rstrip().endswith("## Competing interests"):
        body = body.rstrip() + "\n\n[To be added by the authors.]"

    legends = between("## Figure legends", "## Tables")
    legend1 = re.search(r"\*\*Figure 1\..*", legends).group(0)
    legend2 = re.search(r"\*\*Figure 2\..*", legends).group(0)
    legend3 = re.search(r"\*\*Figure 3\..*", legends).group(0)
    figures = ROOT / "docs" / "figures"
    figure1 = f"![]({figures.as_posix()}/{FIGURE_FILES[0]}){{width=6.25in}}\n\n{legend1}"
    figure2 = f"![]({figures.as_posix()}/{FIGURE_FILES[1]}){{width=6.25in}}\n\n{legend2}"
    figure3 = f"![]({figures.as_posix()}/{FIGURE_FILES[2]}){{width=6.25in}}\n\n{legend3}"

    def table(start, end):
        block = between(start, end)
        heading, rest = block.split("\n", 1)
        return f"**{heading.removeprefix('### ')}**\n\n" + widen(rest.strip())

    body = insert_after(body, "We aimed to determine", figure1)
    body = insert_after(body, "We developed the four strategies in 186 Cochrane reviews", table("### Table 1.", "### Table 2."))
    body = insert_after(body, "A strategy met the criterion for acceptable performance when at least 59 of the 61 reviews", table("### Table 2.", "### Table 3.") + "\n\n" + figure2)
    body = insert_after(body, "Because the human decisions in evaluation 1 were simulated", figure3)
    body = insert_after(body, "Of the 90,593 records", table("### Table 3.", "## Supplementary Information"))

    body, references = number_citations(body, read_references())
    # Blank lines keep the list loose: pandoc would give a tight list the table style Compact.
    out = f"{title}\n\n{title_page}\n\n{body}\n\n## References\n\n" + "\n\n".join(references) + "\n"
    if "—" in out:
        raise ValueError("em dash in the manuscript")
    return out, references


def manuscript_body(out):
    """Return the LF-normalized text before the References heading."""
    return re.split(r"^## References\s*$", out.replace("\r\n", "\n"), maxsplit=1, flags=re.M)[0]


def page_fingerprint(out):
    """Fingerprint the manuscript text, template, figure dimensions, and layout code."""
    text = manuscript_body(out).replace((ROOT / "docs" / "figures").as_posix(), "docs/figures")
    sizes = {}
    for name in FIGURE_FILES:
        with (ROOT / "docs" / "figures" / name).open("rb") as source:
            header = source.read(24)
        sizes[name] = list(struct.unpack(">II", header[16:24]))
    layout = inspect.getsource(to_docx).replace("\r\n", "\n")
    return {"text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "reference_docx_sha256": hashlib.sha256((ROOT / "docs" / "reference.docx").read_bytes()).hexdigest(), "figure_sizes": sizes, "layout_code_sha256": hashlib.sha256(layout.encode("utf-8")).hexdigest()}


def checklist_cells(checklist_text):
    """Parse checklist body rows, excluding the header and separator."""
    rows = []
    for line in checklist_text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells[0] != "Section" and not re.fullmatch(r"[-: ]+", cells[0]):
            rows.append(cells)
    return rows


def spacing_fingerprint(out, checklist_text, spacing):
    """Include only the checklist page column used for this spacing."""
    pairs = [[cells[1], cells[4 if spacing == "1.5" else 5]] for cells in checklist_cells(checklist_text)]
    text = json.dumps(pairs, separators=(",", ":"), ensure_ascii=False)
    return dict(page_fingerprint(out), checklist_pages_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())


def page_reasons(entry, current):
    """Explain which parts of a page record are out of date."""
    if not isinstance(entry, dict):
        return ["no record for this spacing"]
    reasons = []
    if entry.get("text_sha256") != current["text_sha256"]:
        reasons.append("the manuscript text changed")
    if entry.get("reference_docx_sha256") != current["reference_docx_sha256"]:
        reasons.append("docs/reference.docx changed")
    sizes = entry.get("figure_sizes") or {}
    for name, size in current["figure_sizes"].items():
        if not isinstance(sizes, dict) or sizes.get(name) != size:
            reasons.append(f"a figure changed size: {name}")
    if entry.get("layout_code_sha256") != current["layout_code_sha256"]:
        reasons.append("the layout code changed (to_docx in scripts/build_final_docx.py)")
    if "checklist_pages_sha256" in current and entry.get("checklist_pages_sha256") != current["checklist_pages_sha256"]:
        reasons.append("the page numbers of this spacing in docs/tripod_llm_checklist.md changed after they were recorded")
    return reasons


def read_page_record(record_path):
    """Read page records, treating a missing or unreadable file as no record."""
    try:
        record = json.loads(Path(record_path).read_text(encoding="utf-8").replace("\r\n", "\n"))
        return record if isinstance(record, dict) else {}
    except (OSError, ValueError):
        return {}


def check_pages(out, spacing, record_path, allow_stale):
    """Stop a final build when its checklist page numbers are out of date."""
    entry = read_page_record(record_path).get(spacing)
    checklist_text = (ROOT / "docs" / "tripod_llm_checklist.md").read_text(encoding="utf-8")
    reasons = page_reasons(entry, spacing_fingerprint(out, checklist_text, spacing))
    if not reasons:
        return
    recorded = f" (recorded_on: {entry['recorded_on']})" if isinstance(entry, dict) and entry.get("recorded_on") else ""
    message = f"TRIPOD-LLM checklist page numbers are out of date for spacing {spacing}{recorded}: " + "; ".join(reasons) + ".\nExport the manuscript docx to PDF from Word, run python scripts/tripod_pages.py compare, correct docs/tripod_llm_checklist.md by hand, and run python scripts/tripod_pages.py record. Pass --allow-stale-pages to build a draft anyway."
    print(("WARNING: " if allow_stale else "") + message, file=sys.stderr)
    if not allow_stale:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--stem", default="LLM second reviewer")
    parser.add_argument("--date", required=True)
    parser.add_argument("--spacing", choices=["1.5", "1"], default="1.5", help="1.5 for the coauthors, 1 for arXiv")
    parser.add_argument("--allow-stale-pages", action="store_true", help="build a draft although the TRIPOD-LLM page numbers are out of date")
    parser.add_argument("--pages-record", type=Path, default=PAGES_RECORD, help="record of the manuscript the page numbers were drawn from")
    args = parser.parse_args()
    out, references = manuscript_markdown()
    check_pages(out, args.spacing, args.pages_record, args.allow_stale_pages)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    single = args.spacing == "1"
    label = " single-spaced" if single else ""
    manuscript = args.out_dir / "manuscript.md"
    manuscript.write_text(out, encoding="utf-8", newline="\n")
    to_docx(manuscript, args.out_dir / f"{args.stem} manuscript final {args.date}{label}.docx", False, single)
    supplement = args.out_dir / "supplement.md"
    supplement.write_text(supplement_markdown(single), encoding="utf-8", newline="\n")
    to_docx(supplement, args.out_dir / f"{args.stem} supplement final {args.date}{label}.docx", True, single)
    print(args.out_dir, len(out.split()), "words,", len(references), "references")


if __name__ == "__main__":
    main()

"""Build the final manuscript as Markdown for pandoc, with no tracked changes.

Figures and tables are placed right after the paragraph that first cites them.
Citations [Author year] become superscript numbers in order of first citation.

Usage:
    python scripts/build_final_docx.py --out-dir final --stem "LLM second screener" --date 2026-11-02
"""
import argparse
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
    if body.count(anchor) < 1:
        raise ValueError(f"no anchor: {anchor}")
    end = body.index("\n\n", body.index(anchor))
    return body[:end] + "\n\n" + addition + body[end:]


def to_docx(markdown, docx, landscape):
    """Run pandoc, then scale every table to the text width."""
    subprocess.run(["pandoc", str(markdown), "-f", "markdown", "-t", "docx", f"--reference-doc={ROOT / 'docs' / 'reference.docx'}", f"--resource-path={ROOT}", "-o", str(docx)], check=True)
    width = 13000 if landscape else 9000
    temporary = docx.with_suffix(".tmp")

    def grid(match):
        columns = [int(x) for x in re.findall(r'w:w="(\d+)"', match.group(0))]
        return "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{round(x * width / sum(columns))}" />' for x in columns) + "</w:tblGrid>"

    with zipfile.ZipFile(docx) as source, zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "word/document.xml":
                xml = re.sub(r"<w:tblGrid>.*?</w:tblGrid>", grid, data.decode("utf-8"), flags=re.S)
                if landscape:
                    xml, n = re.subn(r"<w:pgSz [^>]*/>", '<w:pgSz w:w="15840" w:h="12240" w:orient="landscape" />', xml)
                    if n == 0:
                        xml = xml.replace("</w:body>", '<w:sectPr><w:pgSz w:w="15840" w:h="12240" w:orient="landscape" /><w:pgMar w:top="1080" w:right="1296" w:bottom="1080" w:left="1296" w:header="720" w:footer="720" w:gutter="0" /></w:sectPr></w:body>')
                data = xml.encode("utf-8")
            target.writestr(item, data)
    temporary.replace(docx)
    with zipfile.ZipFile(docx) as check:
        if check.testzip() is not None:
            raise ValueError("damaged docx")


def supplement_markdown():
    text = (ROOT / "docs" / "supplement.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    text += "\n" + (ROOT / "docs" / "tripod_llm_checklist.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    blocks = [widen(b) if b.startswith("|") else b for b in text.split("\n\n")]
    return "\n\n".join(blocks)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--stem", default="LLM second screener")
    parser.add_argument("--date", required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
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
    figures = ROOT / "docs" / "figures"
    figure1 = f"![]({figures.as_posix()}/external61_figure1.png){{width=6.3in}}\n\n{legend1}"
    figure2 = f"![]({figures.as_posix()}/posthoc_p1a.png){{width=6.3in}}\n\n{legend2}"

    def table(start, end):
        block = between(start, end)
        heading, rest = block.split("\n", 1)
        return f"**{heading.removeprefix('### ')}**\n\n" + widen(rest.strip())

    body = insert_after(body, "Table 1 shows", table("### Table 1.", "### Table 2."))
    body = insert_after(body, "The second-screener strategy was the only strategy that met the criterion with half", table("### Table 2.", "### Table 3.") + "\n\n" + figure1)
    body = insert_after(body, "When we regenerated only the human title-and-abstract decisions", figure2)
    body = insert_after(body, "External validation 2 comprised 10 reviews", table("### Table 3.", "## Supplementary Information"))

    body, references = number_citations(body, read_references())
    out = f"{title}\n\n{title_page}\n\n{body}\n\n## References\n\n" + "\n".join(references) + "\n"
    if "—" in out:
        raise ValueError("em dash in the manuscript")
    manuscript = args.out_dir / "manuscript.md"
    manuscript.write_text(out, encoding="utf-8", newline="\n")
    to_docx(manuscript, args.out_dir / f"{args.stem} manuscript final {args.date}.docx", False)
    supplement = args.out_dir / "supplement.md"
    supplement.write_text(supplement_markdown(), encoding="utf-8", newline="\n")
    to_docx(supplement, args.out_dir / f"{args.stem} supplement final {args.date}.docx", True)
    print(args.out_dir, len(out.split()), "words,", len(references), "references")


if __name__ == "__main__":
    main()

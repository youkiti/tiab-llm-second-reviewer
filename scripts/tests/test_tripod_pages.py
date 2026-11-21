"""Tests for manuscript fingerprints and PDF page checks."""
import copy
import json
from pathlib import Path
import struct
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_final_docx as build
import tripod_pages as pages


def write_record(path, record):
    path.write_text(json.dumps(record) + "\n", encoding="utf-8", newline="\n")


@pytest.fixture
def fingerprint_tree(tmp_path, monkeypatch):
    root = tmp_path / "checkout"
    figures = root / "docs" / "figures"
    figures.mkdir(parents=True)
    (root / "docs" / "reference.docx").write_bytes(b"template")
    (root / "docs" / "tripod_llm_checklist.md").write_text("", encoding="utf-8", newline="\n")
    for name in build.FIGURE_FILES:
        (figures / name).write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 8 + struct.pack(">II", 640, 480))
    monkeypatch.setattr(build, "ROOT", root)
    return root


def test_fingerprint_location_references_and_line_endings(fingerprint_tree, tmp_path, monkeypatch):
    figure_dir = (fingerprint_tree / "docs" / "figures").as_posix()
    text = f"Title\n\n![]({figure_dir}/strategies_figure1.png)\n\n## References\n\nOld\n"
    first = build.page_fingerprint(text)
    assert build.page_fingerprint(text.replace("Old", "New")) == first
    assert build.page_fingerprint(text.replace("\n", "\r\n")) == first
    other = tmp_path / "elsewhere"
    (other / "docs" / "figures").mkdir(parents=True)
    (other / "docs" / "reference.docx").write_bytes(b"template")
    for name in build.FIGURE_FILES:
        (other / "docs" / "figures" / name).write_bytes((fingerprint_tree / "docs" / "figures" / name).read_bytes())
    monkeypatch.setattr(build, "ROOT", other)
    assert build.page_fingerprint(text.replace(figure_dir, (other / "docs" / "figures").as_posix())) == first
    assert first["figure_sizes"][build.FIGURE_FILES[0]] == [640, 480]


@pytest.mark.parametrize("state", ["current", "text", "null", "missing", "unreadable"])
def test_check_pages(fingerprint_tree, tmp_path, capsys, state):
    out = "Title\n\n## References\n"
    entry = dict(build.spacing_fingerprint(out, "", "1.5"), recorded_on="2026-11-20")
    if state == "text":
        entry["text_sha256"] = "old"
    record_path = tmp_path / "record.json"
    if state != "missing":
        write_record(record_path, {"1.5": None if state == "null" else entry})
    if state == "unreadable":
        record_path.write_text("{invalid", encoding="utf-8", newline="\n")
    if state == "current":
        build.check_pages(out, "1.5", record_path, False)
        assert capsys.readouterr() == ("", "")
    else:
        with pytest.raises(SystemExit) as error:
            build.check_pages(out, "1.5", record_path, False)
        assert error.value.code == 1
        message = capsys.readouterr().err
        assert "page numbers" in message and "out of date" in message and "1.5" in message
        assert "2026-11-20" in message if state == "text" else "no record" in message
        build.check_pages(out, "1.5", record_path, True)
        assert capsys.readouterr().err.startswith("WARNING:")


def test_reasons_name_changed_parts(fingerprint_tree):
    current = build.page_fingerprint("Title")
    entry = copy.deepcopy(current)
    assert build.page_reasons(entry, current) == []
    entry["text_sha256"] = "old"
    entry["reference_docx_sha256"] = "old"
    entry["figure_sizes"][build.FIGURE_FILES[1]] = [1, 2]
    reasons = build.page_reasons(entry, current)
    assert len(reasons) == 3
    assert "text" in reasons[0]
    assert "docs/reference.docx" in reasons[1]
    assert build.FIGURE_FILES[1] in reasons[2]


def test_build_stops_before_creating_output(tmp_path, monkeypatch, capsys, fingerprint_tree):
    output = tmp_path / "output"
    monkeypatch.setattr(build, "manuscript_markdown", lambda: ("Title", []))
    monkeypatch.setattr(sys, "argv", ["build_final_docx.py", "--out-dir", str(output), "--date", "2026-11-21", "--pages-record", str(tmp_path / "missing.json")])
    with pytest.raises(SystemExit) as error:
        build.main()
    assert error.value.code == 1
    assert not output.exists()
    assert "out of date" in capsys.readouterr().err


def test_status_both_spacings(fingerprint_tree, tmp_path, capsys):
    record = tmp_path / "record.json"
    assert pages.status("Title", record, "") == 1
    assert capsys.readouterr().out.count("no record for this spacing") == 2
    entry = dict(build.spacing_fingerprint("Title", "", "1.5"), recorded_on="2026-11-21")
    write_record(record, {"1.5": entry, "1": entry})
    assert pages.status("Title", record, "") == 0
    assert capsys.readouterr().out.count("current") == 2


@pytest.mark.parametrize("reported,expected", [
    ("Not in the abstract. Methods, Large language models", ["Large language models"]),
    ("Partly in the abstract (numbers of reviews). Sources and splits are in Methods, Data", ["Abstract", "Data"]),
    ("Not in Abstract. Methods, Large language models", ["Large language models"]),
    ("Methods, Data and Large language models; counts in docs/methods_details.md", ["Data", "Large language models"]),
    ("Data availability", ["Data availability"]),
    ("No patient or EHR data. Table 1", ["Table 1"]),
    ("docs/methods_details.md (cost, run times, response times). Inference ran on the providers' servers", []),
])
def test_reported_real_cells(reported, expected):
    out, _ = build.manuscript_markdown()
    anchors = pages.manuscript_anchors(out)
    assert [a["name"] for a in pages.reported_matches(reported, anchors)] == expected


MANUSCRIPT = """A sample title

## Abstract

First paragraph.

### Candidates for full-text assessment

## Methods

### Data

**Table 1. Sample table**

### Candidates for full-text assessment

#### A wrapped heading

**Figure 1. Sample figure**

## Discussion

### Missing heading

## References

1. A reference
"""


@pytest.fixture
def small_pdf(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    path = tmp_path / "sample.pdf"
    texts = [
        "A sample title\nAbstract\nFirst paragraph.\nCandidates for full-text assessment",
        "Methods\nData is mentioned in running text.\nData\nTable 1. Sample table",
        "Candidates for full-text assessment\nA wrapped\nheading\nFigure 1. Sample figure",
        "Discussion",
        "References\n1. A reference",
    ]
    with pymupdf.open() as document:
        for text in texts:
            page = document.new_page()
            page.insert_text((50, 50), text)
        document.save(path)
    return path, texts


def checklist_text(rows):
    header = "| Section | Item | Checklist item | Reported | Page | Page, single-spaced |\n| --- | --- | --- | --- | --- | --- |\n"
    return header + "\n".join(f"| Test | {i} | Description | {reported} | {page} | {page} |" for i, (reported, page) in enumerate(rows, 1))


def test_pdf_anchors_ranges_and_verdicts(small_pdf, monkeypatch):
    pdf, texts = small_pdf
    monkeypatch.setattr(pages, "plain_blocks", lambda out: texts[:4])
    checklist = checklist_text([("Abstract", ""), ("Unknown", "2"), ("Methods, Data", "2"), ("Methods", "3"), ("Data", "5"), ("Missing heading", "4")])
    result = pages.analyze_pdf(MANUSCRIPT, checklist, "1.5", pdf)
    assert result["blocks"] == 4 and not result["missing"] and not result["extra"]
    assert [a["start"] for a in result["anchors"]] == [1, 1, 1, 2, 2, 2, 3, 3, 3, 4, None, 5]
    assert [a["end"] for a in result["anchors"][:10]] == [1, 1, 1, 3, 2, 2, 3, 3, 3, 4]
    assert [r["verdict"] for r in result["rows"]] == list(pages.VERDICTS)
    report = pages.markdown_report(result, "1.5")
    assert "PDF matches the current manuscript: yes." in report
    assert "Data p.2-2" in report and "Summary:" in report
    assert "Measured line spacing: not measured." in report
    only_running = pages.locate_anchors("Title\n\n## Methods\n\n### Data\n\n## References", ["Title\nMethods\nData appears in running text\nReferences"])
    assert only_running[2]["start"] is None


def test_heading_ignores_running_text_with_punctuation():
    anchors = pages.locate_anchors("Title\n\n## Data\n\n## References", ["Title\ndata.", "Data.", "Data\nReferences"])
    assert anchors[1]["start"] == 3


@pytest.mark.parametrize("kind", ["title", "heading"])
@pytest.mark.parametrize("text,found", [("Ａ   sample\theading", True), ("A sample\nheading", True), ("a sample heading", False), ("A sample heading.", False)])
def test_exact_anchor_normalization(kind, text, found):
    manuscript = "A sample heading\n\n## References" if kind == "title" else "Title\n\n## A sample heading\n\n## References"
    anchors = pages.locate_anchors(manuscript, [text if kind == "title" else "Title\n" + text])
    assert (anchors[0 if kind == "title" else 1]["start"] == 1) == found


def test_consecutive_same_name_anchors_use_different_lines():
    anchors = pages.locate_anchors("Title\n\n## Same\n\n## Same\n\n## References", ["Title\nSame", "Same\nReferences"])
    assert [a["start"] for a in anchors] == [1, 1, 2, 2]


def test_reported_matches_all_same_name_ranges(small_pdf):
    _, texts = small_pdf
    anchors = pages.locate_anchors(MANUSCRIPT, texts)
    name = "Candidates for full-text assessment"
    matches = pages.reported_matches(name, anchors)
    assert [(a["start"], a["end"]) for a in matches] == [(1, 1), (3, 3)]
    rows = pages.checklist_rows(checklist_text([(name, "1"), (name, "3"), (name, "4"), (name, "5")]), "1.5", anchors, 5)
    assert [r["verdict"] for r in rows] == ["section start", "section start", "OUTSIDE", "OUTSIDE"]


def test_record_keeps_other_spacing_and_note(small_pdf, fingerprint_tree, tmp_path, monkeypatch):
    pdf, texts = small_pdf
    monkeypatch.setattr(pages, "plain_blocks", lambda out: texts[:4])
    record = tmp_path / "record.json"
    other = {"recorded_on": "2000-01-01", "text_sha256": "keep"}
    write_record(record, {"note": "keep note", "1": other, "1.5": None})
    assert pages.record_pages(MANUSCRIPT, checklist_text([("Data", "2")]), "1.5", pdf, record) == 0
    saved = json.loads(record.read_text(encoding="utf-8"))
    assert saved["1"] == other and saved["note"] == "keep note"
    assert saved["1.5"]["recorded_on"] == pages.date.today().isoformat()
    assert not build.page_reasons(saved["1.5"], build.spacing_fingerprint(MANUSCRIPT, checklist_text([("Data", "2")]), "1.5"))


@pytest.mark.parametrize("failure", ["block", "OUTSIDE", "anchor not found"])
def test_record_refuses_and_force_overrides(small_pdf, fingerprint_tree, tmp_path, monkeypatch, capsys, failure):
    pdf, texts = small_pdf
    monkeypatch.setattr(pages, "plain_blocks", lambda out: texts[:4] + (["Absent paragraph"] if failure == "block" else []))
    row = ("Data", "5") if failure == "OUTSIDE" else ("Missing heading", "4") if failure == "anchor not found" else ("Data", "2")
    record = tmp_path / "record.json"
    assert pages.record_pages(MANUSCRIPT, checklist_text([row]), "1", pdf, record) == 1
    assert not record.exists()
    refused = capsys.readouterr().err
    assert "Record refused" in refused
    assert ("PDF lacks 1 manuscript blocks" if failure == "block" else failure) in refused
    write_record(record, {"note": "preserve", "1.5": None, "1": None})
    before = record.read_bytes()
    assert pages.record_pages(MANUSCRIPT, checklist_text([row]), "1", pdf, record) == 1
    assert record.read_bytes() == before
    capsys.readouterr()
    assert pages.record_pages(MANUSCRIPT, checklist_text([row]), "1", pdf, record, True) == 0
    assert "--force overrides" in capsys.readouterr().err


def test_plain_blocks_uses_utf8_and_normalizes_crlf(monkeypatch):
    def run(command, input, stdout, check):
        assert command == ["pandoc", "-f", "markdown", "-t", "plain", "--wrap=none"]
        assert input == "Caf\u00e9\n\n".encode("utf-8")
        assert check
        class Result:
            stdout = "Caf\u00e9\r\n\r\nSecond\r\n".encode("utf-8")
        return Result()
    monkeypatch.setattr(pages.subprocess, "run", run)
    assert pages.plain_blocks("Caf\u00e9\n\n## References\nignored") == ["Caf\u00e9", "Second"]
    assert pages.squeeze("\uff21-B caf\u00e9!") == "abcaf\u00e9"


def test_compare_requires_pdf(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["tripod_pages.py", "compare"])
    with pytest.raises(SystemExit) as error:
        pages.main()
    assert error.value.code == 2


def test_status_without_pdf_dependency(fingerprint_tree, tmp_path, monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "pymupdf", None)
    monkeypatch.setattr(build, "manuscript_markdown", lambda: ("Title", []))
    monkeypatch.setattr(sys, "argv", ["tripod_pages.py", "status", "--record", str(tmp_path / "missing.json")])
    assert pages.main() == 1
    assert "no record" in capsys.readouterr().out


def test_compare_output_and_one_word_change(small_pdf, tmp_path, monkeypatch, capsys):
    pdf, _ = small_pdf
    monkeypatch.setattr(pages, "plain_blocks", lambda out: ["First changed paragraph."])
    checklist = tmp_path / "docs" / "tripod_llm_checklist.md"
    checklist.parent.mkdir()
    checklist.write_text(checklist_text([("Data", "2")]), encoding="utf-8", newline="\n")
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "manuscript_markdown", lambda: (MANUSCRIPT, []))
    report = tmp_path / "report.md"
    record = tmp_path / "untouched.json"
    write_record(record, {"note": "unchanged"})
    before_record, before_checklist = record.read_bytes(), checklist.read_bytes()
    monkeypatch.setattr(sys, "argv", ["tripod_pages.py", "compare", "--pdf-1.5", str(pdf), "--pdf-1", str(pdf), "--out", str(report), "--record", str(record)])
    assert pages.main() == 0
    output = capsys.readouterr().out
    assert output == report.read_text(encoding="utf-8")
    assert output.count("Blocks: 1; missing: 1") == 2
    assert output.count("PDF matches the current manuscript: no.") == 2
    assert "Missing: First changed paragraph." in output
    assert record.read_bytes() == before_record
    assert checklist.read_bytes() == before_checklist


def test_record_cli(small_pdf, fingerprint_tree, tmp_path, monkeypatch):
    pdf, texts = small_pdf
    checklist = fingerprint_tree / "docs" / "tripod_llm_checklist.md"
    checklist.write_text(checklist_text([("Data", "2")]), encoding="utf-8", newline="\n")
    monkeypatch.setattr(build, "manuscript_markdown", lambda: (MANUSCRIPT, []))
    monkeypatch.setattr(pages, "plain_blocks", lambda out: texts[:4])
    record = tmp_path / "record.json"
    monkeypatch.setattr(sys, "argv", ["tripod_pages.py", "record", "--spacing", "1.5", "--pdf", str(pdf), "--record", str(record)])
    assert pages.main() == 0
    saved = json.loads(record.read_text(encoding="utf-8"))
    assert saved["1"] is None
    assert saved["note"] == pages.NOTE
    assert not build.page_reasons(saved["1.5"], build.spacing_fingerprint(MANUSCRIPT, checklist.read_text(encoding="utf-8"), "1.5"))


def test_extra_paragraph_refuses_record(small_pdf, fingerprint_tree, tmp_path, monkeypatch, capsys):
    pdf, texts = small_pdf
    blocks = "\n".join(texts[:4]).splitlines()
    blocks.remove("First paragraph.")
    monkeypatch.setattr(pages, "plain_blocks", lambda out: blocks)
    result = pages.analyze_pdf(MANUSCRIPT, "", "1.5", pdf)
    assert not result["missing"]
    assert result["extra"] == ["firstparagraph"]
    assert "- Extra: firstparagraph" in pages.markdown_report(result, "1.5")
    record = tmp_path / "record.json"
    assert pages.record_pages(MANUSCRIPT, "", "1.5", pdf, record) == 1
    assert not record.exists()
    assert "the PDF has text that is not in the current manuscript" in capsys.readouterr().err


def test_repeated_table_header_and_order(tmp_path, monkeypatch):
    pymupdf = pytest.importorskip("pymupdf")
    pdf = tmp_path / "table.pdf"
    out = "Title\n\n| Long header | Value |\n| :--- | ---: |\n| Row | One |\n\n## References"
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((50, 50), "Title\nLong header Value\nRow One\nLong header Value\nTail\nReferences\nIgnored reference")
        document.save(pdf)
    monkeypatch.setattr(pages, "plain_blocks", lambda out: ["Title", "Long header Value Row One", "Tail"])
    result = pages.analyze_pdf(out, "", "1", pdf)
    assert not result["missing"] and not result["extra"]
    monkeypatch.setattr(pages, "plain_blocks", lambda out: ["Tail", "Title"])
    assert pages.analyze_pdf(out, "", "1", pdf)["missing"] == ["Title"]
    monkeypatch.setattr(pages, "plain_blocks", lambda out: ["Title", "Long header Value Row One", "Tail", "References", "Ignored reference"])
    assert not pages.analyze_pdf(out.replace("## References", ""), "", "1", pdf)["extra"]


@pytest.fixture
def spaced_pdf(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")

    def make(pitch, count=30):
        pdf = tmp_path / f"pitch-{pitch}-{count}.pdf"
        lines = ["Title"] + [f"Body line {i}" for i in range(count - 1)]
        with pymupdf.open() as document:
            page = document.new_page()
            for i, text in enumerate(lines):
                page.insert_text((50, 50 + i * pitch), text, fontsize=12)
            document.save(pdf)
        return pdf, lines
    return make


@pytest.mark.parametrize("pitch,version", [(20.7, "1.5"), (13.8, "1")])
def test_spacing_measurement_and_record(spaced_pdf, fingerprint_tree, tmp_path, monkeypatch, capsys, pitch, version):
    pymupdf = pytest.importorskip("pymupdf")
    pdf, lines = spaced_pdf(pitch)
    with pymupdf.open(pdf) as document:
        ratio = pages.measure_spacing(document)
    assert ratio == pytest.approx(pitch / 12)
    assert pages.measured_version(ratio) == version
    monkeypatch.setattr(pages, "plain_blocks", lambda out: lines)
    other = "1" if version == "1.5" else "1.5"
    record = tmp_path / "record.json"
    assert pages.record_pages("Title", "", version, pdf, record) == 0
    before = record.read_bytes()
    assert pages.record_pages("Title", "", other, pdf, record) == 1
    assert record.read_bytes() == before
    assert f"the PDF looks like spacing {version}" in capsys.readouterr().err
    report = pages.markdown_report(pages.analyze_pdf("Title", "", other, pdf), other)
    assert f"{ratio:.2f}; indicates spacing {version}" in report
    assert f"the PDF looks like spacing {version}" in report
    assert pages.record_pages("Title", "", other, pdf, record, True) == 0
    assert "--force overrides" in capsys.readouterr().err


def test_spacing_too_few_lines(spaced_pdf):
    pymupdf = pytest.importorskip("pymupdf")
    pdf, _ = spaced_pdf(20.7, 10)
    with pymupdf.open(pdf) as document:
        assert pages.measure_spacing(document) is None


def test_layout_code_fingerprint(fingerprint_tree, monkeypatch):
    entry = build.page_fingerprint("Title")

    def other_layout():
        return None

    monkeypatch.setattr(build, "to_docx", other_layout)
    current = build.page_fingerprint("Title")
    reason = "the layout code changed (to_docx in scripts/build_final_docx.py)"
    assert entry["layout_code_sha256"] != current["layout_code_sha256"]
    assert build.page_reasons(entry, current) == [reason]
    del current["layout_code_sha256"]
    assert build.page_reasons(current, build.page_fingerprint("Title")) == [reason]


@pytest.mark.parametrize("spacing,column", [("1.5", 4), ("1", 5)])
def test_page_column_fingerprint_and_build_check(fingerprint_tree, tmp_path, capsys, spacing, column):
    original = checklist_text([("Abstract", "1")])
    record = {s: build.spacing_fingerprint("Title", original, s) for s in ("1.5", "1")}
    cells = original.splitlines()[-1].split("|")
    cells[column + 1] = " 2 "
    changed = "\n".join(original.splitlines()[:-1] + ["|".join(cells)])
    other = "1" if spacing == "1.5" else "1.5"
    current = build.spacing_fingerprint("Title", changed, spacing)
    assert build.page_reasons(record[spacing], current) == ["the page numbers of this spacing in docs/tripod_llm_checklist.md changed after they were recorded"]
    assert not build.page_reasons(record[other], build.spacing_fingerprint("Title", changed, other))
    assert build.page_reasons(build.page_fingerprint("Title"), current)
    record_path = tmp_path / "record.json"
    write_record(record_path, record)
    (fingerprint_tree / "docs" / "tripod_llm_checklist.md").write_text(changed, encoding="utf-8", newline="\n")
    build.check_pages("Title", other, record_path, False)
    with pytest.raises(SystemExit) as error:
        build.check_pages("Title", spacing, record_path, False)
    assert error.value.code == 1
    assert "changed after they were recorded" in capsys.readouterr().err
    assert pages.status("Title", record_path, changed) == 1
    output = capsys.readouterr().out
    assert f"Spacing {spacing}: recorded_on none; out of date:" in output
    assert f"Spacing {other}: recorded_on none; current" in output


@pytest.mark.parametrize("page", ["999", "x", "0", "-1"])
@pytest.mark.parametrize("reported", ["Abstract", "No section"])
def test_invalid_page_outside(page, reported):
    anchors = pages.locate_anchors("Title\n\n## Abstract", ["Title\nAbstract"])
    rows = pages.checklist_rows(checklist_text([(reported, page)]), "1.5", anchors, 1)
    assert rows[0]["verdict"] == "OUTSIDE"


@pytest.mark.parametrize("prefix,end", [("\n\n", 1), ("Earlier section text\n", 2)])
def test_section_boundary_first_nonempty_line(prefix, end):
    anchors = pages.locate_anchors("Title\n\n## First\n\n## Second", ["Title\nFirst\nText", prefix + "Second\nReferences"])
    assert anchors[1]["end"] == end
    assert anchors[2]["end"] >= anchors[2]["start"]

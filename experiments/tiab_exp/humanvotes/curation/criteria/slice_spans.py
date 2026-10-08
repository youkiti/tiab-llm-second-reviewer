"""Cut the lines named in a spans file out of a review's text file, verbatim.

Usage: python -I -X utf8 slice_spans.py <text file> <spans json> <output json>

The spans file is {"review_id": ..., "fields": [{"field", "heading", "segments": [{"start_line", "end_line"}],
"first_words", "last_words", "note"}], "not_found": [{"field", "reason"}]}. Line numbers are 1-based and
inclusive, as the text file is numbered. Nothing is rewritten: the output text is the file's own lines.
"""
import json
import re
import sys
from pathlib import Path

FIELDS = ("objectives", "types_of_studies", "types_of_participants", "types_of_interventions",
          "types_of_comparisons", "types_of_outcomes", "settings_and_other", "exclusion_criteria", "eligibility_other")
MARK = re.compile(r"^===== PDF page (\d+) of \d+ =====$")


def words(text):
    return re.sub(r"[^0-9a-z]+", " ", text.lower()).split()


def main():
    text_path, spans_path, out_path = map(Path, sys.argv[1:4])
    lines = text_path.read_text(encoding="utf-8").split("\n")
    spans = json.loads(spans_path.read_text(encoding="utf-8"))
    page_of, page = [], 0
    for line in lines:
        m = MARK.match(line)
        if m:
            page = int(m.group(1))
        page_of.append(page)
    problems, fields = [], []
    for item in spans.get("fields", []):
        name = item.get("field")
        if name not in FIELDS:
            problems.append(f"unknown field {name!r}")
            continue
        # Segments are kept in the order given (the printed reading order), which need not be ascending:
        # two-column pages can come out of the PDF text with their paragraphs shuffled.
        segments, taken = [], []
        for seg in item.get("segments", []):
            a, b = seg.get("start_line"), seg.get("end_line")
            if not (isinstance(a, int) and isinstance(b, int) and 1 <= a <= b <= len(lines)):
                problems.append(f"{name}: bad line range {a}-{b}")
                continue
            if any(a <= y and x <= b for x, y in taken):
                problems.append(f"{name}: segment {a}-{b} overlaps another segment")
            taken.append((a, b))
            chunk = lines[a - 1:b]
            segments.append(dict(start_line=a, end_line=b, first_page=page_of[a - 1], last_page=page_of[b - 1], lines=chunk))
        if not segments:
            problems.append(f"{name}: no usable segment")
            continue
        joined = [line for seg in segments for line in seg["lines"]]
        body = words(" ".join(joined))
        first, last = words(item.get("first_words") or ""), words(item.get("last_words") or "")
        fields.append(dict(
            field=name, heading=item.get("heading"), note=item.get("note") or "", segments=segments,
            text="\n".join(joined), n_chars=sum(map(len, joined)),
            checks=dict(first_words_match=bool(first) and body[:len(first)] == first,
                        last_words_match=bool(last) and body[-len(last):] == last,
                        contains_page_marker=any(MARK.match(line) for line in joined),
                        blank_lines=sum(not line.strip() for line in joined),
                        replacement_chars=sum(line.count("�") for line in joined))))
    seen = [f["field"] for f in fields]
    for name in set(seen):
        if seen.count(name) > 1:
            problems.append(f"{name}: listed more than once")
    result = dict(review_id=spans.get("review_id"), text_file=text_path.name, n_lines=len(lines), fields=fields,
                  not_found=spans.get("not_found", []), problems=problems)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f in fields:
        c = f["checks"]
        print(f"{f['field']}: {len(f['segments'])} segment(s), pages {f['segments'][0]['first_page']}-{f['segments'][-1]['last_page']}, "
              f"{f['n_chars']} chars, first_ok={c['first_words_match']} last_ok={c['last_words_match']} "
              f"page_marker_inside={c['contains_page_marker']}")
    for p in problems:
        print("PROBLEM:", p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

"""Draft links from each review's included reports (read from the review PDF) to its search records.

A link is a draft for human confirmation, not a label. A report with no link is not an exclusion:
included studies found outside the database search are not among the records.

Only two kinds of link are treated as settled without a look: an identical DOI and an identical
normalised title. A prefix or fuzzy title match is always "to_confirm". The records carry no year
or author, so two different documents with the same title cannot be told apart here; records linked
by more than one report are counted so that such collisions are visible.

Usage: python -I -X utf8 match_included.py <humanvotes dir> <review_id> [<review_id> ...]
"""
import gzip
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

HIGH, LOW = 0.92, 0.75
MIN_PREFIX = 30
MAX_DF = 2000
MAX_SCORED = 300
MAX_SHOWN = 5
SETTLED = ("doi", "title_exact")
FOLD = str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ı": "i"})


def norm(text):
    text = unicodedata.normalize("NFKD", (text or "").lower().translate(FOLD))
    text = "".join(ch if ch.isalnum() else " " for ch in text if not unicodedata.combining(ch))
    return " ".join(text.split())


def norm_doi(text):
    text = (text or "").strip().lower()
    text = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", text)
    return re.sub(r"^doi:\s*", "", text).rstrip(".") or None


def load_records(bench, wanted):
    records = defaultdict(list)
    with gzip.open(bench / "records.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["review_id"] in wanted:
                records[row["review_id"]].append(row)
    labels = {}
    with gzip.open(bench / "labels.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["review_id"] in wanted:
                labels[row["review_id"], row["record_id"]] = row["label_ta"]
    missing = sorted(set(wanted) - set(records))
    if missing:
        raise SystemExit(f"no records in the benchmark for: {missing}")
    return records, labels


def match_review(review_id, reports, records, labels):
    titles = [norm(r["title"]) for r in records]
    by_title, by_doi, index = defaultdict(list), defaultdict(list), defaultdict(list)
    for i, (record, title) in enumerate(zip(records, titles)):
        if title:
            by_title[title].append(i)
            for token in set(title.split()):
                index[token].append(i)
        doi = norm_doi(record["doi"])
        if doi:
            by_doi[doi].append(i)

    def describe(i, score, method):
        record = records[i]
        return dict(record_id=record["record_id"], score=round(score, 3), method=method,
                    label_ta=labels[review_id, record["record_id"]], record_title=record["title"])

    def near(title):
        tokens = [t for t in set(title.split()) if 0 < len(index.get(t, ())) <= MAX_DF]
        overlap = Counter(i for t in tokens for i in index[t])
        need = max(2, round(0.4 * len(tokens))) if len(tokens) > 1 else 1
        pool = sorted((i for i, n in overlap.items() if n >= need), key=lambda i: (-overlap[i], i))[:MAX_SCORED]
        matcher = SequenceMatcher(None, autojunk=False)
        matcher.set_seq2(title)
        scored = []
        for i in pool:
            other = titles[i]
            short, long_ = sorted((title, other), key=len)
            if len(short) >= MIN_PREFIX and long_.startswith(short):
                scored.append((1.0, i, "title_prefix"))
                continue
            matcher.set_seq1(other)
            if matcher.real_quick_ratio() >= LOW and matcher.quick_ratio() >= LOW:
                ratio = matcher.ratio()
                if ratio >= LOW:
                    scored.append((ratio, i, "fuzzy"))
        scored.sort(key=lambda item: (item[2] != "title_prefix", -item[0], item[1]))
        return scored[:MAX_SHOWN]

    rows = []
    for report in reports:
        raw_title = report.get("title")
        title = norm(raw_title)
        doi = norm_doi(report.get("doi"))
        found, seen = [], set()
        for i in by_doi.get(doi, ()) if doi else ():
            found.append(describe(i, 1.0, "doi"))
            seen.add(i)
        for i in by_title.get(title, ()) if title else ():
            if i not in seen:
                found.append(describe(i, 1.0, "title_exact"))
                seen.add(i)
        if found:
            status = "doi" if found[0]["method"] == "doi" else "title_exact"
        elif not (raw_title or "").strip():
            status = "no_title"
        elif not title:
            status = "title_not_comparable"
        else:
            scored = near(title)
            found = [describe(i, s, m) for s, i, m in scored]
            status = ("none" if not scored else "title_prefix" if scored[0][2] == "title_prefix"
                      else "fuzzy_high" if scored[0][0] >= HIGH else "candidate")
        rows.append(dict(review_id=review_id, report_id=report["report_id"], pdf_key=str(report.get("pdf_key")),
                         study_label=report.get("study_label"), first_author=report.get("first_author"),
                         year=report.get("year"), title=raw_title, source=report.get("source"),
                         verbatim=report.get("verbatim"), extract_confidence=report.get("confidence"),
                         evidence=report.get("evidence"), status=status,
                         needs_confirmation=status not in SETTLED and bool(found), matches=found))
    return rows


def summarize(rows):
    claims = defaultdict(set)
    label = {}
    for row in rows:
        if row["status"] in SETTLED:
            for m in row["matches"]:
                claims[m["record_id"]].add(row["report_id"])
                label[m["record_id"]] = m["label_ta"]
    return dict(n_reports=len(rows), status=dict(Counter(r["status"] for r in rows)),
                n_reports_settled=sum(r["status"] in SETTLED for r in rows),
                n_reports_to_confirm=sum(r["needs_confirmation"] for r in rows),
                n_reports_without_link=sum(not r["matches"] for r in rows),
                n_settled_reports_with_several_records=sum(r["status"] in SETTLED and len(r["matches"]) > 1 for r in rows),
                n_records_settled=len(claims),
                n_records_claimed_by_several_reports=sum(len(v) > 1 for v in claims.values()),
                settled_records_by_label_ta={str(k): v for k, v in sorted(Counter(label.values()).items(), key=str)})


def main():
    root, wanted = Path(sys.argv[1]), sys.argv[2:]
    records, labels = load_records(root / "bench" / "vembye2025", set(wanted))
    out = root / "final_draft"
    summary = {}
    for review_id in wanted:
        extracted = json.loads((root / "review_pdfs" / "_extracted" / f"{review_id}.json").read_text(encoding="utf-8"))
        rows = match_review(review_id, extracted["included_reports"], records[review_id], labels)
        with open(out / f"{review_id}.matches.jsonl", "w", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        summary[review_id] = dict(n_records=len(records[review_id]), **summarize(rows))
        keys = sorted({r["pdf_key"] for r in rows})
        if len(keys) > 1:
            summary[review_id]["by_pdf"] = {key: summarize([r for r in rows if r["pdf_key"] == key]) for key in keys}
        print(review_id, json.dumps(summary[review_id], ensure_ascii=False))
    (out / "summary.json").write_text(json.dumps(dict(
        thresholds=dict(high=HIGH, low=LOW, min_prefix=MIN_PREFIX, max_df=MAX_DF, max_scored=MAX_SCORED),
        settled=SETTLED, reviews=summary), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

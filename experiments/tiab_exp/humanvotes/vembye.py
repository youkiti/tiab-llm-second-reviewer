"""Reconstruct per-reviewer decisions from the coding report.

Labels are the title-and-abstract decision; label_final is not available in
this source.
"""

import html
import json
import re
from collections import Counter
from pathlib import Path

from . import common as c

REVIEWS = json.loads(Path(__file__).with_name("vembye_reviews.json").read_text(encoding="utf-8"))["reviews"]
FILES = tuple(f"{r['folder']}/{name}" for r in REVIEWS for name in (r["report"], *r["ris"]))
SPAN = re.compile(r"<span([^>]*)>(.*?)</span>", re.I | re.S)
BR = re.compile(r"<br\b[^>]*>", re.I)
TAG = re.compile(r"^([A-Z][A-Z0-9])  - ?(.*)$")


def required_file(root, filename):
    path = Path(root) / filename
    if not path.is_file():
        raise ValueError(f"{filename}: missing raw file")
    return path


def report_rows(root, review, encodings):
    filename = f"{review['folder']}/{review['report']}"
    data = required_file(root, filename).read_bytes()
    try:
        text = data.decode("utf-8-sig")
        encodings[filename] = "utf-8-sig"
    except UnicodeDecodeError:
        text = data.decode("cp1252")
        encodings[filename] = "cp1252"
    rows = re.finditer(r"<tr\b[^>]*>(.*?)</tr>", text, re.I | re.S)
    header = next(rows, None)
    fields = [] if header is None else [html.unescape(x).strip() for x in
              re.findall(r"<th\b[^>]*>(.*?)</th>", header[1], re.I | re.S)]
    for name in ("ItemId", "ShortTitle", "Title", "I/E/D/S flag", *review["columns"]):
        if name not in fields:
            raise ValueError(f"{review['review_id']}: missing column {name}")
    for name in fields[4:]:
        if name not in review["columns"]:
            raise ValueError(f"{review['review_id']}: unmapped column {name}")
    result, non_data, unparsed = [], 0, 0
    for row in rows:
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row[1], re.I | re.S)
        if len(cells) != len(fields):
            non_data += 1
            continue
        people = {}
        for column, cell in zip(fields[4:], cells[4:]):
            role = review["columns"][column]
            for span in SPAN.finditer(cell):
                content = html.unescape(span[2])
                name = re.split(r"<br\b|\[", content, maxsplit=1, flags=re.I)[0].strip()
                if not name:
                    continue
                entry = people.setdefault(name, dict(roles=set(), columns=set(), complete=False, has_note=False))
                entry["roles"].add(role)
                entry["columns"].add(column)
                if role != "tag":
                    entry["complete"] |= "complete" in span[1]
                    entry["has_note"] |= "[" in content
            unparsed += bool(html.unescape(BR.sub("", SPAN.sub("", cell))).strip())
        result.append((html.unescape(cells[0]).strip(), html.unescape(cells[3]).strip(), people))
    return result, non_data, unparsed


def ris_records(root, filename, encodings):
    path = required_file(root, filename)
    encoding = "utf-8-sig"
    try:
        with path.open(encoding=encoding) as stream:
            for line in stream:
                pass
    except UnicodeDecodeError:
        encoding = "cp1252"
    encodings[filename] = encoding
    with path.open(encoding=encoding) as stream:
        fields, previous = None, None
        for line in stream:
            match = TAG.match(line.rstrip("\r\n"))
            if match:
                tag, value = match.groups()
                if tag == "TY":
                    fields, previous = {}, None
                elif tag == "ER" and fields is not None:
                    yield {key: (" ".join(v for v in values if v) if key == "AB"
                                 else next((v for v in values if v), ""))
                           for key, values in fields.items()}
                    fields, previous = None, None
                elif fields is not None:
                    fields.setdefault(tag, []).append(value.strip())
                    previous = tag
            elif fields is not None and previous is not None:
                fields[previous][-1] = (fields[previous][-1] + " " + line.strip()).strip()


def parse_review(root, review, raters, report=None, encodings=None):
    rid = review["review_id"]
    encodings = {} if encodings is None else encodings
    for name in (review["report"], *review["ris"]):
        required_file(root, f"{review['folder']}/{name}")
    rows, non_data, unparsed = report if report is not None else report_rows(root, review, encodings)
    records, roles, files = {}, {}, {}
    n_ris, missing_id, duplicates, index = {}, 0, 0, 0
    for filename, role in review["ris"].items():
        n_ris[filename] = 0
        for row in ris_records(root, f"{review['folder']}/{filename}", encodings):
            n_ris[filename] += 1
            key = row.get("U1")
            if not key:
                missing_id += 1
            else:
                if key not in records:
                    records[key] = c.record(rid, key, index, row.get("T1"), row.get("AB"), row.get("DO"))
                    roles[key], files[key] = set(), set()
                duplicates += role in roles[key]
                roles[key].add(role)
                files[key].add(filename)
            index += 1
    flags, votes, seen_raters = {}, [], set()
    orphan_flags, orphan_examples = Counter(), []
    tag_only = 0
    for key, flag, people in rows:
        flags[key] = flag
        seen_raters.update(people)
        tag_only += sum(entry["roles"] == {"tag"} for entry in people.values())
        if key not in records:
            orphan_flags[flag] += 1
            if len(orphan_examples) < 20:
                orphan_examples.append(key)
            continue
        for name, entry in people.items():
            rs = entry["roles"]
            if rs == {"tag"}:
                continue
            inc, exc = "include" in rs, "exclude" in rs
            result = ((None, "conflicting") if inc and exc else ("include", None) if inc
                      else ("exclude", None) if exc else (None, "uncertain"))
            votes.append(c.vote(rid, key, raters[name], "title_abstract", result, "unassisted",
                                dict(complete=entry["complete"], has_note=entry["has_note"],
                                     also_uncertain=(inc or exc) and "uncertain" in rs),
                                dict(columns=sorted(entry["columns"])),
                                f"{review['folder']}/{review['report']}"))
    labels, conflicts, other, overlap = [], [], Counter(), 0
    for key, rs in roles.items():
        inc, exc = "include" in rs, "exclude" in rs
        ta = None if inc == exc else 1 if inc else 0
        if inc and exc:
            conflicts.append(key)
        if rs == {"other"}:
            other.update(files[key])
        elif "other" in rs:
            overlap += 1
        labels.append(c.label(rid, key, ta, raw=dict(ris_files=sorted(files[key]), item_flag=flags.get(key))))
    counts = Counter(v["record_id"] for v in votes)
    decided = {}
    for vote in votes:
        if vote["decision"] is not None:
            decided.setdefault(vote["record_id"], []).append(vote)
    pairs, disagreements = Counter(), 0
    for vs in decided.values():
        if len(vs) == 2:
            pairs["+".join(sorted(v["rater_id"] for v in vs))] += 1
            disagreements += vs[0]["decision"] != vs[1]["decision"]
    audit = dict(n_ris_records=dict(per_file=n_ris, total=sum(n_ris.values())),
                 ris_records_without_id=missing_id, duplicate_ris_ids=duplicates,
                 conflicting_ris_roles=dict(count=len(conflicts), examples=conflicts[:20]),
                 other_role_records=dict(other), other_role_overlap=overlap,
                 n_records=len(records), n_report_rows=len(rows), non_data_rows=non_data,
                 item_flags=dict(Counter(flag for _, flag, _ in rows)),
                 report_rows_without_record=dict(count=sum(orphan_flags.values()),
                                                 item_flags=dict(orphan_flags), examples=orphan_examples),
                 records_without_report_row=len(records.keys() - flags.keys()),
                 cells_with_unparsed_text=unparsed, tag_only_entries=tag_only,
                 n_raters=len(seen_raters), decisions=c.tally(votes),
                 raters_per_record=dict(Counter(counts[key] for key in records.keys() & flags.keys())),
                 records_with_two_decisions=sum(len(vs) == 2 for vs in decided.values()),
                 records_with_two_or_more_decisions=sum(len(vs) >= 2 for vs in decided.values()),
                 decided_pairs=dict(sorted(pairs.items(), key=lambda item: (-item[1], item[0]))[:20]),
                 disagreements_among_two=disagreements,
                 n_label_ta_pos=c.positive_count(labels, "label_ta"),
                 n_label_ta_null=sum(row["label_ta"] is None for row in labels), encodings=encodings)
    metadata = {key: review[key] for key in ("review_id", "title", "group", "author_status", "author_status_reason")}
    return dict(metadata, criteria=None), list(records.values()), votes, labels, audit


def parse(root):
    reports, names = [], set()
    for review in REVIEWS:
        encodings = {}
        report = report_rows(root, review, encodings)
        names.update(name for _, _, people in report[0] for name in people)
        reports.append((report, encodings))
    raters = c.rater_ids(names)
    reviews, records, votes, labels, audit = [], [], [], [], {}
    for config, (report, encodings) in zip(REVIEWS, reports):
        review, rs, vs, ls, a = parse_review(root, config, raters, report, encodings)
        reviews.append(review)
        records.extend(rs)
        votes.extend(vs)
        labels.extend(ls)
        audit[config["review_id"]] = a
    return reviews, records, votes, labels, audit

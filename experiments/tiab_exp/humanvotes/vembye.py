"""Reconstruct per-reviewer decisions from the coding report.

label_ta is the title-and-abstract decision. For curated reviews, the research
lead defined label_final as search records linked to finally included reports.
The deliberate exception to unknown values staying null is label_final=0 for
all other records in those reviews: it means "not linked to an included report",
not "assessed and excluded at full text". Uncurated final labels remain null.
"""

import html
import json
import re
from collections import Counter
from pathlib import Path

from . import common as c

REVIEWS = json.loads(Path(__file__).with_name("vembye_reviews.json").read_text(encoding="utf-8"))["reviews"]
FINAL_DATA = json.loads(Path(__file__).with_name("vembye_final_inclusion.json").read_text(encoding="utf-8"))
CRITERIA_DATA = json.loads(Path(__file__).with_name("vembye_criteria.json").read_text(encoding="utf-8"))
FINAL = {r["review_id"]: r for r in FINAL_DATA["reviews"]}
CRITERIA = {r["review_id"]: r for r in CRITERIA_DATA["reviews"]}
LINKING = {"human_link", "exact_unreviewed"}
NON_LINKING = {"human_none", "no_candidate", "human_hold", "undecided_candidates"}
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


def final_links(rid, records):
    links = {}
    if rid not in FINAL:
        return links
    for report in FINAL[rid]["reports"]:
        status, keys = report["status"], report["records"]
        context = f"{rid}: report {report['report_id']}"
        if status not in LINKING | NON_LINKING:
            raise ValueError(f"{context}: unknown status {status}")
        for key in keys:
            if key not in records:
                raise ValueError(f"{context}: unknown record {key}")
        if (status in LINKING) != bool(keys):
            raise ValueError(f"{context}: invalid records for status {status}")
        for key in keys:
            links.setdefault(key, {})[report["report_id"]] = status
    return links


def curated_source(review, curated):
    return dict(review_pdf=review["review_pdf"]["file"],
                review_pdf_sha256=review["review_pdf"]["sha256"], curated=curated)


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
    links = final_links(rid, records)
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
        reports = links.get(key, {})
        statuses = set(reports.values())
        basis = ("both" if len(statuses) == 2 else "human" if "human_link" in statuses
                 else "exact_unreviewed" if statuses else "not_linked" if rid in FINAL else None)
        final = int(bool(reports)) if rid in FINAL else None
        labels.append(c.label(rid, key, ta, final=final,
                              raw=dict(ris_files=sorted(files[key]), item_flag=flags.get(key),
                                       final_basis=basis, final_reports=sorted(reports))))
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
    metadata.update(criteria=None, criteria_source=None, final_inclusion_source=None, n_included_reports=None)
    audit.update(final_inclusion=None, criteria=None)
    if rid in FINAL:
        reports = FINAL[rid]["reports"]
        positive = [row for row in labels if row["label_final"] == 1]
        by_ta = dict.fromkeys(("1", "0", "null"), 0)
        by_ta.update(Counter("null" if row["label_ta"] is None else str(row["label_ta"]) for row in positive))
        n_linked = sum(report["status"] in LINKING for report in reports)
        audit["final_inclusion"] = dict(
            n_reports=len(reports), reports_by_status=dict(Counter(r["status"] for r in reports)),
            n_reports_linked=n_linked, n_reports_without_record=len(reports) - n_linked,
            n_records_final_pos=len(positive),
            records_by_basis=dict(Counter(row["raw"]["final_basis"] for row in positive)),
            final_pos_by_label_ta=by_ta,
            records_linked_by_several_reports=sum(len(rs) > 1 for rs in links.values()),
            reports_linking_several_records=sum(r["status"] in LINKING and len(set(r["records"])) > 1
                                               for r in reports))
        metadata.update(final_inclusion_source=curated_source(FINAL[rid], FINAL_DATA["curated"]),
                        n_included_reports=len(reports))
    if rid in CRITERIA:
        fields = CRITERIA[rid]["fields"]
        metadata.update(criteria=[{key: field[key] for key in ("field", "heading", "text")} for field in fields],
                        criteria_source=dict(curated_source(CRITERIA[rid], CRITERIA_DATA["curated"]),
                                             confirmed_by_human=True))
        audit["criteria"] = dict(n_fields=len(fields), fields=[field["field"] for field in fields],
                                 n_chars=sum(len(field["text"]) for field in fields))
    return metadata, list(records.values()), votes, labels, audit


def parse(root):
    configured = {review["review_id"] for review in REVIEWS}
    for name, data in (("final inclusion", FINAL), ("criteria", CRITERIA)):
        for rid in data:
            if rid not in configured:
                raise ValueError(f"{rid}: unconfigured review in {name}")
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

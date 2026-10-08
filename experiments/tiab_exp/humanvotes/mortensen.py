"""Derive per-worker decisions from answers, not an authors' recorded variable."""

import re
from collections import Counter
from pathlib import Path

from . import common as c

REVIEWS = {
    "appendicitis": ("Appendicitis", "Diagnosis of acute appendicitis"),
    "dst": ("DST", "Decision aids for cancer screening and treatment"),
    "omega3": ("Omega3", "Omega-3 fatty acids and cardiovascular disease"),
    "protonbeam": ("ProtonBeam", "Charged-particle radiation therapy for cancer"),
}


def review_files(rid, name):
    return (f"Data/{rid}.csv", f"Results/{name}.csv", f"Results/{name}_Lvl2.csv",
            f"Results/{name}_processing.r")


FILES = tuple(path for rid, (name, _) in REVIEWS.items() for path in review_files(rid, name))


def classify_answer(value, numeric=False):
    value = (value or "").strip()
    if value in ("", "-"):
        return "unanswered"
    if numeric:
        if value == "NoInfo":
            return "positive"
        if re.fullmatch(r"[+-]?\d+", value):
            number = int(value)
            if number >= 10:
                return "positive"
            if number >= 1:
                return "negative"
        return "unparsed"
    if value in ("Yes", "CantTell"):
        return "positive"
    return "negative" if value == "No" else "unparsed"


def worker_decision(states):
    if "negative" in states:
        return "exclude", None
    if states and all(s == "positive" for s in states):
        return "include", None
    if all(s == "unanswered" for s in states):
        return None, "no_answer"
    if "positive" not in states:
        return None, "unparsed"
    return None, "incomplete"


def excluded_workers(text):
    match = re.search(r"WorkerId\s*%in%\s*c\s*\(", text)
    if not match:
        raise ValueError("missing WorkerId %in% c( exclusion list")
    depth, quote, escaped, end = 1, None, False, None
    for i in range(match.end(), len(text)):
        char = text[i]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                end = i
                break
    if end is None:
        raise ValueError("unterminated worker exclusion list")
    return {m[1] for m in re.findall(r"(['\"])(.*?)\1", text[match.end():end], re.DOTALL)}


def relevant(rows, rid, filename, audit, conflicts):
    values = {}
    for row in rows:
        key, raw = row["AbstractId"], row["Relevant"]
        values.setdefault(key, set()).add(raw)
    result, raw_values, examples = {}, {}, []
    missing = Counter()
    conflict_count = 0
    for key, distinct in values.items():
        raw = "|".join(sorted(distinct))
        raw_values[key] = raw
        if len(distinct) > 1:
            result[key] = None
            conflict_count += 1
            if len(examples) < 20:
                examples.append(dict(abstract_id=key, values=sorted(distinct)))
            continue
        value = (raw or "").strip()
        result[key] = int(value) if value in ("0", "1") else None
        if result[key] is None:
            missing["no_answer" if not value else "unparsed"] += 1
    audit[filename] = dict(missing)
    conflicts[filename] = dict(count=conflict_count, examples=examples)
    return result, raw_values


def parse_review(root, rid, name, title, raters):
    data_file, vote_file, final_file, script_file = review_files(rid, name)
    encodings = {}
    _, data = c.read_csv(root, data_file, ["abstractId", "title", "abstract", "pmid"], encodings)
    fields, responses = c.read_csv(root, vote_file, ["WorkerId", "AbstractId", "Relevant"], encodings)
    _, final_rows = c.read_csv(root, final_file, ["AbstractId", "Relevant"], encodings)
    questions = sorted((k for k in fields if re.fullmatch(r"Question\d+", k)), key=lambda k: int(k[8:]))
    if not questions:
        raise ValueError(f"{vote_file}: missing column Question1")
    script_bytes = (Path(root) / script_file).read_bytes()
    try:
        script = script_bytes.decode("utf-8-sig")
        encodings[script_file] = "utf-8-sig"
    except UnicodeDecodeError:
        script = script_bytes.decode("cp1252")
        encodings[script_file] = "cp1252"
    excluded = excluded_workers(script)
    missing_labels, conflicts = {}, {}
    ta, raw_ta = relevant(responses, rid, vote_file, missing_labels, conflicts)
    final, raw_final = relevant(final_rows, rid, final_file, missing_labels, conflicts)
    if set(ta) != set(final):
        raise ValueError(f"{rid}: AbstractId sets differ between label files")
    records = [c.record(rid, row["abstractId"], i, row["title"], row["abstract"], pmid=row["pmid"])
               for i, row in enumerate(data)]
    known = {r["record_id"] for r in records}
    labels = [c.label(rid, key, ta.get(key), final.get(key),
                      raw={"Relevant": raw_ta.get(key), "Relevant_Lvl2": raw_final.get(key)})
              for key in (r["record_id"] for r in records)]
    votes, seen, orphans = [], set(), []
    duplicates, honeypots = 0, 0
    unparsed = dict.fromkeys(questions, 0)
    numeric = {"appendicitis": "Question2", "protonbeam": "Question4"}.get(rid)
    for row in responses:
        key, worker = row["AbstractId"], row["WorkerId"]
        pair = key, worker
        honeypot = row.get("Honeypot") == "1"
        honeypots += honeypot
        states = [classify_answer(row[q], q == numeric) for q in questions]
        for q, state in zip(questions, states):
            unparsed[q] += state == "unparsed"
        if key not in known:
            orphans.append(key)
        duplicate = pair in seen
        duplicates += duplicate
        seen.add(pair)
        if duplicate or key not in known:
            continue
        votes.append(c.vote(rid, key, raters[worker], "title_abstract", worker_decision(states),
                            "crowd_questions", dict(honeypot=honeypot, author_excluded_worker=worker in excluded),
                            {q: row[q] for q in questions}, vote_file))
    with_votes = {v["record_id"] for v in votes}
    counts = Counter(v["record_id"] for v in votes if not v["flags"]["honeypot"])
    workers = {row["WorkerId"] for row in responses}
    audit = dict(n_records=len(records), n_records_with_votes=len(with_votes),
                 n_records_without_votes=len(records) - len(with_votes), n_response_rows=len(responses),
                 n_votes_written=len(votes), duplicate_responses=duplicates,
                 responses_without_record=dict(count=len(orphans), examples=list(dict.fromkeys(orphans))[:20]),
                 n_workers=len(workers), n_author_excluded_workers_present=len(workers & excluded),
                 n_honeypot_rows=honeypots, decisions=c.tally(votes), unparsed_cells=unparsed,
                 n_label_ta_pos=c.positive_count(labels, "label_ta"),
                 n_label_final_pos=c.positive_count(labels, "label_final"),
                 final_without_ta=sum(r["label_final"] == 1 and r["label_ta"] != 1 for r in labels),
                 votes_per_record=dict(Counter(counts[key] for key in with_votes)),
                 undetermined_labels=missing_labels, conflicting_relevant=conflicts, encodings=encodings)
    return dict(review_id=rid, title=title, criteria=None), records, votes, labels, audit


def parse(root):
    workers = set()
    for rid, (name, _) in REVIEWS.items():
        _, rows = c.read_csv(root, review_files(rid, name)[1], ["WorkerId"], {})
        workers.update(row["WorkerId"] for row in rows)
    raters = c.rater_ids(workers)
    reviews, records, votes, labels, audit = [], [], [], [], {}
    for rid, (name, title) in REVIEWS.items():
        review, rs, vs, ls, a = parse_review(root, rid, name, title, raters)
        reviews.append(review)
        records.extend(rs)
        votes.extend(vs)
        labels.extend(ls)
        audit[rid] = a
    return reviews, records, votes, labels, audit

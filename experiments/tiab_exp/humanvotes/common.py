"""Shared serialization, CSV decoding, and benchmark invariants."""

import csv
import io
from collections import Counter
from pathlib import Path

from ..dataset import encode, gzip_lines, json_write, sha256, utc_now


def read_csv(root, filename, required, encodings):
    csv.field_size_limit(10**9)
    data = (Path(root) / filename).read_bytes()
    try:
        text = data.decode("utf-8-sig")
        encoding = "utf-8-sig"
    except UnicodeDecodeError:
        text = data.decode("cp1252")
        encoding = "cp1252"
    encodings[filename] = encoding
    reader = csv.DictReader(io.StringIO(text, newline=""))
    fields = reader.fieldnames or []
    for name in required:
        if name not in fields:
            raise ValueError(f"{filename}: missing column {name}")
    return fields, list(reader)


def nullable(value):
    return value if value and value.strip() else None


def rater_ids(names):
    return {name: f"r{i:03d}" for i, name in enumerate(sorted(set(names)), 1)}


def decision(value, positive="include", negative="exclude"):
    value = (value or "").strip().lower()
    if value == positive:
        return "include", None
    if value == negative:
        return "exclude", None
    return None, "unparsed" if value else "no_answer"


def tally(votes):
    result = dict.fromkeys(("include", "exclude", "incomplete", "no_answer", "unparsed"), 0)
    result.update(Counter(v["decision"] or v["undetermined_reason"] for v in votes))
    return result


def record(review, key, index, title, abstract=None, doi=None, pmid=None):
    return dict(review_id=review, record_id=str(key), source_row=index,
                title=nullable(title), abstract=nullable(abstract),
                doi=nullable(doi), pmid=nullable(pmid))


def label(review, key, ta=None, final=None, reference=None, raw=None):
    return dict(review_id=review, record_id=str(key), label_ta=ta,
                label_final=final, label_reference=reference, raw=raw or {})


def vote(review, key, rater, stage, result, condition, flags, raw, filename):
    return dict(review_id=review, record_id=str(key), rater_id=rater, stage=stage,
                decision=result[0], undetermined_reason=result[1], condition=condition,
                flags=flags, raw=raw, source_file=filename)


def positive_count(labels, field):
    values = [row[field] for row in labels if row[field] is not None]
    return sum(values) if values else None


def review_counts(review, records, votes, labels):
    rid = review["review_id"]
    rs = [r for r in records if r["review_id"] == rid]
    vs = [v for v in votes if v["review_id"] == rid]
    ls = [row for row in labels if row["review_id"] == rid]
    return dict(review, n_records=len(rs),
                n_records_with_votes=len({v["record_id"] for v in vs}),
                n_raters=len({v["rater_id"] for v in vs}),
                **{"n_" + field + "_pos": positive_count(ls, field)
                   for field in ("label_ta", "label_final", "label_reference")})


def validate(records, votes, labels):
    keys = [(r["review_id"], r["record_id"]) for r in records]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate record")
    known = set(keys)
    seen = set()
    for row in votes:
        key = row["review_id"], row["record_id"]
        if key not in known:
            raise ValueError("vote without record")
        if row["decision"] not in ("include", "exclude", None):
            raise ValueError("invalid decision")
        if ((row["decision"] is None and not row["undetermined_reason"])
                or (row["decision"] is not None and row["undetermined_reason"] is not None)):
            raise ValueError("invalid undetermined_reason")
        vote_key = (*key, row["rater_id"], row["stage"])
        if vote_key in seen:
            raise ValueError("duplicate vote")
        seen.add(vote_key)
    label_counts = Counter()
    for row in labels:
        key = row["review_id"], row["record_id"]
        if key not in known:
            raise ValueError("label without record")
        for field in ("label_ta", "label_final", "label_reference"):
            value = row[field]
            if value is not None and (type(value) is not int or value not in (0, 1)):
                raise ValueError(f"invalid {field}")
        label_counts[key] += 1
    if any(label_counts[key] != 1 for key in known):
        raise ValueError("record must have exactly one label")


def write_benchmark(out_dir, source, reviews, records, votes, labels, audit, raw_files):
    validate(records, votes, labels)
    reviews = sorted((review_counts(r, records, votes, labels) for r in reviews),
                     key=lambda r: r["review_id"])
    records = sorted(records, key=lambda r: (r["review_id"], r["source_row"]))
    order = {(r["review_id"], r["record_id"]): i for i, r in enumerate(records)}
    votes = sorted(votes, key=lambda v: (order[v["review_id"], v["record_id"]],
                                        v["rater_id"], v["stage"]))
    labels = sorted(labels, key=lambda r: order[r["review_id"], r["record_id"]])
    blobs = {"reviews.jsonl": "".join(encode(r) + "\n" for r in reviews).encode("utf-8"),
             "records.jsonl.gz": gzip_lines(records), "votes.jsonl.gz": gzip_lines(votes),
             "labels.jsonl.gz": gzip_lines(labels)}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, blob in blobs.items():
        (out_dir / name).write_bytes(blob)
    manifest = dict(format=1, source={k: v for k, v in source.items() if k != "files"},
                    raw_files=raw_files, created=utc_now(), audit=audit,
                    counts=dict(reviews=len(reviews), records=len(records),
                                votes=len(votes), labels=len(labels)),
                    files={name: sha256(out_dir / name) for name in blobs})
    json_write(out_dir / "benchmark.json", manifest)
    return reviews

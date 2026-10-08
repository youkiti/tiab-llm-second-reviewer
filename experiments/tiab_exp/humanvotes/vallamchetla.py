"""Normalize PICOS votes; the reference label's screening stage is unverified."""

from collections import Counter

from . import common as c

FILES = ("Screening_articles and decisions.csv",)
RATERS = ("A1", "A2", "B1", "B2")


def parse(root):
    rid, filename = "vallamchetla2025", FILES[0]
    encodings = {}
    required = ["Title", "Abstract", "DOI", "Gold_std dataset"] + [r + "_reviewer" for r in RATERS]
    _, rows = c.read_csv(root, filename, required, encodings)
    records, votes, labels = [], [], []
    raters = c.rater_ids(RATERS)
    label_missing = Counter()
    for i, row in enumerate(rows):
        records.append(c.record(rid, i, i, row["Title"], row["Abstract"], row["DOI"]))
        for name in RATERS:
            col = name + "_reviewer"
            votes.append(c.vote(rid, i, raters[name], "title_abstract", c.decision(row[col]),
                                "ai_summary" if name.endswith("1") else "unassisted",
                                {"more_experienced": name.startswith("B")},
                                {col: row[col]}, filename))
        value, reason = c.decision(row["Gold_std dataset"])
        if reason:
            label_missing[reason] += 1
        labels.append(c.label(rid, i, reference=None if value is None else int(value == "include"),
                              raw={"Gold_std dataset": row["Gold_std dataset"]}))
    audit = dict(n_records=len(records),
                 per_rater={r: c.tally([v for v in votes if v["rater_id"] == r]) for r in raters.values()},
                 n_label_reference_pos=c.positive_count(labels, "label_reference"),
                 undetermined_labels=dict(label_missing),
                 empty_abstracts=sum(r["abstract"] is None for r in records),
                 empty_dois=sum(r["doi"] is None for r in records),
                 duplicate_titles=sum(n - 1 for n in Counter(row["Title"] for row in rows).values()),
                 encodings=encodings)
    reviews = [dict(review_id=rid, title="Do it faster with PICOS screening set", criteria=None)]
    return reviews, records, votes, labels, audit

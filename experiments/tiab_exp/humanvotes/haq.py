"""Normalize title votes and explicitly observed screening stages."""

from collections import Counter

from . import common as c

FILES = ("screening_results_all_records.csv",)
RATERS = ("title_vote_haq", "title_vote_anand")
STAGES = ("title_verdict", "has_abstract", "abstract_verdict", "has_fulltext", "fulltext_verdict")


def stage_labels(row):
    title, has_abstract, abstract, has_fulltext, fulltext = [(row[k] or "").strip() for k in STAGES]
    allowed = (("Relevant", "Irrelevant"), ("", "Yes", "No"),
               ("", "Relevant", "Irrelevant"), ("", "Yes"), ("", "Included", "Excluded"))
    if any(value not in values for value, values in zip(
            (title, has_abstract, abstract, has_fulltext, fulltext), allowed)):
        return None, None, 7
    if title == "Irrelevant" and not any((has_abstract, abstract, has_fulltext, fulltext)):
        return 0, 0, 1
    if title == "Relevant" and has_abstract == "No" and not any((abstract, has_fulltext, fulltext)):
        return 0, 0, 2
    if (title == "Relevant" and has_abstract == "Yes" and abstract == "Irrelevant"
            and not any((has_fulltext, fulltext))):
        return 0, 0, 3
    if title == "Relevant" and has_abstract == "Yes" and abstract == "Relevant":
        if fulltext == "Included":
            return 1, 1, 4
        if fulltext == "Excluded":
            return 1, 0, 5
        return 1, None, 6
    return None, None, 7


def parse(root):
    rid, filename = "haq2026", FILES[0]
    encodings = {}
    _, rows = c.read_csv(root, filename, ["title", "doi", "title_vote_final", "exclusion_reason",
                                         *RATERS, *STAGES], encodings)
    raters = c.rater_ids(RATERS)
    records, votes, labels, examples = [], [], [], []
    states = dict.fromkeys(range(1, 8), 0)
    disagreements = 0
    for i, row in enumerate(rows):
        records.append(c.record(rid, i, i, row["title"], doi=row["doi"]))
        results = [c.decision(row[col], "y", "n") for col in RATERS]
        disagreements += all(v[0] is not None for v in results) and results[0][0] != results[1][0]
        for col, result in zip(RATERS, results):
            votes.append(c.vote(rid, i, raters[col], "title", result, "unassisted", {},
                                {"title_vote": row[col]}, filename))
        ta, final, state = stage_labels(row)
        states[state] += 1
        if state == 7 and len(examples) < 20:
            examples.append(i)
        labels.append(c.label(rid, i, ta, final,
                              raw={col: row[col] for col in (*STAGES, "exclusion_reason")}))
    audit = dict(n_records=len(records),
                 per_rater={r: c.tally([v for v in votes if v["rater_id"] == r]) for r in raters.values()},
                 disagreements=disagreements, title_vote_final=dict(Counter(r["title_vote_final"] for r in rows)),
                 label_states=states, inconsistent_stage_rows=dict(count=states[7], examples=examples),
                 n_label_ta_pos=c.positive_count(labels, "label_ta"),
                 n_label_final_pos=c.positive_count(labels, "label_final"),
                 empty_dois=sum(r["doi"] is None for r in records), encodings=encodings)
    reviews = [dict(review_id=rid, title="Cloud outsourcing risk management for cloud consumers", criteria=None)]
    return reviews, records, votes, labels, audit

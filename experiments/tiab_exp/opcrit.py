"""Post hoc experiment: does one added sentence on subgroup participants change Jev's decisions?

docs/posthoc_operational_criteria_plan.md (written 2026-10-21, fixed before any run). The experiment
was added after the results were seen; it is not the planned analysis and it does not change the
pre-registered eight-row decision. Nothing here calls a model: ``build`` writes one dataset with two
criteria variants for the existing runner (``tiab_exp.run``), and ``summarize`` reads the ledgers the
runner wrote.

Variants: ``long`` (A, the criteria of the earlier runs) and ``long_oprule`` (B, ``long`` followed by a
blank line and RULE, the sentence fixed in section 3 of the plan).

Sets (section 4 of the plan):

- S1: the 66 final inclusions of the 61-review validation that the D-31 stage 1 did not call
  exclusions (29 subgroup-type, 37 other), all with an original Jev p below 0.3. Criteria are recovered
  from the stored v1.13 prompts and checked by re-rendering to the stored SHA-256.
- S2: the 335 final inclusions with exactly two decided title/abstract votes in the ten Vembye
  reviews (``posthoc_astra_cost.subgroup_records``).
- S3: 1,000 non-final records of the same ten reviews, 500 with an abstract-stage inclusion
  (``label_ta == 1``) and 500 without, allocated across reviews in proportion to the stratum size
  (largest remainder), drawn once with a seed derived from the master seed 20260719 and frozen in
  ``s3_sample.json`` before the dataset is written.

Set membership and the stored Jev p go to ``membership.json`` (the dataset schema has no room for
them). ``summarize`` writes CSV files and ``manifest.json`` (input hashes, commit, parameters) into
``--out``; ``--markdown`` prints the tables. A ledger row whose status is not ok has no p: it is
counted as "no value" and never as a negative.
"""

import argparse
import csv
import json
import math
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import dataset, prompt, subset
from .humanvotes import posthoc_astra_cost as cost
from .humanvotes.posthoc_astra import git_revision
from .run import read_ledger

PLAN = "docs/posthoc_operational_criteria_plan.md"
NAME = "opcrit-20261021"
ADAPTER = "opcrit"
VERSION = "v1.13"
MASTER_SEED = 20260719
S3_NAME = b"posthoc-operational-s3"
BOOT_NAME = b"posthoc-operational-boot"
S3_PER_STRATUM = 500
STRATA = ("ta_pos", "ta_neg")
THRESHOLD = 0.3
BOOTSTRAP = 2000
RESULTS = "/home/youki/codes/tiab-screening-simulation/simulation/results"
RULE = ("Additional rule on participants: A study is eligible when all of its participants belong to a "
        "subgroup of the population defined above (for example, people with a specific condition, "
        "diagnosis, risk status, test result, or sex), even if that subgroup is not named in these "
        "criteria, provided the study otherwise meets the criteria.")
RULE_SHA256 = dataset.text_hash(RULE)
VARIANTS = ("long", "long_oprule")
GROUP_FIELDS = ("group n reviews a_ok a_pos b_ok b_pos b_neg a_novalue b_novalue paired rescued lost "
                "share_a share_b diff diff_low diff_high").split()
FLIP_FIELDS = "set compared flips stored_neg_a_pos stored_pos_a_neg stored_novalue a_novalue".split()
FLIP_RECORD_FIELDS = "set id review stored_p a_p a_status".split()
BAND_FIELDS = "measure group count of missing band".split()
STATUS_FIELDS = "set variant status count".split()


def paths(results):
    root = Path(results)
    s1 = root / "external61-20261008"
    hv = root / "humanvotes-ai-20261008"
    return dict(
        s1_csv=s1 / "analysis/d31/jev_negative_final.csv",
        s1_confirmed=s1 / "analysis/d31/subgroup-20261020/confirmed.json",
        s1_prompts=s1 / "runs/external61/jev-1.13.0/prompts.jsonl",
        s1_scores=s1 / "scores/jev-external61-long.jsonl.gz",
        bench=root / "humanvotes/bench/vembye2025",
        vembye_scores=hv / "scores/jev.jsonl.gz",
        vembye_data=hv / "datasets/humanvotes-vembye10",
        vembye_prompts=hv / "runs/humanvotes-vembye10/jev-1.13.0/prompts.jsonl",
        vembye_confirmed=hv / "analysis/subgroup-20261020/confirmed.json",
        vembye_readings=hv / "analysis/subgroup-20261020/readings.json")


# ---------------------------------------------------------------- criteria


def recover_criteria(instruction, version=VERSION):
    """Criteria text inside a rendered instruction; None-safe checks are left to ``check_rendered``."""
    head, tail = prompt.TEMPLATES[version].split("{{CRITERIA}}")
    if not (instruction.startswith(head) and instruction.endswith(tail)):
        raise ValueError("instruction does not follow the template")
    return instruction[len(head):len(instruction) - len(tail)]


def check_rendered(review, criteria, stored_sha, version=VERSION):
    """Refuse when the criteria do not re-render to the stored instruction hash."""
    if dataset.text_hash(prompt.instruction(version, criteria)) != stored_sha:
        raise ValueError(f"review {review}: criteria do not re-render to the stored instruction hash")


def read_prompts(path, variant="long", version=VERSION):
    """``{review: (instruction or None, instruction_sha256)}`` for one variant and version."""
    found = {}
    for row in dataset.json_lines(path):
        if row["variant"] != variant or row["prompt_version"] != version:
            continue
        if row["review"] in found:
            raise ValueError(f"{Path(path).name}: duplicate prompt for review {row['review']}")
        found[row["review"]] = (row.get("instruction"), row["instruction_sha256"])
    return found


def recovered_criteria(prompts, reviews):
    result = {}
    for review in sorted(reviews):
        if review not in prompts:
            raise ValueError(f"review {review}: no stored prompt")
        instruction, stored = prompts[review]
        if dataset.text_hash(instruction) != stored:
            raise ValueError(f"review {review}: stored instruction does not match its own hash")
        criteria = recover_criteria(instruction)
        check_rendered(review, criteria, stored)
        result[review] = criteria
    return result


def check_vembye_criteria(reviews, prompts):
    """Each Vembye review's ``long`` criteria must render to the hash stored by the original run."""
    for rid, review in reviews.items():
        if rid not in prompts:
            raise ValueError(f"review {rid}: no stored prompt")
        check_rendered(rid, review["criteria"]["long"], prompts[rid][1])


def with_rule(long):
    return long + "\n\n" + RULE


# ---------------------------------------------------------------- S3 draw


def allocate(sizes, total):
    """Largest-remainder allocation of ``total`` over ``sizes`` in proportion to size, never above a size."""
    available = sum(sizes.values())
    if not 0 <= total <= available:
        raise ValueError("cannot allocate more than the stratum holds")
    order = sorted(sizes)
    quotas = {r: total * sizes[r] / available for r in order}
    result = {r: min(int(math.floor(quotas[r])), sizes[r]) for r in order}
    left = total - sum(result.values())
    for review in sorted(order, key=lambda r: (-(quotas[r] - math.floor(quotas[r])), r)):
        if left == 0:
            break
        if result[review] < sizes[review]:
            result[review] += 1
            left -= 1
    if left:
        raise ValueError("allocation left records unassigned")
    return result


def s3_rng():
    return np.random.default_rng(np.random.SeedSequence(MASTER_SEED, spawn_key=(zlib.crc32(S3_NAME),)))


def draw_s3(frame, total=S3_PER_STRATUM):
    """``frame[stratum][review]`` is a list of record ids. Reviews are visited in sorted order,
    TA-positive stratum before TA-negative within a review, ids sorted before sampling."""
    allocation = {s: allocate({r: len(ids) for r, ids in frame[s].items()}, total) for s in STRATA}
    rng = s3_rng()
    chosen = {s: {} for s in STRATA}
    for review in sorted({r for s in STRATA for r in frame[s]}):
        for stratum in STRATA:
            ids = sorted(frame[stratum].get(review, []))
            k = allocation[stratum].get(review, 0)
            picked = rng.choice(len(ids), size=k, replace=False) if k else []
            chosen[stratum][review] = sorted(ids[i] for i in picked)
    return allocation, chosen


def s3_frame(records):
    frame = {s: defaultdict(list) for s in STRATA}
    for row in records:
        if row["label"] != 0 or row["label_ta"] is None:
            continue
        frame["ta_pos" if row["label_ta"] == 1 else "ta_neg"][row["review"]].append(row["id"])
    return {s: {r: sorted(ids) for r, ids in by.items()} for s, by in frame.items()}


def frozen_s3(path, frame, source_files, total=S3_PER_STRATUM):
    """Draw once and freeze; an existing file is reused after its source hashes and ids are checked."""
    path = Path(path)
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved.get("source_files") != source_files:
            raise ValueError("frozen S3 sample was drawn from different source files")
        if saved.get("per_stratum") != total:
            raise ValueError("frozen S3 sample was drawn for a different size per stratum")
        for stratum in STRATA:
            sizes = {r: len(ids) for r, ids in frame[stratum].items()}
            allocation = saved["allocation"][stratum]
            if sum(allocation.values()) != total or allocation != allocate(sizes, total):
                raise ValueError("frozen S3 allocation differs from the current stratum sizes")
            known = {i for ids in frame[stratum].values() for i in ids}
            if not {i for ids in saved["ids"][stratum].values() for i in ids} <= known:
                raise ValueError("frozen S3 sample holds ids outside the current frame")
        return saved
    allocation, chosen = draw_s3(frame, total)
    saved = dict(plan=PLAN, seed=dict(master_seed=MASTER_SEED, spawn_name=S3_NAME.decode(),
                                      spawn_key=[zlib.crc32(S3_NAME)]),
                 per_stratum=total, source_files=source_files,
                 stratum_sizes={s: {r: len(ids) for r, ids in sorted(frame[s].items())} for s in STRATA},
                 allocation=allocation, ids=chosen)
    path.parent.mkdir(parents=True, exist_ok=True)
    dataset.json_write(path, saved)
    return saved


# ---------------------------------------------------------------- build


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def s1_label_ta(path, ids):
    """label_ta and the stored p of the S1 records from the external-validation score file."""
    found = {}
    for row in dataset.json_lines(path):
        if row["id"] in ids:
            found[row["id"]] = row
    if set(found) != set(ids):
        raise ValueError(f"S1: {len(set(ids) - set(found))} records missing from the score file")
    return found


def s1_records(p):
    confirmed = json.loads(Path(p["s1_confirmed"]).read_text(encoding="utf-8"))
    by_id = {c["record_id"]: c for c in confirmed}
    if len(by_id) != len(confirmed):
        raise ValueError("S1 confirmed file has duplicate ids")
    table = defaultdict(list)
    for row in read_csv(p["s1_csv"]):
        table[row["record_id"]].append(row)
    if set(by_id) - table.keys() or any(len(table[i]) != 1 for i in by_id):
        raise ValueError("S1 confirmed ids are not each in the CSV once")
    scores = s1_label_ta(p["s1_scores"], set(by_id))
    records, member = [], {}
    for rid, conf in sorted(by_id.items()):
        row = table[rid][0]
        score = scores[rid]
        if row["review"] != conf["review"] or score["review"] != conf["review"] or score["label"] != 1:
            raise ValueError(f"S1 {rid}: review or label mismatch")
        if not rid.startswith(row["review"] + ":"):
            raise ValueError(f"S1 {rid}: id does not carry its review")
        stored = float(row["jev_p"])
        if score["status"] != "ok" or abs(score["p"] - stored) > 1e-9:
            raise ValueError(f"S1 {rid}: CSV jev_p differs from the score file")
        records.append(dataset.record(row["review"], rid[len(row["review"]) + 1:], row["title"],
                                      row["abstract"], score["label_ta"], 1))
        member[rid] = dict(set="S1", review=row["review"], final=conf["final"], subtype=conf["subtype"],
                           orig_p=stored, orig_status="ok")
    return records, member


def s2_ids(p):
    """Final inclusions with two decided votes, as posthoc_astra_cost defines them, and their subgroups."""
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = cost.load(
        p["bench"], [f"jev={p['vembye_scores']}"], THRESHOLD)
    records = cost.subgroup_records(targets, metadata, labels, decided, models)
    readings = json.loads(Path(p["vembye_readings"]).read_text(encoding="utf-8"))
    confirmed = json.loads(Path(p["vembye_confirmed"]).read_text(encoding="utf-8"))
    strict, broad = cost.definition_sets(readings, confirmed, records)
    return sorted(records), strict, broad, models["jev"]


def membership_entry(kind, row, score, **extra):
    return dict(set=kind, review=row["review"], orig_p=score["p"], orig_status=score["status"], **extra)


def write_membership(path, member, out):
    """Write membership.json only when absent; an existing one must be identical, and a dataset
    must not already sit in ``out`` without it."""
    path, out = Path(path), Path(out)
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != json.loads(json.dumps(member)):
            raise ValueError("membership.json exists and differs from the new membership")
        return
    if out.exists() and any(out.iterdir()):
        raise ValueError("dataset exists without membership.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    dataset.json_write(path, member)


def build(out, frozen, results=RESULTS, total=S3_PER_STRATUM):
    p = paths(results)
    out, frozen = Path(out), Path(frozen)
    frozen.mkdir(parents=True, exist_ok=True)
    s1_recs, member = s1_records(p)
    s1_reviews = sorted({r["review"] for r in s1_recs})
    s1_criteria = recovered_criteria(read_prompts(p["s1_prompts"]), s1_reviews)
    vembye = dataset.load(p["vembye_data"])
    vembye_reviews = {rid: r for rid, r in vembye.reviews.items()}
    check_vembye_criteria(vembye_reviews, read_prompts(p["vembye_prompts"]))
    if set(s1_reviews) & set(vembye_reviews):
        raise ValueError("S1 and Vembye reviews overlap")
    by_id = {r["id"]: r for rows in vembye.records.values() for r in rows}
    ids2, strict, broad, scores = s2_ids(p)
    s2_recs = []
    for rid in ids2:
        row = by_id[rid]
        if row["label"] != 1:
            raise ValueError(f"S2 {rid}: not a final inclusion")
        s2_recs.append(row)
        member[rid] = membership_entry("S2", row, scores[rid], subgroup_broad=rid in broad,
                                       subgroup_strict=rid in strict)
    frame = s3_frame(by_id.values())
    sample = frozen_s3(frozen / "s3_sample.json", frame, vembye.manifest["files"], total)
    s3_recs = []
    for stratum in STRATA:
        for review, ids in sample["ids"][stratum].items():
            for rid in ids:
                row = by_id[rid]
                if row["label"] != 0 or (row["label_ta"] == 1) != (stratum == "ta_pos"):
                    raise ValueError(f"S3 {rid}: not in its stratum")
                s3_recs.append(row)
                member[rid] = membership_entry("S3", row, scores[rid], stratum=stratum)
    records = s1_recs + s2_recs + s3_recs
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("a record is in two sets")
    reviews = []
    for review in s1_reviews:
        long = s1_criteria[review]
        reviews.append(dict(review=review, criteria=dict(long=long, long_oprule=with_rule(long)),
                            criteria_parts_missing=dict(long=[], long_oprule=[]),
                            meta=dict(source="long criteria recovered from the stored v1.13 prompts of the "
                                             "external-validation Jev run")))
    for review in sorted(vembye_reviews):
        old = vembye_reviews[review]
        long = old["criteria"]["long"]
        reviews.append(dict(review=review, criteria=dict(long=long, long_oprule=with_rule(long)),
                            criteria_parts_missing=dict(long=old["criteria_parts_missing"]["long"],
                                                        long_oprule=old["criteria_parts_missing"]["long"]),
                            meta=old["meta"]))
    groups = defaultdict(list)
    for row in records:
        groups[row["review"]].append(row)
    for review in reviews:
        review.update(dataset.counts(groups[review["review"]]))
    membership_path = frozen / "membership.json"
    write_membership(membership_path, member, out)
    inputs = [p[k] for k in ("s1_csv", "s1_confirmed", "s1_prompts", "s1_scores", "vembye_scores",
                             "vembye_prompts", "vembye_confirmed", "vembye_readings")]
    inputs += [Path(p["bench"]) / name for name in ("benchmark.json", "reviews.jsonl", "labels.jsonl.gz",
                                                    "votes.jsonl.gz")]
    inputs += [Path(p["vembye_data"]) / name for name in ("dataset.json", "reviews.jsonl", "records.jsonl.gz")]
    source = dataset.source_info(inputs, git_revision())
    source.update(plan=PLAN, rule=RULE, rule_sha256=RULE_SHA256, threshold=THRESHOLD,
                  membership=dict(path=str(membership_path), sha256=dataset.sha256(membership_path)),
                  s3_sample=dict(path=str(frozen / "s3_sample.json"),
                                 sha256=dataset.sha256(frozen / "s3_sample.json")))
    data = dataset.write(out, NAME, ADAPTER, source, reviews, records, label_ta_nullable=True)
    return data, member, sample


def build_summary(data, member, sample):
    sets = Counter(m["set"] for m in member.values())
    lines = [f"dataset {data.manifest['name']}: {data.manifest['counts']}",
             f"records per set: S1={sets['S1']} S2={sets['S2']} S3={sets['S3']}; reviews={len(data.reviews)}",
             "S1 final: " + str(dict(Counter(m["final"] for m in member.values() if m["set"] == "S1"))),
             "S1 subtype (final=count): " + str(dict(Counter(
                 m["subtype"] for m in member.values() if m["set"] == "S1" and m["final"] == "count"))),
             "S2 subgroup broad/strict: " + str((sum(m["subgroup_broad"] for m in member.values() if m["set"] == "S2"),
                                                 sum(m["subgroup_strict"] for m in member.values() if m["set"] == "S2")))]
    for stratum in STRATA:
        lines.append(f"S3 {stratum} per review: {sample['allocation'][stratum]} "
                     f"(total {sum(sample['allocation'][stratum].values())}; "
                     f"stratum size {sum(sample['stratum_sizes'][stratum].values())})")
    lines.append(f"rule sha256 {RULE_SHA256}")
    return "\n".join(lines)


# ---------------------------------------------------------------- summarize


def band(count):
    """Reading-guide band of the plan (section 5): 15 or more, 5 or fewer, in between."""
    if count >= 15:
        return "ge15"
    if count <= 5:
        return "le5"
    return "between"


def decision(row, threshold=THRESHOLD):
    """1 / 0 for an ok row, None for a missing or non-ok row (no value, never a negative)."""
    if row is None or row["status"] != "ok":
        return None
    return int(row["p"] >= threshold)


def ledger_path(runs, name, model, variant):
    return Path(runs) / subset.safe_name(name) / model / "direct" / subset.safe_name(variant) / "ledger.jsonl"


def find_model(runs, name, model=None):
    base = Path(runs) / subset.safe_name(name)
    if model:
        return model
    found = sorted(d.name for d in base.iterdir() if (d / "direct").is_dir()) if base.is_dir() else []
    if len(found) != 1:
        raise ValueError(f"expected exactly one model folder under {base}, found {found}; pass --model")
    return found[0]


def read_ledgers(data, runs, model=None):
    model = find_model(runs, data.manifest["name"], model)
    ids = {r["id"]: rid for rid, rows in data.records.items() for r in rows}
    ledgers, files = {}, {}
    for variant in VARIANTS:
        path = ledger_path(runs, data.manifest["name"], model, variant)
        rows = read_ledger(path) if path.exists() else {}
        for key, row in rows.items():
            review = ids.get(key)
            if review is None or row.get("review") != review:
                raise ValueError(f"{variant}: ledger has an unknown record")
            expected = dataset.text_hash(prompt.instruction(VERSION, data.reviews[review]["criteria"][variant]))
            if row.get("instruction_sha256") != expected or row.get("prompt_version") != VERSION:
                raise ValueError(f"{variant}: ledger instruction hash does not match the dataset")
        ledgers[variant] = rows
        files[variant] = dict(path=str(path), sha256=dataset.sha256(path) if path.exists() else None)
    return model, ledgers, files


def record_table(data, member, ledgers):
    """One row per dataset record with both decisions."""
    rows = []
    for review, records in data.records.items():
        for record in records:
            m = member[record["id"]]
            a, b = ledgers["long"].get(record["id"]), ledgers["long_oprule"].get(record["id"])
            rows.append(dict(id=record["id"], review=review, m=m, a=decision(a), b=decision(b),
                             a_status=a["status"] if a else "missing", b_status=b["status"] if b else "missing",
                             a_p=a["p"] if a else None))
    return rows


def boot_rng():
    return np.random.default_rng(np.random.SeedSequence(MASTER_SEED, spawn_key=(zlib.crc32(BOOT_NAME),)))


def bootstrap_diff(per_review, reps=BOOTSTRAP):
    """Review-level percentile interval of the B - A difference in positive share among paired records.

    ``per_review`` maps a review to (paired records, A positives, B positives) among those pairs. Each
    resample draws the reviews with replacement; resamples with no pairs are dropped."""
    if not per_review:
        return None, None
    arr = np.array([per_review[r] for r in sorted(per_review)], dtype=float)
    idx = boot_rng().integers(0, len(arr), size=(reps, len(arr)))
    sums = arr[idx].sum(axis=1)
    keep = sums[:, 0] > 0
    if not keep.any():
        return None, None
    diffs = (sums[keep, 2] - sums[keep, 1]) / sums[keep, 0]
    low, high = np.percentile(diffs, [2.5, 97.5])
    return float(low), float(high)


def group_row(name, recs, reps=BOOTSTRAP):
    a_ok = [r for r in recs if r["a"] is not None]
    b_ok = [r for r in recs if r["b"] is not None]
    paired = [r for r in recs if r["a"] is not None and r["b"] is not None]
    a_pos, b_pos = sum(r["a"] for r in a_ok), sum(r["b"] for r in b_ok)
    row = dict(group=name, n=len(recs), reviews=len({r["review"] for r in recs}), a_ok=len(a_ok), a_pos=a_pos,
               b_ok=len(b_ok), b_pos=b_pos, b_neg=len(b_ok) - b_pos, a_novalue=len(recs) - len(a_ok),
               b_novalue=len(recs) - len(b_ok), paired=len(paired),
               rescued=sum(r["a"] == 0 and r["b"] == 1 for r in paired),
               lost=sum(r["a"] == 1 and r["b"] == 0 for r in paired),
               share_a=None, share_b=None, diff=None, diff_low=None, diff_high=None)
    if paired:
        pa, pb = sum(r["a"] for r in paired), sum(r["b"] for r in paired)
        row.update(share_a=pa / len(paired), share_b=pb / len(paired), diff=(pb - pa) / len(paired))
        per_review = defaultdict(lambda: [0, 0, 0])
        for r in paired:
            cell = per_review[r["review"]]
            cell[0] += 1
            cell[1] += r["a"]
            cell[2] += r["b"]
        row["diff_low"], row["diff_high"] = bootstrap_diff(per_review, reps)
    return row


def s1_groups(recs, reps=BOOTSTRAP):
    s1 = [r for r in recs if r["m"]["set"] == "S1"]
    count = [r for r in s1 if r["m"]["final"] == "count"]
    other = [r for r in s1 if r["m"]["final"] == "not"]
    groups = [group_row("count", count, reps), group_row("not", other, reps), group_row("all", s1, reps)]
    subtypes = [group_row("subtype:" + t, [r for r in count if r["m"]["subtype"] == t], reps)
                for t in sorted({r["m"]["subtype"] for r in count})]
    subtypes.append(group_row("final=not", other, reps))
    return groups, subtypes


def s2_sets(recs, reps=BOOTSTRAP):
    s2 = [r for r in recs if r["m"]["set"] == "S2"]
    return [group_row("subgroup_broad", [r for r in s2 if r["m"]["subgroup_broad"]], reps),
            group_row("subgroup_strict", [r for r in s2 if r["m"]["subgroup_strict"]], reps),
            group_row("other", [r for r in s2 if not r["m"]["subgroup_broad"]], reps),
            group_row("all", s2, reps)]


def s3_strata(recs, reps=BOOTSTRAP):
    s3 = [r for r in recs if r["m"]["set"] == "S3"]
    rows = [group_row(s, [r for r in s3 if r["m"]["stratum"] == s], reps) for s in STRATA]
    return rows + [group_row("all", s3, reps)]


def stored_decision(m, threshold=THRESHOLD):
    if m["orig_status"] != "ok":
        return None
    return int(m["orig_p"] >= threshold)


def flips(recs):
    """A against the stored original p at the threshold, for S1 and S2."""
    summary, listing = [], []
    for kind in ("S1", "S2"):
        group = [r for r in recs if r["m"]["set"] == kind]
        row = dict(set=kind, compared=0, flips=0, stored_neg_a_pos=0, stored_pos_a_neg=0,
                   stored_novalue=0, a_novalue=0)
        for r in group:
            stored = stored_decision(r["m"])
            if stored is None:
                row["stored_novalue"] += 1
            if r["a"] is None:
                row["a_novalue"] += 1
            if stored is None or r["a"] is None:
                continue
            row["compared"] += 1
            if stored != r["a"]:
                row["flips"] += 1
                row["stored_neg_a_pos" if r["a"] else "stored_pos_a_neg"] += 1
                listing.append(dict(set=kind, id=r["id"], review=r["review"], stored_p=r["m"]["orig_p"],
                                    a_p=r["a_p"], a_status=r["a_status"]))
        summary.append(row)
    return summary, listing


def bands(recs):
    """Reading-guide bands for the S1 count group: B positive, rescued against A, rescued against the stored p."""
    count = [r for r in recs if r["m"]["set"] == "S1" and r["m"]["final"] == "count"]
    b_pos = sum(r["b"] == 1 for r in count)
    rescued_a = sum(r["a"] == 0 and r["b"] == 1 for r in count)
    rescued_stored = sum(stored_decision(r["m"]) == 0 and r["b"] == 1 for r in count)
    missing_b = sum(r["b"] is None for r in count)
    missing_a = sum(r["a"] is None or r["b"] is None for r in count)
    missing_stored = sum(stored_decision(r["m"]) is None or r["b"] is None for r in count)
    rows = []
    for measure, c, missing in (("b_positive", b_pos, missing_b), ("rescued_vs_a", rescued_a, missing_a),
                                ("rescued_vs_stored", rescued_stored, missing_stored)):
        rows.append(dict(measure=measure, group="S1 count", count=c, of=len(count), missing=missing,
                         band="incomplete" if missing else band(c)))
    return rows


def status_counts(recs):
    counter = Counter()
    for r in recs:
        counter[r["m"]["set"], "long", r["a_status"]] += 1
        counter[r["m"]["set"], "long_oprule", r["b_status"]] += 1
    return [dict(set=s, variant=v, status=st, count=c) for (s, v, st), c in sorted(counter.items())]


def summarize(dataset_dir, runs, frozen, out, show_markdown=False, model=None, reps=BOOTSTRAP):
    data = dataset.load(dataset_dir)
    if sorted(data.manifest["criteria_variants"]) != sorted(VARIANTS):
        raise ValueError("dataset does not have exactly the variants long and long_oprule")
    if any(r["criteria"]["long_oprule"] != with_rule(r["criteria"]["long"]) for r in data.reviews.values()):
        raise ValueError("long_oprule is not long plus the fixed rule")
    membership_path = Path(frozen) / "membership.json"
    expected = data.manifest["source"]["membership"]["sha256"]
    if dataset.sha256(membership_path) != expected:
        raise ValueError("membership.json does not match the dataset source info")
    member = json.loads(membership_path.read_text(encoding="utf-8"))
    model, ledgers, files = read_ledgers(data, runs, model)
    recs = record_table(data, member, ledgers)
    if {r["id"] for r in recs} != set(member):
        raise ValueError("membership and dataset list different records")
    groups, subtypes = s1_groups(recs, reps)
    flip_rows, flip_records = flips(recs)
    tables = {"s1_groups.csv": (GROUP_FIELDS, groups), "s1_subtypes.csv": (GROUP_FIELDS, subtypes),
              "s2_sets.csv": (GROUP_FIELDS, s2_sets(recs, reps)), "s3_strata.csv": (GROUP_FIELDS, s3_strata(recs, reps)),
              "flips.csv": (FLIP_FIELDS, flip_rows), "flips_records.csv": (FLIP_RECORD_FIELDS, flip_records),
              "bands.csv": (BAND_FIELDS, bands(recs)), "status_counts.csv": (STATUS_FIELDS, status_counts(recs))}
    manifest = dict(command="summarize", dataset=str(dataset_dir), dataset_files=data.manifest["files"],
                    model=model, ledgers=files, membership=dict(path=str(membership_path), sha256=expected),
                    threshold=THRESHOLD, bootstrap=dict(reps=reps, seed=MASTER_SEED, spawn_name=BOOT_NAME.decode()),
                    rule_sha256=RULE_SHA256)
    finish(out, tables, manifest, show_markdown)
    return tables


def finish(out, tables, manifest, show_markdown):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, (fields, rows) in tables.items():
        cost.write_csv(out / name, fields, rows)
        outputs[name] = dataset.sha256(out / name)
    dataset.json_write(out / "manifest.json", dict(manifest, git_commit=git_revision(), outputs=outputs,
                                                   note=f"post hoc; {PLAN}; not the planned analysis"))
    if show_markdown:
        print("These tables are a post hoc experiment and are not the planned analysis.")
        cost.markdown(tables)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build")
    b.add_argument("--out", required=True, help="dataset directory")
    b.add_argument("--frozen", required=True, help="directory for s3_sample.json and membership.json")
    b.add_argument("--results", default=RESULTS, help="simulation/results directory (read only)")
    s = commands.add_parser("summarize")
    s.add_argument("--dataset", required=True)
    s.add_argument("--runs", required=True)
    s.add_argument("--frozen", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--model")
    s.add_argument("--markdown", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "build":
            print(build_summary(*build(args.out, args.frozen, args.results)))
        else:
            summarize(args.dataset, args.runs, args.frozen, args.out, args.markdown, args.model)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

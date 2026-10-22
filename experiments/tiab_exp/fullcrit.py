"""Post hoc full-criteria dataset builder and ledger summaries; no model calls.

See docs/posthoc_full_criteria_plan.md. Non-ok requests have no value, never a negative.
"""

import argparse
import json
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import dataset, opcrit, prompt
from .opcrit import allocate, read_prompts, recovered_criteria, write_membership
from .humanvotes import posthoc_astra_cost as cost
from .humanvotes.posthoc_astra import git_revision
from .run import read_ledger

PLAN = "docs/posthoc_full_criteria_plan.md"
NAME = "fullcrit-20261023"
ADAPTER = "fullcrit"
VERSION = "v1.13"
MASTER_SEED = 20260719
T2_NAME = b"posthoc-fullcrit-t2"
BOOT_NAME = b"posthoc-fullcrit-boot"
T2_PER_STRATUM = 500
STRATA = ("ta_pos", "ta_neg")
THRESHOLD = 0.3
BOOTSTRAP = 2000
VARIANTS = ("long", "long_full")
RESULTS = Path(__file__).resolve().parents[2] / "simulation/results"
GROUP_FIELDS = ("group n reviews a_ok a_pos c_ok c_pos c_neg a_novalue c_novalue paired rescued lost "
                "share_a share_c diff diff_low diff_high").split()
FLIP_FIELDS = opcrit.FLIP_FIELDS
FLIP_RECORD_FIELDS = opcrit.FLIP_RECORD_FIELDS
STATUS_FIELDS = opcrit.STATUS_FIELDS


def paths(results):
    root = Path(results)
    external = root / "external61-20261008"
    p4e = root / "posthoc-astra-20261021/p4e"
    return dict(data=external / "datasets/external61",
                scores=external / "scores/jev-external61-long.jsonl.gz",
                prompts=external / "runs/external61/jev-1.13.0/prompts.jsonl",
                p4e=p4e / "p4e_xml_criteria.jsonl", judgments=p4e / "judgments_confirmed.jsonl")


def with_full(long, text):
    objectives = [p for p in long.split("\n\n") if p.startswith("Objectives: ")]
    if len(objectives) > 1:
        raise ValueError("multiple Objectives paragraphs")
    return objectives[0] + "\n\n" + text if objectives else text


def review_values(path, reviews, field):
    found = {}
    for row in dataset.json_lines(path):
        rid = row["review"]
        if rid not in reviews or rid in found:
            raise ValueError(f"{path}: unknown or duplicate review {rid}")
        value = row[field]
        if (field == "text" and (not isinstance(value, str) or not value.strip()) or
                field == "applies" and type(value) is not bool):
            raise ValueError(f"{rid}: invalid {field}")
        found[rid] = value
    if set(found) != set(reviews):
        raise ValueError(f"{path}: missing review {field}")
    return found


def t2_rng():
    return np.random.default_rng(np.random.SeedSequence(MASTER_SEED, spawn_key=(zlib.crc32(T2_NAME),)))


def draw_t2(frame, total=T2_PER_STRATUM):
    """``frame[stratum][review]`` is a list of record ids. Reviews are visited in sorted order,
    TA-positive stratum before TA-negative within a review, ids sorted before sampling."""
    allocation = {s: allocate({r: len(ids) for r, ids in frame[s].items()}, total) for s in STRATA}
    rng = t2_rng()
    chosen = {s: {} for s in STRATA}
    for review in sorted({r for s in STRATA for r in frame[s]}):
        for stratum in STRATA:
            ids = sorted(frame[stratum].get(review, []))
            k = allocation[stratum].get(review, 0)
            picked = rng.choice(len(ids), size=k, replace=False) if k else []
            chosen[stratum][review] = sorted(ids[i] for i in picked)
    return allocation, chosen


def t2_frame(records):
    frame = {s: defaultdict(list) for s in STRATA}
    for row in records:
        if row["label"] != 0 or row["label_ta"] is None:
            continue
        frame["ta_pos" if row["label_ta"] == 1 else "ta_neg"][row["review"]].append(row["id"])
    return {s: {r: sorted(ids) for r, ids in by.items()} for s, by in frame.items()}


def frozen_t2(path, frame, source_files, total=T2_PER_STRATUM):
    """Draw once and freeze; an existing file is reused after its source hashes and ids are checked."""
    path = Path(path)
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved.get("source_files") != source_files:
            raise ValueError("frozen T2 sample was drawn from different source files")
        if saved.get("per_stratum") != total:
            raise ValueError("frozen T2 sample was drawn for a different size per stratum")
        for stratum in STRATA:
            sizes = {r: len(ids) for r, ids in frame[stratum].items()}
            allocation = saved["allocation"][stratum]
            if sum(allocation.values()) != total or allocation != allocate(sizes, total):
                raise ValueError("frozen T2 allocation differs from the current stratum sizes")
            known = {i for ids in frame[stratum].values() for i in ids}
            if not {i for ids in saved["ids"][stratum].values() for i in ids} <= known:
                raise ValueError("frozen T2 sample holds ids outside the current frame")
            flat = [i for ids in saved["ids"][stratum].values() for i in ids]
            if len(flat) != total or len(set(flat)) != total:
                raise ValueError("frozen T2 sample has a different size or duplicate ids")
            for review in set(frame[stratum]) | set(saved["ids"][stratum]):
                ids = saved["ids"][stratum].get(review, [])
                if (len(ids) != allocation.get(review, 0) or
                        not set(ids) <= set(frame[stratum].get(review, []))):
                    raise ValueError("frozen T2 ids differ from the review allocation")
        return saved
    allocation, chosen = draw_t2(frame, total)
    saved = dict(plan=PLAN, seed=dict(master_seed=MASTER_SEED, spawn_name=T2_NAME.decode(),
                                      spawn_key=[zlib.crc32(T2_NAME)]),
                 per_stratum=total, source_files=source_files,
                 stratum_sizes={s: {r: len(ids) for r, ids in sorted(frame[s].items())} for s in STRATA},
                 allocation=allocation, ids=chosen)
    path.parent.mkdir(parents=True, exist_ok=True)
    dataset.json_write(path, saved)
    return saved


def build(out, frozen, results=RESULTS, total=T2_PER_STRATUM):
    p = paths(results)
    original = dataset.load(p["data"])
    longs = recovered_criteria(read_prompts(p["prompts"]), original.reviews)
    texts = review_values(p["p4e"], original.reviews, "text")
    applies = review_values(p["judgments"], original.reviews, "applies")
    inputs = [p[k] for k in ("scores", "prompts", "p4e", "judgments")]
    inputs += [p["data"] / name for name in ("dataset.json", "reviews.jsonl", "records.jsonl.gz")]
    source = dataset.source_info(inputs, git_revision())
    hashes = {entry["path"]: entry["sha256"] for entry in source["files"]}
    by_id = {r["id"]: r for rows in original.records.values() for r in rows}
    finals = {rid for rid, row in by_id.items() if row["label"] == 1}
    scores = {}
    for row in dataset.json_lines(p["scores"]):
        if row["id"] in finals:
            if row["id"] in scores:
                raise ValueError("duplicate T1 stored score")
            scores[row["id"]] = row
    if set(scores) != finals:
        raise ValueError("T1 records missing from stored scores")
    member = {}
    for rid in sorted(finals):
        row, score = by_id[rid], scores[rid]
        if score["label"] != 1 or score["review"] != row["review"]:
            raise ValueError(f"T1 {rid}: stored label or review mismatch")
        member[rid] = dict(set="T1", review=row["review"], orig_p=score["p"],
                           orig_status=score["status"], applies=applies[row["review"]])
    frozen = Path(frozen)
    sample_path = frozen / "t2_sample.json"
    sample = frozen_t2(sample_path, t2_frame(by_id.values()), hashes, total)
    for stratum in STRATA:
        for review, ids in sample["ids"][stratum].items():
            for rid in ids:
                if rid in member:
                    raise ValueError("a record is in both sets")
                member[rid] = dict(set="T2", review=review, stratum=stratum)
    records = [by_id[rid] for rid in sorted(member)]
    groups = defaultdict(list)
    for row in records:
        groups[row["review"]].append(row)
    reviews, no_objectives, full_hashes = [], [], {}
    for rid, old in sorted(original.reviews.items()):
        long = longs[rid]
        full = with_full(long, texts[rid])
        if not any(part.startswith("Objectives: ") for part in long.split("\n\n")):
            no_objectives.append(rid)
        full_hashes[rid] = dataset.text_hash(full)
        missing = old["criteria_parts_missing"]["long"]
        reviews.append(dict(review=rid, criteria=dict(long=long, long_full=full),
                            criteria_parts_missing=dict(long=missing, long_full=list(missing)),
                            meta=old["meta"], **dataset.counts(groups[rid])))
    membership_path = frozen / "membership.json"
    write_membership(membership_path, member, out)
    source.update(plan=PLAN, threshold=THRESHOLD, prompt_version=VERSION,
                  no_objectives=no_objectives, p4e_sha256=dataset.sha256(p["p4e"]),
                  long_full_sha256=full_hashes,
                  membership=dict(path=str(membership_path), sha256=dataset.sha256(membership_path)),
                  t2_sample=dict(path=str(sample_path), sha256=dataset.sha256(sample_path)))
    data = dataset.write(out, NAME, ADAPTER, source, reviews, records, label_ta_nullable=True)
    return data, member, sample


def build_summary(data, member, sample):
    sets = Counter(m["set"] for m in member.values())
    lengths = [len(r["criteria"]["long_full"]) for r in data.reviews.values()]
    return (f"dataset {data.manifest['name']}: {data.manifest['counts']}\n"
            f"records per set: T1={sets['T1']} T2={sets['T2']}; reviews={len(data.reviews)}\n"
            f"T2 per stratum: { {s: sum(sample['allocation'][s].values()) for s in STRATA} }\n"
            f"long_full characters: median={float(np.median(lengths))} max={max(lengths)}")


def read_ledgers(data, runs, model=None):
    model = opcrit.find_model(runs, data.manifest["name"], model)
    ids = {r["id"]: rid for rid, rows in data.records.items() for r in rows}
    ledgers, files = {}, {}
    for variant in VARIANTS:
        path = opcrit.ledger_path(runs, data.manifest["name"], model, variant)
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
            a, c = ledgers["long"].get(record["id"]), ledgers["long_full"].get(record["id"])
            rows.append(dict(id=record["id"], review=review, m=m, a=opcrit.decision(a), c=opcrit.decision(c),
                             a_status=a["status"] if a else "missing", c_status=c["status"] if c else "missing",
                             a_p=a["p"] if a else None))
    return rows


def boot_rng():
    return np.random.default_rng(np.random.SeedSequence(MASTER_SEED, spawn_key=(zlib.crc32(BOOT_NAME),)))


def bootstrap_diff(per_review, reps=BOOTSTRAP):
    """Review-level percentile interval of the C - A difference in positive share among paired records.

    ``per_review`` maps a review to (paired records, A positives, C positives) among those pairs. Each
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
    c_ok = [r for r in recs if r["c"] is not None]
    paired = [r for r in recs if r["a"] is not None and r["c"] is not None]
    a_pos, c_pos = sum(r["a"] for r in a_ok), sum(r["c"] for r in c_ok)
    row = dict(group=name, n=len(recs), reviews=len({r["review"] for r in recs}), a_ok=len(a_ok), a_pos=a_pos,
               c_ok=len(c_ok), c_pos=c_pos, c_neg=len(c_ok) - c_pos, a_novalue=len(recs) - len(a_ok),
               c_novalue=len(recs) - len(c_ok), paired=len(paired),
               rescued=sum(r["a"] == 0 and r["c"] == 1 for r in paired),
               lost=sum(r["a"] == 1 and r["c"] == 0 for r in paired),
               share_a=None, share_c=None, diff=None, diff_low=None, diff_high=None)
    if paired:
        pa, pb = sum(r["a"] for r in paired), sum(r["c"] for r in paired)
        row.update(share_a=pa / len(paired), share_c=pb / len(paired), diff=(pb - pa) / len(paired))
        per_review = defaultdict(lambda: [0, 0, 0])
        for r in paired:
            cell = per_review[r["review"]]
            cell[0] += 1
            cell[1] += r["a"]
            cell[2] += r["c"]
        row["diff_low"], row["diff_high"] = bootstrap_diff(per_review, reps)
    return row


def summarize(dataset_dir, runs, frozen, out, show_markdown=False, model=None, reps=BOOTSTRAP):
    data = dataset.load(dataset_dir)
    if sorted(data.manifest["criteria_variants"]) != sorted(VARIANTS):
        raise ValueError("dataset does not have exactly the variants long and long_full")
    source = data.manifest["source"]
    if any(dataset.text_hash(r["criteria"]["long_full"]) != source["long_full_sha256"][rid]
           for rid, r in data.reviews.items()):
        raise ValueError("long_full hash differs from dataset source info")
    membership_path = Path(frozen) / "membership.json"
    expected = source["membership"]["sha256"]
    if dataset.sha256(membership_path) != expected:
        raise ValueError("membership.json does not match the dataset source info")
    member = json.loads(membership_path.read_text(encoding="utf-8"))
    ids = {r["id"] for rows in data.records.values() for r in rows}
    if ids != set(member):
        raise ValueError("membership and dataset list different records")
    model, ledgers, files = read_ledgers(data, runs, model)
    recs = record_table(data, member, ledgers)
    t1 = [r for r in recs if r["m"]["set"] == "T1"]
    negatives = [r for r in t1 if opcrit.stored_decision(r["m"]) == 0]
    groups = [group_row("all", t1, reps)]
    groups += [group_row(f"applies={str(value).lower()}",
                         [r for r in t1 if r["m"]["applies"] == value], reps) for value in (True, False)]
    # Reuse the stored-decision comparison with its two input groups renamed for this experiment.
    noise_input = [dict(r, m=dict(r["m"], set="S1")) for r in t1]
    noise_input += [dict(r, m=dict(r["m"], set="S2")) for r in negatives]
    noise, listing = opcrit.flips(noise_input)
    for row in noise + listing:
        row["set"] = "T1_all" if row["set"] == "S1" else "T1_stored_negative"
    strata = [group_row(s, [r for r in recs if r["m"]["set"] == "T2" and
                           r["m"]["stratum"] == s], reps) for s in STRATA]
    statuses = Counter((r["m"]["set"], variant, r[key]) for r in recs
                       for variant, key in (("long", "a_status"), ("long_full", "c_status")))
    tables = {"t1_groups.csv": (GROUP_FIELDS, groups),
              "t1_stored_negative.csv": (GROUP_FIELDS, [group_row("stored_negative", negatives, reps)]),
              "flips.csv": (FLIP_FIELDS, noise), "flips_records.csv": (FLIP_RECORD_FIELDS, listing),
              "t2_strata.csv": (GROUP_FIELDS, strata),
              "status_counts.csv": (STATUS_FIELDS, [dict(set=s, variant=v, status=st, count=n)
                                                    for (s, v, st), n in sorted(statuses.items())])}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, (fields, rows) in tables.items():
        cost.write_csv(out / name, fields, rows)
    dataset.json_write(out / "manifest.json", dict(
        command="summarize", plan=PLAN, git_commit=git_revision(), dataset=str(dataset_dir),
        dataset_files=data.manifest["files"], source=source, model=model, ledgers=files,
        membership=dict(path=str(membership_path), sha256=expected), threshold=THRESHOLD,
        bootstrap=dict(reps=reps, seed=MASTER_SEED, spawn_name=BOOT_NAME.decode()),
        outputs={name: dataset.sha256(out / name) for name in tables},
        note=f"post hoc; {PLAN}; not the planned analysis"))
    if show_markdown:
        print("These tables are a post hoc experiment and are not the planned analysis.")
        cost.markdown(tables)
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build")
    b.add_argument("--out", required=True, help="dataset directory")
    b.add_argument("--frozen", required=True, help="directory for t2_sample.json and membership.json")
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

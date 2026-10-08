"""Standard datasets, deterministic serialization and integrity checks."""

import gzip
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def text_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def json_write(path, value):
    Path(path).write_text(encode(value) + "\n", encoding="utf-8")


def json_lines(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            try:
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError("expected object")
                yield value
            except (ValueError, TypeError) as exc:
                raise ValueError(f"{Path(path).name} line {number}: invalid object") from exc


def gzip_lines(rows):
    raw = "".join(encode(row) + "\n" for row in rows).encode("utf-8")
    return gzip.compress(raw, mtime=0)


def source_info(paths, revision=None):
    result = {"files": [{"path": str(Path(p)), "sha256": sha256(p)} for p in paths]}
    if revision is not None:
        result["git_revision"] = revision
    return result


def record(review, key, title, abstract, label_ta, label):
    return dict(id=f"{review}:{key}", review=review, title=title, abstract=abstract,
                has_title=bool(title.strip()), has_abstract=bool(abstract.strip()),
                label_ta=label_ta, label=label)


def counts(records):
    return dict(n_records=len(records), r_ta=sum(r["label_ta"] == 1 for r in records),
                r_final=sum(r["label"] for r in records))


@dataclass
class Dataset:
    path: Path
    manifest: dict
    reviews: dict
    records: dict


def validate(manifest, reviews, records):
    nullable = manifest.get("label_ta_nullable", False)
    if type(nullable) is not bool:
        raise ValueError("dataset.json line 1: invalid label_ta_nullable")
    ids, groups = set(), {r["review"]: [] for r in reviews}
    order = [r["review"] for r in reviews]
    if order != sorted(set(order)):
        raise ValueError("reviews.jsonl line 1: reviews must be unique and sorted")
    variants = manifest["criteria_variants"]
    previous = -1
    positions = {rid: i for i, rid in enumerate(order)}
    for number, row in enumerate(records, 1):
        rid = row.get("review")
        try:
            assert rid in groups
            assert isinstance(row["id"], str) and row["id"].startswith(rid + ":")
            assert row["id"] not in ids
            assert positions[rid] >= previous
            for field in ("title", "abstract"):
                assert isinstance(row[field], str)
                assert type(row["has_" + field]) is bool
                assert row["has_" + field] == bool(row[field].strip())
            assert type(row["label"]) is int and row["label"] in (0, 1)
            assert (nullable and row["label_ta"] is None or
                    type(row["label_ta"]) is int and row["label_ta"] in (0, 1))
            if not nullable:
                assert row["label"] <= row["label_ta"]
        except (AssertionError, KeyError, TypeError) as exc:
            raise ValueError(f"review {rid}, records.jsonl.gz line {number}: invalid record") from exc
        ids.add(row["id"])
        previous = positions[rid]
        groups[rid].append(row)
    for number, review in enumerate(reviews, 1):
        rid = review["review"]
        try:
            assert isinstance(rid, str) and rid
            assert isinstance(review["meta"], dict)
            assert set(review["criteria"]) == set(variants)
            assert set(review["criteria_parts_missing"]) == set(variants)
            for variant in variants:
                assert isinstance(review["criteria"][variant], str)
                assert isinstance(review["criteria_parts_missing"][variant], list)
                assert all(isinstance(x, str) for x in review["criteria_parts_missing"][variant])
            assert all(type(review[k]) is int and review[k] == v
                       for k, v in counts(groups[rid]).items())
        except (AssertionError, KeyError, TypeError) as exc:
            raise ValueError(f"review {rid}, reviews.jsonl line {number}: invalid review/counts") from exc
    totals = dict(reviews=len(reviews), records=len(records),
                  r_ta=sum(r["label_ta"] == 1 for r in records),
                  r_final=sum(r["label"] for r in records),
                  no_abstract=sum(not r["has_abstract"] for r in records),
                  no_title=sum(not r["has_title"] for r in records))
    if manifest["counts"] != totals or any(type(v) is not int for v in manifest["counts"].values()):
        raise ValueError("dataset.json line 1: counts mismatch")
    return groups


def write(path, name, adapter, source, reviews, records, *, label_ta_nullable=False):
    if type(label_ta_nullable) is not bool:
        raise ValueError("label_ta_nullable must be boolean")
    path = Path(path)
    reviews = sorted(reviews, key=lambda r: r["review"])
    groups = {r["review"]: [] for r in reviews}
    for row in records:
        groups[row["review"]].append(row)
    records = [row for review in reviews for row in groups[review["review"]]]
    blobs = {"reviews.jsonl": "".join(encode(r) + "\n" for r in reviews).encode("utf-8"),
             "records.jsonl.gz": gzip_lines(records)}
    manifest = dict(name=name, format_version=1, adapter=adapter, created_at=utc_now(),
                    source=source, criteria_variants=sorted(reviews[0]["criteria"]) if reviews else [],
                    files={k: hashlib.sha256(v).hexdigest() for k, v in blobs.items()},
                    counts=dict(reviews=len(reviews), records=len(records),
                                r_ta=sum(r["label_ta"] == 1 for r in records),
                                r_final=sum(r["label"] for r in records),
                                no_abstract=sum(not r["has_abstract"] for r in records),
                                no_title=sum(not r["has_title"] for r in records)))
    if label_ta_nullable:
        manifest["label_ta_nullable"] = True
    validate(manifest, reviews, records)
    if path.exists() and any(path.iterdir()):
        old = load(path)
        if (old.manifest.get("label_ta_nullable", False) != label_ta_nullable or
                old.manifest["files"] != manifest["files"]) or any(
                old.manifest[k] != manifest[k] for k in ("name", "adapter", "source")):
            raise ValueError("non-empty output differs from converted dataset")
        return old
    path.mkdir(parents=True, exist_ok=True)
    for filename, blob in blobs.items():
        (path / filename).write_bytes(blob)
    json_write(path / "dataset.json", manifest)
    return load(path)


def load(path):
    path = Path(path)
    try:
        manifest = json.loads((path / "dataset.json").read_text(encoding="utf-8"))
        assert manifest["format_version"] == 1
        assert all(isinstance(manifest[k], str) for k in ("name", "adapter", "created_at"))
        assert isinstance(manifest["source"], dict)
        assert isinstance(manifest["criteria_variants"], list)
        assert len(set(manifest["criteria_variants"])) == len(manifest["criteria_variants"])
        assert set(manifest["files"]) == {"reviews.jsonl", "records.jsonl.gz"}
        for filename, digest in manifest["files"].items():
            if sha256(path / filename) != digest:
                raise ValueError(f"{filename} line 1: hash mismatch")
        reviews = list(json_lines(path / "reviews.jsonl"))
        records = list(json_lines(path / "records.jsonl.gz"))
        groups = validate(manifest, reviews, records)
        return Dataset(path, manifest, {r["review"]: r for r in reviews}, groups)
    except (KeyError, TypeError, AssertionError, OSError, EOFError, UnicodeError) as exc:
        raise ValueError("dataset.json line 1: invalid dataset") from exc

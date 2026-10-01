"""Draw once and freeze a review subset."""

import argparse
import json
import zlib
from pathlib import Path

import numpy as np

from . import dataset


def safe_name(name):
    if not name or name in (".", "..") or any(c in name for c in '/\\:'):
        raise ValueError("expected a single path component")
    return name


def freeze(data, name, k, min_r_final, master_seed, rng):
    safe_name(name)
    eligible = sorted(rid for rid, r in data.reviews.items() if r["r_final"] >= min_r_final)
    if not 0 <= k <= len(eligible):
        raise ValueError("k outside eligible review count")
    path = data.path / "subsets" / (name + ".json")
    identity = dict(name=name, k=k, min_r_final=min_r_final, master_seed=master_seed,
                    eligible=len(eligible), dataset_files=data.manifest["files"])
    if path.exists():
        result = json.loads(path.read_text(encoding="utf-8"))
        if any(result.get(key) != value for key, value in identity.items()):
            raise ValueError("existing frozen subset differs")
        if len(result["reviews"]) != k or result["reviews"] != sorted(set(result["reviews"])) or not set(result["reviews"]) <= set(eligible):
            raise ValueError("invalid frozen selection")
        print("Existing identical subset left unchanged")
    else:
        chosen = sorted(eligible[int(i)] for i in rng.choice(len(eligible), size=k, replace=False))
        result = dict(**identity, reviews=chosen, created_at=dataset.utc_now())
        path.parent.mkdir(parents=True, exist_ok=True)
        dataset.json_write(path, result)
    rows = [data.reviews[r] for r in result["reviews"]]
    print(f"r_final <20: {sum(r['r_final'] < 20 for r in rows)}; >=20: {sum(r['r_final'] >= 20 for r in rows)}")
    print({key: sum(r[key] for r in rows) for key in ("n_records", "r_ta", "r_final")})
    return result


def resolve(data, selection):
    if selection == "all":
        return [rid for rid, row in data.reviews.items() if row["n_records"] >= 1]
    if selection.startswith("file:"):
        ids = Path(selection[5:]).read_text(encoding="utf-8").splitlines()
        ids = [rid.strip() for rid in ids if rid.strip()]
    else:
        frozen = json.loads((data.path / "subsets" / (safe_name(selection) + ".json")).read_text(encoding="utf-8"))
        if frozen["dataset_files"] != data.manifest["files"]:
            raise ValueError("subset dataset hashes differ")
        ids = frozen["reviews"]
    if len(ids) != len(set(ids)) or not set(ids) <= data.reviews.keys():
        raise ValueError("subset has duplicate or unknown reviews")
    return sorted(ids)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--k", type=int, required=True)
    parser.add_argument("--min-r-final", type=int, default=1)
    parser.add_argument("--master-seed", type=int, default=20260719)
    args = parser.parse_args()
    rng = np.random.default_rng(np.random.SeedSequence(args.master_seed, spawn_key=(
        zlib.crc32(b"review_subset"), zlib.crc32(args.name.encode("utf-8")))))
    freeze(dataset.load(args.dataset), args.name, args.k, args.min_r_final, args.master_seed, rng)


if __name__ == "__main__":
    main()

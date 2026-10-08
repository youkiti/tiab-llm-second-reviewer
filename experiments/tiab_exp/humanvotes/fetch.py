"""Fetch pinned public source files with resumable integrity checks."""

import argparse
import json
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

from ..dataset import sha256

# The Mendeley Data download link answers 403 to requests but redirects curl to this public bucket.
ALLOWED_HOSTS = {"raw.githubusercontent.com",
                 "prod-dcd-datasets-public-files-eu-west-1.s3.eu-west-1.amazonaws.com"}


def sources():
    return json.loads(Path(__file__).with_name("sources.json").read_text(encoding="utf-8"))["sources"]


def fetch_source(source, out_dir, session, *, sleep, max_attempts=4):
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")
    for item in source["files"]:
        url = urlsplit(item["url"])
        if url.scheme != "https" or url.hostname not in ALLOWED_HOSTS:
            raise ValueError("source URL must use HTTPS and an allowed host")
    results = []
    for item in source["files"]:
        path = Path(out_dir) / source["id"] / item["path"]
        if path.is_file() and sha256(path) == item["sha256"]:
            results.append(dict(path=item["path"], status="present", reason=None, attempts=0))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        status, reason = "failed", None
        for attempt in range(1, max_attempts + 1):
            try:
                with session.get(item["url"], timeout=(15, 120), stream=True,
                                 allow_redirects=True) as response:
                    if response.status_code != 200:
                        reason = f"http_{response.status_code}"
                    else:
                        with part.open("wb") as handle:
                            for chunk in response.iter_content(chunk_size=1024 * 1024):
                                handle.write(chunk)
                        if sha256(part) != item["sha256"]:
                            reason = "hash_mismatch"
                        elif part.stat().st_size != item["bytes"]:
                            reason = "size_mismatch"
                        else:
                            part.replace(path)
                            status, reason = "downloaded", None
            except (requests.RequestException, OSError) as exc:
                reason = type(exc).__name__
            finally:
                part.unlink(missing_ok=True)
            if status == "downloaded":
                break
            if attempt < max_attempts:
                sleep(2 ** (attempt - 1))
        results.append(dict(path=item["path"], status=status, reason=reason, attempts=attempt))
    return results


def main():
    entries = sources()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=["all"] + [s["id"] for s in entries], required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    failed = False
    with requests.Session() as session:
        for source in entries:
            if args.source not in ("all", source["id"]):
                continue
            results = fetch_source(source, args.out, session, sleep=time.sleep)
            counts = {status: sum(r["status"] == status for r in results)
                      for status in ("present", "downloaded", "failed")}
            for row in results:
                print(f"{source['id']} {row['path']}: {row['status']}"
                      f" reason={row['reason']} attempts={row['attempts']}")
            print(f"{source['id']}: {len(results)} files, {counts['present']} present, "
                  f"{counts['downloaded']} downloaded, {counts['failed']} failed")
            failed |= bool(counts["failed"])
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()

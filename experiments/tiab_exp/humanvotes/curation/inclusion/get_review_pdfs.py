"""Download the review PDFs (Vembye repository at a pinned revision, plus one BMC article) and write a manifest."""
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

tree_path, out = Path(sys.argv[1]), Path(sys.argv[2])
REV = "321aad01b6c2ebe3fcdeb7e069a008c39060869f"
RAW = f"https://raw.githubusercontent.com/MikkelVembye/screen_benchmarks/{REV}/"
FOLDERS = {
    "Adult child ratio": "campbell_adult_child_ratio", "Asylum": "campbell_asylum",
    "class size": "campbell_class_size", "Class size special edu": "campbell_class_size_special_edu",
    "deployment": "campbell_deployment", "development training": "campbell_development_training",
    "Foster adoptive": "campbell_foster_adoptive", "inclusion": "campbell_inclusion",
    "Outreach": "campbell_outreach", "Service learning": "campbell_service_learning",
    "Voluntary": "campbell_voluntary", "school reviews": "campbell_school_reviews",
}
BMC = dict(review_id="niph_who_qes_chronic_pain", name="Ames_2024_BMC_Geriatrics_s12877-023-04608-4.pdf",
           url="https://bmcgeriatr.biomedcentral.com/counter/pdf/10.1186/s12877-023-04608-4.pdf",
           source="BMC Geriatrics, doi:10.1186/s12877-023-04608-4")


def get(url):
    last = None
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research data retrieval)"})
            with urllib.request.urlopen(request, timeout=120) as response:
                if response.status == 200:
                    return response.read(), None
                last = f"http_{response.status}"
        except urllib.error.HTTPError as exc:
            last = f"http_{exc.code}"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = type(exc).__name__
        time.sleep(2 ** attempt)
    return None, last


def blob_sha(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


jobs = []
for item in json.loads(tree_path.read_text(encoding="utf-8"))["tree"]:
    path = item["path"]
    folder = path.rsplit("/", 1)[0] if "/" in path else ""
    if item["type"] == "blob" and path.lower().endswith(".pdf") and folder in FOLDERS:
        jobs.append(dict(review_id=FOLDERS[folder], name=path.rsplit("/", 1)[1], url=RAW + quote(path),
                         source=f"MikkelVembye/screen_benchmarks@{REV}:{path}", git_blob=item["sha"], bytes=item["size"]))
jobs.append(BMC)
manifest, failed = [], 0
for job in jobs:
    target = out / job["review_id"] / job["name"]
    data = target.read_bytes() if target.is_file() else None
    status = "present"
    if data is None:
        data, reason = get(job["url"])
        status = "downloaded"
        if data is None:
            failed += 1
            print(f"FAILED {job['review_id']} | {job['name'][:60]} | {reason}")
            continue
    problems = []
    if not data.startswith(b"%PDF"):
        problems.append("not_a_pdf")
    if "git_blob" in job and blob_sha(data) != job["git_blob"]:
        problems.append("git_blob_mismatch")
    if "bytes" in job and len(data) != job["bytes"]:
        problems.append("size_mismatch")
    if problems:
        failed += 1
        print(f"REJECTED {job['review_id']} | {job['name'][:60]} | {problems}")
        continue
    if status == "downloaded":
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        part.write_bytes(data)
        part.replace(target)
    manifest.append(dict(review_id=job["review_id"], file=job["name"], source=job["source"],
                         sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                         verified="git blob sha" if "git_blob" in job else "PDF header only"))
    print(f"{status} {job['review_id']} | {len(data) / 1048576:.1f}MB | {job['name'][:70]}")
out.mkdir(parents=True, exist_ok=True)
(out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"{len(jobs)} files: {len(manifest)} ok, {failed} failed")
sys.exit(1 if failed else 0)

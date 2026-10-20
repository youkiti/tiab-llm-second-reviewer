"""Per-review gap between Jev's literal reading of the criteria and the review team's line (post hoc).

Definitions fixed before looking at the numbers in docs/manuscript_outline.md section 7 (commit 874338a):
- broader: among final inclusions (label == 1), the share Jev called negative.
- narrower: among records Jev called positive, the share the humans excluded at title/abstract
  (label_ta == 0); records with label_ta null are left out of this denominator.
Jev is positive when status != "ok" or p >= threshold (as in tiab_exp.humanvotes.combine).
Jev's own errors are mixed in, so both shares are upper-bound guides to the team's interpretation.

Usage:
  python scripts/plot_literal_gap.py --set external61=<jev scores> --set vembye=<jev scores> --out <dir>
"""
import argparse, csv, gzip, hashlib, json, math, statistics, subprocess
from collections import defaultdict
from pathlib import Path

LABELS = {"external61": "61 external-validation reviews", "vembye": "10 reviews with real dual votes (Vembye)"}
COLORS = {"external61": "#2a5d9f", "vembye": "#c8553d"}
MARKERS = {"external61": "o", "vembye": "s"}
INK, MUTED = "#222222", "#6b6b6b"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def per_review(path, threshold):
    acc = defaultdict(lambda: dict(n=0, final=0, final_jev_neg=0, jev_pos_ta_known=0, jev_pos_ta_excl=0))
    seen = set()
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["id"] in seen:
                raise SystemExit(f"duplicate id {r['id']}")
            seen.add(r["id"])
            if not r["id"].startswith(r["review"] + ":"):
                raise SystemExit(f"id does not start with its review: {r['id']}")
            if r["status"] == "ok" and not (type(r["p"]) in (int, float) and math.isfinite(r["p"]) and 0 <= r["p"] <= 1):
                raise SystemExit(f"bad p for {r['id']}")
            if r["status"] != "ok" and r["p"] is not None:
                raise SystemExit(f"non-ok score with p for {r['id']}")
            if r["label"] not in (0, 1) or r["label_ta"] not in (0, 1, None):
                raise SystemExit(f"bad label for {r['id']}")
            pos = r["status"] != "ok" or r["p"] >= threshold
            a = acc[r["review"]]
            a["n"] += 1
            if r["label"] == 1:
                a["final"] += 1
                a["final_jev_neg"] += not pos
            if pos and r["label_ta"] is not None:
                a["jev_pos_ta_known"] += 1
                a["jev_pos_ta_excl"] += r["label_ta"] == 0
    rows, dropped = [], []
    for review, a in sorted(acc.items()):
        if a["final"] == 0 or a["jev_pos_ta_known"] == 0:
            dropped.append(dict(review=review, reason="no final inclusions" if a["final"] == 0 else "no Jev positives with known label_ta"))
            continue
        rows.append(dict(review=review, **a, broader=a["final_jev_neg"] / a["final"],
                         narrower=a["jev_pos_ta_excl"] / a["jev_pos_ta_known"]))
    return rows, len(acc), dropped


def summary(rows, key):
    v = [r[key] for r in rows]
    q = statistics.quantiles(v, n=4, method="exclusive") if len(v) >= 2 else [None, None, None]
    return dict(median=statistics.median(v), min=min(v), max=max(v), q1=q[0], q3=q[2],
                quartile_method="statistics.quantiles exclusive")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", action="append", required=True, help="name=path to Jev score file")
    ap.add_argument("--threshold", type=float, default=0.3)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    specs = [spec.split("=", 1) for spec in a.set]
    unknown = [name for name, _ in specs if name not in LABELS]
    if unknown:
        raise SystemExit(f"unknown set names: {unknown}")
    here = Path(__file__).resolve()
    git = lambda *args: subprocess.run(["git", *args], capture_output=True, text=True, cwd=here.parent).stdout.strip()
    data, manifest = {}, dict(threshold=a.threshold, script_sha256=sha256(here), commit=git("rev-parse", "--short", "HEAD"),
                              worktree_dirty=bool(git("status", "--porcelain", "--", str(here))), inputs={}, sets={})
    for name, path in specs:
        rows, n_reviews, dropped = per_review(path, a.threshold)
        data[name] = rows
        manifest["inputs"][name] = dict(path=path, sha256=sha256(path))
        manifest["sets"][name] = dict(reviews_in_file=n_reviews, reviews_plotted=len(rows), dropped=dropped,
                                      broader=summary(rows, "broader"), narrower=summary(rows, "narrower"))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    with open(out / "reviews.csv", "w", newline="", encoding="utf-8") as fh:
        fields = ["set", "review", "n", "final", "final_jev_neg", "broader", "jev_pos_ta_known", "jev_pos_ta_excl", "narrower"]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for name, rows in data.items():
            for r in rows:
                w.writerow({k: (name if k == "set" else r[k]) for k in fields})

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    for name, rows in data.items():
        ax.scatter([r["broader"] for r in rows], [r["narrower"] for r in rows], s=34, marker=MARKERS[name],
                   facecolors=COLORS[name], edgecolors="white", linewidths=1.2, alpha=0.85,
                   label=f"{LABELS[name]} (n={len(rows)})", zorder=3)
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.set_xlabel("Team broader than the criteria text:\nshare of final inclusions that Jev called negative", color=INK)
    ax.set_ylabel("Team narrower than the criteria text:\nshare of Jev positives excluded at title/abstract", color=INK)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#999999")
    ax.tick_params(colors=MUTED)
    ax.grid(color="#e6e6e6", linewidth=0.6, zorder=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=1, frameon=False, fontsize=8)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(out / f"literal_gap.{ext}", dpi=300)
    print(json.dumps(manifest["sets"], indent=1))


if __name__ == "__main__":
    main()

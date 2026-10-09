"""Human/model overlap added after docs/experiment_plan_humanvotes.md.

These tables were added after seeing results and are not the planned analysis.
The assumed human error levels of PROTOCOL.md 14.2 are shown only for contrast
and are not re-chosen from these results. Only exactly two decided votes count.
Non-ok model outputs are positive. All tables derive from the complete cells;
all validation, computation and consistency assertions precede output creation.
"""

import argparse
from collections import Counter
from contextlib import redirect_stdout
import csv
from io import StringIO
import json
import math
from pathlib import Path

from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.stats import multivariate_normal, norm

from ..dataset import json_write, sha256
from . import audit_overlay, combine


STRATA = ("final_pos", "ta_only_pos", "ta_neg", "ta_null")
CELL_FIELDS = "review_id group model stratum human_includes ai n".split()
MISS_FIELDS = ("review_id group model r_final neither_missed humans_missed_ai_caught "
               "ai_missed_human_caught both_missed votes vote_caught_ai_caught "
               "vote_missed_ai_caught vote_caught_ai_missed vote_missed_ai_missed").split()
DISAGREE_FIELDS = ("review_id group model stratum n_records human_human_disagree "
                   "n_votes human_ai_disagree_votes").split()
ASSUMPTION_FIELDS = ("review_id group model stratum n_records none_include one_include both_include "
                     "n_votes include_votes votes_ai_pos include_votes_ai_pos votes_ai_neg "
                     "include_votes_ai_neg tetrachoric_human_ai tetrachoric_human_human").split()
FIELDS = {"cells.csv": CELL_FIELDS, "misses.csv": MISS_FIELDS,
          "disagreement.csv": DISAGREE_FIELDS, "assumption.csv": ASSUMPTION_FIELDS}


def tetrachoric(n11, n10, n01, n00):
    """Invert the BVN CDF; integrate its rho derivative without random sampling."""
    if min(n11, n10, n01, n00) <= 0:
        return None
    n = n11 + n10 + n01 + n00
    p_row, p_col = (n11 + n10) / n, (n11 + n01) / n
    x, y = norm.ppf([p_row, p_col])

    def residual(rho):
        # Plackett's identity: d Phi_2(x, y; rho) / d rho = phi_2(x, y; rho).
        integral = quad(lambda r: multivariate_normal.pdf([x, y], mean=[0, 0],
                        cov=[[1, r], [r, 1]]), 0, rho, epsabs=1e-11, epsrel=1e-11)[0]
        return p_row * p_col + integral - n11 / n

    if residual(-.999) * residual(.999) >= 0:
        return None
    return float(brentq(residual, -.999, .999))


def stratum(label):
    if label["label_final"] == 1:
        return "final_pos"
    return "ta_null" if label["label_ta"] is None else "ta_only_pos" if label["label_ta"] else "ta_neg"


def derive(cells, targets, metadata, models):
    """Derive review and pooled tables solely from cell counts."""
    counts = Counter()
    for row in cells:
        key = row["model"], row["stratum"], row["human_includes"], row["ai"]
        counts[row["review_id"], *key] += row["n"]
        counts["ALL", *key] += row["n"]
    misses, disagreement, assumption = [], [], []
    for review in [*targets, "ALL"]:
        for model in models:
            base = dict(review_id=review, group=metadata[review].get("group") if review != "ALL" else "", model=model)
            for s in (*STRATA, "all"):
                c = {(i, a): sum(counts[review, model, t, i, a] for t in (STRATA if s == "all" else [s]))
                     for i in range(3) for a in range(2)}
                n = sum(c.values())
                includes = [sum(c[i, a] for a in range(2)) for i in range(3)]
                pos, neg = [2 * sum(c[i, a] for i in range(3)) for a in (1, 0)]
                ipos, ineg = [sum(i * c[i, a] for i in range(3)) for a in (1, 0)]
                disagreement.append(dict(**base, stratum=s, n_records=n, human_human_disagree=includes[1],
                                         n_votes=2 * n, human_ai_disagree_votes=pos - ipos + ineg))
                if s == "all":
                    continue
                assumption.append(dict(**base, stratum=s, n_records=n, none_include=includes[0],
                    one_include=includes[1], both_include=includes[2], n_votes=2 * n,
                    include_votes=ipos + ineg, votes_ai_pos=pos, include_votes_ai_pos=ipos,
                    votes_ai_neg=neg, include_votes_ai_neg=ineg,
                    tetrachoric_human_ai=tetrachoric(ipos, pos - ipos, ineg, neg - ineg),
                    tetrachoric_human_human=tetrachoric(includes[2], includes[1] / 2, includes[1] / 2, includes[0])))
                if s == "final_pos":
                    misses.append(dict(**base, r_final=n, neither_missed=c[1, 1] + c[2, 1],
                        humans_missed_ai_caught=c[0, 1], ai_missed_human_caught=c[1, 0] + c[2, 0],
                        both_missed=c[0, 0], votes=2 * n, vote_caught_ai_caught=ipos,
                        vote_missed_ai_caught=pos - ipos, vote_caught_ai_missed=ineg,
                        vote_missed_ai_missed=neg - ineg))
    return {"cells.csv": cells, "misses.csv": misses, "disagreement.csv": disagreement, "assumption.csv": assumption}


def tabulate(targets, metadata, labels, decided, scores):
    models = list(scores) + (["any"] if len(scores) > 1 else [])
    counts = Counter()
    for record, label in labels.items():
        if decided[record]["k"] != 2:
            continue
        review, rid = record
        decisions = {m: rows[f"{review}:{rid}"]["decision"] for m, rows in scores.items()}
        if len(scores) > 1:
            decisions["any"] = int(any(decisions.values()))
        for model, a in decisions.items():
            counts[review, model, stratum(label), decided[record]["i"], a] += 1
    cells = [dict(review_id=r, group=metadata[r].get("group"), model=m, stratum=s,
                  human_includes=i, ai=a, n=counts[r, m, s, i, a])
             for r in targets for m in models for s in STRATA for i in range(3) for a in range(2)]
    tables = derive(cells, targets, metadata, models)
    reference = {(r["review_id"], r["rule"]): r for r in
                 combine.tabulate(targets, metadata, labels, decided, scores)[0] if r["set"] == "two_votes"}
    for row in tables["misses.csv"]:
        review, model = row["review_id"], row["model"]
        if review == "ALL":
            continue
        cc = [c for c in cells if (c["review_id"], c["model"]) == (review, model)]
        h, a, single = [reference[review, rule] for rule in ("human_or", model, "single_or_" + model)]
        caught = row["neither_missed"] + row["humans_missed_ai_caught"]
        assert h["tp_final"] == row["neither_missed"] + row["ai_missed_human_caught"]
        assert h["selected"] == sum(c["n"] for c in cc if c["human_includes"] >= 1)
        assert h["n"] == sum(c["n"] for c in cc)
        assert single["tp_final"] == 2 * caught + row["vote_caught_ai_missed"]
        assert a["tp_final"] == caught
        assert a["selected"] == sum(c["n"] for c in cc if c["ai"] == 1)
    return tables


def markdown(tables):
    def table(title, fields, rows):
        print(f"\n### {title}\n")
        for row in [fields, ["---"] * len(fields), *rows]:
            print("| " + " | ".join("-" if v is None else str(v).replace("|", "\\|").replace("\n", " ") for v in row) + " |")

    def rate(y, n):
        return y / n if n else None

    table("Misses", MISS_FIELDS, [[r[f] for f in MISS_FIELDS] for r in tables["misses.csv"]])
    table("Disagreement", DISAGREE_FIELDS, [[r[f] for f in DISAGREE_FIELDS]
          for r in tables["disagreement.csv"] if r["stratum"] in ("all", "final_pos")])
    rows = tables["assumption.csv"]
    table("Assumption contrast", ["model", "stratum", "human include rate", "AI positive", "AI negative",
          "tetrachoric human-AI", "tetrachoric human-human"],
          [[r["model"], r["stratum"], rate(r["include_votes"], r["n_votes"]),
            rate(r["include_votes_ai_pos"], r["votes_ai_pos"]), rate(r["include_votes_ai_neg"], r["votes_ai_neg"]),
            r["tetrachoric_human_ai"], r["tetrachoric_human_human"]] for r in rows if r["review_id"] == "ALL"])
    print("Assumed values for contrast (PROTOCOL.md 14.2): include probability 0.87 for final_pos, "
          "0.87 for ta_only_pos, 0.20 for ta_neg; latent correlation human–LLM 0 or 0.5, "
          "human–human 0 or 0.25. These values are not re-chosen from these results.")
    stats = []
    for s in STRATA:
        values = sorted(r["include_votes"] / r["n_votes"] for r in rows
                        if r["review_id"] != "ALL" and r["model"] == rows[0]["model"]
                        and r["stratum"] == s and r["n_votes"] > 0)
        def percentile(p):
            if not values:
                return None
            index = (len(values) - 1) * p
            low, high = math.floor(index), math.ceil(index)
            return values[low] + (values[high] - values[low]) * (index - low)
        stats.append([s, len(values), percentile(.5), percentile(.25), percentile(.75)])
    table("Human include rate across reviews", ["stratum", "reviews", "median", "25%", "75%"], stats)


def analyze(bench, scores, out, show_markdown=False, threshold=0.3, corrections=None):
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be finite and in [0, 1]")
    benchmark, files, provenance, targets, metadata, labels, decided, models, votes = combine.read_inputs(bench, scores, threshold)
    correction_info = None
    if corrections is not None:
        data = json.loads(Path(corrections).read_text(encoding="utf-8"))
        for entry in data.get("links", []) + data.get("set_aside_as_pass", []):
            if entry["review_id"] not in targets:
                raise ValueError(f"corrections entry for non-target review: {entry}")
        audit_overlay.validate_corrections(data, labels, votes)
        correction_info = dict(path=str(corrections), sha256=sha256(corrections))
    baseline = tabulate(targets, metadata, labels, decided, models)
    versions = {}
    tables = baseline
    if corrections is not None:
        tables = {name: [] for name in FIELDS}
        for version in audit_overlay.VERSIONS:
            ll, vv = audit_overlay.transform(labels, votes, data, version)
            current = tabulate(targets, metadata, ll, audit_overlay.vote_counts(vv), models)
            if version == "plan":
                assert current == baseline, "plan overlap rows differ from uncorrected rows"
            versions[version] = current
            for name, rows in current.items():
                tables[name].extend(dict(version=version, **r) for r in rows)
    counts = {s: sum(r["n"] for r in baseline["cells.csv"] if r["model"] == next(iter(models))
                    and r["stratum"] == s) for s in STRATA}
    summary = dict(bench=str(bench), benchmark_files=benchmark["files"], verified_files=files,
                   benchmark_created=benchmark["created"], scores=provenance, threshold=threshold,
                   reviews=targets, counts=dict(records=len(labels), two_votes=counts), outputs={},
                   note="added after docs/experiment_plan_humanvotes.md; not the planned analysis")
    if correction_info is not None:
        summary.update(corrections=correction_info, versions=list(audit_overlay.VERSIONS))
    rendered = StringIO()
    if show_markdown:
        with redirect_stdout(rendered):
            print("These tables were added after the plan and are not the planned analysis.")
            for version, current in versions.items():
                print(f"\n## {version}")
                markdown(current)
            if not versions:
                markdown(baseline)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (out / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=(["version"] if corrections is not None else []) + FIELDS[name],
                                    lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        summary["outputs"][name] = sha256(out / name)
    json_write(out / "summary.json", summary)
    if show_markdown:
        print(rendered.getvalue(), end="")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--scores", action="append", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--corrections")
    parser.add_argument("--threshold", type=float, default=0.3)
    args = parser.parse_args()
    try:
        analyze(args.bench, args.scores, args.out, args.markdown, args.threshold, args.corrections)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

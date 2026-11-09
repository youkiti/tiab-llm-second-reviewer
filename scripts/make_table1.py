"""Make descriptive manuscript Table 1 (post hoc).

This table was added after the evaluation results were seen and is
post hoc. Inputs under --root: external61-20261008/datasets/external61/reviews.jsonl,
external61-20261008/review_types.csv,
searchbench-20261001/datasets/searchbench-191-v2/reviews.jsonl,
searchbench-20261001/stage5-ex014513/reviews189.txt, and
humanvotes-ai-20261008/datasets/humanvotes-vembye10/reviews.jsonl.
Additional inputs relative to the repository root: docs/review_types_development.csv
(review, type) and docs/humanvotes_review_facts.csv (review, type,
last_database_search, final_inclusions). Ignores criteria.
The development column excludes the three development reviews without final inclusions, as in all analyses.
Writes table1.csv, table1.md and manifest.json under --out;
--docs-copy optionally receives table1.md. Quartiles use the exclusive method.
"""

import argparse
import csv
import hashlib
import json
import shutil
import statistics
import subprocess
from datetime import date
from pathlib import Path

HEADERS = ("Characteristic", "Development (186 reviews)", "Test (61 reviews)", "Real-decision test (10 reviews)")
TYPE_NAMES = ("intervention", "diagnostic", "qualitative")
EXCLUDED_DEVELOPMENT = {"CD009593", "CD009820", "CD014841"}


def read_csv(path, required=None):
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if required is None:
            required = {"review", "type", "search_cutoff", "cutoff_2023_or_later", "r_final_ge20"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path}: missing required columns")
        return list(reader)


def search_date(value, path, review, allow_missing=False):
    if allow_missing and value in (None, ""):
        return None
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError("expected YYYY-MM-DD")
        return parsed
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{path}: invalid search date for {review}: {value!r}") from exc


def load_reviews(path):
    reviews = {}
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            try:
                row = json.loads(line)
                review = row["review"]
                if not isinstance(review, str) or not review.strip() or review in reviews:
                    raise ValueError("empty or duplicate review id")
                for field in ("n_records", "r_final", "r_ta"):
                    if type(row[field]) is not int or row[field] < 0:
                        raise ValueError(f"{field} must be a non-negative integer")
                if max(row["r_final"], row["r_ta"]) > row["n_records"]:
                    raise ValueError("invalid record denominator or positive counts")
                reviews[review] = row
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}: line {number}: {exc}") from exc
    return reviews


def load_development(path, list_path):
    reviews = load_reviews(path)
    ids = list_path.read_text(encoding="utf-8").splitlines()
    if any(not review.strip() for review in ids) or len(ids) != len(set(ids)):
        raise ValueError(f"{list_path}: blank or duplicate review ids")
    missing = set(ids) - reviews.keys()
    if missing:
        raise ValueError(f"{list_path}: ids missing from {path}: {sorted(missing)}")
    selected = {review: reviews[review] for review in ids}
    if len(selected) != 189:
        raise ValueError(f"{list_path}: expected 189 selected reviews from {path}, found {len(selected)}")
    excluded = {review for review, row in selected.items() if row["r_final"] == 0}
    if len(excluded) != 3 or excluded != EXCLUDED_DEVELOPMENT:
        raise ValueError(f"{path}: unexpected development reviews without final inclusions: {sorted(excluded)}")
    selected = {review: row for review, row in selected.items() if row["r_final"] > 0}
    if len(selected) != 186:
        raise ValueError(f"{path}: expected 186 development reviews with final inclusions, found {len(selected)}")
    return selected


def load_types(path, reviews):
    types = {}
    for number, row in enumerate(read_csv(path), 2):
        review = row["review"]
        if review not in reviews or review in types or row["type"] not in TYPE_NAMES:
            raise ValueError(f"{path}: row {number}: unknown/duplicate review or invalid type")
        types[review] = row
    if types.keys() != reviews.keys():
        raise ValueError(f"{path}: review ids do not match the external set")
    for review, row in types.items():
        cutoff = search_date(row["search_cutoff"], path, review)
        meta = reviews[review].get("meta")
        if not isinstance(meta, dict):
            raise ValueError(f"{path}: {review} has no dataset search date to compare")
        if meta.get("search_cutoff") != cutoff.isoformat():
            raise ValueError(f"{path}: search_cutoff disagrees with reviews.jsonl for {review}")
        flags = {
            "cutoff_2023_or_later": int(cutoff >= date(2023, 1, 1)),
            "r_final_ge20": int(reviews[review]["r_final"] >= 20),
        }
        for field, expected in flags.items():
            if row[field] != str(expected):
                raise ValueError(f"{path}: inconsistent {field} for {review}")
    return [sum(row["type"] == name for row in types.values()) for name in TYPE_NAMES]


def load_review_facts(path, reviews, required, excluded=()):
    facts = {}
    for number, row in enumerate(read_csv(path, required), 2):
        review = row["review"]
        if review in excluded:
            continue
        if review not in reviews or review in facts or row["type"] not in TYPE_NAMES:
            raise ValueError(f"{path}: row {number}: unknown/duplicate review or invalid type")
        facts[review] = row
    if facts.keys() != reviews.keys():
        raise ValueError(f"{path}: review ids do not match the selected reviews")
    return facts


def counts_by_type(facts):
    return [sum(row["type"] == name for row in facts.values()) for name in TYPE_NAMES]


def number(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def distribution(values, path, percentage=False):
    if len(values) < 2:
        raise ValueError(f"{path}: at least two values are required for quartiles")
    q1, _, q3 = statistics.quantiles(values, n=4, method="exclusive")
    median = statistics.median(values)
    if percentage:
        return f"{median:.1f}% [{q1:.1f}%, {q3:.1f}%]"
    return f"{number(median)} [{number(q1)}, {number(q3)}]"


def count_percent(count, total):
    return f"{count:,} ({100 * count / total:.1f}%)"


def summarize(reviews, path, record_dates=False, allow_missing=False, type_counts=None):
    rows = list(reviews.values())
    n = len(rows)
    if n < 2:
        raise ValueError(f"{path}: at least two reviews are required")
    totals = {field: sum(row[field] for row in rows) for field in ("n_records", "r_final", "r_ta")}
    cells = [f"{n:,}"]
    for field in ("n_records", "r_final", "r_ta"):
        cells.append(f"{totals[field]:,}; {distribution([row[field] for row in rows], path)}")
    if any(row["n_records"] == 0 for row in rows):
        raise ValueError(f"{path}: selected review has zero records")
    cells.append(distribution([100 * row["r_final"] / row["n_records"] for row in rows], path, percentage=True))
    small_final = sum(row["r_final"] < 20 for row in rows)
    small_ta = sum(row["r_ta"] <= 18 for row in rows)
    cells.append(count_percent(small_final, n))
    cells.append(count_percent(small_ta, n))
    cells.append(" / ".join(f"{value:,}" for value in type_counts) if type_counts is not None else "not recorded")
    counts = dict(reviews=n, **totals, r_final_lt20=small_final, r_ta_le18=small_ta)
    if type_counts is not None:
        counts["review_types"] = dict(zip(TYPE_NAMES, type_counts))
    if record_dates:
        dates = []
        for row in rows:
            meta = row.get("meta", {})
            if not isinstance(meta, dict):
                raise ValueError(f"{path}: invalid meta for {row['review']}")
            cutoff = search_date(meta.get("search_cutoff"), path, row["review"], allow_missing)
            if cutoff is not None:
                dates.append(cutoff)
        recent = sum(value >= date(2023, 1, 1) for value in dates)
        missing = n - len(dates)
        span = f"{min(dates)} to {max(dates)}" if dates else "not recorded"
        cell = span
        if missing:
            raise ValueError(f"{path}: {missing:,} reviews have missing last search dates")
        cells.append(cell)
        counts.update(search_dates_recorded=len(dates), search_dates_missing=missing, search_dates_ge2023=recent)
    else:
        cells.append("not recorded")
    return cells, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, required=True, help="simulation/results directory")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--docs-copy", type=Path, help="optional directory for the Markdown copy")
    args = parser.parse_args()
    paths = {name: args.root / relative for name, relative in (
        ("external", "external61-20261008/datasets/external61/reviews.jsonl"),
        ("types", "external61-20261008/review_types.csv"),
        ("development", "searchbench-20261001/datasets/searchbench-191-v2/reviews.jsonl"),
        ("development_ids", "searchbench-20261001/stage5-ex014513/reviews189.txt"),
        ("vembye", "humanvotes-ai-20261008/datasets/humanvotes-vembye10/reviews.jsonl"),
    )}
    repo = Path(__file__).resolve().parent.parent
    paths["development_types"] = repo / "docs/review_types_development.csv"
    paths["humanvotes_facts"] = repo / "docs/humanvotes_review_facts.csv"
    external = load_reviews(paths["external"])
    development = load_development(paths["development"], paths["development_ids"])
    vembye = load_reviews(paths["vembye"])
    for name, reviews, expected in (("external", external, 61), ("vembye", vembye, 10)):
        if len(reviews) != expected:
            raise ValueError(f"{paths[name]}: expected {expected} reviews, found {len(reviews)}")
    types = load_types(paths["types"], external)
    development_facts = load_review_facts(paths["development_types"], development, {"review", "type"}, excluded=EXCLUDED_DEVELOPMENT)
    humanvotes_facts = load_review_facts(paths["humanvotes_facts"], vembye, {"review", "type", "last_database_search", "final_inclusions"})
    sources = {"campbell_": 0, "niph_": 0}
    for review in humanvotes_facts:
        prefix = next((prefix for prefix in sources if review.startswith(prefix)), None)
        if prefix is None:
            raise ValueError(f"{paths['humanvotes_facts']}: unknown source prefix for {review}")
        sources[prefix] += 1
    if sum(sources.values()) != 10:
        raise ValueError("Expected ten source reviews in evaluation 2")
    months = []
    for review, row in humanvotes_facts.items():
        month = row["last_database_search"]
        search_date(month + "-01", paths["humanvotes_facts"], review)
        months.append(month)
        final = int(row["final_inclusions"])
        if not 0 <= final <= vembye[review]["n_records"]:
            raise ValueError(f"{paths['humanvotes_facts']}: invalid final inclusions for {review}")
        vembye[review]["r_final"] = final
    if sum(row["r_final"] for row in vembye.values()) != 517:
        raise ValueError("Expected 517 final inclusions in evaluation 2")
    columns = []
    counts = {}
    for name, reviews, dated, missing, type_counts in (
        ("external", external, True, False, types),
        ("development", development, True, True, counts_by_type(development_facts)),
        ("vembye", vembye, False, False, counts_by_type(humanvotes_facts)),
    ):
        cells, counts[name] = summarize(reviews, paths[name], dated, missing, type_counts)
        if name == "vembye":
            cells[-1] = f"{min(months)} to {max(months)}"
            counts[name].update(search_dates_recorded=len(months), search_dates_missing=0,
                                search_dates_ge2023=sum(month >= "2023-01" for month in months))
        columns.append(cells)
    columns = [columns[1], columns[0], columns[2]]
    labels = (
        "Reviews",
        "Records",
        "Final inclusions",
        "Title-and-abstract positives",
        "Final inclusions per record (%)",
        "Reviews with fewer than 20 final inclusions",
        "Reviews with 18 or fewer title-and-abstract positives",
    )
    groups = [counts[name] for name in ("development", "external", "vembye")]
    table = [("Reviews", *(column[0] for column in columns))]
    table.append(("Source of reviews", "Cochrane Database of Systematic Reviews",
                  "Cochrane Database of Systematic Reviews",
                  f"Campbell Collaboration {sources['campbell_']}, Norwegian Institute of Public Health for WHO {sources['niph_']}"))
    table.append(("Human title-and-abstract decisions available", "Review team's consensus only",
                  "Review team's consensus only", "Recorded decisions of two reviewers"))
    table.append(("Human decisions used in the strategies", "Simulated (sensitivity 0.87, specificity 0.80)",
                  "Simulated (sensitivity 0.87, specificity 0.80)", "Real, as recorded"))
    for name, label in zip(TYPE_NAMES, ("Intervention reviews", "Diagnostic test accuracy reviews", "Qualitative evidence syntheses")):
        table.append((label, *(count_percent(group["review_types"][name], group["reviews"]) for group in groups)))
    table.append(("Last search date, range", *(column[-1] for column in columns)))
    table.append(("Last search on or after 1 January 2023",
                  *(count_percent(group["search_dates_ge2023"], group["reviews"]) for group in groups)))
    table.extend((label, *(column[i] for column in columns)) for i, label in enumerate(labels) if i > 0)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent,
        capture_output=True, text=True, check=True
    ).stdout.strip()
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "table1.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADERS)
        writer.writerows(table)
    markdown = ["| " + " | ".join(HEADERS) + " |", "| " + " | ".join(["---"] * 4) + " |"]
    markdown.extend("| " + " | ".join(row) + " |" for row in table)
    markdown.extend(["", "For counts, values are shown as total followed by median per review [first quartile, third quartile]. For percentages, values are median per review [first quartile, third quartile]. Review counts are shown as n (%). Evaluation 2: 10 real-decision test reviews, with dual-screening decisions from published data. Of its 517 final inclusions, 335 had two decisions and were used in the analyses. Because the review team's consensus defines the title-and-abstract labels and the final inclusions in the Cochrane reviews, the simulated decisions apply to the second-reviewer strategy and to dual independent screening. Strategies 2 and 3 assume error-free human checking, which reveals the review team's title-and-abstract label. Review type in the development and test reviews followed the eligibility sections of each Cochrane review: index tests for diagnostic accuracy, phenomena of interest for qualitative, otherwise intervention. For evaluation 2, we read review type and the month of the last search from the published reviews."])
    markdown[-1] += " Review characteristics are listed first, and the counts describe the data, not the results of any strategy."
    (args.out / "table1.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    manifest = dict(commit=commit, post_hoc=True, quartile_method="statistics.quantiles exclusive",
                    inputs={name: dict(path=str(path.resolve()), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
                            for name, path in paths.items()}, counts=counts, table_rows=len(table),
                    outputs=["table1.csv", "table1.md", "manifest.json"])
    if args.docs_copy is not None:
        args.docs_copy.mkdir(parents=True, exist_ok=True)
        destination = args.docs_copy / "table1.md"
        if destination.resolve() != (args.out / destination.name).resolve():
            shutil.copyfile(args.out / destination.name, destination)
        manifest["docs_copy"] = str(destination.resolve())
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(counts, indent=2))
    print(f"Outputs: {args.out.resolve()}")
    if args.docs_copy is not None:
        print(f"Docs copy: {destination.resolve()}")


if __name__ == "__main__":
    main()

"""Make manuscript Tables 2, 3, S8, S4, S11, S13, S16, S18 and S2.

Select and format existing results under --root (default simulation/results);
only the stated review counts and effort-band medians are grouped here.
The eight strategy-and-setting rows of Table 2 retain their pre-specified status.
No models are fitted or simulations rerun.
Writes one English Markdown file per table and manuscript_tables.manifest.json
under --out (default docs/tables). Sources and SHA-256 hashes are recorded for
all inputs, together with the current git commit and this script's path.
"""

import argparse
import csv
import hashlib
import json
import math
import statistics
import subprocess
from pathlib import Path


PROCEDURES = (
    ("s1_union_independent", "Second-reviewer strategy (independent errors)"),
    ("s1_union_dependent", "Second-reviewer strategy (correlated errors)"),
    ("s2a_hybrid", "Audit of LLM-excluded records (positives first)"),
    ("s2b_adaptive", "Audit of LLM-excluded records (prevalence-guided)"),
    ("s3_readdepth_round1", "Preset-depth reading (shallow)"),
    ("s3_readdepth_round2", "Preset-depth reading (intermediate)"),
    ("s3_readdepth_round3", "Preset-depth reading (deep)"),
    ("s4_either", "LLM-only screening"),
    ("ref_dual_independent", "Two humans (independent errors)"),
    ("ref_dual_dependent", "Two humans (correlated errors)"),
    ("ref_a_alone", "Jev alone"),
    ("ref_b_alone", "Qwen alone"),
)
TABLE2_LABELS = {
    "s1_union_independent": ("1. One human + LLM, each reading every record (second-reviewer strategy)", "Simulated, independent errors"),
    "s1_union_dependent": ("1. One human + LLM, each reading every record (second-reviewer strategy)", "Simulated, correlated errors"),
    "s2a_hybrid": ("2a. Audit of LLM-excluded records (positives first)", "Recorded labels, taken as error-free"),
    "s2b_adaptive": ("2b. Audit of LLM-excluded records (prevalence-guided)", "Recorded labels, taken as error-free"),
    "s3_readdepth_round1": ("3. Preset-depth reading (shallow)", "Recorded labels, taken as error-free"),
    "s3_readdepth_round2": ("3. Preset-depth reading (intermediate)", "Recorded labels, taken as error-free"),
    "s3_readdepth_round3": ("3. Preset-depth reading (deep)", "Recorded labels, taken as error-free"),
    "s4_either": ("4. LLM-only screening (Jev or Qwen)", "None"),
    "ref_dual_independent": ("Comparator: two humans (dual independent screening)", "Simulated, independent errors"),
    "ref_dual_dependent": ("Comparator: two humans (dual independent screening)", "Simulated, correlated errors"),
    "ref_a_alone": ("Comparator: Jev alone", "None"),
    "ref_b_alone": ("Comparator: Qwen alone", "None"),
}
HUMAN_STRATEGY = {
    "human_or": "Comparator: two humans (a record selected by either proceeds)",
    "human_single": "Comparator: one human",
    "single_or_jev": "1. One human + Jev (second-reviewer strategy)",
    "single_or_qwen": "Comparator: one human + Qwen",
    "jev": "Comparator: Jev alone",
    "any": "4. LLM-only screening (Jev or Qwen)",
}
HUMAN_RULES = (
    ("human_or", "Two humans (union)", 1.0),
    ("human_single", "One human", 0.5),
    ("single_or_jev", "Second-reviewer strategy", 0.5),
    ("single_or_qwen", "One human + Qwen", 0.5),
    ("jev", "Jev alone", 0.0),
    ("any", "LLM-only screening", 0.0),
)
HYBRID_ROUTES = {
    "hybrid_all_checked": "All records checked",
    "hybrid_cut_test": "Stopping test along the ranking (19 or more positives)",
    "hybrid_spot_test": "Stopping test on the remaining records (fewer than 19 positives, positive in the sample)",
    "hybrid_spot_stop": "Stopped without a test (fewer than 19 positives, no positive in the sample)",
}

INPUTS = {
    "hybrid_paths": "external61-20261008/analysis/hybrid_paths.csv",
    "judgement": "external61-20261008/table/judgement.csv",
    "fit": "external61-20261008/analysis/re_fit.csv",
    "descriptive": "external61-20261008/analysis/descriptive.csv",
    "human_fit": "humanvotes-ai-20261008/combine/re_summary.csv",
    "human_rules": "humanvotes-ai-20261008/combine/rules.csv",
    "imperfect": "posthoc-astra-20261021/p1/p1f_summary.csv",
    "effort": "external61-20261008/table/reviews.csv",
    "reviews": "external61-20261008/datasets/external61/reviews.jsonl",
    "readings": "external61-20261008/analysis/design-mismatch-20261022/readings.json",
    "design_input": "external61-20261008/analysis/design-mismatch-20261022/input.json",
    "reread": "posthoc-astra-20261021/p2c/p2c_pooled.csv",
    "reference": "posthoc-astra-20261021/p2c/p2c_reference.csv",
    "ranking": "searchbench-20261001/perfect-ranking-bound-20261022/manifest.json",
    "groups": "fullcrit-20261023/summary/t1_groups.csv",
    "negative": "fullcrit-20261023/summary/t1_stored_negative.csv",
    "strata": "fullcrit-20261023/summary/t2_strata.csv",
    "flips": "fullcrit-20261023/summary/flips.csv",
}


def read_csv(path, required):
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if not set(required).issubset(reader.fieldnames or []):
            raise ValueError(f"{path}: missing required columns")
        return list(reader)


def index(rows, *keys):
    result = {}
    for row in rows:
        key = tuple(row[field] for field in keys)
        if key in result:
            raise ValueError(f"Duplicate key {key}")
        result[key] = row
    return result


def truth(value):
    if value.upper() not in ("TRUE", "FALSE"):
        raise ValueError(f"Invalid boolean: {value!r}")
    return value.upper() == "TRUE"


def proportion(value):
    return f"{float(value):.2f}".replace("-", "−")


def proportion3(value):
    return f"{float(value):.3f}".replace("-", "−")


def limit(value):
    return proportion3(value) if proportion(value) == "0.90" else proportion(value)


def effort(value):
    return f"{float(value):.2f}".replace("-", "−")


def count(value):
    return f"{int(value):,}".replace("-", "−")


def interval(row, estimate="re", low="re_lo", high="re_hi", formatter=proportion):
    return f"{formatter(row[estimate])} [{formatter(row[low])}, {formatter(row[high])}]"


def fallback(row):
    flags = [truth(row[key]) for key in ("tau_zero", "boundary_mass", "unstable", "sparse")]
    return any(flags) or not truth(row["fitted"])


def estimate(row):
    if fallback(row):
        return f"pooled {proportion(row['pooled'])}"
    return interval(row)


def markdown(headers, rows):
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ")
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        if len(row) != len(headers):
            raise ValueError("Table row has the wrong number of cells")
        lines.append("| " + " | ".join(cell(value) for value in row) + " |")
    return "\n".join(lines)


def make_table3(human_fit_rows, human_rules_rows):
    human = index([row for row in human_fit_rows if row["reviews_set"] == "all" and row["set"] == "two_votes"], "rule", "measure")
    rules = human_rules_rows
    rows = []
    for rule, label, human_effort in HUMAN_RULES:
        sens = human[(rule, "sens_final")]
        selected = [row for row in rules if row["set"] == "two_votes" and row["rule"] == rule]
        index(selected, "review_id")
        misses = sum(int(row["tp_final"]) < int(row["r_final"]) for row in selected)
        if len(selected) != 10:
            raise ValueError(f"{rule}: expected ten review rows")
        total = int(sens["total"])
        if total not in (335, 670):
            raise ValueError(f"{rule}: expected 335 or 670 final inclusions, got {total}")
        denominator = "335 included reports" if total == 335 else "335 included reports, once for each of the 2 reviewers"
        share = human[(rule, "selected")]
        share_estimate = proportion(share["re"]) if total == 670 else interval(share)
        rows.append([HUMAN_STRATEGY[rule], f"{count(sens['events'])}/{count(sens['total'])} ({proportion(sens['pooled'])})", denominator, count(misses), share_estimate, effort(human_effort)])
    return ("Table 3: The 10 real-decision reviews",
        [markdown(["Strategy", "Included reports caught, n/N (proportion)", "What N counts", "Reviews with a missed included report, n of 10", "Share of records sent to full-text assessment, typical-review estimate [95% CI]", "Human effort"], rows)],
        ["Uses reviews_set=all and set=two_votes; sensitivity uses measure=sens_final and full-text share uses measure=selected.",
         "The three rows with one human (one human, one human + Jev, one human + Qwen) count each included report once for each of the two reviewers (335 included reports and 2 reviewers give 670). For these rows the share of records is shown as a point estimate without a confidence interval, because the same records contribute once for each reviewer. Reviews with a missed included report count review rows where tp_final < r_final."], ["human_fit", "human_rules"])


def make_tables(root):
    tables = {}
    diagnostics = {}

    def csv_rows(name, *required):
        return read_csv(root / INPUTS[name], required)

    def json_data(name):
        return json.loads((root / INPUTS[name]).read_text(encoding="utf-8"))

    def add(filename, title, blocks, notes, sources):
        tables[filename] = (title, blocks, notes, sources)

    judgements = index([row for row in csv_rows("judgement", "stratum", "procedure", "reviews", "successes", "failures", "evaluable", "lower95", "pass", "effort_median", "effort_q1", "effort_q3", "fn_final", "reviews_with_fn") if row["stratum"] == "all"], "procedure")
    fits = index(csv_rows("fit", "procedure", "measure", "re", "re_lo", "re_hi", "pooled", "tau_zero", "boundary_mass", "unstable", "sparse", "fitted"), "procedure", "measure")
    descriptive = index(csv_rows("descriptive", "procedure", "measure", "events", "total", "fn_final", "reviews_with_fn"), "procedure", "measure")
    rows = []
    estimate_rows = []
    audit_shares = set()
    diagnostics["fallbacks"] = []
    diagnostics["missing_fulltext"] = []
    diagnostics["boundary_sensitivity"] = []
    for procedure, label in PROCEDURES:
        row = judgements[(procedure,)]
        reviews, successes, failures, evaluable = (int(row[key]) for key in ("reviews", "successes", "failures", "evaluable"))
        if reviews != 61 or successes + failures != evaluable or evaluable != reviews:
            raise ValueError(f"{procedure}: inconsistent review counts or expected 61 reviews")
        if not procedure.startswith("ref_") and truth(row["pass"]) != (successes >= 59):
            raise ValueError(f"{procedure}: pass disagrees with at least 59 successes")
        sens = fits[(procedure, "sens_final")]
        desc = descriptive[(procedure, "sens_final")]
        for field in ("fn_final", "reviews_with_fn"):
            if int(row[field]) != int(desc[field]):
                raise ValueError(f"{procedure}: judgement/descriptive {field} mismatch")
        if int(sens["events"]) != int(desc["events"]) or int(sens["total"]) != int(desc["total"]):
            raise ValueError(f"{procedure}: fitted/descriptive counts mismatch")
        if fallback(sens):
            diagnostics["fallbacks"].append([procedure, "sens_final"])
        sensitivity_cell = estimate(sens)
        if not fallback(sens) and proportion3(sens["re"]) == "1.000":
            sensitivity_cell += "‡"
            diagnostics["boundary_sensitivity"].append(procedure)
        full = fits.get((procedure, "fulltext"))
        if full is None:
            diagnostics["missing_fulltext"].append(procedure)
        if procedure.startswith("s3_"):
            full_cell = "not computed"
        elif full is None:
            full_cell = "—"
        else:
            full_cell = estimate(full)
            if fallback(full):
                diagnostics["fallbacks"].append([procedure, "fulltext"])
        if procedure in ("s2a_hybrid", "s2b_adaptive"):
            audit_shares.add(full_cell)
            full_cell = "†"
        criterion = "not judged" if procedure.startswith("ref_") else ("Yes" if truth(row["pass"]) else "No")
        if not float(row["effort_q1"]) <= float(row["effort_median"]) <= float(row["effort_q3"]):
            raise ValueError(f"{procedure}: effort quartiles do not contain the median")
        effort_cell = interval(row, "effort_median", "effort_q1", "effort_q3", effort)
        rows.append([*TABLE2_LABELS[procedure], count(successes), criterion, effort_cell, f"{count(desc['events'])}/{count(desc['total'])}", f"{count(row['fn_final'])} ({count(row['reviews_with_fn'])})"])
        estimate_rows.append([*TABLE2_LABELS[procedure], sensitivity_cell, full_cell])
    if len(audit_shares) != 1:
        raise ValueError("strategies 2a and 2b differ in the share found by human checking")
    audit_share = audit_shares.pop()
    add("table2.md", "Table 2: The four strategies against the reliability criterion (61 test reviews)",
        [markdown(["Strategy", "Human decisions", "Reviews reaching the sensitivity target, n of 61", "Reliability criterion met (59 or more)", "Human effort, median [IQR]", "Included reports caught, n/N", "Included reports missed, n (reviews with a miss)"], rows)],
        ["The strategies and their settings were fixed before they were applied to the test reviews. Each of the eight rows of strategies 1 to 4 (a strategy under one setting) was judged separately. A row met the reliability criterion when at least 59 of the 61 reviews reached the sensitivity target of 0.95, which corresponds to a one-sided 95% lower confidence limit above 0.90 for the proportion of reviews reaching the target (limits in Supplementary Table S5). The comparator rows were not judged. Human effort is relative to two humans reading every record. Included reports were counted by report.",
         "Included reports missed are counted by report over all 61 reviews, with the number of reviews that had at least one miss in parentheses, and human effort is shown as median [interquartile range] across reviews.",
         "Included reports caught, n/N, is the pooled count over all 61 reviews.",
         "Human title-and-abstract decisions in strategy 1 and in the two-human comparator were simulated with sensitivity 0.87 and specificity 0.80 for each human. Strategies 2a, 2b and 3 assume error-free human checking.",
         "LLM-only screening: records flagged by Jev or Qwen proceed to full-text assessment. Second-reviewer strategy: one human + Jev.",
         "Jev: LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B, an open-weight LLM."], ["judgement", "fit", "descriptive"])
    add("s22_table2_estimates.md", "Table S2: Sensitivity and share of records sent to full-text assessment, typical-review estimates (61 test reviews)",
        [markdown(["Strategy", "Human decisions", "Sensitivity, typical-review estimate [95% CI]", "Share of records sent to full-text assessment, typical-review estimate [95% CI]"], estimate_rows)],
        ["The rows are those of Table 2. Typical-review estimates come from random-effects models across reviews.",
         "The typical-review estimate of sensitivity rounds to 1.00 for most strategies because most reviews had no miss.",
         "Human title-and-abstract decisions in strategy 1 and in the two-human comparator were simulated with sensitivity 0.87 and specificity 0.80 for each human. Strategies 2a, 2b and 3 assume error-free human checking.",
         "Pooled values are shown where the review-level model could not be estimated reliably (few reviews with a miss, or between-review variance estimated as zero). Values rounded to 1.00 can still be below one.",
         "‡ Footnote to the sensitivity marked ‡ (deep preset-depth reading in this table): the model estimate lies at the boundary of the parameter space and should not be read as a summary.",
         f"† Footnote to the share of records sent to full-text assessment for strategies 2a and 2b: human checking found screening-positive records in {audit_share} of all records, a quantity not comparable with the other rows.",
         "LLM-only screening: records flagged by Jev or Qwen proceed to full-text assessment. Second-reviewer strategy: one human + Jev.",
         "Jev: LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B, an open-weight LLM."], ["judgement", "fit", "descriptive"])

    human_fit_rows = csv_rows("human_fit", "reviews_set", "set", "rule", "measure", "events", "total", "pooled", "re", "re_lo", "re_hi")
    rules = csv_rows("human_rules", "review_id", "set", "rule", "r_final", "tp_final")
    human = index([row for row in human_fit_rows if row["reviews_set"] == "all" and row["set"] == "two_votes"], "rule", "measure")
    add("table3.md", *make_table3(human_fit_rows, rules))

    names = dict(PROCEDURES)
    settings = {"se0.87_sp0.8_corr-none": "Sensitivity 0.87, specificity 0.80, independent errors", "se0.87_sp0.8_corr-primary": "Sensitivity 0.87, specificity 0.80, correlated errors", "perfect": "Error-free human"}
    rows = []
    diagnostics["perfect_human_effort"] = {}
    for row in csv_rows("imperfect", "config", "procedure", "reviews", "fails", "misses", "pooled_sens", "effort_median"):
        if row["config"] == "perfect" and row["procedure"] in ("s2a_hybrid", "s2b_adaptive"):
            single = float(row["effort_median"])
            double = float(judgements[(row["procedure"],)]["effort_median"])
            if not math.isclose(2 * single, double, abs_tol=1e-12):
                raise ValueError(f"{row['procedure']}: perfect-human effort does not double to Table 2")
            diagnostics["perfect_human_effort"][row["procedure"]] = {"s8": single, "table2": double}
        rows.append([settings[row["config"]], names[row["procedure"]], count(int(row["reviews"]) - int(row["fails"])), count(row["misses"]), proportion(row["pooled_sens"]), effort(row["effort_median"])])
    add("s08_p1f.md", "Table S4: Strategies 2 and 3 with the same imperfect human as strategy 1",
        [markdown(["Setting", "Strategy", "Reviews reaching 0.95", "Missed included reports", "Pooled sensitivity", "Human effort, median"], rows)],
        ["All input settings, including the error-free-human reference, are shown. Effort is reproduced from this input without rescaling.",
         "Effort here counts one decision per record checked by the single human; Table 2 counts two decisions per record checked, so the error-free-human values 0.44 and 0.47 correspond to 0.87 and 0.94 in Table 2."], ["imperfect", "judgement"])

    reviews = [json.loads(line) for line in (root / INPUTS["reviews"]).read_text(encoding="utf-8").splitlines()]
    review_index = index(reviews, "review")
    efforts = index(csv_rows("effort", "procedure", "review", "effort"), "procedure", "review")
    rows = []
    for low, high, label in ((0, 18, "0–18"), (19, 37, "19–37"), (38, 56, "38–56"), (57, float("inf"), "57+")):
        ids = [key[0] for key, row in review_index.items() if low <= row["r_ta"] <= high]
        for procedure, name in (("s2a_hybrid", "2a. Audit of LLM-excluded records (positives first)"), ("s2b_adaptive", "2b. Audit of LLM-excluded records (prevalence-guided)")):
            values = [float(efforts[(procedure, review)]["effort"]) for review in ids]
            rows.append([label, name, count(len(values)), effort(statistics.median(values))])
    route_rows = [[HYBRID_ROUTES[row["path"]], count(row["reviews"]), effort(float(row["effort_median"]))]
                  for row in csv_rows("hybrid_paths", "path", "reviews", "effort_median") if int(row["reviews"]) > 0]
    add("s09_effort_bands.md", "Table S8: Human effort of audits of LLM-excluded records by number of screening-positive records and by route of strategy 2a",
        [markdown(["Screening-positive records (r_ta)", "Strategy", "Reviews in band", "Human effort, median"], rows),
         markdown(["Route of strategy 2a", "Reviews", "Human effort, median"], route_rows)],
        ["Grouping by the total number of screening-positive records in each review. Effort is relative to two humans reading every record."], ["effort", "reviews", "hybrid_paths"])

    readings = json_data("readings")
    design_input = json_data("design_input")
    observed = index(readings["studies"], "review", "study_id")
    expected = index(design_input, "review", "study_id")
    if observed.keys() != expected.keys():
        raise ValueError("Design readings and input study IDs differ")
    rows = []
    for review, quote in sorted(readings["criteria_quotes"].items()):
        if not all(quote in row["criteria"] for row in design_input if row["review"] == review):
            raise ValueError(f"{review}: criterion quote not found in input")
        studies = [row for row in readings["studies"] if row["review"] == review]
        if any(row["verdict"] not in ("合う", "合わない", "不明") for row in studies):
            raise ValueError(f"{review}: unknown design verdict")
        shortened = quote if len(quote) <= 160 else quote[:159] + "…"
        rows.append([review, shortened, count(len(studies)), count(sum(row["verdict"] == "合う" for row in studies))])
    add("s13_design_check.md", "Table S11: Study design of studies still missed (study-level count)",
        [markdown(["Review", "Required design (criterion quote)", "Studies read", "Studies whose design matches"], rows)],
        ["Study-level readings; secondary reports of included studies count as one study. Criterion quotes longer than 160 characters are truncated to 159 characters and an ellipsis."], ["readings", "design_input"])

    rows = []
    for row in csv_rows("reference", "scope", "rule", "r_final", "missed", "sensitivity", "reviews_ge_095", "selected_share", "effort"):
        if row["scope"] != "pooled":
            raise ValueError("Expected pooled re-reading reference")
        if row["rule"] == "human_or":
            if int(row["r_final"]) != 335:
                raise ValueError("Expected 335 final inclusions in the two-human reference")
            rows.append(["Two humans (union)", "—", "—", count(row["missed"]), proportion(row["sensitivity"]), count(row["reviews_ge_095"]), proportion(row["selected_share"]), effort(row["effort"])])
    sens = human[("single_or_jev", "sens_final")]
    selected = [row for row in rules if row["set"] == "two_votes" and row["rule"] == "single_or_jev"]
    reaching = sum(int(row["tp_final"]) / int(row["r_final"]) >= 0.95 for row in selected)
    rows.append(["Second-reviewer strategy, no re-reading", "—", "—", count(int(sens["total"]) - int(sens["events"])), proportion(sens["pooled"]), count(reaching), proportion(human[("single_or_jev", "selected")]["pooled"]), effort(0.5)])
    diagnostics["reread_final_inclusion_votes"] = 670
    for row in csv_rows("reread", "p_final", "p_other", "r_final", "expected_missed", "expected_sensitivity", "expected_reviews_ge_095", "selected_share", "effort"):
        if int(row["r_final"]) != 2 * 335:
            raise ValueError("Expected 670 = 2 × 335 final-inclusion votes in re-reading rows")
        rows.append(["Same-human re-reading", proportion(row["p_final"]), proportion(row["p_other"]), f"{float(row['expected_missed']) / 2:.1f}", proportion(row["expected_sensitivity"]), f"{float(row['expected_reviews_ge_095']):.2f}", proportion(row["selected_share"]), effort(row["effort"])])
    add("s16_reread.md", "Table S16: Re-reading disagreements by the same human (assumed probabilities, real-decision reviews)",
        [markdown(["Strategy", "p_final", "p_other", "Expected missed included reports (of 335, per human)", "Expected sensitivity", "Expected reviews reaching the target (of 10)", "Share sent to full text", "Human effort"], rows)],
        ["Re-reading: the same human re-reads records that the human excluded and the LLM (Jev) flagged positive, and keeps each included report with probability p_final and each other record with probability p_other (assumed values). Values are averaged over the two humans.",
         "Human effort is relative to two humans reading every record; the no-re-reading reference counts one decision per record, and re-reading adds a decision for each disagreement checked again."], ["reread", "reference", "human_fit", "human_rules"])

    summary = json_data("ranking")["summary"]
    rows = []
    probabilities = []
    level_names = {"spend_first_0.025": "First spend test (level 0.025)", "single_0.05": "Single test (level 0.05)"}
    for level, row in summary.items():
        label = level_names[level]
        rows.append([label, count(row["reviews"]), f"{proportion(row['median'])} [{proportion(row['q1'])}–{proportion(row['q3'])}]", effort(row["one_human_median"]), count(row["sample_size_median"])])
        for band, values in row["bands"].items():
            band_label = band.replace("57-", "57+").replace("-", "–")
            rows.append([f"{label}: positives {band_label}", count(values["n"]), proportion(values["median"]), "—", "—"])
        for specificity, values in row.get("no_false_positive", {}).items():
            value = values["median"]
            formatted = f"{value:.0e}".replace("-", "−") if 0 < value < 0.001 else (proportion3(value) if 0.001 <= value < 0.01 else proportion(value))
            probabilities.append([label, proportion3(specificity), formatted, count(values["reviews_gt_0_5"])])
    add("s19_perfect_ranking.md", "Table S18: Arithmetic for active learning: a perfect ranking with the spend stopping test (development data, 189 reviews)",
        [markdown(["Stopping level / band", "Reviews", "Share read, median [Q1–Q3]", "One-human effort, median", "Sample size, median"], rows),
         markdown(["Stopping level", "Specificity", "No-false-positive probability, median", "Reviews with probability > 0.5"], probabilities)],
        ["Arithmetic under a perfect ranking, reproduced from the manifest summary. The first spend test is made at level 0.025; the single test is one unspent test at level 0.05. Band rows show medians only.",
         "Human effort counts one decision per record read relative to two humans reading every record. Small probabilities use scientific notation with one significant digit."], ["ranking"])

    groups = csv_rows("groups", "group", "n", "reviews", "a_pos", "c_pos", "rescued", "lost", "diff", "diff_low", "diff_high")
    negatives = csv_rows("negative", "group", "n", "reviews", "a_pos", "c_pos", "rescued", "lost", "diff", "diff_low", "diff_high")
    group_names = {"all": "All included reports", "applies=true": "Omitted sections contain eligibility conditions", "applies=false": "Omitted sections contain no eligibility conditions", "stored_negative": "Stored negatives", "ta_pos": "Screening-positive record", "ta_neg": "Title-and-abstract negative"}
    rows = []
    for row in groups + negatives:
        rows.append([group_names[row["group"]], *(count(row[key]) for key in ("n", "reviews", "a_pos", "c_pos", "rescued", "lost")), interval(row, "diff", "diff_low", "diff_high", proportion3)])
    strata_rows = []
    for row in csv_rows("strata", "group", "n", "share_a", "share_c", "diff", "diff_low", "diff_high"):
        strata_rows.append([group_names[row["group"]], count(row["n"]), proportion(row["share_a"]), proportion(row["share_c"]), interval(row, "diff", "diff_low", "diff_high", proportion3)])
    flips = index(csv_rows("flips", "set", "flips", "compared"), "set")[("T1_all",)]
    add("s20_full_criteria.md", "Table S13: Jev rerun with the full eligibility criteria",
        [markdown(["T1 group", "n", "Reviews", "Positive A", "Positive C", "Rescued", "Lost", "Share difference C − A [low, high]"], rows),
         markdown(["T2 stratum", "n", "Share positive A", "Share positive C", "Difference C − A [low, high]"], strata_rows)],
        [f"Noise (same criteria rerun): {count(flips['flips'])} flips of {count(flips['compared'])} T1 records.",
         "A = criteria as originally given; C = full criteria. Rescued = A negative to C positive; lost = A positive to C negative. Intervals use the existing review-level bootstrap results.",
         "Differences are shown to three decimals because they are small."], ["groups", "negative", "strata", "flips"])
    return tables, diagnostics


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("simulation/results"), help="simulation/results directory")
    parser.add_argument("--out", type=Path, default=Path("docs/tables"), help="output directory")
    args = parser.parse_args()
    hashes = {name: hashlib.sha256((args.root / relative).read_bytes()).hexdigest() for name, relative in INPUTS.items()}
    tables, diagnostics = make_tables(args.root)
    script = Path(__file__).resolve()
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=script.parent,
        capture_output=True, text=True, check=True
    ).stdout.strip()
    args.out.mkdir(parents=True, exist_ok=True)
    for filename, (title, blocks, notes, sources) in tables.items():
        source = "; ".join(f"{INPUTS[name]} (SHA-256 {hashes[name][:12]})" for name in sources)
        content = "\n\n".join([f"# {title}", *blocks, *notes, f"Source: {source}"])
        (args.out / filename).write_text(content + "\n", encoding="utf-8")
    manifest = dict(
        commit=commit,
        script=str(script),
        inputs={name: dict(path=relative, sha256=hashes[name]) for name, relative in INPUTS.items()},
        outputs=[*tables, "manuscript_tables.manifest.json"],
        diagnostics=diagnostics,
    )
    (args.out / "manuscript_tables.manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(diagnostics, indent=2))
    print(f"Outputs: {args.out.resolve()}")


if __name__ == "__main__":
    main()

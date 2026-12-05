"""Assemble supplementary information from saved results without refitting models."""

import argparse
import csv
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from make_manuscript_tables import PROCEDURES, count, effort, limit, markdown, proportion, proportion3


NAMES = dict(PROCEDURES)
EXTERNAL = "external61-20261008/"
# Number of records of the 61 external-validation-1 reviews, as stated in docs/manuscript_draft.md (Results, threshold paragraph).
EXTERNAL61_RECORDS = 383511
# The p1c runs cover the 61 test reviews for both report and study counting.
TEST_REVIEWS = 61
POSTHOC = "posthoc-astra-20261021/"
EXISTING = {
    8: "s09_effort_bands.md",
    4: "s08_p1f.md",
    11: "s13_design_check.md",
    13: "s20_full_criteria.md",
    15: "s17_operational_sentence.md",
    16: "s16_reread.md",
    17: "s21_open_weight.md",
    18: "s19_perfect_ranking.md",
    2: "s22_table2_estimates.md",
}


def read_csv(root, name):
    with (root / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def unique(rows):
    assert len(rows) == 1, f"Expected one row, found {len(rows)}"
    return rows[0]


def positive(value):
    assert value.lower() in ("true", "false")
    return value.lower() == "true"


def criterion(value):
    if float(value) > 0.90:
        return "Met the reliability criterion"
    return "Did not meet the reliability criterion"


def interval(row):
    return f"{proportion(row['re'])} [{proportion(row['re_lo'])}, {proportion(row['re_hi'])}]"


def span(low, high, formatter=count):
    if low == high:
        return formatter(low)
    return f"{formatter(low)}–{formatter(high)}"


SUBPOPULATION_HEADING = "**Unnamed-subpopulation reports in the 61 reviews (29 records, all negative in the stored run)**"
WORDING = (
    ("These denominators differ.\n|", "These denominators differ.\n\n|"),
    ("All input settings, including the error-free-human reference, are shown.\nEffort is reproduced from this input without rescaling.\n\n", ""),
    ("This sensitivity analysis used a modified assessment procedure conditional on Jev's misses.", "Included reports that could not be judged from the title and abstract were assessed among the included reports that Jev missed.\nTwo steps departed from the written assessment procedure.\nAn LLM read each record before the first author assessed it, and two categories of the first step (not applicable and insufficient information) were merged, so the number with insufficient information cannot be shown separately."),
    ("There were 13 inclusions not decidable from the title and abstract across 9 reviews.", "There were 13 inclusions not decidable from the title and abstract across 9 reviews. Twelve of the 13 were secondary reports of included studies."),
    ("| T1 group |", "| Set of records |"),
    ("| T2 stratum |", "| Records that are not included reports |"),
    ("Noise (same criteria rerun): 7 flips of 2,629 T1 records.", "Rerunning the same criteria changed the classification of 7 of the 2,629 included reports."),
    ("keeps each included report with probability Probability of retaining an included report and each other record with probability Probability of retaining another record (assumed values)", "keeps each included report and each other record with the probabilities in the table, which are assumed values"),
    (" (2,000 resamples, master seed 20260719)", " (2,000 resamples)"),
    ("over the 16,384-token input limit. counted as sent to human checking", "over the 16,384-token input limit, counted as sent to human checking"),
    ("Curves show sensitivity and the proportion sent to full-text assessment as the positivity threshold changes in the test reviews.", "Test reviews. Left: number of reviews reaching 0.95 sensitivity at each threshold. Right: share of records sent to full-text assessment, with the records of the 61 reviews combined (pooled). The dotted line marks the threshold of the main analysis, and the dashed line marks the 59 reviews that the reliability criterion requires."),
    ("The figure compares the observed real human decisions with Jev outputs and summarizes robustness analyses in the real-decision reviews.", "The figure shows observed and expected counts for each combination of reviewers in the real-decision reviews."),
)


def polish(text):
    """Fix wording carried over from the working tables."""
    for old, new in WORDING:
        if text.count(old) < 1:
            raise ValueError(f"wording not found: {old[:50]}")
        text = text.replace(old, new)
    text = text.replace("\n\n" + SUBPOPULATION_HEADING, "", 1)
    text = text.replace("| Condition | Positive (of 29) |", SUBPOPULATION_HEADING + "\n\n| Condition | Positive (of 29) |", 1)
    lines = []
    for line in text.split("\n"):
        if not line.startswith(("|", "#", "!")):
            line = re.sub(r"\. ([a-z])", lambda m: ". " + m.group(1).upper(), line)
        lines.append(line)
    return "\n".join(lines)


def existing_table(path, number):
    text = path.read_text(encoding="utf-8")
    heading, body = text.split("\n", 1)
    title = heading.split(":", 1)[1].strip()
    lines = []
    for line in body.splitlines():
        if line.startswith("Source:"):
            continue
        if number == 11 and line.startswith("|"):
            line = "|" + "|".join(line.split("|")[2:])
        if line.startswith("Reproducibility:"):
            continue
        line = re.sub(r"\s*\([^()]*`docs/[^`]+`[^()]*\)", "", line)
        line = re.sub(r"Plan fixed before any request \([^\n]+\)\.", "The plan was fixed before the rerun.", line)
        line = re.sub(r" \(CD\d+ and CD\d+\)", "", line)
        line = line.replace(" (`random30`)", "")
        line = line.replace(" (`infsh/decision-2-0-lux-9b@17n0m1nb`, served by inference.sh)", " (served by inference.sh)")
        line = line.replace(" (r_ta)", "")
        line = line.replace("p_final", "Probability of retaining an included report")
        line = line.replace("p_other", "Probability of retaining another record")
        line = line.replace("—", "Not applicable")
        line = line.replace("; ", ". ")
        if not line.startswith("|"):
            line = re.sub(r"(?<=[a-z0-9)])\. (?=[A-Z])", ".\n", line)
        lines.append(line)
    body = "\n".join(lines).strip()
    # The source notes for these two inputs precede their tables.
    first_table = body.find("| ")
    if first_table > 0:
        preface = body[:first_table].strip()
        body = body[first_table:].strip() + "\n\n" + preface
    return title, body


def build(root, tables):
    sections = {}
    facts = {}
    warnings = [
        "D-31: the classification needed to verify 12 secondary reports was not found in the supplied judgment fields.",
    ]

    def add(number, title, headers, rows, note):
        sections[number] = (title, markdown(headers, rows) + "\n\n" + note)

    stage = "searchbench-20261001/stage5-ex014513/"
    development = []
    for directory, config, arm, name in [
        ("q1-as_is-base", "protocol_v0", "human_llm_union", NAMES["s1_union_independent"]),
        ("q1-as_is-dep", "protocol_v0", "human_llm_union", NAMES["s1_union_dependent"]),
        ("checked-q1", "protocol_v115", "hybrid_fixed", "Audit of LLM-excluded records (positives first)"),
        ("checked-q1", "protocol_v115", "adaptive_stratified", "Audit of LLM-excluded records (prevalence-guided)"),
    ]:
        rows = [row for row in read_csv(root, stage + directory + "/runs.csv") if row["config"] == config and row["arm"] == arm]
        assert len(rows) == 189
        assert len({row["scenario_id"] for row in rows}) == 189
        evaluable = [row for row in rows if int(row["r_final"]) > 0]
        assert len(evaluable) == 186
        failures = sum(float(row["sensitivity_final"]) < 0.95 for row in evaluable)
        median = statistics.median(float(row["workload_fraction"]) for row in evaluable)
        development.append([name, len(evaluable), len(evaluable) - failures, effort(median)])
    depth = [row for row in read_csv(root, "readdepth-20261006/a/reviews.csv") if row["window"] == "0"]
    assert len(depth) == 189
    assert len({row["review"] for row in depth}) == 189
    depth = [row for row in depth if int(row["r_final"]) > 0]
    assert len(depth) == 186
    development.append(["Preset-depth reading (cross-validated)", len(depth), len(depth) - sum(positive(row["fail"]) for row in depth), effort(statistics.median(float(row["workload"]) for row in depth))])
    union = [row for row in read_csv(root, "union3-20261008/reviews.csv") if row["set"] == "dev189" and row["procedure"] == "ai_either" and row["mode"] == "independent"]
    assert len(union) == 189
    union = [row for row in union if int(row["r_final"]) > 0]
    assert len(union) == 186
    development.append(["LLM-only screening", len(union), len(union) - sum(positive(row["fail"]) for row in union), effort(statistics.median(float(row["effort"]) for row in union))])
    facts["development"] = development
    add(1, "Results of the screening strategies in the 186 development reviews", ["Strategy", "Reviews evaluable for sensitivity", "Reviews reaching 0.95", "Human effort, median"], development, "LLM, large language model.\nSensitivity counts included reports by report.\nThe three development reviews without included reports are excluded.\nHuman effort is relative to two humans reading every record.\nThe preset-depth reading result combines the three held-out folds, with a rule fitted outside each fold.\nThese data were used for development.")

    rows = []
    for row in read_csv(root, POSTHOC + "p1c/p1c_summary.csv"):
        name = {"human_llm_union": "Second-reviewer strategy", "dual_human": "Dual independent screening"}[row["procedure"]]
        assumption = {"none": "Independent errors", "primary": "Correlated errors"}[row["corr"]]
        sharing = {"independent": "Independent across reports", "half": "Half shared within studies", "full": "Fully shared within studies"}[row["share"]]
        fails_min, fails_median, fails_max = (float(row[field]) for field in ("fails_min", "fails_median", "fails_max"))
        assert 0 <= fails_min <= fails_median <= fails_max <= TEST_REVIEWS
        rows.append([name, assumption, sharing, row["level"].capitalize(), row["reps"], proportion3(row["pass_prob"]), f"{TEST_REVIEWS - fails_median:g}", span(TEST_REVIEWS - fails_max, TEST_REVIEWS - fails_min), f"{float(row['misses_mean']):.2f}"])
    add(3, "Human errors coinciding within studies", ["Strategy", "Human error assumptions", "Within-study errors", "Counting unit", "Simulation runs", "Proportion meeting the reliability criterion", "Reviews reaching 0.95, median", "Range", "Missed included reports or studies, mean"], rows, "Human sensitivity was 0.87 and specificity was 0.80.\nEach row summarizes repeated simulations under the stated assumption about errors shared by reports of the same study.\nThe reliability criterion uses the one-sided 95% lower confidence limit for the proportion of reviews reaching sensitivity 0.95.\nProportions meeting the reliability criterion are shown to three decimals because, with 200 simulation runs, each is a multiple of 0.005.")

    overlap = read_csv(root, POSTHOC + "p4c/sensitivity.csv")
    keep = read_csv(root, EXTERNAL + "analysis/shared-studies-20261022/keep_one.csv")
    rows = []
    for key, name in PROCEDURES[:8]:
        full = unique([row for row in overlap if row["procedure"] == key and row["set"] == "all"])
        reduced = unique([row for row in overlap if row["procedure"] == key and row["set"] == "without_d31"])
        kept = unique([row for row in keep if row["procedure"] == key and row["level"] == "report"])
        rows.append([name, full["reviews"], count(int(full["evaluable"]) - int(full["failures"])), limit(full["lower95"]), reduced["reviews"], count(int(reduced["evaluable"]) - int(reduced["failures"])), limit(reduced["lower95"]), kept["n_kept"], span(int(kept["n_kept"]) - int(kept["fail_max"]), int(kept["n_kept"]) - int(kept["fail_min"])), span(kept["lower_min"], kept["lower_max"], limit)])
    facts["overlap"] = rows[0]
    add(5, "Reviews sharing included studies", ["Strategy", "All reviews", "Reaching 0.95", "Lower limit", "Without development overlap", "Reaching 0.95", "Lower limit", "One per shared-study cluster", "Reaching 0.95, range", "Lower limit, range"], rows, "Limits are one-sided 95% lower confidence limits for the proportion of reviews reaching sensitivity 0.95.\nThe 44-review analysis excludes reviews sharing included studies with the development data.\nWith 44 reviews, all 44 must reach 0.95 for the lower limit to exceed 0.90.\nThe 49-review analysis retains one review per cluster across all 256 combinations.\nSensitivity counts reports.\nLimits that would round to 0.90 are shown to three decimals, because two decimals cannot show whether they exceed 0.90.")

    study = [row for row in read_csv(root, EXTERNAL + "posthoc-study/out/summary.csv") if row["stratum"] == "all"]
    facts["study"] = {row["procedure"]: int(row["failures_study"]) for row in study}
    for row in study:
        assert int(row["successes_study"]) == int(row["evaluable"]) - int(row["failures_study"])
    add(6, "Sensitivity counted by study", ["Strategy", "Reviews", "Reviews reaching 0.95 by report", "Missed reports", "Reviews reaching 0.95 by study", "Missed studies"], [[NAMES[row["procedure"]], row["evaluable"], int(row["evaluable"]) - int(row["failures_record"]), count(row["fn_record"]), int(row["evaluable"]) - int(row["failures_study"]), count(row["missed_studies"])] for row in study], "Reports of the same study are combined for study-level sensitivity.\nA study is caught if at least one of its reports is caught.\nThe main analysis counts reports.\nThis comparison was added after the results were available.")

    folder = root / EXTERNAL / "analysis/d31/judgements-20261020/records"
    decisions = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("*.json"))]
    applicable = [row for row in decisions if row.get("stage2") == "applicable"]
    facts["undecidable"] = (len(applicable), len({row["review"] for row in applicable}))
    sensitivity = [row for row in read_csv(root, EXTERNAL + "analysis/d31/sensitivity.csv") if row["set"] == "without_d31"]
    for row in sensitivity:
        assert int(row["successes"]) == int(row["evaluable"]) - int(row["failures"])
    add(9, "Included reports that could not be judged from the title and abstract", ["Strategy after excluding affected reviews", "Reviews", "Reviews reaching 0.95", "Lower limit", "Reliability criterion"], [[NAMES[row["procedure"]], row["evaluable"], int(row["evaluable"]) - int(row["failures"]), limit(row["lower95"]), criterion(row["lower95"])] for row in sensitivity], f"There were {len(applicable)} inclusions not decidable from the title and abstract across {facts['undecidable'][1]} reviews.\nThese counts come from confirmed record assessments and are reported only in aggregate.\nThe table excludes the affected reviews.\nLimits are one-sided 95% lower confidence limits.\nThis sensitivity analysis used a modified assessment procedure conditional on Jev's misses.")

    sub1 = unique([row for row in read_csv(root, POSTHOC + "p4g/p4g_61.csv") if row["definition"] == "broad_confirmed_count"])
    sub2 = unique([row for row in read_csv(root, POSTHOC + "p4g-vembye/p4g_vembye.csv") if row["definition"] == "broad_confirmed_count" and row["group"] == "subgroup"])
    misses = [int(sub2["records"]) - int(sub2["human_pair_union"]), int(sub2["records"]) - int(sub2["jev_positive"]), int(sub2["human_votes"]) - int(sub2["human_single_or_jev"])]
    facts["subpopulation"] = (int(sub1["records"]), int(sub1["reviews"]), int(sub2["records"]), int(sub2["reviews"]), *misses)
    add(10, "Unnamed-subpopulation reports (test and real-decision reviews)", ["Dataset", "Unnamed-subpopulation reports", "Reviews"], [["Test reviews", sub1["records"], sub1["reviews"]], ["Real-decision reviews", sub2["records"], sub2["reviews"]]], "The counts use the confirmed broad definition.\nIn the test reviews, we examined 66 Jev misses judged not excludable from the abstract, within 79 stored misses.\nIn the real-decision reviews, we examined all 335 included reports.\nThese denominators differ.\n" + markdown(["Strategy in the real-decision reviews", "Missed unnamed-subpopulation reports", "Counting denominator"], [["Dual independent screening", misses[0], sub2["records"]], ["Jev alone", misses[1], sub2["records"]], ["Second-reviewer strategy", misses[2], sub2["human_votes"]]]) + "\n\nThe second-reviewer strategy counts both choices of the retained human.\nEach of the 69 records contributes two combinations.")

    confirmed = [json.loads(line) for line in (root / POSTHOC / "p4e/judgments_confirmed.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    kinds = Counter(kind for row in confirmed if row["applies"] for kind in set(row["kinds"]))
    facts["eligibility"] = (sum(row["applies"] for row in confirmed), kinds["outcome"])
    add(12, "Eligibility conditions not passed to Jev", ["Type of omitted condition", "Reviews"], [["Any condition", facts["eligibility"][0]], ["Outcome", kinds["outcome"]], ["Setting", kinds["setting"]], ["Other eligibility condition", kinds["other"]]], "Each review is counted once per type.\nTypes can overlap.\nCounts use the confirmed assessments of the 61 test reviews.")

    fits = {}
    for setting, folder in [("0.80", ""), ("0.98", "posthoc-sp98/")]:
        fits[setting] = {row["procedure"]: row for row in read_csv(root, EXTERNAL + folder + "analysis/re_fit.csv") if row["measure"] == "fulltext"}
    facts["specificity"] = [proportion(fits[setting][key]["re"]) for setting in ("0.80", "0.98") for key in ("s1_union_independent", "ref_dual_independent")]
    main_counts = {(row["procedure"], row["stratum"]): (row["failures"], row["fn_final"]) for row in read_csv(root, EXTERNAL + "table/judgement.csv")}
    alternative_counts = {(row["procedure"], row["stratum"]): (row["failures"], row["fn_final"]) for row in read_csv(root, EXTERNAL + "posthoc-sp98/table/judgement.csv")}
    facts["specificity_counts"] = (main_counts, alternative_counts)
    rows = []
    for key, name in PROCEDURES:
        cells = []
        for setting in ("0.80", "0.98"):
            row = fits[setting].get(key)
            if row is None:
                cells.append("Not estimated")
            else:
                cells.append(interval(row))
        rows.append([name, *cells])
    add(14, "Human specificity of 0.98", ["Strategy", "Specificity 0.80, estimate [95% CI]", "Specificity 0.98, estimate [95% CI]"], rows, "CI, confidence interval.\nEstimates are review medians from the saved random-effects models for the proportion sent to full-text assessment.\nFor audits of LLM-excluded records, this proportion counts screening-positive records found during human checking and has a different definition.\nPreset-depth reading has no full-text estimate in these analyses.\nChanging human specificity leaves the number of reviews reaching 0.95 and missed included reports unchanged.")

    strata = read_csv(root, EXTERNAL + "analysis/strata.csv")
    labels = {"r_final<20": "Fewer than 20 included reports", "r_final>=20": "20 or more included reports", "intervention": "Intervention review", "diagnostic": "Diagnostic review", "qualitative": "Qualitative review", "before_2023": "Last search before 2023", "2023_or_later": "Last search in 2023 or later"}
    rows = []
    for key, name in PROCEDURES:
        for row in strata:
            if row["procedure"] != key:
                continue
            assert int(row["successes"]) == int(row["evaluable"]) - int(row["failures"])
            lower = "Descriptive only" if positive(row["described_only"]) else limit(row["lower95"])
            rows.append([name, labels[row["stratum"]], row["evaluable"], int(row["evaluable"]) - int(row["failures"]), lower])
    add(7, "Results by the planned strata", ["Strategy", "Stratum", "Reviews evaluable", "Reviews reaching 0.95", "Lower limit"], rows, "Limits are one-sided 95% lower confidence limits for the proportion of reviews reaching sensitivity 0.95.\nStrata flagged for description only have no lower limit displayed.\nNo decision about meeting the reliability criterion is made from stratified results.\nSensitivity counts included reports by report.\nLimits that would round to 0.90 are shown to three decimals, because two decimals cannot show whether they exceed 0.90.")

    for number, filename in EXISTING.items():
        sections[number] = existing_table(tables / filename, number)

    curves = read_csv(root, POSTHOC + "p4d/p4d_curve.csv")
    threshold_rows = [row for row in curves if float(row["threshold"]) == 0.15 and row["method"] in ("jev", "jev_or_qwen")]
    assert len(threshold_rows) == 2
    facts["threshold"] = [int(row["reviews_below_095"]) for row in threshold_rows]
    assert all(int(row["evaluable"]) == TEST_REVIEWS and int(row["reviews_ge_095"]) + int(row["reviews_below_095"]) == TEST_REVIEWS for row in threshold_rows)
    threshold_lines = []
    for row in threshold_rows:
        records_sent = float(row["fulltext_share_pooled"]) * EXTERNAL61_RECORDS
        if abs(records_sent - round(records_sent)) > 1e-6:
            raise ValueError(f"Full-text share for {row['method']} does not give an integer record count: {records_sent}")
        threshold_lines.append(f"At threshold 0.15, {row['reviews_ge_095']} of the {TEST_REVIEWS} reviews reached sensitivity 0.95 with {'Jev alone' if row['method'] == 'jev' else 'LLM-only screening'}, which sent {round(records_sent):,} ({100 * round(records_sent) / EXTERNAL61_RECORDS:.1f}%) of the {EXTERNAL61_RECORDS:,} records of the 61 reviews combined to full-text assessment.")
    threshold_text = "\n".join(threshold_lines)
    figures = [("Threshold curves for LLM-only screening", "posthoc_p4d.png", "Curves show sensitivity and the proportion sent to full-text assessment as the positivity threshold changes in the test reviews.\nLLM, large language model.\n" + threshold_text + "\nThresholds were explored after the results were available.")]

    patterns = defaultdict(lambda: [0, 0.0])
    for row in read_csv(root, POSTHOC + "p3/p3b_patterns.csv"):
        key = tuple(int(row[field]) for field in ("human_a", "human_b", "jev"))
        patterns[key][0] += int(row["observed"])
        patterns[key][1] += float(row["expected_independent"])
    facts["patterns"] = patterns[(0, 0, 1)]
    pattern_table = markdown(["Human A", "Human B", "Jev", "Observed", "Expected under independence"], [[*("Caught" if value else "Missed" for value in key), values[0], f"{values[1]:.1f}"] for key, values in sorted(patterns.items())])
    loo = [row for row in read_csv(root, POSTHOC + "p3/p3a_leave_one_review_out.csv") if row["dropped_review"]]
    loo_rows = []
    facts["leave_one_out"] = {}
    for key, name in [("human_or", "Dual independent screening"), ("human_single", "One human"), ("single_or_jev", "Second-reviewer strategy"), ("any", "LLM-only screening")]:
        selected = [row for row in loo if row["rule"] == key]
        if not selected:
            continue
        values = [float(row["sensitivity"]) for row in selected]
        facts["leave_one_out"][key] = (min(values), max(values))
        loo_rows.append([name, len(selected), span(min(values), max(values), proportion)])
    figures.append(("Robustness of the real-decision reviews and the overlap of the misses", "vembye_overlap.png", "The figure compares the observed real human decisions with Jev outputs and summarizes robustness analyses in the real-decision reviews.\nThe eight patterns below are summed across reviews among included reports.\nExpected counts assume independent decisions within each review and are then summed.\nBoth humans missed 21 included reports caught by Jev, compared with 19.1 expected under independence.\n\n" + pattern_table + "\n\n" + markdown(["Strategy", "Leave-one-review-out analyses", "Pooled sensitivity, range"], loo_rows) + "\n\nEach analysis omits one review.\nFor one-human strategies, both choices of the retained human contribute to the pooled count."))
    figures.append(("Between-review variation in disagreement between Jev and the reference labels", "literal_gap.png", "Each point represents one review.\nThe horizontal axis is the proportion of included reports that Jev called negative at the threshold of 0.3.\nThe vertical axis is the proportion of records with a Jev probability of at least 0.9 that were excluded at title-and-abstract screening.\nRecords without a title-and-abstract reference label are excluded from the vertical-axis denominator.\nReviews with no strongly positive records have no vertical-axis estimate.\nThe initial definition used all Jev positives at the threshold of 0.3 for the vertical-axis denominator.\nThe plotted definition was changed after the results were available.\nThe two definitions have different denominators.\nDisagreement includes Jev's own errors and cannot separate model error from differences in interpretation of eligibility criteria."))
    gap = read_csv(root, "humanvotes-ai-20261008/analysis/literal-gap-20261026/reviews.csv")
    repo = Path(__file__).resolve().parent.parent
    humanvotes_facts = {row["review"]: row for row in read_csv(repo, "docs/humanvotes_review_facts.csv")}
    vembye_ids = [row["review"] for row in gap if row["set"] == "vembye"]
    if len(vembye_ids) != 10 or set(vembye_ids) != humanvotes_facts.keys():
        raise ValueError("Human-vote review facts do not match the ten gap reviews")
    for row in gap:
        if row["set"] == "vembye":
            row["final"] = humanvotes_facts[row["review"]]["final_inclusions"]
    gap_rows = []
    for dataset, name in [("external61", "Test reviews"), ("vembye", "Real-decision reviews")]:
        for field, denominator, definition in [
            ("broader", "final", "Included reports called negative (threshold 0.3)"),
            ("narrower", "jev_pos_ta_known", "Title-and-abstract exclusions among positives (threshold 0.3)"),
            ("narrower_strong", "strong_ta_known", "Title-and-abstract exclusions among strong positives (threshold 0.9)"),
        ]:
            selected = [row for row in gap if row["set"] == dataset and row[field] != ""]
            assert selected
            values = [float(row[field]) for row in selected]
            denominators = [int(row[denominator]) for row in selected]
            gap_rows.append([name, definition, len(selected), proportion(statistics.median(values)), span(min(values), max(values), proportion), f"{statistics.median(denominators):g}", span(min(denominators), max(denominators))])
    title, filename, caption = figures[-1]
    figures[-1] = (title, filename, caption + "\n\n" + markdown(["Dataset", "Definition", "Reviews", "Proportion, median", "Proportion, range", "Denominator per review, median", "Denominator per review, range"], gap_rows) + "\n\nDenominators are summarized across reviews with an estimate.\nThe initial and revised definitions are both shown without review identifiers.")
    text = "# Supplementary Information\n\n*Large language models as the second reviewer for de novo systematic reviews*\n\n"
    for number in range(1, 19):
        title, body = sections[number]
        text += f"## Supplementary Table S{number}. {title}\n\n{body}\n\n"
    for number, (title, filename, caption) in enumerate(figures, 1):
        text += f"## Supplementary Figure S{number}. {title}\n\n![](docs/figures/{filename})\n\n{caption}\n\n"
    return polish(text.rstrip() + "\n"), facts, warnings


def check_expected(text, facts):
    development = facts["development"]
    assert [row[1] for row in development] == [186] * 6
    assert [row[2] for row in development] == [181, 174, 185, 186, 180, 175]
    assert [row[3] for row in development[2:4]] == ["0.92", "0.99"]
    assert facts["overlap"][4:7] == ["44", "43", "0.897"]
    assert facts["overlap"][7:] == ["49", "48", "0.91"]
    assert [facts["study"][key] for key in ("s1_union_independent", "s1_union_dependent", "s3_readdepth_round3", "s4_either")] == [0, 2, 1, 4]
    assert facts["undecidable"] == (13, 9)
    assert facts["subpopulation"] == (29, 8, 69, 9, 7, 1, 0)
    assert facts["eligibility"] == (32, 22)
    assert facts["specificity"] == ["0.36", "0.38", "0.19", "0.07"]
    assert facts["specificity_counts"][0] == facts["specificity_counts"][1]
    assert facts["patterns"][0] == 21
    assert round(facts["patterns"][1], 1) == 19.1
    assert len(facts["threshold"]) == 2
    assert all(value <= 2 for value in facts["threshold"])
    assert facts["leave_one_out"]["single_or_jev"] == (1.0, 1.0)
    assert [proportion(value) for value in facts["leave_one_out"]["human_or"]] == ["0.92", "0.97"]
    headings = re.findall(r"^## Supplementary (Table|Figure) S(\d+)\.", text, re.MULTILINE)
    assert headings == [("Table", str(number)) for number in range(1, 19)] + [("Figure", str(number)) for number in range(1, 4)]
    prose = re.sub(r"!\[\]\(docs/figures/[^)]+\)", "", text)
    assert not re.search(r"Source:|SHA-256|—|\br_ta\b|\btp_final\b|[A-Za-z]:[\\/]|(?:docs|simulation|results)/|CD\d{6}|campbell_", prose)
    assert "[to be confirmed]" not in prose


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--tables", type=Path, default=Path("docs/tables"))
    parser.add_argument("--out", type=Path, default=Path("docs/supplement.md"))
    args = parser.parse_args()
    text, facts, warnings = build(args.root, args.tables)
    check_expected(text, facts)
    args.out.write_text(text, encoding="utf-8")
    print(f"Wrote {args.out}: 18 supplementary tables and 3 supplementary figures.")
    for warning in warnings:
        print(f"Unverified: {warning}")


if __name__ == "__main__":
    main()

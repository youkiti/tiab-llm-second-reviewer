# Supplementary Information

*Large language models as the second reviewer for de novo systematic reviews*

## Supplementary Table S1. Results of the screening strategies in the 186 development reviews

| Strategy | Reviews evaluable for sensitivity | Reviews reaching 0.95 | Human effort, median |
| --- | --- | --- | --- |
| Second-reviewer strategy (independent errors) | 186 | 181 | 0.50 |
| Second-reviewer strategy (correlated errors) | 186 | 174 | 0.50 |
| Audit of LLM-excluded records (positives first) | 186 | 185 | 0.92 |
| Audit of LLM-excluded records (prevalence-guided) | 186 | 186 | 0.99 |
| Preset-depth reading (cross-validated) | 186 | 180 | 0.36 |
| LLM-only screening | 186 | 175 | 0.00 |

LLM, large language model.
Sensitivity counts included reports by report.
The three development reviews without included reports are excluded.
Human effort is relative to two humans reading every record.
The preset-depth reading result combines the three held-out folds, with a rule fitted outside each fold.
These data were used for development.

## Supplementary Table S2. Sensitivity and share of records sent to full-text assessment, typical-review estimates (61 test reviews)

| Strategy | Human decisions | Sensitivity, typical-review estimate [95% CI] | Share of records sent to full-text assessment, typical-review estimate [95% CI] |
| --- | --- | --- | --- |
| 1. One human + LLM, each reading every record (second-reviewer strategy) | Simulated, independent errors | 1.00 [0.99, 1.00] | 0.36 [0.33, 0.39] |
| 1. One human + LLM, each reading every record (second-reviewer strategy) | Simulated, correlated errors | 0.99 [0.98, 0.99] | 0.33 [0.30, 0.35] |
| 2a. Audit of LLM-excluded records (positives first) | Recorded labels, taken as error-free | pooled 1.00 | † |
| 2b. Audit of LLM-excluded records (prevalence-guided) | Recorded labels, taken as error-free | pooled 1.00 | † |
| 3. Preset-depth reading (shallow) | Recorded labels, taken as error-free | 0.99 [0.98, 1.00] | not computed |
| 3. Preset-depth reading (intermediate) | Recorded labels, taken as error-free | 1.00 [0.99, 1.00] | not computed |
| 3. Preset-depth reading (deep) | Recorded labels, taken as error-free | 1.00 [0.99, 1.00]‡ | not computed |
| 4. LLM-only screening (Jev or Qwen) | None | 0.99 [0.98, 1.00] | 0.19 [0.15, 0.23] |
| Comparator: two humans (dual independent screening) | Simulated, independent errors | pooled 0.98 | 0.38 [0.37, 0.38] |
| Comparator: two humans (dual independent screening) | Simulated, correlated errors | pooled 0.97 | 0.36 [0.35, 0.36] |
| Comparator: Jev alone | None | 0.98 [0.97, 0.99] | 0.16 [0.13, 0.20] |
| Comparator: Qwen alone | None | 0.98 [0.97, 0.99] | 0.13 [0.11, 0.17] |

The rows are those of Table 2.
Typical-review estimates come from random-effects models across reviews.

The typical-review estimate of sensitivity rounds to 1.00 for most strategies because most reviews had no miss.

Human title-and-abstract decisions in strategy 1 and in the two-human comparator were simulated with sensitivity 0.87 and specificity 0.80 for each human.
Strategies 2a, 2b and 3 assume error-free human checking.

Pooled values are shown where the review-level model could not be estimated reliably (few reviews with a miss, or between-review variance estimated as zero).
Values rounded to 1.00 can still be below one.

‡ Footnote to the sensitivity marked ‡ (deep preset-depth reading in this table): the model estimate lies at the boundary of the parameter space and should not be read as a summary.

† Footnote to the share of records sent to full-text assessment for strategies 2a and 2b: human checking found screening-positive records in 0.02 [0.01, 0.03] of all records, a quantity not comparable with the other rows.

LLM-only screening: records flagged by Jev or Qwen proceed to full-text assessment.
Second-reviewer strategy: one human + Jev.

Jev: LLM-based judging model (jev-1.13.0).
Qwen: Qwen3.8 27B, an open-weight LLM.

## Supplementary Table S3. Human errors coinciding within studies

| Strategy | Human error assumptions | Within-study errors | Counting unit | Simulation runs | Proportion meeting the reliability criterion | Reviews reaching 0.95, median | Range | Missed included reports or studies, mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Second-reviewer strategy | Independent errors | Independent across reports | Report | 200 | 0.865 | 60 | 56–61 | 10.14 |
| Second-reviewer strategy | Independent errors | Independent across reports | Study | 200 | 0.995 | 61 | 58–61 | 5.49 |
| Dual independent screening | Independent errors | Independent across reports | Report | 200 | 0.025 | 55 | 46–61 | 44.33 |
| Dual independent screening | Independent errors | Independent across reports | Study | 200 | 0.155 | 56 | 51–61 | 24.40 |
| Second-reviewer strategy | Independent errors | Fully shared within studies | Report | 200 | 0.945 | 60 | 58–61 | 10.38 |
| Second-reviewer strategy | Independent errors | Fully shared within studies | Study | 200 | 1.000 | 61 | 59–61 | 5.83 |
| Dual independent screening | Independent errors | Fully shared within studies | Report | 200 | 0.065 | 56 | 49–60 | 42.34 |
| Dual independent screening | Independent errors | Fully shared within studies | Study | 200 | 0.060 | 55 | 48–60 | 30.54 |
| Second-reviewer strategy | Independent errors | Half shared within studies | Report | 200 | 0.920 | 60 | 57–61 | 10.24 |
| Second-reviewer strategy | Independent errors | Half shared within studies | Study | 200 | 1.000 | 61 | 59–61 | 5.62 |
| Dual independent screening | Independent errors | Half shared within studies | Report | 200 | 0.070 | 55 | 46–61 | 43.12 |
| Dual independent screening | Independent errors | Half shared within studies | Study | 200 | 0.150 | 56 | 50–60 | 24.25 |
| Second-reviewer strategy | Correlated errors | Half shared within studies | Report | 200 | 0.100 | 57 | 52–60 | 33.17 |
| Second-reviewer strategy | Correlated errors | Half shared within studies | Study | 200 | 0.750 | 59 | 57–61 | 17.11 |
| Dual independent screening | Correlated errors | Half shared within studies | Report | 200 | 0.000 | 49 | 39–57 | 77.97 |
| Dual independent screening | Correlated errors | Half shared within studies | Study | 200 | 0.005 | 53 | 43–59 | 42.06 |
| Second-reviewer strategy | Correlated errors | Fully shared within studies | Report | 200 | 0.170 | 57 | 51–61 | 32.72 |
| Second-reviewer strategy | Correlated errors | Fully shared within studies | Study | 200 | 0.665 | 59 | 56–61 | 17.32 |
| Dual independent screening | Correlated errors | Fully shared within studies | Report | 200 | 0.000 | 49 | 41–55 | 77.64 |
| Dual independent screening | Correlated errors | Fully shared within studies | Study | 200 | 0.000 | 52 | 44–58 | 45.34 |
| Second-reviewer strategy | Correlated errors | Independent across reports | Report | 200 | 0.095 | 56 | 52–60 | 33.13 |
| Second-reviewer strategy | Correlated errors | Independent across reports | Study | 200 | 0.700 | 59 | 56–61 | 16.84 |
| Dual independent screening | Correlated errors | Independent across reports | Report | 200 | 0.000 | 49 | 41–58 | 78.19 |
| Dual independent screening | Correlated errors | Independent across reports | Study | 200 | 0.005 | 53 | 47–59 | 41.33 |

Human sensitivity was 0.87 and specificity was 0.80.
Each row summarizes repeated simulations under the stated assumption about errors shared by reports of the same study.
The reliability criterion uses the one-sided 95% lower confidence limit for the proportion of reviews reaching sensitivity 0.95.
Proportions meeting the reliability criterion are shown to three decimals because, with 200 simulation runs, each is a multiple of 0.005.

## Supplementary Table S4. Strategies 2 and 3 with the same imperfect human as strategy 1

| Setting | Strategy | Reviews reaching 0.95 | Missed included reports | Pooled sensitivity | Human effort, median |
| --- | --- | --- | --- | --- | --- |
| Sensitivity 0.87, specificity 0.80, independent errors | Audit of LLM-excluded records (positives first) | 13 | 341 | 0.87 | 0.50 |
| Sensitivity 0.87, specificity 0.80, independent errors | Audit of LLM-excluded records (prevalence-guided) | 13 | 341 | 0.87 | 0.50 |
| Sensitivity 0.87, specificity 0.80, independent errors | Preset-depth reading (shallow) | 13 | 378 | 0.86 | 0.10 |
| Sensitivity 0.87, specificity 0.80, independent errors | Preset-depth reading (intermediate) | 12 | 354 | 0.87 | 0.14 |
| Sensitivity 0.87, specificity 0.80, independent errors | Preset-depth reading (deep) | 12 | 352 | 0.87 | 0.19 |
| Sensitivity 0.87, specificity 0.80, correlated errors | Audit of LLM-excluded records (positives first) | 13 | 355 | 0.86 | 0.50 |
| Sensitivity 0.87, specificity 0.80, correlated errors | Audit of LLM-excluded records (prevalence-guided) | 13 | 355 | 0.86 | 0.50 |
| Sensitivity 0.87, specificity 0.80, correlated errors | Preset-depth reading (shallow) | 12 | 379 | 0.86 | 0.10 |
| Sensitivity 0.87, specificity 0.80, correlated errors | Preset-depth reading (intermediate) | 12 | 364 | 0.86 | 0.14 |
| Sensitivity 0.87, specificity 0.80, correlated errors | Preset-depth reading (deep) | 12 | 362 | 0.86 | 0.19 |
| Error-free human | Audit of LLM-excluded records (positives first) | 60 | 2 | 1.00 | 0.44 |
| Error-free human | Audit of LLM-excluded records (prevalence-guided) | 61 | 5 | 1.00 | 0.47 |
| Error-free human | Preset-depth reading (shallow) | 55 | 45 | 0.98 | 0.10 |
| Error-free human | Preset-depth reading (intermediate) | 55 | 16 | 0.99 | 0.14 |
| Error-free human | Preset-depth reading (deep) | 57 | 14 | 0.99 | 0.19 |

Effort here counts one decision per record checked by the single human.
Table 2 counts two decisions per record checked, so the error-free-human values 0.44 and 0.47 correspond to 0.87 and 0.94 in Table 2.

## Supplementary Table S5. Reviews sharing included studies

| Strategy | All reviews | Reaching 0.95 | Lower limit | Without development overlap | Reaching 0.95 | Lower limit | One per shared-study cluster | Reaching 0.95, range | Lower limit, range |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Second-reviewer strategy (independent errors) | 61 | 60 | 0.92 | 44 | 43 | 0.897 | 49 | 48 | 0.91 |
| Second-reviewer strategy (correlated errors) | 61 | 57 | 0.86 | 44 | 41 | 0.83 | 49 | 46–47 | 0.85–0.88 |
| Audit of LLM-excluded records (positives first) | 61 | 60 | 0.92 | 44 | 43 | 0.897 | 49 | 48 | 0.91 |
| Audit of LLM-excluded records (prevalence-guided) | 61 | 61 | 0.95 | 44 | 44 | 0.93 | 49 | 49 | 0.94 |
| Preset-depth reading (shallow) | 61 | 55 | 0.82 | 44 | 39 | 0.78 | 49 | 44–45 | 0.80–0.82 |
| Preset-depth reading (intermediate) | 61 | 55 | 0.82 | 44 | 38 | 0.75 | 49 | 44 | 0.80 |
| Preset-depth reading (deep) | 61 | 57 | 0.86 | 44 | 40 | 0.80 | 49 | 46 | 0.85 |
| LLM-only screening | 61 | 53 | 0.78 | 44 | 37 | 0.72 | 49 | 42–43 | 0.75–0.77 |

Limits are one-sided 95% lower confidence limits for the proportion of reviews reaching sensitivity 0.95.
The 44-review analysis excludes reviews sharing included studies with the development data.
With 44 reviews, all 44 must reach 0.95 for the lower limit to exceed 0.90.
The 49-review analysis retains one review per cluster across all 256 combinations.
Sensitivity counts reports.
Limits that would round to 0.90 are shown to three decimals, because two decimals cannot show whether they exceed 0.90.

## Supplementary Table S6. Sensitivity counted by study

| Strategy | Reviews | Reviews reaching 0.95 by report | Missed reports | Reviews reaching 0.95 by study | Missed studies |
| --- | --- | --- | --- | --- | --- |
| Second-reviewer strategy (independent errors) | 61 | 60 | 11 | 61 | 6 |
| Second-reviewer strategy (correlated errors) | 61 | 57 | 36 | 59 | 18 |
| Audit of LLM-excluded records (positives first) | 61 | 60 | 2 | 61 | 1 |
| Audit of LLM-excluded records (prevalence-guided) | 61 | 61 | 5 | 61 | 2 |
| Preset-depth reading (shallow) | 61 | 55 | 45 | 58 | 27 |
| Preset-depth reading (intermediate) | 61 | 55 | 16 | 58 | 11 |
| Preset-depth reading (deep) | 61 | 57 | 14 | 60 | 8 |
| LLM-only screening | 61 | 53 | 55 | 57 | 30 |
| Two humans (independent errors) | 61 | 55 | 51 | 56 | 32 |
| Two humans (correlated errors) | 61 | 50 | 83 | 53 | 38 |
| Jev alone | 61 | 50 | 79 | 56 | 44 |
| Qwen alone | 61 | 50 | 92 | 57 | 44 |

Reports of the same study are combined for study-level sensitivity.
A study is caught if at least one of its reports is caught.
The main analysis counts reports.
This comparison was added after the results were available.

## Supplementary Table S7. Results by the planned strata

| Strategy | Stratum | Reviews evaluable | Reviews reaching 0.95 | Lower limit |
| --- | --- | --- | --- | --- |
| Second-reviewer strategy (independent errors) | Fewer than 20 included reports | 30 | 29 | 0.85 |
| Second-reviewer strategy (independent errors) | 20 or more included reports | 31 | 31 | 0.91 |
| Second-reviewer strategy (independent errors) | Intervention review | 53 | 52 | 0.91 |
| Second-reviewer strategy (independent errors) | Diagnostic review | 4 | 4 | Descriptive only |
| Second-reviewer strategy (independent errors) | Qualitative review | 4 | 4 | Descriptive only |
| Second-reviewer strategy (independent errors) | Last search before 2023 | 19 | 19 | 0.85 |
| Second-reviewer strategy (independent errors) | Last search in 2023 or later | 42 | 41 | 0.89 |
| Second-reviewer strategy (correlated errors) | Fewer than 20 included reports | 30 | 29 | 0.85 |
| Second-reviewer strategy (correlated errors) | 20 or more included reports | 31 | 28 | 0.77 |
| Second-reviewer strategy (correlated errors) | Intervention review | 53 | 49 | 0.84 |
| Second-reviewer strategy (correlated errors) | Diagnostic review | 4 | 4 | Descriptive only |
| Second-reviewer strategy (correlated errors) | Qualitative review | 4 | 4 | Descriptive only |
| Second-reviewer strategy (correlated errors) | Last search before 2023 | 19 | 18 | 0.77 |
| Second-reviewer strategy (correlated errors) | Last search in 2023 or later | 42 | 39 | 0.83 |
| Audit of LLM-excluded records (positives first) | Fewer than 20 included reports | 30 | 29 | 0.85 |
| Audit of LLM-excluded records (positives first) | 20 or more included reports | 31 | 31 | 0.91 |
| Audit of LLM-excluded records (positives first) | Intervention review | 53 | 52 | 0.91 |
| Audit of LLM-excluded records (positives first) | Diagnostic review | 4 | 4 | Descriptive only |
| Audit of LLM-excluded records (positives first) | Qualitative review | 4 | 4 | Descriptive only |
| Audit of LLM-excluded records (positives first) | Last search before 2023 | 19 | 19 | 0.85 |
| Audit of LLM-excluded records (positives first) | Last search in 2023 or later | 42 | 41 | 0.89 |
| Audit of LLM-excluded records (prevalence-guided) | Fewer than 20 included reports | 30 | 30 | 0.905 |
| Audit of LLM-excluded records (prevalence-guided) | 20 or more included reports | 31 | 31 | 0.91 |
| Audit of LLM-excluded records (prevalence-guided) | Intervention review | 53 | 53 | 0.95 |
| Audit of LLM-excluded records (prevalence-guided) | Diagnostic review | 4 | 4 | Descriptive only |
| Audit of LLM-excluded records (prevalence-guided) | Qualitative review | 4 | 4 | Descriptive only |
| Audit of LLM-excluded records (prevalence-guided) | Last search before 2023 | 19 | 19 | 0.85 |
| Audit of LLM-excluded records (prevalence-guided) | Last search in 2023 or later | 42 | 42 | 0.93 |
| Preset-depth reading (shallow) | Fewer than 20 included reports | 30 | 28 | 0.80 |
| Preset-depth reading (shallow) | 20 or more included reports | 31 | 27 | 0.73 |
| Preset-depth reading (shallow) | Intervention review | 53 | 47 | 0.79 |
| Preset-depth reading (shallow) | Diagnostic review | 4 | 4 | Descriptive only |
| Preset-depth reading (shallow) | Qualitative review | 4 | 4 | Descriptive only |
| Preset-depth reading (shallow) | Last search before 2023 | 19 | 17 | 0.70 |
| Preset-depth reading (shallow) | Last search in 2023 or later | 42 | 38 | 0.80 |
| Preset-depth reading (intermediate) | Fewer than 20 included reports | 30 | 26 | 0.72 |
| Preset-depth reading (intermediate) | 20 or more included reports | 31 | 29 | 0.81 |
| Preset-depth reading (intermediate) | Intervention review | 53 | 47 | 0.79 |
| Preset-depth reading (intermediate) | Diagnostic review | 4 | 4 | Descriptive only |
| Preset-depth reading (intermediate) | Qualitative review | 4 | 4 | Descriptive only |
| Preset-depth reading (intermediate) | Last search before 2023 | 19 | 19 | 0.85 |
| Preset-depth reading (intermediate) | Last search in 2023 or later | 42 | 36 | 0.74 |
| Preset-depth reading (deep) | Fewer than 20 included reports | 30 | 29 | 0.85 |
| Preset-depth reading (deep) | 20 or more included reports | 31 | 28 | 0.77 |
| Preset-depth reading (deep) | Intervention review | 53 | 49 | 0.84 |
| Preset-depth reading (deep) | Diagnostic review | 4 | 4 | Descriptive only |
| Preset-depth reading (deep) | Qualitative review | 4 | 4 | Descriptive only |
| Preset-depth reading (deep) | Last search before 2023 | 19 | 18 | 0.77 |
| Preset-depth reading (deep) | Last search in 2023 or later | 42 | 39 | 0.83 |
| LLM-only screening | Fewer than 20 included reports | 30 | 26 | 0.72 |
| LLM-only screening | 20 or more included reports | 31 | 27 | 0.73 |
| LLM-only screening | Intervention review | 53 | 45 | 0.74 |
| LLM-only screening | Diagnostic review | 4 | 4 | Descriptive only |
| LLM-only screening | Qualitative review | 4 | 4 | Descriptive only |
| LLM-only screening | Last search before 2023 | 19 | 17 | 0.70 |
| LLM-only screening | Last search in 2023 or later | 42 | 36 | 0.74 |
| Two humans (independent errors) | Fewer than 20 included reports | 30 | 24 | 0.64 |
| Two humans (independent errors) | 20 or more included reports | 31 | 31 | 0.91 |
| Two humans (independent errors) | Intervention review | 53 | 49 | 0.84 |
| Two humans (independent errors) | Diagnostic review | 4 | 3 | Descriptive only |
| Two humans (independent errors) | Qualitative review | 4 | 3 | Descriptive only |
| Two humans (independent errors) | Last search before 2023 | 19 | 17 | 0.70 |
| Two humans (independent errors) | Last search in 2023 or later | 42 | 38 | 0.80 |
| Two humans (correlated errors) | Fewer than 20 included reports | 30 | 23 | 0.61 |
| Two humans (correlated errors) | 20 or more included reports | 31 | 27 | 0.73 |
| Two humans (correlated errors) | Intervention review | 53 | 44 | 0.72 |
| Two humans (correlated errors) | Diagnostic review | 4 | 3 | Descriptive only |
| Two humans (correlated errors) | Qualitative review | 4 | 3 | Descriptive only |
| Two humans (correlated errors) | Last search before 2023 | 19 | 14 | 0.52 |
| Two humans (correlated errors) | Last search in 2023 or later | 42 | 36 | 0.74 |
| Jev alone | Fewer than 20 included reports | 30 | 24 | 0.64 |
| Jev alone | 20 or more included reports | 31 | 26 | 0.69 |
| Jev alone | Intervention review | 53 | 42 | 0.68 |
| Jev alone | Diagnostic review | 4 | 4 | Descriptive only |
| Jev alone | Qualitative review | 4 | 4 | Descriptive only |
| Jev alone | Last search before 2023 | 19 | 15 | 0.58 |
| Jev alone | Last search in 2023 or later | 42 | 35 | 0.71 |
| Qwen alone | Fewer than 20 included reports | 30 | 26 | 0.72 |
| Qwen alone | 20 or more included reports | 31 | 24 | 0.62 |
| Qwen alone | Intervention review | 53 | 42 | 0.68 |
| Qwen alone | Diagnostic review | 4 | 4 | Descriptive only |
| Qwen alone | Qualitative review | 4 | 4 | Descriptive only |
| Qwen alone | Last search before 2023 | 19 | 16 | 0.64 |
| Qwen alone | Last search in 2023 or later | 42 | 34 | 0.68 |

Limits are one-sided 95% lower confidence limits for the proportion of reviews reaching sensitivity 0.95.
Strata flagged for description only have no lower limit displayed.
No decision about meeting the reliability criterion is made from stratified results.
Sensitivity counts included reports by report.
Limits that would round to 0.90 are shown to three decimals, because two decimals cannot show whether they exceed 0.90.

## Supplementary Table S8. Human effort of audits of LLM-excluded records by number of screening-positive records and by route of strategy 2a

| Screening-positive records | Strategy | Reviews in band | Human effort, median |
| --- | --- | --- | --- |
| 0–18 | 2a. Audit of LLM-excluded records (positives first) | 11 | 0.26 |
| 0–18 | 2b. Audit of LLM-excluded records (prevalence-guided) | 11 | 1.00 |
| 19–37 | 2a. Audit of LLM-excluded records (positives first) | 17 | 0.93 |
| 19–37 | 2b. Audit of LLM-excluded records (prevalence-guided) | 17 | 0.99 |
| 38–56 | 2a. Audit of LLM-excluded records (positives first) | 7 | 0.82 |
| 38–56 | 2b. Audit of LLM-excluded records (prevalence-guided) | 7 | 0.82 |
| 57+ | 2a. Audit of LLM-excluded records (positives first) | 26 | 0.80 |
| 57+ | 2b. Audit of LLM-excluded records (prevalence-guided) | 26 | 0.84 |

| Route of strategy 2a | Reviews | Human effort, median |
| --- | --- | --- |
| All records checked | 10 | 1.00 |
| Stopping test along the ranking (19 or more positives) | 42 | 0.86 |
| Stopped without a test (fewer than 19 positives, no positive in the sample) | 9 | 0.16 |

Grouping by the total number of screening-positive records in each review.
Effort is relative to two humans reading every record.

## Supplementary Table S9. Included reports that could not be judged from the title and abstract

| Strategy after excluding affected reviews | Reviews | Reviews reaching 0.95 | Lower limit | Reliability criterion |
| --- | --- | --- | --- | --- |
| Second-reviewer strategy (independent errors) | 52 | 51 | 0.91 | Met the reliability criterion |
| Second-reviewer strategy (correlated errors) | 52 | 48 | 0.83 | Did not meet the reliability criterion |
| Audit of LLM-excluded records (positives first) | 52 | 51 | 0.91 | Met the reliability criterion |
| Audit of LLM-excluded records (prevalence-guided) | 52 | 52 | 0.94 | Met the reliability criterion |
| Preset-depth reading (shallow) | 52 | 46 | 0.78 | Did not meet the reliability criterion |
| Preset-depth reading (intermediate) | 52 | 48 | 0.83 | Did not meet the reliability criterion |
| Preset-depth reading (deep) | 52 | 50 | 0.88 | Did not meet the reliability criterion |
| LLM-only screening | 52 | 45 | 0.76 | Did not meet the reliability criterion |

There were 13 inclusions not decidable from the title and abstract across 9 reviews. Twelve of the 13 were secondary reports of included studies.
These counts come from confirmed record assessments and are reported only in aggregate.
The table excludes the affected reviews.
Limits are one-sided 95% lower confidence limits.
Included reports that could not be judged from the title and abstract were assessed among the included reports that Jev missed.
Two steps departed from the written assessment procedure.
An LLM read each record before the first author assessed it, and two categories of the first step (not applicable and insufficient information) were merged, so the number with insufficient information cannot be shown separately.

## Supplementary Table S10. Unnamed-subpopulation reports (test and real-decision reviews)

| Dataset | Unnamed-subpopulation reports | Reviews |
| --- | --- | --- |
| Test reviews | 29 | 8 |
| Real-decision reviews | 69 | 9 |

The counts use the confirmed broad definition.
In the test reviews, we examined 66 Jev misses judged not excludable from the abstract, within 79 stored misses.
In the real-decision reviews, we examined all 335 included reports.
These denominators differ.

| Strategy in the real-decision reviews | Missed unnamed-subpopulation reports | Counting denominator |
| --- | --- | --- |
| Dual independent screening | 7 | 69 |
| Jev alone | 1 | 69 |
| Second-reviewer strategy | 0 | 138 |

The second-reviewer strategy counts both choices of the retained human.
Each of the 69 records contributes two combinations.

## Supplementary Table S11. Study design of studies still missed (study-level count)

| Required design (criterion quote) | Studies read | Studies whose design matches |
| --- | --- | --- |
| we included parallel‐arm individual‐ and cluster‐randomised controlled trials (RCTs) that had an active weight‐reducing intervention phase of at least 12 weeks | 4 | 4 |
| We included RCTs. | 10 | 10 |
| We included published and unpublished placebo‐controlled trials with random allocation to the experimental and control groups. | 1 | 1 |
| We included retrospective and prospective cohort studies. | 6 | 6 |
| We included retrospective and prospective cohort studies. | 10 | 10 |

Study-level readings. Secondary reports of included studies count as one study.
Criterion quotes longer than 160 characters are truncated to 159 characters and an ellipsis.

## Supplementary Table S12. Eligibility conditions not passed to Jev

| Type of omitted condition | Reviews |
| --- | --- |
| Any condition | 32 |
| Outcome | 22 |
| Setting | 2 |
| Other eligibility condition | 10 |

Each review is counted once per type.
Types can overlap.
Counts use the confirmed assessments of the 61 test reviews.

## Supplementary Table S13. Jev rerun with the full eligibility criteria

| Set of records | n | Reviews | Positive A | Positive C | Rescued | Lost | Share difference C − A [low, high] |
| --- | --- | --- | --- | --- | --- | --- | --- |
| All included reports | 2,629 | 61 | 2,549 | 2,541 | 10 | 18 | −0.003 [−0.009, 0.002] |
| Omitted sections contain eligibility conditions | 1,647 | 32 | 1,601 | 1,591 | 6 | 16 | −0.006 [−0.016, 0.000] |
| Omitted sections contain no eligibility conditions | 982 | 29 | 948 | 950 | 4 | 2 | 0.002 [−0.003, 0.007] |
| Stored negatives | 79 | 22 | 3 | 11 | 9 | 1 | 0.101 [0.038, 0.179] |

| Records that are not included reports | n | Share positive A | Share positive C | Difference C − A [low, high] |
| --- | --- | --- | --- | --- |
| Screening-positive record | 500 | 0.70 | 0.70 | 0.000 [−0.033, 0.036] |
| Title-and-abstract negative | 500 | 0.08 | 0.09 | 0.010 [−0.002, 0.025] |

Rerunning the same criteria changed the classification of 7 of the 2,629 included reports.

A = criteria as originally given.
C = full criteria.
Rescued = A negative to C positive. Lost = A positive to C negative.
Intervals use the existing review-level bootstrap results.

Differences are shown to three decimals because they are small.

## Supplementary Table S14. Human specificity of 0.98

| Strategy | Specificity 0.80, estimate [95% CI] | Specificity 0.98, estimate [95% CI] |
| --- | --- | --- |
| Second-reviewer strategy (independent errors) | 0.36 [0.33, 0.39] | 0.19 [0.16, 0.23] |
| Second-reviewer strategy (correlated errors) | 0.33 [0.30, 0.35] | 0.19 [0.15, 0.23] |
| Audit of LLM-excluded records (positives first) | 0.02 [0.01, 0.03] | 0.02 [0.01, 0.03] |
| Audit of LLM-excluded records (prevalence-guided) | 0.02 [0.01, 0.03] | 0.02 [0.01, 0.03] |
| Preset-depth reading (shallow) | Not estimated | Not estimated |
| Preset-depth reading (intermediate) | Not estimated | Not estimated |
| Preset-depth reading (deep) | Not estimated | Not estimated |
| LLM-only screening | 0.19 [0.15, 0.23] | 0.19 [0.15, 0.23] |
| Two humans (independent errors) | 0.38 [0.37, 0.38] | 0.07 [0.06, 0.08] |
| Two humans (correlated errors) | 0.36 [0.35, 0.36] | 0.07 [0.06, 0.08] |
| Jev alone | 0.16 [0.13, 0.20] | 0.16 [0.13, 0.20] |
| Qwen alone | 0.13 [0.11, 0.17] | 0.13 [0.11, 0.17] |

CI, confidence interval.
Estimates are review medians from the saved random-effects models for the proportion sent to full-text assessment.
For audits of LLM-excluded records, this proportion counts screening-positive records found during human checking and has a different definition.
Preset-depth reading has no full-text estimate in these analyses.
Changing human specificity leaves the number of reviews reaching 0.95 and missed included reports unchanged.

## Supplementary Table S15. Jev rerun with one general sentence on subpopulations added to the criteria

**Unnamed-subpopulation reports in the 61 reviews (29 records, all negative in the stored run)**

| Condition | Positive (of 29) |
|---|---:|
| Stored output | 0 |
| A | 3 |
| B | 6 |

Paired A and B: 3 rescued (A negative, B positive), 0 lost.
Difference in share positive, B − A: +0.10 [review-level bootstrap 95% interval +0.02, +0.27]. Noise: rerunning the same criteria moved 7 of 66 records in this set and 1 of 335 in the real-decision reviews across 0.3, all from negative to positive.

**Real-decision reviews, included reports (335 records)**

| Set | n | A positive | B positive | Lost under B |
|---|---:|---:|---:|---:|
| Subpopulation type (broad definition) | 69 | 69 | 65 | 4 |
| Subpopulation type (narrow definition) | 17 | 17 | 17 | 0 |
| Other included reports | 266 | 265 | 262 | 3 |
| All | 335 | 334 | 327 | 7 |

**Records that are not included reports (real-decision reviews, 1,000 records, 500 per stratum)**

| Title-and-abstract label | n | Share positive, A | Share positive, B | B − A [95% interval] |
|---|---:|---:|---:|---|
| Positive | 500 | 0.72 | 0.69 | −0.026 [−0.079, +0.006] |
| Negative | 500 | 0.13 | 0.13 | −0.002 [−0.015, +0.010] |

Differences are shown to three decimals because they are small.

A = the original long criteria, rerun.
B = the same criteria with one sentence added: studies whose participants all belong to a subpopulation of the review's population are included even when the subpopulation is not named in the criteria.
Jev (jev-1.13.0), threshold 0.3. 1,401 records × 2 conditions, all outputs valid.
Plan fixed before any request.

## Supplementary Table S16. Re-reading disagreements by the same human (assumed probabilities, real-decision reviews)

| Strategy | Probability of retaining an included report | Probability of retaining another record | Expected missed included reports (of 335, per human) | Expected sensitivity | Expected reviews reaching the target (of 10) | Share sent to full text | Human effort |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Two humans (union) | Not applicable | Not applicable | 21 | 0.94 | 8 | 0.07 | 1.00 |
| Second-reviewer strategy, no re-reading | Not applicable | Not applicable | 0 | 1.00 | 10 | 0.17 | 0.50 |
| Same-human re-reading | 0.75 | 0.05 | 15.9 | 0.95 | 7.16 | 0.05 | 0.56 |
| Same-human re-reading | 0.75 | 0.10 | 15.9 | 0.95 | 7.16 | 0.06 | 0.56 |
| Same-human re-reading | 0.75 | 0.25 | 15.9 | 0.95 | 7.16 | 0.08 | 0.56 |
| Same-human re-reading | 0.75 | 0.50 | 15.9 | 0.95 | 7.16 | 0.11 | 0.56 |
| Same-human re-reading | 0.85 | 0.05 | 9.5 | 0.97 | 8.47 | 0.06 | 0.56 |
| Same-human re-reading | 0.85 | 0.10 | 9.5 | 0.97 | 8.47 | 0.06 | 0.56 |
| Same-human re-reading | 0.85 | 0.25 | 9.5 | 0.97 | 8.47 | 0.08 | 0.56 |
| Same-human re-reading | 0.85 | 0.50 | 9.5 | 0.97 | 8.47 | 0.11 | 0.56 |
| Same-human re-reading | 0.95 | 0.05 | 3.2 | 0.99 | 9.65 | 0.06 | 0.56 |
| Same-human re-reading | 0.95 | 0.10 | 3.2 | 0.99 | 9.65 | 0.06 | 0.56 |
| Same-human re-reading | 0.95 | 0.25 | 3.2 | 0.99 | 9.65 | 0.08 | 0.56 |
| Same-human re-reading | 0.95 | 0.50 | 3.2 | 0.99 | 9.65 | 0.11 | 0.56 |
| Same-human re-reading | 1.00 | 0.05 | 0.0 | 1.00 | 10.00 | 0.06 | 0.56 |
| Same-human re-reading | 1.00 | 0.10 | 0.0 | 1.00 | 10.00 | 0.06 | 0.56 |
| Same-human re-reading | 1.00 | 0.25 | 0.0 | 1.00 | 10.00 | 0.08 | 0.56 |
| Same-human re-reading | 1.00 | 0.50 | 0.0 | 1.00 | 10.00 | 0.11 | 0.56 |

Re-reading: the same human re-reads records that the human excluded and the LLM (Jev) flagged positive, and keeps each included report and each other record with the probabilities in the table, which are assumed values.
Values are averaged over the two humans.

Human effort is relative to two humans reading every record. The no-re-reading reference counts one decision per record, and re-reading adds a decision for each disagreement checked again.

## Supplementary Table S17. An open-weight judging model (Decision 2.0 Lux 9B) against Jev on seven development reviews

| Measure | Jev | Lux 9B | Qwen3.8 27B | DeepSeek V4.1 Flash |
|---|---:|---:|---:|---:|
| Pooled sensitivity (included reports) | 0.95 | 0.98 | 0.96 | 0.94 |
| Difference from Jev [95% interval] | ref. | +0.024 [−0.012, +0.059] | +0.010 [0.000, +0.021] | −0.014 [−0.062, +0.012] |
| Included reports missed (of 209) | 10 | 5 | 8 | 13 |
| Reviews with sensitivity ≥ 0.95 (of 7) | 5 | 6 | 5 | 4 |
| Pooled recall (title-and-abstract labels) | 0.86 | 0.87 | 0.87 | 0.77 |
| Difference from Jev [95% interval] | ref. | +0.010 [−0.003, +0.029] | +0.015 [−0.037, +0.043] | −0.085 [−0.163, −0.012] |
| Screening-positive records missed (of 412) | 58 | 54 | 52 | 93 |
| Records sent to human checking | 4,418 | 3,762 | 4,411 | 2,372 |
| Ratio to Jev | ref. | 0.85 | 1.00 | 0.54 |
| Median AUC per review | 1.00 | 0.99 | 0.98 | 0.99 |
| Agreement with Jev (κ, all records) | ref. | 0.64 | 0.69 | 0.54 |

Differences are shown to three decimals because they are small.
Intervals are review-level bootstrap intervals (2,000 resamples).
With seven reviews they are unstable. Read the counts first.
An interval that crosses 0 does not show equivalence or non-inferiority.
Jev's 10 missed included reports all fall in two reviews. In the full 30 reviews Jev's pooled sensitivity was 0.98, so these seven reviews are not representative of the 30.

Planned on 8 October 2026, after the protocol was fixed.
Seven of the 30 fixed development reviews, chosen before any request by a seeded shuffle and a cap of 38,000 records: 37,215 records, 209 included reports, 412 screening-positive records.
Long criteria, prompt v1.13, threshold 0.3, one run per record.
Lux 9B (served by inference.sh): 37,212 valid outputs, 3 without output (over the 16,384-token input limit, counted as sent to human checking), 0 failures.
Jev, Qwen3.8 27B and DeepSeek V4.1 Flash use their stored outputs from the development experiment, restricted to the same seven reviews.
This comparison is not part of either evaluation and does not change the four strategies.

## Supplementary Table S18. Arithmetic for active learning: a perfect ranking with the spend stopping test (development data, 189 reviews)

| Stopping level / band | Reviews | Share read, median [Q1–Q3] | One-human effort, median | Sample size, median |
| --- | --- | --- | --- | --- |
| First spend test (level 0.025) | 189 | 0.84 [0.60–0.88] | 0.42 | 1,046 |
| First spend test (level 0.025): positives 0–18 | 44 | 0.98 | Not applicable | Not applicable |
| First spend test (level 0.025): positives 19–37 | 51 | 0.84 | Not applicable | Not applicable |
| First spend test (level 0.025): positives 38–56 | 27 | 0.71 | Not applicable | Not applicable |
| First spend test (level 0.025): positives 57+ | 67 | 0.52 | Not applicable | Not applicable |
| Single test (level 0.05) | 189 | 0.78 [0.53–0.84] | 0.39 | 932 |
| Single test (level 0.05): positives 0–18 | 44 | 0.95 | Not applicable | Not applicable |
| Single test (level 0.05): positives 19–37 | 51 | 0.78 | Not applicable | Not applicable |
| Single test (level 0.05): positives 38–56 | 27 | 0.64 | Not applicable | Not applicable |
| Single test (level 0.05): positives 57+ | 67 | 0.47 | Not applicable | Not applicable |

| Stopping level | Specificity | No-false-positive probability, median | Reviews with probability > 0.5 |
| --- | --- | --- | --- |
| First spend test (level 0.025) | 0.800 | 4e−102 | 1 |
| First spend test (level 0.025) | 0.980 | 7e−10 | 2 |
| First spend test (level 0.025) | 0.995 | 0.005 | 21 |
| Single test (level 0.05) | 0.800 | 5e−91 | 1 |
| Single test (level 0.05) | 0.980 | 7e−09 | 2 |
| Single test (level 0.05) | 0.995 | 0.009 | 25 |

Arithmetic under a perfect ranking, reproduced from the manifest summary.
The first spend test is made at level 0.025. The single test is one unspent test at level 0.05.
Band rows show medians only.

Human effort counts one decision per record read relative to two humans reading every record.
Small probabilities use scientific notation with one significant digit.

## Supplementary Figure S1. Threshold curves for LLM-only screening

![](docs/figures/posthoc_p4d.png)

Test reviews. Left: number of reviews reaching 0.95 sensitivity at each threshold. Right: share of records sent to full-text assessment, with the records of the 61 reviews combined (pooled). The dotted line marks the threshold of the main analysis, and the dashed line marks the 59 reviews that the reliability criterion requires.
LLM, large language model.
At threshold 0.15, 60 of the 61 reviews reached sensitivity 0.95 with Jev alone, which sent 142,775 (37.2%) of the 383,511 records of the 61 reviews combined to full-text assessment.
At threshold 0.15, 60 of the 61 reviews reached sensitivity 0.95 with LLM-only screening, which sent 144,151 (37.6%) of the 383,511 records of the 61 reviews combined to full-text assessment.
Thresholds were explored after the results were available.

## Supplementary Figure S2. Robustness of the real-decision reviews and the overlap of the misses

![](docs/figures/vembye_overlap.png)

The figure shows observed and expected counts for each combination of reviewers in the real-decision reviews.
The eight patterns below are summed across reviews among included reports.
Expected counts assume independent decisions within each review and are then summed.
Both humans missed 21 included reports caught by Jev, compared with 19.1 expected under independence.

| Human A | Human B | Jev | Observed | Expected under independence |
| --- | --- | --- | --- | --- |
| Missed | Missed | Missed | 0 | 0.1 |
| Missed | Missed | Caught | 21 | 19.1 |
| Missed | Caught | Missed | 0 | 0.2 |
| Missed | Caught | Caught | 42 | 43.6 |
| Caught | Missed | Missed | 0 | 0.2 |
| Caught | Missed | Caught | 43 | 44.6 |
| Caught | Caught | Missed | 2 | 1.6 |
| Caught | Caught | Caught | 227 | 225.6 |

| Strategy | Leave-one-review-out analyses | Pooled sensitivity, range |
| --- | --- | --- |
| Dual independent screening | 10 | 0.92–0.97 |
| One human | 10 | 0.79–0.85 |
| Second-reviewer strategy | 10 | 1.00 |

Each analysis omits one review.
For one-human strategies, both choices of the retained human contribute to the pooled count.

## Supplementary Figure S3. Between-review variation in disagreement between Jev and the reference labels

![](docs/figures/literal_gap.png)

Each point represents one review.
The horizontal axis is the proportion of included reports that Jev called negative at the threshold of 0.3.
The vertical axis is the proportion of records with a Jev probability of at least 0.9 that were excluded at title-and-abstract screening.
Records without a title-and-abstract reference label are excluded from the vertical-axis denominator.
Reviews with no strongly positive records have no vertical-axis estimate.
The initial definition used all Jev positives at the threshold of 0.3 for the vertical-axis denominator.
The plotted definition was changed after the results were available.
The two definitions have different denominators.
Disagreement includes Jev's own errors and cannot separate model error from differences in interpretation of eligibility criteria.

| Dataset | Definition | Reviews | Proportion, median | Proportion, range | Denominator per review, median | Denominator per review, range |
| --- | --- | --- | --- | --- | --- | --- |
| Test reviews | Included reports called negative (threshold 0.3) | 61 | 0.00 | 0.00–0.50 | 20 | 2–296 |
| Test reviews | Title-and-abstract exclusions among positives (threshold 0.3) | 61 | 0.86 | 0.39–0.99 | 403 | 15–3,810 |
| Test reviews | Title-and-abstract exclusions among strong positives (threshold 0.9) | 59 | 0.25 | 0.00–1.00 | 16 | 1–164 |
| Real-decision reviews | Included reports called negative (threshold 0.3) | 10 | 0.00 | 0.00–0.17 | 39.5 | 6–148 |
| Real-decision reviews | Title-and-abstract exclusions among positives (threshold 0.3) | 10 | 0.74 | 0.53–0.94 | 1174.5 | 312–3,130 |
| Real-decision reviews | Title-and-abstract exclusions among strong positives (threshold 0.9) | 9 | 0.00 | 0.00–0.75 | 3 | 1–34 |

Denominators are summarized across reviews with an estimate.
The initial and revised definitions are both shown without review identifiers.

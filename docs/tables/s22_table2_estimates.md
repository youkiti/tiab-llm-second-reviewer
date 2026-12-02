# Table S18: Sensitivity and share of records sent to full-text assessment, typical-review estimates (evaluation 1, 61 test reviews)

| Strategy | Human decisions | Sensitivity, typical-review estimate [95% CI] | Share of records sent to full-text assessment, typical-review estimate [95% CI] |
| --- | --- | --- | --- |
| 1. One human + LLM, each reading every record (second-reviewer strategy) | Simulated, independent errors | 1.00 [0.99, 1.00] | 0.36 [0.33, 0.39] |
| 1. One human + LLM, each reading every record (second-reviewer strategy) | Simulated, correlated errors | 0.99 [0.98, 0.99] | 0.33 [0.30, 0.35] |
| 2a. Positives-first audit of LLM-negative records | Recorded labels, taken as error-free | pooled 1.00 | † |
| 2b. Prevalence-guided audit of LLM-negative records | Recorded labels, taken as error-free | pooled 1.00 | † |
| 3. Humans read the LLM's ranking to a preset depth (rule 1) | Recorded labels, taken as error-free | 0.99 [0.98, 1.00] | not computed |
| 3. Humans read the LLM's ranking to a preset depth (rule 2) | Recorded labels, taken as error-free | 1.00 [0.99, 1.00] | not computed |
| 3. Humans read the LLM's ranking to a preset depth (rule 3) | Recorded labels, taken as error-free | 1.00 [0.99, 1.00]‡ | not computed |
| 4. LLM-only screening (Jev or Qwen) | None | 0.99 [0.98, 1.00] | 0.19 [0.15, 0.23] |
| Comparator: two humans (dual independent screening) | Simulated, independent errors | pooled 0.98 | 0.38 [0.37, 0.38] |
| Comparator: two humans (dual independent screening) | Simulated, correlated errors | pooled 0.97 | 0.36 [0.35, 0.36] |
| Comparator: Jev alone | None | 0.98 [0.97, 0.99] | 0.16 [0.13, 0.20] |
| Comparator: Qwen alone | None | 0.98 [0.97, 0.99] | 0.13 [0.11, 0.17] |

The rows are those of Table 2. Typical-review estimates come from random-effects models across reviews.

The typical-review estimate of sensitivity rounds to 1.00 for most strategies because most reviews had no miss.

Human title-and-abstract decisions in strategy 1 and in the two-human comparator were simulated with sensitivity 0.87 and specificity 0.80 for each human. Strategies 2a, 2b and 3 assume error-free human checking.

Pooled values are shown where the review-level model could not be estimated reliably (few reviews with a miss, or between-review variance estimated as zero). Values rounded to 1.00 can still be below one.

‡ Footnote to the sensitivity marked ‡ (preset-depth rule 3 in this table): the model estimate lies at the boundary of the parameter space and should not be read as a summary.

† Footnote to the share of records sent to full-text assessment for strategies 2a and 2b: human checking found screening-positive records in 0.02 [0.01, 0.03] of all records, a quantity not comparable with the other rows.

LLM-only screening: records flagged by Jev or Qwen proceed to full-text assessment. Second-reviewer strategy: one human + Jev.

Jev: LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B, an open-weight LLM.

Source: external61-20261008/table/judgement.csv (SHA-256 c41819ce7395); external61-20261008/analysis/re_fit.csv (SHA-256 313ee4fd97c8); external61-20261008/analysis/descriptive.csv (SHA-256 75c115c49132)

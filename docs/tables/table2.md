# Table 2: The four strategies against the criterion (evaluation 1, 61 test reviews)

| Strategy | Setting | Reviews below 0.95 (of 61) | One-sided 95% lower confidence limit | Criterion met | Human effort, median [IQR] | Final inclusions caught, n/N | Sensitivity, review-level median estimate [95% CI] | Missed final inclusions, total (reviews with a miss) | Share of records that were candidates for full-text assessment, review-level median estimate [95% CI] |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Second-reviewer strategy (independent errors) | 1 | 0.92 | Yes | 0.50 [0.50, 0.50] | 2,618/2,629 | 1.00 [0.99, 1.00] | 11 (8) | 0.36 [0.33, 0.39] |
| 1 | Second-reviewer strategy (correlated errors) | 4 | 0.86 | No | 0.50 [0.50, 0.50] | 2,593/2,629 | 0.99 [0.98, 0.99] | 36 (16) | 0.33 [0.30, 0.35] |
| 2a | Hybrid audit | 1 | 0.92 | Yes | 0.87 [0.69, 0.97] | 2,627/2,629 | pooled 1.00 | 2 (2) | † |
| 2b | Adaptive audit | 0 | 0.95 | Yes | 0.94 [0.83, 1.00] | 2,624/2,629 | pooled 1.00 | 5 (3) | † |
| 3 | Set-depth rule 1 | 6 | 0.82 | No | 0.19 [0.14, 0.40] | 2,584/2,629 | 0.99 [0.98, 1.00] | 45 (15) | not computed |
| 3 | Set-depth rule 2 | 6 | 0.82 | No | 0.29 [0.17, 0.69] | 2,613/2,629 | 1.00 [0.99, 1.00] | 16 (9) | not computed |
| 3 | Set-depth rule 3 | 4 | 0.86 | No | 0.39 [0.27, 0.60] | 2,615/2,629 | 1.00 [0.99, 1.00]‡ | 14 (6) | not computed |
| 4 | LLM-only screening | 8 | 0.78 | No | 0.00 [0.00, 0.00] | 2,574/2,629 | 0.99 [0.98, 1.00] | 55 (18) | 0.19 [0.15, 0.23] |
| Ref. | Two humans (independent errors) | 6 | 0.82 | not applicable | 1.00 [1.00, 1.00] | 2,578/2,629 | pooled 0.98 | 51 (23) | 0.38 [0.37, 0.38] |
| Ref. | Two humans (correlated errors) | 11 | 0.72 | not applicable | 1.00 [1.00, 1.00] | 2,546/2,629 | pooled 0.97 | 83 (32) | 0.36 [0.35, 0.36] |
| Ref. | Jev alone | 11 | 0.72 | not applicable | 0.00 [0.00, 0.00] | 2,550/2,629 | 0.98 [0.97, 0.99] | 79 (22) | 0.16 [0.13, 0.20] |
| Ref. | Qwen alone | 11 | 0.72 | not applicable | 0.00 [0.00, 0.00] | 2,537/2,629 | 0.98 [0.97, 0.99] | 92 (21) | 0.13 [0.11, 0.17] |

The strategies and their settings were fixed before evaluation 1. The criterion was applied to the eight rows of strategies 1 to 4, not to the reference rows. Human effort is relative to two humans reading every record. Final inclusions were counted by report.

Missed final inclusions are counted by report over all 61 reviews, with the number of reviews that had at least one miss in parentheses, and human effort is shown as median [interquartile range] across reviews.

Final inclusions caught, n/N, is the pooled count over all 61 reviews. The review-level median estimate in the next column rounds to 1.00 for most strategies because most reviews had no miss.

Human title-and-abstract decisions in strategy 1 and in dual independent screening (Two humans) were simulated with sensitivity 0.87 and specificity 0.80 for each human. Strategies 2a, 2b and 3 assume error-free human checking.

Pooled values are shown where the review-level model could not be estimated reliably (few reviews with a miss, or between-review variance estimated as zero). Values rounded to 1.00 can still be below one.

‡ The estimate lies at the boundary of the parameter space and should not be read as a summary.

† For strategies 2a and 2b, human checking found title-and-abstract positives in 0.02 [0.01, 0.03] of all records, a quantity not comparable with the other rows.

LLM-only screening: records flagged by Jev or Qwen proceed to full-text assessment. Second-reviewer strategy: one human + Jev.

Jev: LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B, an open-weight LLM.

Source: external61-20261008/table/judgement.csv (SHA-256 c41819ce7395); external61-20261008/analysis/re_fit.csv (SHA-256 313ee4fd97c8); external61-20261008/analysis/descriptive.csv (SHA-256 75c115c49132)

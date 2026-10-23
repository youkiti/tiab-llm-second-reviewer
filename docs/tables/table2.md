# Table 2: Pre-specified judgements of the eight rows (external validation, 61 reviews)

| Procedure | Reviews below 0.95 (of 61) | One-sided 95% lower bound | Criterion met | Human effort, median | Sensitivity, review-level median estimate [95% CI] | Missed final inclusions (reports / reviews) | Share sent to full text, review-level median estimate [95% CI] |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1. One human + Jev (independent errors) | 1 | 0.925 | Yes | 0.50 | 0.997 [0.991, 0.999] | 11 / 8 | 0.362 [0.331, 0.394] |
| 2. One human + Jev (correlated errors) | 4 | 0.856 | No | 0.50 | 0.990 [0.983, 0.995] | 36 / 16 | 0.326 [0.299, 0.355] |
| 3. Hybrid (2a) | 1 | 0.925 | Yes | 0.87 | — (pooled 0.999) | 2 / 2 | 0.020 [0.014, 0.028]† |
| 4. Adaptive with safety stratum (2b) | 0 | 0.952 | Yes | 0.94 | — (pooled 0.998) | 5 / 3 | 0.020 [0.014, 0.028]† |
| 5. Read to a set depth, rule 1 | 6 | 0.815 | No | 0.19 | 0.994 [0.985, 0.997] | 45 / 15 | not computed |
| 6. Read to a set depth, rule 2 | 6 | 0.815 | No | 0.29 | 0.999 [0.992, 1.000] | 16 / 9 | not computed |
| 7. Read to a set depth, rule 3 | 4 | 0.856 | No | 0.39 | 1.000 [0.992, 1.000]‡ | 14 / 6 | not computed |
| 8. Jev or Qwen positive | 8 | 0.776 | No | 0.00 | 0.990 [0.980, 0.995] | 55 / 18 | 0.190 [0.152, 0.234] |
| Ref. Two humans (independent errors) | 6 | 0.815 | — | 1.00 | — (pooled 0.981) | 51 / 23 | 0.378 [0.372, 0.384] |
| Ref. Two humans (correlated errors) | 11 | 0.719 | — | 1.00 | — (pooled 0.968) | 83 / 32 | 0.358 [0.352, 0.365] |
| Ref. Jev alone | 11 | 0.719 | — | 0.00 | 0.985 [0.972, 0.992] | 79 / 22 | 0.162 [0.129, 0.202] |
| Ref. Qwen alone | 11 | 0.719 | — | 0.00 | 0.984 [0.971, 0.992] | 92 / 21 | 0.135 [0.107, 0.168] |

The first eight judgements were pre-specified; reference rows have no judgement. Human effort is relative to two humans reading every record.

Human judgements in strategy 1 and in the two-human reference were simulated with sensitivity 0.87 and specificity 0.80 for each human; strategies 2a, 2b and 3 assume error-free human checking.

— : the review-level model could not be estimated reliably (few reviews with a miss, or between-review variance estimated as zero); the pooled proportion is shown instead. Values rounded to 1.000 can still be below one.

‡ The estimate lies at the boundary of the parameter space and should not be read as a summary.

† For 2a and 2b, the share of title/abstract positives found by human checking; not comparable with the other rows.

Source: external61-20261008/table/judgement.csv (SHA-256 c41819ce7395); external61-20261008/analysis/re_fit.csv (SHA-256 313ee4fd97c8); external61-20261008/analysis/descriptive.csv (SHA-256 75c115c49132)

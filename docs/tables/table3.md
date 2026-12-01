# Table 3: Evaluation 2 (10 real-decision test reviews)

| Strategy | Final inclusions caught, n/N (proportion) | What N counts | Reviews with a missed final inclusion, n of 10 | Share of records that were candidates for full-text assessment, review-level median estimate [95% CI] | Human effort |
| --- | --- | --- | --- | --- | --- |
| Comparator: two humans (a record selected by either proceeds) | 314/335 (0.94) | 335 final inclusions | 4 | 0.08 [0.04, 0.17] | 1.00 |
| Comparator: one human | 543/670 (0.81) | 335 final inclusions, once for each of the 2 reviewers | 8 | 0.06 | 0.50 |
| 1. One human + Jev (second-reviewer strategy) | 670/670 (1.00) | 335 final inclusions, once for each of the 2 reviewers | 0 | 0.18 | 0.50 |
| Comparator: one human + Qwen | 663/670 (0.99) | 335 final inclusions, once for each of the 2 reviewers | 2 | 0.12 | 0.50 |
| Comparator: Jev alone | 333/335 (0.99) | 335 final inclusions | 2 | 0.16 [0.10, 0.25] | 0.00 |
| 4. LLM-only screening (Jev or Qwen) | 335/335 (1.00) | 335 final inclusions | 0 | 0.18 [0.11, 0.28] | 0.00 |

Uses reviews_set=all and set=two_votes; sensitivity uses measure=sens_final and full-text share uses measure=selected.

The three rows with one human (one human, one human + Jev, one human + Qwen) count each final inclusion once for each of the two reviewers (335 final inclusions and 2 reviewers give 670). For these rows the share of records is shown as a point estimate without a confidence interval, because the same records contribute once for each reviewer. Reviews with a missed final inclusion count review rows where tp_final < r_final.

Source: humanvotes-ai-20261008/combine/re_summary.csv (SHA-256 f3698297727b); humanvotes-ai-20261008/combine/rules.csv (SHA-256 9e08e70ced2a)

# Table 3: External validation 2 (10 reviews with real dual-screening votes)

| Strategy | Setting | Final inclusions caught (events/total and proportion) | Reviews with a missed final inclusion | Share of records that were candidates for full-text assessment, review-level median estimate [95% CI] | Human effort |
| --- | --- | --- | --- | --- | --- |
| Ref. | Two humans (union) | 314/335 (0.94) | 4 | 0.08 [0.04, 0.17] | 1.00 |
| Ref. | One human | 543/670 (0.81) | 8 | 0.06 [0.02, 0.12] | 0.50 |
| 1 | Second-reviewer strategy | 670/670 (1.00) | 0 | 0.18 [0.11, 0.28] | 0.50 |
| Ref. | One human + Qwen | 663/670 (0.99) | 2 | 0.12 [0.07, 0.20] | 0.50 |
| Ref. | Jev alone | 333/335 (0.99) | 2 | 0.16 [0.10, 0.25] | 0.00 |
| 4 | LLM-only screening | 335/335 (1.00) | 0 | 0.18 [0.11, 0.28] | 0.00 |

Uses reviews_set=all and set=two_votes; sensitivity uses measure=sens_final and full-text share uses measure=selected.

The One human, Second-reviewer strategy and One human + Qwen rows count each final inclusion once for each of the two humans (335 final inclusions and 2 humans give 670 inclusion-human combinations), so their intervals are too narrow. Reviews with a missed final inclusion count review rows where tp_final < r_final.

Source: humanvotes-ai-20261008/combine/re_summary.csv (SHA-256 f3698297727b); humanvotes-ai-20261008/combine/rules.csv (SHA-256 9e08e70ced2a)

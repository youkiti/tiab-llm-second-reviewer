# Table 3: External validation 2 (10 reviews with real dual-screening votes)

| Strategy | Setting | Final inclusions caught (events/total and proportion) | Reviews with a missed final inclusion | Share sent to full-text assessment, review-level median estimate [95% CI] | Human effort |
| --- | --- | --- | --- | --- | --- |
| Ref. | Two humans (union) | 314/335 (0.937) | 4 | 0.082 [0.037, 0.170] | 1.00 |
| Ref. | One human | 543/670 (0.810) | 8 | 0.056 [0.025, 0.123] | 0.50 |
| 1 | Second-screener strategy | 670/670 (1.000) | 0 | 0.184 [0.115, 0.283] | 0.50 |
| Ref. | One human + Qwen | 663/670 (0.990) | 2 | 0.121 [0.071, 0.198] | 0.50 |
| Ref. | Jev alone | 333/335 (0.994) | 2 | 0.159 [0.095, 0.254] | 0.00 |
| 4 | LLM-only screening | 335/335 (1.000) | 0 | 0.177 [0.107, 0.278] | 0.00 |

Uses reviews_set=all and set=two_votes; sensitivity uses measure=sens_final and full-text share uses measure=selected.

The One human, Second-screener strategy and One human + Qwen rows count each final inclusion once for each of the two humans (335 final inclusions and 2 humans give 670 inclusion-human combinations), so their intervals are too narrow. Reviews with a missed final inclusion count review rows where tp_final < r_final.

Source: humanvotes-ai-20261008/combine/re_summary.csv (SHA-256 f3698297727b); humanvotes-ai-20261008/combine/rules.csv (SHA-256 9e08e70ced2a)

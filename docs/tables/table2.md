# Table 2: The four strategies against the reliability criterion (61 test reviews)

| Strategy | Human decisions | Reviews reaching the sensitivity target, n of 61 | Reliability criterion met (59 or more) | Human effort, median [IQR] | Included reports caught, n/N | Included reports missed, n (reviews with a miss) |
| --- | --- | --- | --- | --- | --- | --- |
| 1. One human + LLM, each reading every record (second-reviewer strategy) | Simulated, independent errors | 60 | Yes | 0.50 [0.50, 0.50] | 2,618/2,629 | 11 (8) |
| 1. One human + LLM, each reading every record (second-reviewer strategy) | Simulated, correlated errors | 57 | No | 0.50 [0.50, 0.50] | 2,593/2,629 | 36 (16) |
| 2a. Positives-first audit of LLM-negative records | Recorded labels, taken as error-free | 60 | Yes | 0.87 [0.69, 0.97] | 2,627/2,629 | 2 (2) |
| 2b. Prevalence-guided audit of LLM-negative records | Recorded labels, taken as error-free | 61 | Yes | 0.94 [0.83, 1.00] | 2,624/2,629 | 5 (3) |
| 3. Humans read the LLM's ranking to a preset depth (rule 1) | Recorded labels, taken as error-free | 55 | No | 0.19 [0.14, 0.40] | 2,584/2,629 | 45 (15) |
| 3. Humans read the LLM's ranking to a preset depth (rule 2) | Recorded labels, taken as error-free | 55 | No | 0.29 [0.17, 0.69] | 2,613/2,629 | 16 (9) |
| 3. Humans read the LLM's ranking to a preset depth (rule 3) | Recorded labels, taken as error-free | 57 | No | 0.39 [0.27, 0.60] | 2,615/2,629 | 14 (6) |
| 4. LLM-only screening (Jev or Qwen) | None | 53 | No | 0.00 [0.00, 0.00] | 2,574/2,629 | 55 (18) |
| Comparator: two humans (dual independent screening) | Simulated, independent errors | 55 | not judged | 1.00 [1.00, 1.00] | 2,578/2,629 | 51 (23) |
| Comparator: two humans (dual independent screening) | Simulated, correlated errors | 50 | not judged | 1.00 [1.00, 1.00] | 2,546/2,629 | 83 (32) |
| Comparator: Jev alone | None | 50 | not judged | 0.00 [0.00, 0.00] | 2,550/2,629 | 79 (22) |
| Comparator: Qwen alone | None | 50 | not judged | 0.00 [0.00, 0.00] | 2,537/2,629 | 92 (21) |

The strategies and their settings were fixed before they were applied to the test reviews. Each of the eight rows of strategies 1 to 4 (a strategy under one setting) was judged separately. A row met the reliability criterion when at least 59 of the 61 reviews reached the sensitivity target of 0.95, which corresponds to a one-sided 95% lower confidence limit above 0.90 for the proportion of reviews reaching the target (limits in Supplementary Table S5). The comparator rows were not judged. Human effort is relative to two humans reading every record. Included reports were counted by report.

Included reports missed are counted by report over all 61 reviews, with the number of reviews that had at least one miss in parentheses, and human effort is shown as median [interquartile range] across reviews.

Included reports caught, n/N, is the pooled count over all 61 reviews.

Human title-and-abstract decisions in strategy 1 and in the two-human comparator were simulated with sensitivity 0.87 and specificity 0.80 for each human. Strategies 2a, 2b and 3 assume error-free human checking.

LLM-only screening: records flagged by Jev or Qwen proceed to full-text assessment. Second-reviewer strategy: one human + Jev.

Jev: LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B, an open-weight LLM.

Source: external61-20261008/table/judgement.csv (SHA-256 c41819ce7395); external61-20261008/analysis/re_fit.csv (SHA-256 313ee4fd97c8); external61-20261008/analysis/descriptive.csv (SHA-256 75c115c49132)

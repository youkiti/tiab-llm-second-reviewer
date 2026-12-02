# Table S16: Re-reading disagreements by the same human (assumed probabilities, real-decision reviews)

| Strategy | p_final | p_other | Expected missed included reports (of 335, per human) | Expected sensitivity | Expected reviews reaching the target (of 10) | Share sent to full text | Human effort |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Two humans (union) | — | — | 21 | 0.94 | 8 | 0.07 | 1.00 |
| Second-reviewer strategy, no re-reading | — | — | 0 | 1.00 | 10 | 0.17 | 0.50 |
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

Re-reading: the same human re-reads records that the human excluded and the LLM (Jev) flagged positive, and keeps each included report with probability p_final and each other record with probability p_other (assumed values). Values are averaged over the two humans.

Human effort is relative to two humans reading every record; the no-re-reading reference counts one decision per record, and re-reading adds a decision for each disagreement checked again.

Source: posthoc-astra-20261021/p2c/p2c_pooled.csv (SHA-256 48423d639ee2); posthoc-astra-20261021/p2c/p2c_reference.csv (SHA-256 d1ec3db72508); humanvotes-ai-20261008/combine/re_summary.csv (SHA-256 f3698297727b); humanvotes-ai-20261008/combine/rules.csv (SHA-256 9e08e70ced2a)

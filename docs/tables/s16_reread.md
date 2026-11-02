# Table S15: Re-reading disagreements by the same human (assumed probabilities, external validation 2)

| Strategy | p_final | p_other | Expected missed final inclusions (of 335, per human) | Expected sensitivity | Expected reviews reaching 0.95 (of 10) | Share sent to full text | Human effort |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Two humans (union) | — | — | 21 | 0.937 | 8 | 0.072 | 1.00 |
| Second-screener strategy, no re-reading | — | — | 0 | 1.000 | 10 | 0.165 | 0.50 |
| Same-human re-reading | 0.750 | 0.050 | 15.9 | 0.953 | 7.16 | 0.055 | 0.56 |
| Same-human re-reading | 0.750 | 0.100 | 15.9 | 0.953 | 7.16 | 0.061 | 0.56 |
| Same-human re-reading | 0.750 | 0.250 | 15.9 | 0.953 | 7.16 | 0.078 | 0.56 |
| Same-human re-reading | 0.750 | 0.500 | 15.9 | 0.953 | 7.16 | 0.107 | 0.56 |
| Same-human re-reading | 0.850 | 0.050 | 9.5 | 0.972 | 8.47 | 0.055 | 0.56 |
| Same-human re-reading | 0.850 | 0.100 | 9.5 | 0.972 | 8.47 | 0.061 | 0.56 |
| Same-human re-reading | 0.850 | 0.250 | 9.5 | 0.972 | 8.47 | 0.078 | 0.56 |
| Same-human re-reading | 0.850 | 0.500 | 9.5 | 0.972 | 8.47 | 0.107 | 0.56 |
| Same-human re-reading | 0.950 | 0.050 | 3.2 | 0.991 | 9.65 | 0.055 | 0.56 |
| Same-human re-reading | 0.950 | 0.100 | 3.2 | 0.991 | 9.65 | 0.061 | 0.56 |
| Same-human re-reading | 0.950 | 0.250 | 3.2 | 0.991 | 9.65 | 0.078 | 0.56 |
| Same-human re-reading | 0.950 | 0.500 | 3.2 | 0.991 | 9.65 | 0.107 | 0.56 |
| Same-human re-reading | 1.000 | 0.050 | 0.0 | 1.000 | 10.00 | 0.055 | 0.56 |
| Same-human re-reading | 1.000 | 0.100 | 0.0 | 1.000 | 10.00 | 0.061 | 0.56 |
| Same-human re-reading | 1.000 | 0.250 | 0.0 | 1.000 | 10.00 | 0.078 | 0.56 |
| Same-human re-reading | 1.000 | 0.500 | 0.0 | 1.000 | 10.00 | 0.107 | 0.56 |

Re-reading: the same human re-reads records that the human excluded and the LLM (Jev) flagged positive, and keeps each final inclusion with probability p_final and each other record with probability p_other (assumed values). Values are averaged over the two humans.

Human effort is relative to two humans reading every record; the no-re-reading reference counts one decision per record, and re-reading adds a decision for each disagreement checked again.

Source: posthoc-astra-20261021/p2c/p2c_pooled.csv (SHA-256 48423d639ee2); posthoc-astra-20261021/p2c/p2c_reference.csv (SHA-256 d1ec3db72508); humanvotes-ai-20261008/combine/re_summary.csv (SHA-256 f3698297727b); humanvotes-ai-20261008/combine/rules.csv (SHA-256 9e08e70ced2a)

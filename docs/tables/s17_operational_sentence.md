# Table S13: Jev rerun with one general sentence on subpopulations added to the criteria

A = the original long criteria, rerun; B = the same criteria with one sentence added: studies whose participants all belong to a subpopulation of the review's population are included even when the subpopulation is not named in the criteria. Jev (jev-1.13.0), threshold 0.3; 1,401 records × 2 conditions, all outputs valid. Plan fixed before any request (`docs/posthoc_operational_criteria_plan.md`).

**Subpopulation-type final inclusions in the 61 reviews (29 records, all negative in the stored run)**

| Condition | Positive (of 29) |
|---|---:|
| Stored output | 0 |
| A | 3 |
| B | 6 |

Paired A and B: 3 rescued (A negative, B positive), 0 lost. Difference in share positive, B − A: +0.10 [review-level bootstrap 95% interval +0.02, +0.27]. Noise: rerunning the same criteria moved 7 of 66 records in this set and 1 of 335 in external validation 2 across 0.3, all from negative to positive.

**External validation 2, final inclusions (335 records)**

| Set | n | A positive | B positive | Lost under B |
|---|---:|---:|---:|---:|
| Subpopulation type (broad definition) | 69 | 69 | 65 | 4 |
| Subpopulation type (narrow definition) | 17 | 17 | 17 | 0 |
| Other final inclusions | 266 | 265 | 262 | 3 |
| All | 335 | 334 | 327 | 7 |

**Records that are not final inclusions (external validation 2, 1,000 records, 500 per stratum)**

| Title-and-abstract label | n | Share positive, A | Share positive, B | B − A [95% interval] |
|---|---:|---:|---:|---|
| Positive | 500 | 0.72 | 0.69 | −0.026 [−0.079, +0.006] |
| Negative | 500 | 0.13 | 0.13 | −0.002 [−0.015, +0.010] |

Differences are shown to three decimals because they are small.

Source: `docs/posthoc_operational_criteria_results.md` section 2 (outputs under `simulation/results/posthoc-operational-20261021/summary/`, produced on the DGX Spark; not copied to this machine).

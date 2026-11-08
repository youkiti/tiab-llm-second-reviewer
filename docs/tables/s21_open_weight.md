# Table S15: An open-weight judging model (Decision 2.0 Lux 9B) against Jev on seven development reviews

Planned on 8 October 2026, after the protocol was fixed (`docs/experiment_plan_vega.md` sections 3.2 and 3.3; exploration record section 3.10). Seven of the 30 fixed development reviews (`random30`), chosen before any request by a seeded shuffle and a cap of 38,000 records: 37,215 records, 209 final inclusions, 412 title-and-abstract positives. Long criteria, prompt v1.13, threshold 0.3, one run per record. Lux 9B (`infsh/decision-2-0-lux-9b@17n0m1nb`, served by inference.sh): 37,212 valid outputs, 3 without output (over the 16,384-token input limit; counted as sent to human checking), 0 failures. Jev, Qwen3.8 27B and DeepSeek V4.1 Flash use their stored outputs from the development experiment, restricted to the same seven reviews. This comparison is not part of either evaluation and does not change the four strategies.

| Measure | Jev | Lux 9B | Qwen3.8 27B | DeepSeek V4.1 Flash |
|---|---:|---:|---:|---:|
| Pooled sensitivity (final inclusions) | 0.95 | 0.98 | 0.96 | 0.94 |
| Difference from Jev [95% interval] | ref. | +0.024 [−0.012, +0.059] | +0.010 [0.000, +0.021] | −0.014 [−0.062, +0.012] |
| Final inclusions missed (of 209) | 10 | 5 | 8 | 13 |
| Reviews with sensitivity ≥ 0.95 (of 7) | 5 | 6 | 5 | 4 |
| Pooled recall (title-and-abstract labels) | 0.86 | 0.87 | 0.87 | 0.77 |
| Difference from Jev [95% interval] | ref. | +0.010 [−0.003, +0.029] | +0.015 [−0.037, +0.043] | −0.085 [−0.163, −0.012] |
| Title-and-abstract positives missed (of 412) | 58 | 54 | 52 | 93 |
| Records sent to human checking | 4,418 | 3,762 | 4,411 | 2,372 |
| Ratio to Jev | ref. | 0.85 | 1.00 | 0.54 |
| Median AUC per review | 1.00 | 0.99 | 0.98 | 0.99 |
| Agreement with Jev (κ, all records) | ref. | 0.64 | 0.69 | 0.54 |

Differences are shown to three decimals because they are small. Intervals are review-level bootstrap intervals (2,000 resamples, master seed 20260719). With seven reviews they are unstable; read the counts first. An interval that crosses 0 does not show equivalence or non-inferiority. Jev's 10 missed final inclusions all fall in two reviews (CD003519 and CD010599); in the full 30 reviews Jev's pooled sensitivity was 0.98, so these seven reviews are not representative of the 30.

Reproducibility: Lux 9B was later run from its open weights (model repository commit `1dcd1e7f`) on a local DGX Spark, without network access. On 350 records previously scored through inference.sh, the largest difference in output probability was 0.008, and no record changed its decision at 0.3.

Source: `simulation/results/vega-20261008/contrast-jev-vs-lux-9b/summary.csv` (SHA-256 bd1dca77953c), `contrast-jev-vs-qwen3.8-27b/summary.csv` (SHA-256 ac90197dc1d8), `contrast-jev-vs-deepseek-v4.1-flash/summary.csv` (SHA-256 74700c66ddf7), view `forced_no_output`; code `f4a42b4`. Local reproduction: dgx-spark-setup `docs/inventory.md`, section "11. 段階 3 の作業" (commit `c8ccb5c`).

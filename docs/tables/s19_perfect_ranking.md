# Table S16: Arithmetic for active learning: a perfect ranking with the spend stopping test (development data, 189 reviews)

| Stopping level / band | Reviews | Share read, median [Q1–Q3] | One-human effort, median | Sample size, median |
| --- | --- | --- | --- | --- |
| First spend test (level 0.025) | 189 | 0.84 [0.60–0.88] | 0.42 | 1,046 |
| First spend test (level 0.025): positives 0–18 | 44 | 0.98 | — | — |
| First spend test (level 0.025): positives 19–37 | 51 | 0.84 | — | — |
| First spend test (level 0.025): positives 38–56 | 27 | 0.71 | — | — |
| First spend test (level 0.025): positives 57+ | 67 | 0.52 | — | — |
| Single test (level 0.05) | 189 | 0.78 [0.53–0.84] | 0.39 | 932 |
| Single test (level 0.05): positives 0–18 | 44 | 0.95 | — | — |
| Single test (level 0.05): positives 19–37 | 51 | 0.78 | — | — |
| Single test (level 0.05): positives 38–56 | 27 | 0.64 | — | — |
| Single test (level 0.05): positives 57+ | 67 | 0.47 | — | — |

| Stopping level | Specificity | No-false-positive probability, median | Reviews with probability > 0.5 |
| --- | --- | --- | --- |
| First spend test (level 0.025) | 0.800 | 4e−102 | 1 |
| First spend test (level 0.025) | 0.980 | 7e−10 | 2 |
| First spend test (level 0.025) | 0.995 | 0.005 | 21 |
| Single test (level 0.05) | 0.800 | 5e−91 | 1 |
| Single test (level 0.05) | 0.980 | 7e−09 | 2 |
| Single test (level 0.05) | 0.995 | 0.009 | 25 |

Arithmetic under a perfect ranking, reproduced from the manifest summary. The first spend test is made at level 0.025; the single test is one unspent test at level 0.05. Band rows show medians only.

Human effort counts one decision per record read relative to two humans reading every record. Small probabilities use scientific notation with one significant digit.

Source: searchbench-20261001/perfect-ranking-bound-20261022/manifest.json (SHA-256 5d67af5991d2)

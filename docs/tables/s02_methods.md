# Supplementary Methods S2: Details of the strategies, the human error model, and effort

All settings below were fixed in protocol v2.0 (PROTOCOL.md chapters 10, 11 and 14) before the outputs for the 61 external-validation reviews were obtained. They were not changed after the results were seen.

## Common settings

- LLM outputs: Jev (jev-1.13.0), an LLM-based judging model, with the long eligibility criteria and a threshold of 0.3; strategy 4 adds Qwen3.8 27B. A record whose model output could not be obtained counts as positive. We refer to Jev and Qwen collectively as LLMs.
- Order of human checking (strategies 2a, 2b and 3): a fixed ranking by Jev's output in descending order, with ties broken at random. Active learning (ASReview) was not used.
- During a strategy, human checking reveals the title-and-abstract screening label. The included report label is used only for scoring.
- Strategies that use random numbers were replayed once per review, with seeds derived from master seed 20260719. No replay was repeated or selected.

## Human error model (strategy 1 and dual independent screening)

A human reviewer sends a record to full-text review with probability 0.87 when the record is an included report, 0.87 when it is positive only at title-and-abstract, and 0.20 when it is negative at title-and-abstract (specificity 0.80). These values come from the single-screening arm of a randomised trial (Gartlehner et al. 2020); applying its specificity to the title-and-abstract negatives and using the same probability for the two positive groups are additional assumptions without measurements.

Errors are correlated through a Gaussian copula at two pre-specified levels, and both were run:

| Level | Human reviewer and Jev | Human reviewer and human reviewer |
|---|---:|---:|
| Independent errors | 0 | 0 |
| Correlated errors | 0.5 | 0.25 |

One pair of human reviewer decisions was generated per review and shared by strategy 1 and dual independent screening (paired comparison).

## The four strategies

- **Strategy 1, one human + Jev:** one human reviewer decides on all records. Records sent on by the human reviewer or LLM-selected (Jev) go to full-text review. No statistical stopping rule.
- **Strategy 2a, audit of LLM-excluded records (positives first):** humans check all Jev positives, then a random sample of 100 of the remaining records. If 19 or more screening-positive records have been found by then, humans continue down the ranking and stop by the stopping test below. If fewer than 19 have been found, screening stops without a test when the sample held no positive, and otherwise the stopping test is applied to the remaining records. The cut-off of 19 is the point below which the stopping test requires checking about 95% of the remaining records.
- **Strategy 2b, audit of LLM-excluded records (prevalence-guided):** prevalence is estimated by a stratified audit and assigned to low, middle or high categories (boundaries 0.5% and 5%). When the interval spans categories, the safer procedure is used. Low: humans check all Jev positives, then the stopping test is applied to the LLM-excluded records. Middle and high: humans check down the ranking and stop by the stopping test.
- **Strategy 3, preset-depth reading:** humans check down the ranking up to a share of records predicted from six features of the review that use no labels (number of records, shares of records in two output bands, mean of the top 1% of outputs, share of records without an abstract, and length of the criteria). Three rules, built during development on three splits of the 189 development reviews (margins 0.0, 1.0 and 0.75 on the logit scale), were applied unchanged. Each was judged separately. No stopping test.
- **Strategy 4, Jev or Qwen:** records positive for either model go to full-text review without human title-and-abstract screening.

## Stopping test (strategies 2a and 2b)

The stopping rule is the whole procedure. The stopping test is the hypergeometric test within it.

From all unchecked records, a simple random sample is drawn and a hypergeometric test is made of the null hypothesis that enough eligible records remain to prevent 95% recall of the screening-positive records. Recall refers to title-and-abstract labels and sensitivity to included reports. The sample size is the smallest that rejects the null when the sample holds no positive, and the test rejects only then. Test $t$ is made at level $0.05/2^t$, so the levels sum to at most 0.05 however many tests are made. A sample used in a test moves to the checked set whatever the outcome. Along the ranking, humans check in steps of 5% of all records, and a test is made after a step that found no new positive. The guarantee concerns recall of the title-and-abstract labels, not sensitivity for included reports, and does not cover the route of strategy 2a that stops without a test.

## Effort

Human effort is the total number of title-and-abstract decisions divided by $2N$, where $N$ is the number of records, so that two humans deciding on all records give 1.0. For strategies 2a, 2b and 3, one record checked by humans counts as two decisions. Effort does not include full-text review; the share of records sent to full text is reported alongside.

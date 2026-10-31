# Large language models as the second screener in de novo systematic reviews

<!--
Manuscript draft for npj Digital Medicine (Article), arranged to the journal's format on 2026-10-26.
Format checked against the journal's Content types and Submission guidelines pages (quotes matched to saved page text):
- Order: Title page, Abstract, Introduction, Results, Discussion, Methods, then Data availability, Code availability, Acknowledgements, Author contributions, Competing interests, References, Figure legends; tables at the end of the text file.
- Title: up to 15 words, free of punctuation, idioms and puns. Abstract: up to 150 words, no subheadings. Introduction: no subheadings. Results and Methods: subheadings. Discussion: no subheadings, and no separate limitations or conclusions sections.
- Funding goes in Acknowledgements; a separate Funding statement is not permitted.
- Supplementary Methods are not permitted: all methods are in the main text (the former Supplementary Methods S2 is merged into Methods).
- Figure legends: up to 350 words each, placed after the references. References: up to 60 (not strictly enforced), numbered in order of appearance, Nature style.
Sources:
- docs/manuscript_outline.md (master f5da124): methods (section 3), results (sections 4.1 to 4.5), terminology (section 10), title decision (2026-10-26)
- Discussion draft v2 (Claude Doc https://claude.ai/artifact/RcSyAfHaZXnMjUiZxXq4Er, rev 78), copied without paragraph labels
- docs/tables/table1.md, table2.md, table3.md and s02_methods.md
Status: Abstract is a first draft; Introduction is a skeleton; Results, Discussion and Methods are drafts not yet reviewed by the authors. Numbers come only from the outline. Citations are placeholders [Author year] to be numbered.
-->

**Authors:** [to be added]

**Affiliations:** [to be added]

**Corresponding author:** [to be added]

## Abstract

<!-- First draft, about 145 words. -->

Dual independent screening of titles and abstracts doubles human effort in systematic reviews. We fixed four screening strategies in advance on 189 development reviews and applied them once to 61 reviews not used in their development (external validation 1; 383,511 records). The criterion was that the one-sided 95% lower confidence limit of the proportion of reviews reaching 95% sensitivity for final inclusions exceeded 0.90. Using a large language model (LLM) as the second screener was the only strategy that achieved a 50% reduction in title-and-abstract decisions and met the criterion, but only when human and LLM errors were independent. Under both error models it missed fewer final inclusions than dual independent screening (11 versus 51; 36 versus 83). LLM-only screening and reading to a set depth did not meet the criterion. In real dual-screening votes from 10 reviews (external validation 2), one human plus the LLM caught every final inclusion. Full-text assessment increased with real votes or higher human specificity.

## Introduction

<!-- Skeleton. No subheadings are permitted in the Introduction. -->

- Dual independent title-and-abstract screening is the expected standard; single screening misses more studies [Gartlehner 2020; Waffenschmidt 2019]. Screening is one of the most time-consuming steps.
- LLMs and ranking tools can reduce screening effort [Wang 2025 (TrialMind); Fagerberg 2026; Vembye 2025]. Evaluations usually report pooled or mean sensitivity, which can hide reviews that miss studies; an evidence synthesis is judged one review at a time.
- In a de novo review there is no reference standard at the start: no labels, no list of included studies, no known prevalence. A model and its settings must be fixed on other reviews.
- Halving human effort by replacing the second human is trivial by design. The open question is whether replacement keeps included studies in each review, and under which conditions it fails (how often human and LLM errors overlap).
- Guidance asks for AI used in evidence synthesis to be evaluated and reported transparently [Flemyng 2025; RAISE 2 (draft v4)].
- Aim: to compare four strategies that keep humans in different places (the human who reads every record, the human who audits LLM-negative records, the human who reads to a set depth, and no human at title and abstract), fixed in advance and applied once to 61 reviews not used in their development, with a check against real dual-screening votes.

## Results

### Characteristics of the reviews

Table 1 shows development (189 reviews), external validation 1 (61 reviews) and external validation 2 (10 reviews). The reviews of external validation 1 had a median of 3,015 records and 20 final inclusions per review; 30 (49.2%) had fewer than 20 final inclusions. We present the results in the order of the data: development, external validation 1 and external validation 2. External validation 1 addresses whether each strategy met the criterion, how this depended on the human error assumptions, whether human effort could be reduced further, whether the unit of counting and the nature of the misses changed the conclusion, and how many records went to full-text assessment. External validation 2 examines, with real dual-screening votes, how many final inclusions each strategy caught, how the misses overlapped, and how many records went to full-text assessment.

<!-- 2026-10-29: Results rearranged in the order of the data (development, external validation 1, external validation 2), with the questions as subheadings (outline section 4, "並べ方（2026-10-29）"). -->

### Development of the screening strategies

<!-- outline 4.6 -->

In replays of the 189 development reviews (186 with at least one final inclusion formed the denominator for sensitivity), the strategies with a safety layer that audits LLM-negative records had zero or one review below 0.95 but needed human effort of 0.92 to 0.99. One human plus Jev needed effort of 0.50 and had five reviews below 0.95 with independent errors and 12 with correlated errors. The set-depth rules, each applied to development reviews other than those it was built on, had six reviews below 0.95 in total, and LLM-only screening had 11 (Supplementary Table S1). These results shaped the four strategies and their settings, which we then fixed before the external validation; they are not evidence of performance on new reviews.

### External validation 1 with simulated human decisions

#### Performance of the four strategies

<!-- outline 4.1 -->

Using an LLM as the second screener was the only strategy that met the criterion with half the human effort of dual independent screening, and it did so only with independent errors. Strategy 1 met the criterion with independent errors (one review below 0.95; lower limit 0.925) but not with correlated errors (four; 0.856). Both forms of strategy 2 met it, 2a (one; 0.925) and 2b (none; 0.952), with human effort of 0.87 and 0.94. None of the three set-depth rules of strategy 3 met it (six, six and four; 0.815, 0.815 and 0.856), and neither did strategy 4 (eight; 0.776) (Table 2, Figure 1).

Using an LLM as the second screener, with a human effort of 0.50, missed 11 final inclusions in eight reviews, against 51 in 23 reviews for dual independent screening with effort 1.0. With correlated errors the counts were 36 and 83.

#### Dependence on the human error assumptions

<!-- outline 4.2 -->

When we regenerated only the human decisions, holding the 61 reviews and the stored LLM outputs fixed, the second-screener strategy met the criterion in 86% of 200 replications with independent errors and human sensitivity 0.87, against 3% for dual independent screening (Figure 2). With the correlated-error setting it met the criterion in 10%, and in 75% with human sensitivity 0.95. Mean misses were 10.1 and 44.3 with independent errors, 33.1 and 78.2 with the correlated-error setting, and 50.0 and 122.6 with strong correlation; the second-screener strategy missed fewer in every setting. Letting human errors coincide within the reports of one study did not change this direction (Supplementary Table S2).

#### Strategies that reduce human effort further

<!-- outline 4.3 -->

No strategy that reduced human effort below one half met the criterion. LLM-only screening had eight reviews below 0.95 (0.776) and missed 55 final inclusions in 18 reviews; Jev alone had 11 reviews below 0.95. The three set-depth rules, with effort of 0.19 to 0.39, had six, six and four reviews below 0.95. The two audit strategies met the criterion but needed human effort of 0.87 and 0.94. The audit strategies' effort did not come only from reviews with 18 or fewer title-and-abstract positives, of which there were 11 of 61; most of strategy 2a's effort came from the 42 reviews that entered the stopping test along the ranking (median effort 0.86; Supplementary Table S3).

When strategies 2 and 3 were given the same imperfect human as strategy 1, every one had 48 or 49 reviews below 0.95, with pooled sensitivity of 0.86 to 0.87 (Supplementary Table S4). Jev alone and LLM-only screening kept the number of reviews below 0.95 to two or fewer only at thresholds of 0.15 or lower, at which 37% to 38% of records (pooled) went to full text (Supplementary Table S5).

#### Review overlap, unit of counting and the nature of the misses

<!-- outline 4.4 and the overlap analyses of outline 4.1 -->

Removing the 17 reviews that shared included studies with the development reviews, or keeping one review from each cluster of reviews sharing studies (all 256 combinations), did not change the direction of the result for any strategy (Supplementary Table S6).

Counting missed studies instead of missed reports reduced the misses of every strategy, most for those involving an LLM (Supplementary Table S7). By study, strategy 1 with independent errors had no review below 0.95, strategy 1 with correlated errors had two, and set-depth rule 3 had one, so the uniqueness of the second-screener strategy held only when misses were counted by report, the main unit of counting. LLM-only screening still had four reviews below 0.95 by study.

Of the 79 final inclusions that Jev missed, 13 in nine reviews looked excludable from the abstract and were confirmed from the full text; 12 of these were secondary reports of included studies (Supplementary Table S8). Excluding these nine reviews did not change which strategies and settings met the criterion. All 31 studies still missed by study in the reviews where strategies 3 and 4 fell below the target matched the design that the review required (Supplementary Table S9); they differed in population or question instead. Twenty-nine final inclusions in eight of the 61 reviews were subpopulation-type inclusions, whose population was a subset of the review's population that the eligibility criteria did not name (Supplementary Table S10).

In 32 of the 61 reviews, a section of the eligibility criteria not passed to Jev held a condition affecting inclusion, most often a restriction on reported outcomes (22 reviews) (Supplementary Table S11). Passing the full criteria to Jev changed the share of final inclusions flagged from 0.970 to 0.967 (Supplementary Table S12).

#### Full-text assessment

<!-- outline 4.5 -->

With human specificity of 0.98, no result against the criterion and no count of misses changed; only the share sent to full text changed (Supplementary Table S13). The direction of the difference in full-text assessment therefore depended on the assumed human specificity. With the assumed specificity of 0.80, the second-screener strategy sent a review-level median of 0.362 of records to full text, against 0.378 for dual independent screening. With specificity of 0.98, close to that observed in published dual-screening data [Vembye 2025], the shares were 0.194 and 0.068 (about 2.9 times).

### External validation 2 with real dual-screening votes

#### Final inclusions caught

<!-- outline 4.2 (real votes) -->

External validation 2 comprised 10 reviews with two humans' recorded votes (80,661 records with two votes; 335 final inclusions). One human plus Jev caught all 335 final inclusions whichever of the two humans was kept (670 of 670 inclusion-human combinations), whereas the union of the two humans caught 314 of 335 (Table 3). LLM-only screening, the union of Jev and Qwen, also caught all 335; Jev alone caught 333.

#### Overlap and nature of the misses

<!-- outline 4.2 (P3b) and 4.4 (subpopulation-type inclusions) -->

The eight patterns of misses by human A, human B and Jev were close to those expected under independent errors (for example, 21 observed and 19.1 expected for inclusions missed by both humans and caught by Jev), but Jev missed only two final inclusions, so the votes could not distinguish independent from correlated errors (Supplementary Table S14). Sixty-nine of the 335 final inclusions, in nine reviews, were subpopulation-type inclusions: the union of the two humans missed seven, Jev one, and one human plus Jev none (Supplementary Table S10).

#### Full-text assessment

<!-- outline 4.5 -->

One human plus Jev, which sends a record to full text when either the human or Jev selects it, sent 0.184 of records to full text, against 0.082 for the two humans, which send a record when either human selects it (about 2.3 times; Table 3).

## Discussion

<!-- Discussion draft v2 (2026-10-26), copied from the Claude Doc without paragraph labels. No subheadings, limitations or conclusions sections are permitted. Not yet reviewed by the authors. -->

Using an LLM as the second screener was the only strategy that achieved a 50% reduction in title-and-abstract decisions and met our review-level criterion. We fixed four strategies in advance and applied them once to 61 reviews not used in their development. This strategy met the criterion only when human and LLM errors were independent (one review below 95% sensitivity, one-sided 95% lower bound 0.925). Under either error model, it missed fewer final inclusions than the two humans did. LLM-only screening and reading to a set depth did not meet the criterion. The two audit strategies met it, but only with close to the full human effort of dual independent screening. We judged each review against its own target and scored sensitivity against final inclusions that did not depend on LLM output. The price of this reduction was more full-text assessment with the real dual-screening votes and with a human specificity close to that observed in published data.

The second-screener strategy missed fewer final inclusions than dual independent screening under every error assumption we tested. Whether it met the criterion depended on how often the human and the LLM missed the same record. When we regenerated the human decisions, it met the criterion in 86% of replications with independent errors but in 10% with the correlated-error setting. These frequencies describe our fixed reviews and stored LLM outputs, not the chance of success in a new review. The real dual-screening votes in external validation 2 matched what independence predicts. Jev missed only two of their final inclusions, however, so the votes cannot distinguish independent from correlated errors. A replay of AI-assisted single screening in 160 Cochrane reviews found recall below 90% when human and model errors were highly correlated [Nowak 2026]. Error overlap is the condition on which this approach depends.

The second-screener strategy kept its advantage when we gave the other strategies the same imperfect human. Our main analysis gave the audit and set-depth strategies an error-free human checker. With the human assumptions of the second-screener strategy, they fell below the target in most reviews. The uniqueness of our result held only when we counted missed reports. When we counted missed studies, strategy 1 with correlated errors and one set-depth rule also met the criterion, while LLM-only screening still did not. Counting review by review matters because a high average sensitivity does not guarantee that every review reaches its target. Fagerberg and colleagues let two LLMs exclude records that no human then read, and reported a mean review-level sensitivity of 98.0% across 419 Cochrane reviews [Fagerberg 2026]. Yet 56 of 361 reviews still missed at least one inclusion. Ranking tools face the same limit [Wang 2025]. We did not choose among the strategies after seeing the results, and our plan reserves a prospective pilot for the second-screener strategy alone.

Errors in the reference standard did not explain the final inclusions that the LLM missed. Most were secondary reports of included studies, or studies whose participants or questions appeared to fall outside the written eligibility criteria. Of the 13 abstract-undecidable inclusions that Jev missed, 12 were secondary reports. Counting studies instead of reports removed many such misses, yet LLM-only screening still fell below the target in four reviews. All studies still missed in those reviews matched the design that the review required. They differed in population or question instead, such as cohorts of kidney transplant recipients in a review of tuberculosis. In external validation 2, Jev or Qwen caught every final inclusion, but success in 10 reviews cannot satisfy our criterion. Our case for keeping a human rests on the 61 reviews of external validation 1.

Review teams refine their eligibility criteria as they read records. Criteria fixed in a prompt at the outset do not follow these refinements. This is one reason to keep a human on every record. Guidance expects such refinement [Cochrane Handbook; MacDonald 2024], and published reviews often change their criteria after registration [Silagy 2002; Sandoval-Lentisco 2025; Hu 2021]. Studies of LLM screening report the same pattern [Homiar 2025; Lee 2026]. Our data add one example. Many final inclusions were subpopulation-type inclusions, whose population the eligibility criteria did not name. In external validation 2, the human and Jev missed different records of this type, and their union recovered all of them. A general sentence on subpopulations did not carry this line to Jev (Supplementary Table S15). Vembye and colleagues proposed one human with GPT as the second screener [Vembye 2025], and we tested that proposal against final inclusions. We did not observe how criteria changed during screening.

The 50% reduction applies to title-and-abstract decisions, not to total workload. The second-screener strategy can send more records to full-text assessment than dual independent screening. The direction depends on human specificity. Under our assumed value, both strategies sent a similar share of records to full-text assessment. With a specificity close to that observed in published dual-screening data, the share was about 2.9 times as high. Whether total cost falls depends on how long a full-text assessment takes relative to a title-and-abstract decision. At ten times as long, the second-screener strategy was cheaper in about half of the reviews. Reviewers who want to limit full-text work can have the same human re-read the records on which they and the LLM disagree. This step changes the union rule, so our results do not show whether it meets the criterion (Supplementary Table S16).

Our main limitation is that meeting the criterion rests on an assumption about how often human and LLM errors overlap. The real dual-screening votes could not distinguish independent from correlated errors, and they came from 10 reviews, mostly in social science and education. Second, 61 reviews give limited precision, and some reviews shared included studies, although removing them did not change the direction of the result for any strategy. Third, all reviews came from one benchmark, and we could not rule out that Jev had seen them during training. Jev is also available only through its provider, although an open-weight model reached similar aggregate accuracy in seven development reviews (Supplementary Table S17). Fourth, we replayed fixed criteria and stored outputs, so we did not capture changing criteria or run-to-run variation. Finally, we counted decisions, not time, and tested four fixed strategies. Sending LLM-positive records straight to full text would reduce human effort at title and abstract further. In exchange, it would add full-text work and remove the human's occasion to refine the criteria.

A prospective study should measure how often human and LLM errors overlap in de novo screening. It should take these measurements while the review team is still refining its criteria, and test whether one human reading every record absorbs these refinements. Eligibility criteria that name the subpopulations a review will include may raise the sensitivity of humans and LLMs alike.

In summary, reviewers conducting de novo systematic reviews can screen titles and abstracts with an LLM as the second screener instead of a second human. The human and the LLM should each read every record, and records that either selects should proceed to full-text assessment. Reviewers should expect more full-text work and should know that this evidence assumes largely independent human and LLM errors.

## Methods

<!-- The former Supplementary Methods S2 is merged here: the journal does not permit Supplementary Methods. -->

### Study design and reporting

We conducted a retrospective simulation study with a pre-specified external validation. We developed screening strategies on 189 development reviews, fixed four strategies with their settings, and applied them once to 61 reviews that were not used in development (external validation 1). We added a second external validation with real dual-screening votes in 10 reviews from published data [Vembye 2025] (external validation 2). We report the study following TRIPOD-LLM for the evaluation and classification items [Gallifant 2025] (checklist in the Supplementary Information) and with reference to the reporting items of RAISE 2 (draft for consultation, version 4, 25 August 2026) [Thomas 2026].

### Data

**Development reviews.** We used 189 Cochrane reviews whose search strategies were re-run in PubMed to rebuild the screened record sets (816,035 records; 4,579 final inclusions).

**External validation 1.** We used 61 reviews from the same benchmark that were not used in exploration (383,511 records; 2,629 final inclusions; Table 1). Fifty-three were intervention reviews, four diagnostic test accuracy reviews and four qualitative reviews; 42 had a last search on or after 1 January 2023.

**External validation 2 (real dual-screening votes).** From published data [Vembye 2025] we used the 10 reviews in which two humans' recorded title-and-abstract votes were available (90,593 records), mostly in social science and education. The authors of that dataset did not run GPT on these 10 reviews. We added final inclusions and eligibility criteria from the published reviews; for final inclusions, an LLM drafted the list and the principal investigator confirmed it. Whether the votes were initial independent decisions or votes made after consulting each other cannot be told from the public data.

**Reference standard.** Sensitivity was scored against final inclusions. During a strategy, human checking revealed only the title-and-abstract label; final inclusions were never revealed to the strategies. Recall refers to title-and-abstract labels and sensitivity to final inclusions.

### Large language models

Jev (jev-1.13.0) is an LLM-based judging model available through its provider's API; Qwen3.8 27B is an open-weight model. We refer to both as LLMs. Each record was sent once to each model with the review's long eligibility criteria (the Objectives and the Types of studies, participants and interventions sections) and a fixed prompt (version 1.13), and a record was LLM-positive when the output was 0.3 or higher. A record whose output could not be obtained counted as positive. Prompts contained no information that identifies the review (review title, authors, journal). Outputs were stored and every analysis was conditioned on this single run.

### Screening strategies

The four strategies differ in where a human stays. Human checking in strategies 2 and 3 followed a fixed ranking by Jev's output in descending order, with ties broken at random; active learning (ASReview) was not used. During a strategy, human checking revealed the title-and-abstract label; the final inclusion label was used only for scoring.

**Strategy 1, an LLM as the second screener.** One human screener and Jev each decide on every record independently, and records that either selects proceed to full-text assessment (the union rule). We call this the second-screener strategy. It has no statistical stopping rule.

**Strategy 2a, hybrid.** Humans check all Jev-positive records, then a random sample of 100 of the remaining records. If 19 or more title-and-abstract positives have been found by then, humans continue down the ranking and stop by the stopping test. If fewer than 19 have been found, screening stops without a test when the sample held no positive, and otherwise the stopping test is applied to the remaining records. The cut-off of 19 is the point below which the stopping test requires checking about 95% of the remaining records.

**Strategy 2b, adaptive with a safety stratum.** Prevalence is estimated by a stratified audit and assigned to low, middle or high categories (boundaries 0.5% and 5%); when the interval spans categories, the safer procedure is used. In the low category, humans check all Jev-positive records, then the stopping test is applied to the LLM-negative records. In the middle and high categories, humans check down the ranking and stop by the stopping test. We call strategies 2a and 2b the two audit strategies.

**Strategy 3, reading to a set depth.** Humans check down the ranking up to a share of records predicted by a set-depth rule from six features of the review that use no labels: the number of records, the shares of records in two output bands, the mean of the top 1% of outputs, the share of records without an abstract, and the length of the criteria. Three rules, built in pre-registration exploration on three splits of the 189 development reviews (margins 0.0, 1.0 and 0.75 on the logit scale), were applied unchanged, and each was judged separately. There is no stopping test.

**Strategy 4, LLM-only screening.** Records flagged by Jev or Qwen proceed to full-text assessment without human title-and-abstract screening.

**Comparators.** We compared the strategies with dual independent screening by two humans and with a single LLM (Jev alone; Qwen alone).

### Stopping test

The stopping rule is the whole procedure of strategies 2a and 2b; the stopping test is the hypergeometric test within it. From all unchecked records, a simple random sample is drawn and the null hypothesis that enough eligible records remain to prevent 95% recall of the title-and-abstract positives is tested. The sample size is the smallest that rejects the null hypothesis when the sample holds no positive, and the test rejects only then. The t-th test is made at level 0.05/2^t, so the levels sum to at most 0.05 however many tests are made. A sample used in a test moves to the checked set whatever the outcome. Along the ranking, humans check in steps of 5% of all records, and a test is made after a step that found no new positive. The guarantee concerns recall of the title-and-abstract labels, not sensitivity for final inclusions, and does not cover the route of strategy 2a that stops without a test.

### Human error model

Human title-and-abstract decisions were not observed in the 61 reviews, so we simulated them. A human screener sent a record to full-text assessment with probability 0.87 when it was a final inclusion or a title-and-abstract positive, and 0.20 when it was a title-and-abstract negative (specificity 0.80). These values come from the single-screening arm of a randomised trial [Gartlehner 2020]; applying its specificity to the title-and-abstract negatives and using the same probability for the two positive groups are additional assumptions without measurements. Errors were correlated through a Gaussian copula at two levels, both of which were run: independent errors, and correlated errors (0.5 between the human screener and Jev; 0.25 between the two human screeners). One pair of human decisions was generated per review and shared by strategy 1 and dual independent screening. Strategies 2 and 3 were replayed with error-free human checking.

### Outcomes and criterion

For each review we recorded whether sensitivity for final inclusions reached 0.95. Strategy 1 was evaluated under two human error assumptions, strategy 2 has two forms (2a and 2b) and strategy 3 has three set-depth rules, so we applied the criterion eight times (Table 2). The criterion was that the one-sided 95% Clopper–Pearson lower limit of the proportion of reviews reaching 0.95 exceeded 0.90, which allows at most two of 61 reviews below 0.95 (lower limit 0.9004). Human effort was the number of human title-and-abstract decisions divided by twice the number of records, so that dual independent screening gives 1.0; for strategies 2 and 3, one record checked by humans counted as two decisions. Effort does not include full-text assessment, and we did not measure time. We summarised proportions across reviews as review-level median estimates from random-effects models, and effort as medians and quartiles. We also report missed final inclusions and the share of records sent to full-text assessment.

### Development and fixing the protocol

Before the external validation we explored strategies on the development reviews. The original design selected one of 18 candidate configurations. Arithmetic showed that a safety layer that audits LLM-negative records and stops by a stopping test makes humans read about 95% of the remaining records in reviews with 18 or fewer title-and-abstract positives. Together with the replays of the 189 development reviews (Results; Supplementary Table S1), this led us to reduce the design to four strategies that keep humans in different places. The rules of strategy 3 were built on three splits of the development reviews and each was evaluated on the reviews outside its split. Active learning that updates the ranking with human labels was not among the four strategies; arithmetic on the development reviews, computed after the external validation, shows why one imperfect human would be unlikely to stop early with it (Supplementary Table S18).

The protocol (version 2.0) and the execution plan were fixed in a repository commit (private repository `2cbd2a1`; public repository `71c48fd`, 8 October 2026) before any model was run on the 61 reviews. The four strategies, their settings, the formulas of strategy 3, the criterion, and the use of the results were not changed after the results were seen. We did not correct for multiplicity across the eight applications of the criterion, and we did not select one strategy among those that met it. A commit is not a third-party timestamp; the full history, with record-level labels removed, is public (see Data availability).

### Analysis of external validation 2

In external validation 2 the two humans' recorded votes were used as observed, and only records with two votes entered the analyses (80,661 records; 335 of 519 final inclusions). Dual independent screening was the union of the two humans' votes. For one human, and for one human plus an LLM, each of the two humans was kept in turn and the two cases were counted with equal weight, so the denominator was 670 inclusion-human combinations and the review-level intervals of these rows are too narrow. A record proceeded to full-text assessment when the human or the LLM selected it. This external validation was planned as pre-registration exploration with no pass mark. Success in all 10 reviews would give a one-sided 95% lower limit of 0.741, so it cannot test the criterion.

### Analyses added after the results were seen

We added the following analyses after seeing the external-validation results. The definition of each was fixed in a commit before it was computed or read, and none changed any result against the criterion in Table 2. In external validation 1: a grid of human error assumptions (200 replications per setting; Figure 2) and human errors coinciding within studies; the same imperfect human in strategies 2 and 3; human effort of the audit strategies by number of title-and-abstract positives; threshold curves; overlap with the development reviews and reviews sharing included studies; sensitivity counted by study instead of by report; a check of study designs among the misses; counts of subpopulation-type inclusions; eligibility conditions not passed to Jev; Jev reruns with the full eligibility criteria and with one general sentence; and human specificity of 0.98. In external validation 2: robustness checks, the eight-pattern table of misses and counts of subpopulation-type inclusions. Inclusions not decidable from the title and abstract (abstract-undecidable inclusions) were a planned secondary analysis.

### Open-weight model

Because Jev is available only through its provider, we compared an open-weight judging model (Decision 2.0 Lux 9B) with Jev, Qwen and DeepSeek in seven development reviews chosen before any request (37,215 records; 209 final inclusions) as pre-registration exploration (Supplementary Table S17). No pass mark was set and the model was not used in the four strategies.

### Randomness

Random numbers were derived from master seed 20260719, and each strategy was replayed once per review; no replay was repeated or selected.

## Data availability

Protocol, decision log, plans and aggregate results are available at https://github.com/youkiti/tiab-llm-second-screener (to be made public at preprint submission). Record-level labels of the benchmarks are withheld to avoid their use in model training; they are available to editors and reviewers on request. The screening data used in external validation 2 are available from the original authors' repository [Vembye 2025].

## Code availability

The code for the simulation, the replays and the tables and figures is available at https://github.com/youkiti/tiab-llm-second-screener under the MIT licence (to be made public at preprint submission).

## Acknowledgements

This research was supported by AMED under Grant Number JP26rea522132. [Other acknowledgements to be added.]

## Author contributions

[to be added, by initials]

## Competing interests

[to be added]

## References

<!-- Placeholders, to be numbered in order of appearance in Nature style (up to 60, not strictly enforced). -->

- Fagerberg 2026, medRxiv, doi:10.64898/2026.06.02.26354724
- Flemyng 2025, position statement on AI use in evidence synthesis, Environ Evid 14:20, doi:10.1186/s13750-025-00374-5
- Gallifant 2025, TRIPOD-LLM, Nat Med 31:60-69, doi:10.1038/s41591-024-03425-5
- Gartlehner 2020, single-reviewer screening trial
- Homiar 2025, BMJ Ment Health, doi:10.1136/bmjment-2025-301762
- Hu 2021, Res Synth Methods
- Lee 2026, J Epidemiol, doi:10.2188/jea.JE20260233
- MacDonald 2024, Campbell guidance, doi:10.1002/cl2.1433
- MECIR; Cochrane Handbook (chapters 3, 4 and 6)
- Nowak 2026, Value Health 29(Suppl 6):S311, doi:10.1016/j.jval.2026.03.1576
- Sandoval-Lentisco 2025, Adv Methods Pract Psychol Sci, doi:10.1177/25152459241300113
- Silagy 2002, JAMA 287:2831-2834, doi:10.1001/jama.287.21.2831
- Thomas 2026, RAISE 2 (draft for consultation, version 4, 25 August 2026), OSF, doi:10.17605/OSF.IO/FWAUD
- Vembye 2025, Psychol Methods, doi:10.1037/met0000769
- Waffenschmidt 2019
- Wang 2025, TrialMind, npj Digit Med

## Figure legends

**Figure 1. Sensitivity for final inclusions in each of the 61 reviews of external validation 1, by strategy and setting.** Each dot is one review; filled dots count reports (the main unit) and open dots count studies. The dashed line marks 0.95. The right-hand columns give the number of reviews below 0.95 by report (by study) and the median human effort. File: `docs/figures/external61_figure1.png`.

**Figure 2. Proportion of 200 replications meeting the criterion under different human error assumptions (61 reviews).** Left: the second-screener strategy (one human + Jev); right: dual independent screening. Lines show the correlation between errors; the dotted line marks the human sensitivity assumed in the main analysis. Human specificity 0.80. File: `docs/figures/posthoc_p1a.png`.

## Tables

### Table 1. Characteristics of the reviews

<!-- copied from docs/tables/table1.md -->

| Characteristic | Development (189 reviews) | External validation 1 (61 reviews) | External validation 2 (10 reviews) |
| --- | --- | --- | --- |
| Reviews | 189 | 61 | 10 |
| Records | 816,035; 1,698 [578.5, 5,197.5] | 383,511; 3,015 [895, 7,171] | 90,593; 9,109.5 [4,792, 13,725] |
| Final inclusions | 4,579; 14 [6, 29.5] | 2,629; 20 [11.5, 50.5] | 519; 39.5 [11.25, 87.75] |
| Title-and-abstract positives | 10,215; 36 [20, 72.5] | 4,840; 40 [28.5, 134.5] | 3,658; 375.5 [236.5, 478] |
| Final inclusions per record (%) | 1.0% [0.2%, 3.2%] | 1.0% [0.3%, 2.4%] | 0.5% [0.1%, 1.3%] |
| Reviews with fewer than 20 final inclusions | 118 (62.4%) | 30 (49.2%) | 3 (30.0%) |
| Reviews with 18 or fewer title-and-abstract positives | 44 (23.3%) | 11 (18.0%) | 0 (0.0%) |
| Review type: intervention / diagnostic accuracy / qualitative | not recorded | 53 / 4 / 4 | not recorded |
| Last search date: range; on or after 2023-01-01 | 2015-01-20 to 2025-09-01; 13 (6.9%) | 2018-01-24 to 2025-08-07; 42 (68.9%) | not recorded |

Values are total; median per review [Q1, Q3] for counts, median per review [Q1, Q3] for percentages, and n (%) for review counts. External validation 2: 10 reviews with two humans' recorded title-and-abstract votes from published data. Of its 519 final inclusions, 335 had two votes and were used in the analyses.

### Table 2. The four strategies against the criterion (external validation 1, 61 reviews)

<!-- copied from docs/tables/table2.md -->

| Strategy | Setting | Reviews below 0.95 (of 61) | One-sided 95% lower bound | Criterion met | Human effort, median | Sensitivity, review-level median estimate [95% CI] | Missed final inclusions (reports / reviews) | Share sent to full text, review-level median estimate [95% CI] |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | One human + Jev (independent errors) | 1 | 0.925 | Yes | 0.50 | 0.997 [0.991, 0.999] | 11 / 8 | 0.362 [0.331, 0.394] |
| 1 | One human + Jev (correlated errors) | 4 | 0.856 | No | 0.50 | 0.990 [0.983, 0.995] | 36 / 16 | 0.326 [0.299, 0.355] |
| 2a | Hybrid | 1 | 0.925 | Yes | 0.87 | — (pooled 0.999) | 2 / 2 | 0.020 [0.014, 0.028]† |
| 2b | Adaptive with a safety stratum | 0 | 0.952 | Yes | 0.94 | — (pooled 0.998) | 5 / 3 | 0.020 [0.014, 0.028]† |
| 3 | Read to a set depth, rule 1 | 6 | 0.815 | No | 0.19 | 0.994 [0.985, 0.997] | 45 / 15 | not computed |
| 3 | Read to a set depth, rule 2 | 6 | 0.815 | No | 0.29 | 0.999 [0.992, 1.000] | 16 / 9 | not computed |
| 3 | Read to a set depth, rule 3 | 4 | 0.856 | No | 0.39 | 1.000 [0.992, 1.000]‡ | 14 / 6 | not computed |
| 4 | Jev or Qwen positive | 8 | 0.776 | No | 0.00 | 0.990 [0.980, 0.995] | 55 / 18 | 0.190 [0.152, 0.234] |
| Ref. | Two humans (independent errors) | 6 | 0.815 | — | 1.00 | — (pooled 0.981) | 51 / 23 | 0.378 [0.372, 0.384] |
| Ref. | Two humans (correlated errors) | 11 | 0.719 | — | 1.00 | — (pooled 0.968) | 83 / 32 | 0.358 [0.352, 0.365] |
| Ref. | Jev alone | 11 | 0.719 | — | 0.00 | 0.985 [0.972, 0.992] | 79 / 22 | 0.162 [0.129, 0.202] |
| Ref. | Qwen alone | 11 | 0.719 | — | 0.00 | 0.984 [0.971, 0.992] | 92 / 21 | 0.135 [0.107, 0.168] |

The strategies and their settings were fixed before the external validation; the criterion was applied to the eight rows of strategies 1 to 4, not to the reference rows. Human effort is relative to two humans reading every record. Human title-and-abstract decisions in strategy 1 and in dual independent screening (Two humans) were simulated with sensitivity 0.87 and specificity 0.80 for each human; strategies 2a, 2b and 3 assume error-free human checking. — : the review-level model could not be estimated reliably (few reviews with a miss, or between-review variance estimated as zero); the pooled proportion is shown instead. Values rounded to 1.000 can still be below one. ‡ The estimate lies at the boundary of the parameter space and should not be read as a summary. † For 2a and 2b, the share of title-and-abstract positives found by human checking; not comparable with the other rows. Jev: LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B. We refer to both as LLMs.

### Table 3. External validation 2, real dual-screening votes (10 reviews)

<!-- copied from docs/tables/table3.md -->

| Strategy | Final inclusions caught (events/total and proportion) | Reviews with a missed inclusion | Share sent to full text, review-level median estimate [95% CI] | Human effort |
| --- | --- | --- | --- | --- |
| Two humans (union) | 314/335 (0.937) | 4 | 0.082 [0.037, 0.170] | 1.00 |
| One human | 543/670 (0.810) | 8 | 0.056 [0.025, 0.123] | 0.50 |
| One human + Jev | 670/670 (1.000) | 0 | 0.184 [0.115, 0.283] | 0.50 |
| One human + Qwen | 663/670 (0.990) | 2 | 0.121 [0.071, 0.198] | 0.50 |
| Jev alone | 333/335 (0.994) | 2 | 0.159 [0.095, 0.254] | 0.00 |
| Jev or Qwen | 335/335 (1.000) | 0 | 0.177 [0.107, 0.278] | 0.00 |

The one-human rows count each of the two humans once (denominator = votes), so their intervals are too narrow. The two-human row sends a record to full text when either human selects it; the one-human + LLM rows when either the human or the LLM selects it.

## Supplementary Information (list)

<!-- Submitted as one merged PDF. Supplementary Methods are not permitted, so the former S2 is in the main Methods. Numbered in order of first citation in the main text (Results, Discussion, Methods). Renumbered again on 2026-10-29 after the Results were rearranged in the order of the data; the number in review copy 2 (2026-10-29) is in brackets. S19 and S20 are not cited in the main text yet. Large tables can go as Supplementary Data. -->

- S1 Development results (189 reviews) [copy 2: S17]
- S2 Human errors coinciding within studies [S2]
- S3 Human effort of the audit strategies by number of title-and-abstract positives (`docs/tables/s09_effort_bands.md`) [S5]
- S4 Strategies 2 and 3 with the same imperfect human (`s08_p1f.md`) [S6]
- S5 Threshold curves for LLM-only screening (figure) [S7]
- S6 Reviews sharing included studies [S1]
- S7 Sensitivity counted by study [S8]
- S8 Abstract-undecidable inclusions [S9]
- S9 Study designs of the studies still missed (`s13_design_check.md`) [S10]
- S10 Subpopulation-type inclusions (external validation 1 and 2) [S11]
- S11 Eligibility conditions not passed to Jev [S12]
- S12 Jev rerun with the full eligibility criteria (`s20_full_criteria.md`) [S13]
- S13 Human specificity of 0.98 [S4]
- S14 Robustness of external validation 2 and the overlap of misses (figure) [S3]
- S15 Jev rerun with one general sentence on subpopulations (`s17_operational_sentence.md`) [S14]
- S16 Re-reading disagreements by the same human (`s16_reread.md`) [S15]
- S17 An open-weight judging model against Jev (`s21_open_weight.md`) [S16]
- S18 Arithmetic for active learning (`s19_perfect_ranking.md`) [S18]
- S19 Strata (fewer than 20 final inclusions, review type, last search date) and the routes of strategy 2a [S19] (not cited yet)
- S20 Between-review variation in disagreement between Jev and the reference labels (figure) [S20] (not cited yet)
- TRIPOD-LLM checklist (to be prepared)

Also required by the journal: the Editorial Policy Checklist (before peer review) and the Nature Portfolio Reporting Summary (with the revised manuscript after peer review).

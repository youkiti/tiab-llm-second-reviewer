# Large language models as the second reviewer for de novo systematic reviews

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
Status: the whole text was proofread and revised by the corresponding author in the Claude Doc https://claude.ai/artifact/Nqijq5K7Gp3XtNpWrkgPsu (rev 60, 2026-11-01); it has not yet been reviewed by the coauthors. Numbers come only from the outline. Citations are placeholders [Author year] to be numbered.
-->

**Authors:** Yuki Kataoka^1–6^, Ryuhei So^3,7,8^, Yasushi Tsujimoto^3,9,10^, Atsushi Mizuno^11^, Rikuta Hamaya^12^, Hisashi Noma^13,14^, Kimi Oseto^15^, Toshi A. Furukawa^10^

**Affiliations:**

1. Center for Postgraduate Clinical Training and Career Development, Nagoya University Hospital, Nagoya, Aichi, Japan
2. Center for Medical Education, Graduate School of Medicine, Nagoya University, Nagoya, Aichi, Japan
3. Scientific Research WorkS Peer Support Group (SRWS-PSG), Osaka, Japan
4. Department of Healthcare Epidemiology, Graduate School of Medicine, Kyoto University, Kyoto, Japan
5. Department of International and Community Oral Health, Tohoku University Graduate School of Dentistry, Sendai, Miyagi, Japan
6. Department of Internal Medicine, Kyoto Min-iren Asukai Hospital, Kyoto, Japan
7. Department of Psychiatry, Okayama Psychiatric Medical Center, Okayama, Japan
8. Department of Public Health, Okayama University Graduate School of Medicine, Dentistry and Pharmaceutical Sciences, Okayama, Japan
9. Oku Medical Clinic, Osaka, Japan
10. Department of Health Promotion and Human Behavior, Kyoto University Graduate School of Medicine/School of Public Health, Kyoto, Japan
11. Department of Cardiovascular Medicine, St. Luke's International Hospital, St. Luke's International University, Tokyo, Japan
12. Division of Preventive Medicine, Department of Medicine, Brigham and Women's Hospital and Harvard Medical School, Boston, MA, USA
13. Department of Interdisciplinary Statistical Mathematics, The Institute of Statistical Mathematics, Tachikawa, Tokyo, Japan
14. The Graduate Institute for Advanced Studies, The Graduate University for Advanced Studies (SOKENDAI), Tachikawa, Tokyo, Japan
15. Nara Medical University Library, Kashihara, Nara, Japan

**Corresponding author:** Yuki Kataoka (youkiti@gmail.com)

**ORCID:** Yuki Kataoka <https://orcid.org/0000-0001-7982-5213>; Ryuhei So <https://orcid.org/0000-0002-9838-350X>; Yasushi Tsujimoto <https://orcid.org/0000-0002-7214-5589>; Atsushi Mizuno <https://orcid.org/0000-0002-7596-7633>; Rikuta Hamaya <https://orcid.org/0009-0001-2129-8956>; Hisashi Noma <https://orcid.org/0000-0002-2520-9949>; Toshi A. Furukawa <https://orcid.org/0000-0003-2159-3776>

## Abstract

<!-- 150 words (split on spaces). 2026-12-01: rewritten from the co-author's tracked change of 2026-11-30 (H.N., item 5): 60/61 and 57/61, the 200 simulation runs 173/200 and 19/200, the sentence that Jev missed only two reports (restored on the corresponding author's decision) and the conclusion on prospective evaluation. Renamed for the other co-author's comments (T.A.F.): "fixed every setting" replaces "fixed their settings" (the settings are listed in the Introduction), and the terms follow Box 1. 2026-12-02: the audit strategies and the preset-depth rules get one sentence each, so that all four strategies have a result (reader feedback). -->

<!-- 2026-12-04: rewritten for the co-author's seven comments of 2026-12-03 (T.A.F.), on the corresponding author's decision: the abstract uses none of the Box 1 terms (reliability criterion, audit, preset-depth, effort), the 200 post hoc simulations (173/200 and 19/200) and the sentence that Jev missed only two reports stay in the Results and Discussion only, and the conclusion stays "prospective evaluation". -->

<!-- 2026-12-04, later the same day: the abstract now follows the co-author's own rewrite (T.A.F., 183 words), cut to 150 words on the corresponding author's decisions: one background sentence ("after tuning on known answers, which de novo reviews lack"), the two simulated humans (55 and 50) joined to the main result, "87% and 94%" (two medians, not a range), "both had judged" (335 of 517), and the strategy names of the main text (second-reviewer strategy, audits, preset-depth rules, LLM-only screening). The first Discussion paragraph now says "prospective evaluation" like the abstract and the last paragraph. -->

<!-- 2026-12-04, evening: the abstract is now the co-author's second rewrite (T.A.F., 149 words, written into the shared docx), with two changes on the corresponding author's decision: "moderate sensitivity" became "high sensitivity" (the Discussion cites a mean review-level sensitivity of 0.980), and ", so results cannot be extrapolated to de novo reviews" became ", which is impossible in de novo reviews". The two simulated humans (55 and 50), the audit effort (87% and 94%), "both had judged" (335 of 517) and "not sole" are no longer in the abstract and stay in the main text. In the Introduction, two sentences follow the co-author's edits: the last sentence of the second paragraph (as the co-author wrote it, on the corresponding author's decision) and the first sentence of the fifth paragraph (with "once" kept). -->

Title-and-abstract screening by two independent reviewers is laborious. Large language models (LLMs) have shown high sensitivity, but often with settings tuned on the reviews evaluated, which is impossible in de novo reviews. We developed four human–LLM strategies in 186 Cochrane reviews, fixed all settings, and applied them to 61 new reviews, requiring at least 59 to reach 0.95 sensitivity for included reports. With one simulated human and an LLM (the second-reviewer strategy), 60 reviews reached the target under independent errors and 57 under correlated errors. Audits of LLM-excluded records succeeded only with error-free human checking. Preset-depth reading (55–57 reviews) and LLM-only screening (53) fell short. In 10 reviews with real dual-screening data, the second-reviewer strategy found all 335 included reports, versus 314 for both humans, but sent 2.3 times as many records to full-text assessment. These findings support prospective evaluation of an LLM as the second reviewer.

## Introduction

Systematic reviews rely on dual independent screening, in which two people read every title and abstract and either can catch a study that the other missed [Gartlehner 2020; Waffenschmidt 2019]. Reading every record twice is laborious: at a median of 17.2 minutes per 100 records for each reviewer, 3,000 records take two reviewers about 17 person-hours [Oami 2024]. Evaluations on completed reviews report that large language models (LLMs) find most of the studies included by human reviewers, although sensitivity varies across reviews [Wang 2025; Fagerberg 2026; Vembye 2025].

These evaluations summarize performance as the mean or median sensitivity across reviews. A review team, however, screens one review and needs to know whether that review will reach its target, and a mean sensitivity of 0.95 can hide reviews well below it [Fagerberg 2026; Clark 2025]. The relevant measure is therefore the proportion of reviews that reach the target. Reported sensitivity also rests on choices made with the answers in hand, such as a set of records built to contain the studies already known to be included [Wang 2025] or prompts and thresholds tuned on the reviews being evaluated [Vembye 2025; Clark 2025]. Because a de novo review starts without labels, without a list of included studies and without a known prevalence, assessment of LLM's performance in a de novo review requires that the LLM and the settings be fixed before screening begins.

How the human should work with a fixed LLM has also not been compared directly. Several roles are possible. One role, proposed from evaluations with settings tuned on the same reviews, keeps a human on every record and lets an LLM replace the second reviewer. Disagreements are resolved or, if the LLM's specificity is very high, a record that either selects proceeds to full-text assessment. Under the second rule, one human still reads every record and no disagreement needs resolving, so the human title-and-abstract decisions fall by half, but no further [Vembye 2025]. Another role uses priority screening tools such as ASReview, which rank records and let humans stop reading early [van de Schoot 2021]. Humans could also check the records that the LLM excludes, or only a sample of them [Louw 2026]. In a recent simulation of 15 stopping methods, only one method never stopped before reaching its target recall, and that method read many extra records [Repke 2026]. That study excluded small datasets and did not fix settings in advance. Whether any of these roles keeps each review at its target when the LLM is fixed in advance is unknown.

We aimed to determine which role for the human would let a review that uses an LLM fixed in advance reach 0.95 sensitivity for included reports (records that the review included after full-text assessment), with fewer human title-and-abstract decisions than dual independent screening. We also examined how often a human and an LLM missed the same included report. We compared four strategies (Figure 1b). In the second-reviewer strategy, one human and an LLM each screen every record, and a record that either selects proceeds to full-text assessment. In the two audits of LLM-excluded records, humans check only part of the records and, in most reviews, stop when a statistical test allows. The positives-first audit starts with all records that the LLM selects and then a random sample of the rest. The prevalence-guided audit starts with random samples of the records that the LLM selects and of those it rejects, estimates from them how common screening-positive records are, and chooses its checking procedure from that estimate. In preset-depth reading, humans read only the top of the LLM's ranking, to a depth that a rule predicts before any record is read. We built three such rules, for shallow, intermediate and deep reading. In LLM-only screening, a record that either of two LLMs selects proceeds without human screening.

We developed the strategies on one set of completed Cochrane reviews (development reviews), fixed every setting, such as the LLM threshold, the audit sample sizes and the depth rules, and then applied them once to a new set of Cochrane reviews (Figure 1a). No record was re-screened by a human for this study. We took the records and decisions of completed reviews, obtained LLM outputs for every record and computed what each strategy would have selected. The 61 Cochrane reviews used to test the strategies (test reviews) recorded only the decisions that each review team agreed on. Wherever a strategy needed the decisions of an individual human reviewer, we therefore simulated them. In 10 further reviews, the recorded decisions of two human reviewers were available (real-decision reviews), and nothing was simulated. We judged each strategy at two levels. Within a review, the sensitivity target was 0.95. Across the 61 test reviews, the reliability criterion required at least 59 reviews to reach the target, which keeps the one-sided 95% lower confidence limit for the proportion of reviews reaching it above 0.90 (Methods). Box 1 defines the terms used throughout.

**Box 1. Key terms**

| Term | Meaning in this study |
| --- | --- |
| Included report | A record that the review included after full-text assessment. This is the reference standard. A study with several reports counts once for each report. |
| Screening-positive record | A record that the original review team sent from title-and-abstract screening to full-text assessment, whether or not it was finally included. |
| Sensitivity | The proportion of a review's included reports that a strategy sends to full-text assessment. |
| Recall | The proportion of a review's screening-positive records that human checking or an LLM finds. Cited studies may use recall for included studies. |
| Sensitivity target | A sensitivity of 0.95 or higher within one review. A review either reaches the target or does not. |
| Reliability criterion | The one-sided 95% lower confidence limit for the proportion of reviews reaching the target exceeds 0.90. In the 61 test reviews, at least 59 must reach the target. A strategy either meets the criterion or does not. |
| Human effort | The number of human title-and-abstract decisions divided by twice the number of records. Dual independent screening gives 1.0 and one human reading every record gives 0.5. |
| LLM-selected, LLM-excluded | A record with an LLM output of 0.3 or higher, or below 0.3. |
| Stopping test | A statistical test, used in audits of LLM-excluded records, that tells humans when they may stop checking records. |
| Independent or correlated errors | Whether a human and an LLM (or two humans) miss eligible records independently of each other, or tend to miss the same records. |
| Typical-review estimate | The proportion in a typical review (one whose random effect is zero), from a random-effects model across reviews. |

## Results

<!-- 2026-12-01: rearranged for the co-author's comments (T.A.F.) in the order of his Introduction-Methods-Results rewrite: the pre-specified primary analysis, its robustness, the analyses that explain it, then evaluation 2. Each subsection says whether it was pre-specified or added after the results were seen (checked against Methods and docs/experiment_plan_external61.md, not taken from the rewrite). Headings: outline section 4, "並べ方と用語（2026-12-01）". -->

### Characteristics of the reviews

We developed the four strategies in 186 Cochrane reviews (development reviews, Table 1). The development reviews had a median of 1,733 records and 14 included reports per review. We then applied the fixed strategies once to 61 other Cochrane reviews (test reviews). Cochrane reviews record only the review team's agreed decisions. The test reviews had a median of 3,015 records and 20 included reports per review, and 30 (49.2%) had fewer than 20 included reports, in which a single miss takes sensitivity below 0.95. We also used 10 further reviews, mostly in social science and education, with published decisions of two human reviewers (real-decision reviews).

### Development in the 186 reviews

In the 186 development reviews, human effort with the second-reviewer strategy (strategy 1) was 0.50 by design. We implemented one simulated imperfect human reviewer (sensitivity 0.87 and specificity 0.80, Methods) in the second-reviewer strategy. It reached the target in 181 of the 186 reviews (97.3%) when errors were independent between human and LLM, and in 174 (93.5%) when they were correlated (latent correlation 0.5, Supplementary Table S1). The audits of LLM-excluded records (strategies 2a and 2b) reached it in 185 and 186 reviews (99.5% and 100%) and needed human effort of 0.92 to 0.99. Preset-depth reading (strategy 3), with each of its three rules tested on the reviews outside those it was built on, reached it in 180 of 186 reviews (96.8%) in total, with median human effort of 0.36. LLM-only screening (strategy 4), which needs no human effort, reached it in 175 of 186 (94.1%). We fixed all four strategies and their settings before applying them to the test reviews.

### Test reviews, primary analysis: which strategies met the reliability criterion

This analysis was specified before the strategies were applied to the test reviews. Because the 61 test reviews record only the review team's agreed decisions, we simulated the decisions of individual human reviewers for the second-reviewer strategy and for dual independent screening. Each simulated reviewer sent an included report or another screening-positive record to full-text assessment with probability 0.87 and any other record with probability 0.20, values from a randomized trial of single-reviewer screening [Gartlehner 2020] (Methods). We assumed either independent or correlated human and LLM errors. LLM-only screening involves no human decision, and audits of LLM-excluded records and preset-depth reading take the review team's recorded title-and-abstract labels as error-free human checking.

Three of the eight applications met the reliability criterion: the second-reviewer strategy when we assumed independent errors (60 of the 61 reviews reached the target, against the 59 required) and both audits (60 and 61 reviews, Table 2, Figure 2). Five did not: the second-reviewer strategy when we assumed correlated errors (57 reviews), preset-depth reading at all three depths (55, 55 and 57 reviews) and LLM-only screening (53 reviews). Of the strategies that met the reliability criterion, only the second-reviewer strategy reduced human effort to one half. The audits needed 0.87 and 0.94 of the human title-and-abstract decisions of dual independent screening. Supplementary Table S2 gives sensitivity and the share of records sent to full-text assessment for each row of Table 2, as typical-review estimates where the model could be estimated reliably and as pooled values otherwise.

Dual independent screening by two simulated humans, the practice that the second-reviewer strategy would replace, would not have met the reliability criterion either. It was a comparator and was not judged, but it reached the target in only 55 of the 61 reviews with independent errors and in 50 with correlated errors (Table 2). Of the 2,629 included reports in the 61 reviews, the second-reviewer strategy missed 11 and two humans missed 51 when errors were independent. When errors were correlated, the second-reviewer strategy missed 36 and two humans missed 83. Jev alone and Qwen alone each reached the target in 50 of the 61 reviews and missed 79 and 92 included reports.

### Test reviews, robustness of the primary analysis

The analyses in this section were added after the results were seen, except the planned strata. None changed any result against the reliability criterion in Table 2.

#### Dependence on the assumed human errors

Because the human decisions in the test reviews were simulated, these 61 reviews cannot show whether real human errors are independent of the LLM's. We therefore redrew the human title-and-abstract decisions 200 times for each combination of human sensitivity and error correlation, keeping the 61 reviews and the stored LLM outputs fixed (Figure 3). When we set human sensitivity to 0.87 and assumed independent errors, the second-reviewer strategy met the reliability criterion in 86.5% of the 200 simulation runs. Screening by two humans without an LLM met it in 2.5%. When we assumed correlated errors (latent correlation 0.5 between human and LLM errors), the second-reviewer strategy met the reliability criterion in 9.5% of the simulation runs when human sensitivity was 0.87 and in 75.0% when it was 0.95.

Meeting the reliability criterion and missing fewer included reports than dual independent screening are separate questions. Jev alone missed 3.0% of the included reports (79 of 2,629). A human with sensitivity 0.87 misses 13%. Accordingly, when human sensitivity was 0.87, the second-reviewer strategy had fewer mean misses per simulation run than dual independent screening under every error assumption. The mean misses were 10.1 versus 44.3 when errors were independent, 33.1 versus 78.2 when the latent correlation between human and LLM errors was 0.5, and 50.0 versus 122.6 when it was 0.75. Dual independent screening had fewer mean misses only when human sensitivity was 0.98, or when it was 0.95 and the latent correlation was 0.5. Letting human errors coincide within the reports of one study did not change which of the two missed fewer (Supplementary Table S3). The real-decision reviews were used to examine whether the errors of real human reviewers are independent of the LLM's.

#### The same imperfect human in every strategy

The results for audits of LLM-excluded records and preset-depth reading in Table 2 assume error-free human checking, whereas the second-reviewer strategy has one imperfect human. The comparison across strategies is therefore not on equal terms. When we gave strategies 2 and 3 the same imperfect human as strategy 1 (sensitivity 0.87 and specificity 0.80), only 12 or 13 of the 61 reviews reached the target for each audit and each depth of preset-depth reading, under either error assumption (Supplementary Table S4).

#### Overlap with the development reviews and counting by study

Seventeen of the 61 test reviews (27.9%) shared at least one included study with the development reviews, and removing them changed the number of reviews that did not reach the target by at most one for any strategy. In the remaining 44 reviews, the reliability criterion requires every review to reach the target. The second-reviewer strategy with independent errors and the audit of LLM-excluded records (positives first) each had one review that did not. Only the audit of LLM-excluded records (prevalence-guided) met the reliability criterion. Keeping one review from each group of test reviews that shared studies did not change which strategies met the reliability criterion (Supplementary Table S5). When we counted each study once instead of each report, preset-depth reading (deep) also met the reliability criterion (60 reviews, median human effort 0.39). The second-reviewer strategy met it under both error assumptions (61 and 59 reviews), and LLM-only screening still did not (57 reviews, Supplementary Table S6).

#### Planned strata

Results by the planned strata (fewer than 20 included reports, review type and last search date) are in Supplementary Table S7.

### Test reviews, explaining the results

Three summaries in this section were planned: the routes of the audit of LLM-excluded records (positives first), the share of records sent to full-text assessment at the assumed human specificity of 0.80, and the secondary analysis of included reports that could not be judged from the title and abstract. The other analyses were added after the results were seen.

#### Why the audits of LLM-excluded records saved little human effort

The strategies in which humans read only some of the records either saved little human effort (the audits) or did not meet the reliability criterion (preset-depth reading, Table 2). The high effort of the audits did not come only from the 11 reviews (18.0%) with 18 or fewer screening-positive records, in which the stopping test requires checking at least 95% of the remaining records (Methods). Most of the human effort of the positives-first audit came from the 42 reviews (68.9%) in which humans checked down the ranking until the stopping test allowed them to stop (median human effort 0.86, Supplementary Table S8). Preset-depth reading reduced human effort to between 0.19 and 0.39 and did not meet the reliability criterion.

#### Why LLM-only screening fell short

LLM-only screening did not meet the reliability criterion, and this result involves no simulated human. LLM-only screening, in which a record selected by either Jev or Qwen proceeds, reached the target in 53 of the 61 reviews and missed 55 of the 2,629 included reports. Jev alone, the LLM in strategies 1 to 3, reached it in 50 reviews and missed 79 (Table 2). Lowering the threshold from the 0.3 of the main analysis was not a practical remedy. Among thresholds tested in steps of 0.05, Jev alone and LLM-only screening met the reliability criterion only when the threshold was 0.15 or lower. When it was 0.15, they sent 142,775 (37.2%) and 144,151 (37.6%) of the 383,511 records to full-text assessment (Supplementary Figure S1).

More than half of the 79 included reports that Jev alone missed (42, 53.2%) either could not be judged from the title and abstract or belonged to a population that the eligibility criteria did not name. Thirteen (16.5%), in nine reviews, could not be judged from the title and abstract: the title and abstract alone pointed to exclusion, and the review team included the record after reading the full text. Twelve of the 13 were secondary reports of included studies, such as secondary analyses or companion qualitative studies (Supplementary Table S9). Excluding the nine reviews with such reports, a planned secondary analysis, did not change which strategies met the reliability criterion. A further 29 (36.7%), in eight reviews, were unnamed-subpopulation reports, in which the study population was a subset of the review's population that the eligibility criteria did not name (Supplementary Table S10).

#### Study designs of the missed studies

This check counted studies, not reports. It covered the studies that preset-depth reading or LLM-only screening missed in the reviews where these strategies did not reach the target, not the 79 reports that Jev alone missed. There were 31 such studies, and all had the study design that the review required. They differed from the review in population or question (Supplementary Table S11).

#### Full eligibility criteria for Jev

Giving Jev the full eligibility criteria did not raise its sensitivity. In the main analysis, Jev received only the main eligibility sections of each review. In 32 of the 61 reviews (52.5%), a section that it did not receive held a condition affecting inclusion, most often a restriction on reported outcomes (22 of the 32 reviews, 68.8%, Supplementary Table S12). When we passed the full eligibility criteria, Jev selected 10 included reports that it had not selected before and no longer selected 18. Its pooled sensitivity, with all included reports counted together, stayed at 0.97 (Supplementary Table S13). In the main analysis, with the main eligibility sections, Jev's typical-review sensitivity was 0.98 (Supplementary Table S2).

#### Records sent to full-text assessment

Whether the second-reviewer strategy sent more records to full-text assessment than dual independent screening depended on the assumed human specificity. When human specificity was set to 0.80, as in the main analysis, the shares were similar (typical-review estimate 0.36 for the second-reviewer strategy and 0.38 for dual independent screening). When it was set to 0.98, the share was about 2.8 times as high with the second-reviewer strategy (0.19 and 0.07, both with independent errors, Supplementary Table S14).

### The 10 real-decision reviews

We planned this evaluation on 8 October 2026, after the protocol was fixed, and set no reliability criterion for it. The analyses of the patterns of misses, of unnamed-subpopulation reports and of the included reports without two decisions were added after the results were seen.

The test reviews could not show whether real human errors are independent of the LLM's, because their human decisions were simulated. We therefore used 10 further reviews with the recorded decisions of two human reviewers, and we simulated no decision (Table 1). Ten reviews are too few for the reliability criterion. Even if all 10 reached the target, the lower confidence limit would stay below 0.90 (Methods).

#### Included reports caught

Of the 90,593 records, 80,661 (89.0%) had two decisions and entered the analyses, and these held 335 of the 517 included reports (64.8%). The second-reviewer strategy caught all 335 included reports, whichever of the two humans was paired with Jev (670 of 670 when each human is counted in turn). Dual independent screening, in which a record selected by either of the two real reviewers proceeds, caught 314 of 335 (sensitivity 0.94), and one human alone caught 543 of 670 (sensitivity 0.81, below the 0.87 assumed for the test reviews, Table 3). LLM-only screening, in which a record selected by either Jev or Qwen proceeds, also caught all 335, and Jev alone caught 333 (sensitivity 0.99). Of the other 182 included reports, which did not have exactly two decisions, Jev selected 179 and Qwen 180 (a count added after the results were seen, Methods).

#### Overlap of the misses and the independence of errors

Each included report could be caught or missed by human A, human B and Jev, which gives eight patterns. The observed patterns were close to those expected if the three made errors independently (Supplementary Figure S2). For example, both humans missed and Jev caught 21 included reports, compared with 19.1 expected. No included report was missed by Jev together with a human (0.2, 0.2 and 0.1 expected for the three patterns in which Jev and at least one human missed). Because Jev missed only two of the 335 included reports, the real decisions could not distinguish independent from correlated errors. Sixty-nine of the 335 included reports (20.6%), in nine reviews, were unnamed-subpopulation reports: dual independent screening missed seven (10.1%), Jev alone one (1.4%), and the second-reviewer strategy none (Supplementary Table S10).

#### Records sent to full-text assessment

In the real-decision reviews, the second-reviewer strategy would have sent a typical-review estimate of 0.18 of records to full-text assessment, against 0.08 for dual independent screening, about 2.3 times as high (Table 3).

## Discussion

<!-- No subheadings, limitations or conclusions sections are permitted. -->

We developed and fixed four strategies on development reviews and applied them once to separate reviews. With independent human and LLM errors, screening with an LLM as the second reviewer was the only strategy that met our reliability criterion with half the human title-and-abstract decisions. The audits of LLM-excluded records met it with close to the full human effort of dual independent screening, and preset-depth reading and LLM-only screening did not meet it. Two simulated humans, the current practice, would not have met the reliability criterion either (55 and 50 of the 61 reviews reached the target). With real dual-screening decisions, the second-reviewer strategy caught more included reports than dual independent screening. These results support prospective evaluation of an LLM as the second reviewer, not as the sole reviewer.

The case for an LLM as the second reviewer rests on one condition: error overlap. Error overlap is how often the human and the LLM miss the same record. With regenerated human title-and-abstract decisions, the second-reviewer strategy met the reliability criterion in 86.5% of simulation runs with independent errors and in 9.5% with correlated errors. These frequencies describe our fixed reviews and stored LLM outputs, not the chance of success in a new review. The real decisions were close to what independence predicts. Because Jev missed only two of the 335 included reports in these 10 reviews, these decisions cannot distinguish independent from correlated errors. Correlated errors have lowered recall elsewhere. A simulation on Cochrane reviews, with a deliberately weaker non-LLM classifier, found recall below 0.90 with highly correlated human and model errors [Nowak 2026]. Error overlap mattered less for the number of missed reports. At the human sensitivity of 0.87 that we assumed, the second-reviewer strategy missed fewer included reports than dual independent screening under every error correlation that we examined, from independent errors (mean 10.1 against 44.3 misses per simulation run) to strongly correlated errors (50.0 against 122.6). Only with human sensitivity of 0.98, or 0.95 with a latent correlation of 0.5, did two humans miss fewer. At a human sensitivity of 0.98, both met the reliability criterion in more than 90% of simulation runs.

The second-reviewer strategy stood alone in meeting the reliability criterion at half the human effort or less only when we counted missed reports. When we counted missed studies, the second-reviewer strategy with correlated errors and preset-depth reading (deep) also met the reliability criterion, and LLM-only screening still did not. Given the same imperfect human, the audits and preset-depth reading reached the sensitivity target in only 12 or 13 of the 61 reviews. All these counts judged each review against included reports, which did not depend on LLM output.

Judging each review separately matters. A high average sensitivity does not guarantee that every review reaches its target. One study let two LLMs exclude records from first-pass human screening, audited a sample of those records, and reported a mean review-level sensitivity of 0.980 across 361 Cochrane reviews [Fagerberg 2026]. Of these reviews, 56 (15.5%) still missed at least one inclusion. Ranking tools face the same limit [Howard 2020].

A clean audit of a fixed share of the LLM-excluded records does not guarantee the target either. In a rapid scoping review, humans re-assessed every report that an LLM had included, and one reviewer checked 15% of the excluded studies and found no screening error [Louw 2026]. The authors noted that this check did not rule out missed eligible reports. If the 15% was a random sample of the records that the LLM excluded, an audit of this size that finds nothing is still compatible with up to 18 missed reports (one-sided 95% upper confidence limit). With the 360 reports that the review included, 18 further misses would still mean a sensitivity of 0.95. In a review that found 20 reports, the median number of included reports in our test reviews, the same 18 would mean a sensitivity of 0.53. The stopping test in our audits instead sets its sample size from the number of screening-positive records found, and the audits needed human effort of 0.87 and 0.94.

<!-- 2026-11-30: Louw 2026 added (corresponding author's choice: the long form here and a citation in the Introduction). Numbers: exact hypergeometric, 15% sample with no hit, largest K with P(no hit | K missed) > 0.05 is 18 for 1,000 to 20,000 excluded records (0.85^18 = 0.054, 0.85^19 = 0.046). 360/(360+18) = 0.952, 20/(20+18) = 0.526. Both treat the count as reports found. The 61 test reviews have at most 296 included reports (docs/external61_reviews.csv), below the 342 found reports at which 18 further misses keep 0.95. Source: sections 2.4 and 3.1 and Figure 1 of doi:10.1002/rmv.70223 (15,096 records excluded with the LLM at title-and-abstract screening and 232 at full-text screening). The article does not say whether the 15% was random or which exclusions it covered. With only the 232 full-text exclusions the limit is 17 or 18, depending on rounding. This 18 is not the 18 of "18 or fewer screening-positive records" (that one comes from 1/(1 - 0.95)). An independent check of the arithmetic and the quotations was made by a separate agent before the pull request. -->


One human with GPT as the second reviewer has been proposed [Vembye 2025], and we tested that proposal against included reports. In the real-decision reviews, LLM-only screening caught all 335 included reports, but success in 10 reviews cannot meet our reliability criterion. Our case for keeping a human rests on the 61 test reviews. A human also does what a fixed prompt cannot. Review teams refine their eligibility criteria as they read records, and criteria fixed in a prompt at the outset do not follow these refinements. Methodological guidance expects criteria to be piloted before screening, allows guidance on applying them to be updated during screening, and accepts justified changes later [Cochrane Handbook; MacDonald 2024]. Each of these steps needs a human reading records. Published reviews often change their criteria after registration [Silagy 2002; Sandoval-Lentisco 2025; Hu 2021], and studies of LLM screening report similar changes [Homiar 2025; Lee 2026]. Cochrane reviews show a similar gap between written criteria and what is included. A secondary analysis of an included trial counts as an included report, although a criterion that names randomized controlled trials does not describe it. About half of the included reports that Jev missed were of this kind or belonged to subpopulations that the eligibility criteria did not name, and a general sentence in the prompt recovered few of them (Supplementary Table S15). The results of a review alone therefore do not define a reference standard. Benchmarks for screening should state their reference standard and flag secondary analyses and unnamed-subpopulation reports so that users can change the reference standard to suit their purpose.

The 50% reduction applies to title-and-abstract decisions, not to total workload. Total workload also includes full-text assessment, and whether the second-reviewer strategy increases it depends on human specificity. Under our assumed value, the second-reviewer strategy and dual independent screening sent a similar share of records to full-text assessment. With a human specificity of 0.98, close to that observed in published data, the second-reviewer strategy sent about 2.8 times as many records. At this specificity, and assuming that a full-text assessment takes 10 times as long as a title-and-abstract decision, the second-reviewer strategy needed less total work in about half of the 61 reviews. Review teams could limit full-text assessment by having the same human re-read the records that the human excluded and the LLM selected, at the possible price of some missed included reports (a calculation with assumed probabilities, Supplementary Table S16).

Our study has several limitations. First, error overlap remains uncertain. The real decisions could not distinguish independent from correlated errors. These decisions came from only 10 reviews, mostly in social science and education, and validation in other fields is needed. Second, the 247 development and test reviews came from one benchmark, and we could not rule out that Jev had seen them during training. We did rebuild their record sets by rerunning only the MEDLINE search strategies in PubMed, and we scored only included reports that these searches retrieved. Records found only in other databases, such as Embase or CINAHL, were therefore not represented. Third, Jev is available only through its provider. The open-weight LLM Qwen alone reached the sensitivity target in as many reviews as Jev alone in the test reviews (50 of 61). Decision 2.0 Lux 9B, an open-weight judging model, reached similar pooled sensitivity and recall in seven development reviews (Supplementary Table S17). Fourth, because we re-ran the strategies with fixed criteria and stored LLM outputs, we did not capture changing criteria or run-to-run variation. Fifth, records in the benchmark were mostly in English according to the language field of PubMed (92% in the development reviews and 94% in the test reviews), and we did not examine sensitivity by language or for records without an abstract. Fairness in this task concerns which studies reach a review, and we could not assess it for studies published in other languages. Sixth, our account of why Jev missed records rests on one author's reading after a first pass by an LLM. This reading cannot separate model error from the conventions of the reference standard or from how each team interpreted its criteria. Finally, we counted decisions, not time, and did not measure how the results depend on reviewer experience. Prospective validation is therefore needed to show whether the second-reviewer strategy improves efficiency in practice.

A prospective study should measure error overlap between humans and LLMs in de novo screening. It should take these measurements while the review team is still refining its criteria. It should also test whether one human reading every record absorbs these refinements. Eligibility criteria that name subpopulations may raise the sensitivity of humans and LLMs alike.

In summary, these findings support prospective evaluation of an LLM as the second reviewer, in place of a second human, for title-and-abstract screening in de novo systematic reviews. In such an evaluation, the human and the LLM should each read every record. Records that either selects should proceed to full-text assessment, and records without a valid LLM output should count as selected. At least one reviewer trained in title-and-abstract screening is needed. Review teams should expect more full-text assessment, and the evidence so far assumes largely independent human and LLM errors.

## Methods

<!-- The former Supplementary Methods S2 is merged here: the journal does not permit Supplementary Methods. -->

### Study design and reporting

We conducted a retrospective simulation study with a pre-specified evaluation of fixed strategies. We developed screening strategies on 186 development reviews, fixed four strategies with their settings, and applied them once to 61 test reviews that were not used in development. We added a second evaluation in 10 real-decision reviews, which had real dual-screening decisions from published data [Vembye 2025]. We report the study following TRIPOD-LLM for the evaluation and classification items [Gallifant 2025] (checklist in the Supplementary Information). We also referred to the reporting items of RAISE 2 (draft for consultation and revision, version 4, 25 August 2026) [Thomas 2026] and the position statement on AI use in evidence synthesis [Flemyng 2025]. Because this study used only published reviews and publicly available data and involved no human participants, ethics committee approval was not required.

### Data

**Development reviews.** We built a benchmark from Cochrane reviews with open-access full text in PubMed Central. We used 189 reviews whose MEDLINE search strategies were rerun in PubMed to rebuild the screened record sets (816,035 records and 4,579 included reports). Strategies written for other platforms, mostly Ovid, were translated into PubMed syntax. In three reviews the rebuilt search returned none of their 38 included PMIDs. We excluded these three reviews, which had no included reports, from the evaluation of the strategies. This left 186 development reviews (806,749 records and 4,579 included reports). The split was not random: reviews present in an earlier public screening dataset [Chan 2025] went to development and the others became the test reviews. The selection of reviews and the processing of records are described in the repository (Code availability).

**Test reviews.** We used 61 reviews from the same benchmark that were not used in development (383,511 records and 2,629 included reports, Table 1). Fifty-three were intervention reviews, four diagnostic test accuracy reviews and four qualitative evidence syntheses. Forty-two had a last search on or after 1 January 2023.

**Real-decision reviews.** From published data with real dual-screening decisions [Vembye 2025] we used the 10 reviews for which we could add included reports and eligibility criteria (90,593 records), mostly in social science and education. The authors of that dataset did not run GPT on these 10 reviews. We added included reports and eligibility criteria from the published reviews. For included reports, an LLM listed the included studies from each review and a script matched them to the records by DOI or exact title. The first author inspected 130 of the resulting 517 records. The other 387 were accepted without inspection because their title, first author and year matched, with the year allowed to differ by one. Whether the real decisions were made independently or after the two reviewers consulted each other cannot be told from the published data.

**Reference standard.** We scored sensitivity against included reports. Each record carried two labels from the original review: whether the review team sent it to full-text assessment (a screening-positive record, also called its title-and-abstract label) and whether the review included it after full-text assessment (an included report). In the benchmark, a record found in neither the included nor the excluded studies of the review was taken as not screening-positive, which was an inference. Included reports that the rebuilt search did not return were outside the denominator of sensitivity: 734 of 5,313 included PMIDs (13.8%) in the development reviews and 680 of 3,309 (20.6%) in the test reviews. During a strategy, human checking revealed only whether a record was screening-positive. Which records were included reports was never revealed to the strategies. Recall refers to screening-positive records and sensitivity to included reports.

### Large language models

Jev (jev-1.13.0, TypeSafe AI, Inc.) is a closed-weight LLM-based judging model, available through its provider's API, that returns a value between 0 and 1 for a yes-or-no question. Qwen3.8 27B is an open-weight model, which we called through OpenRouter with temperature 0, a maximum of 16 output tokens and no seed. For Qwen, we asked for a one-word answer (include or exclude) and took as the output the probability of include divided by the sum of the probabilities of include and exclude at the first answer token. Jev's API has no temperature or seed setting. We refer to both as LLMs. We did not train or fine-tune either model. We ran the models between 1 and 7 October 2026 on the development reviews and on 8 October 2026 on the test and real-decision reviews.

We sent each record to each LLM with a fixed prompt (version 1.13) and the main eligibility sections of the review's eligibility criteria, retried requests that failed and stored one output per record. These main eligibility sections comprised the Objectives and the Types of studies, participants and interventions sections in the benchmark, and all eligibility criteria items in the real-decision reviews. Records without an abstract were judged on the title alone.

We classified a record as LLM-selected when the output was 0.3 or higher. This is the default inclusion threshold of the TiAb Review Plugin, an open-source tool for title-and-abstract screening with Jev. We fixed it before the development runs, after re-running 22 other Cochrane reviews at 0.3 and 0.5. We did not tune it on the development reviews and applied the same value to Qwen. It is an operating default, not an optimized value. A record whose output could not be obtained counted as LLM-selected.

Prompts contained no information that identified the review (review title, authors, journal). We stored the outputs and conditioned every analysis on this single run, except the Jev reruns (Analyses added after the results were seen). We started from a screening prompt used in an earlier replication study and added one sentence on the principle that a record should not be excluded only because information is missing. We compared no other wording. The one comparison concerned the criteria text, in 30 development reviews, and the first author chose the main eligibility sections because they were closer to the input the protocol required and could be extracted mechanically. No test or real-decision review was used. The prompt, request settings, run times and costs are in the repository (Code availability).

### Screening strategies

The four strategies differ in where a human stays. Human checking in strategies 2 and 3 followed a fixed ranking by Jev's output in descending order, with ties broken at random. Active learning (ASReview [van de Schoot 2021]) was not used.

**Strategy 1, an LLM as the second reviewer.** One human reviewer and Jev each decide on every record independently, and records that either selects proceed to full-text assessment. We call this the second-reviewer strategy. It has no stopping test.

**Strategy 2a, audit of LLM-excluded records (positives first).** Humans check all Jev-positive records, then a random sample of 100 of the remaining records (all of them if fewer than 100). If 19 or more screening-positive records have been found by then, humans continue down the ranking and stop by the stopping test. If fewer than 19 have been found and the sample holds no positive, screening stops without a test. If fewer than 19 have been found and the sample holds a positive, the stopping test is applied to the remaining records. The cut-off of 19 is the point below which the stopping test requires checking at least 95% of the remaining records.

**Strategy 2b, audit of LLM-excluded records (prevalence-guided).** Humans check a random sample of 200 Jev-positive and 200 Jev-negative records (all records of a stratum with fewer than 200). The prevalence of screening-positive records is estimated from this audit and assigned to a low, middle or high category (boundaries 0.5% and 5%). When the 95% interval of the estimate spans categories, the procedure for the lowest such category is used. In the low category, humans check all Jev-positive records, and then the stopping test is applied to the Jev-negative records. In the middle and high categories, humans check down the ranking and stop by the stopping test. We call strategies 2a and 2b audits of LLM-excluded records.

**Strategy 3, preset-depth reading.** In preset-depth reading, a rule predicts the share of records that humans will check down the ranking. The rule uses six review features that require no labels: the number of records, the shares of records in two output bands, the mean of the top 1% of outputs, the share of records without an abstract, and the length of the eligibility criteria. During development, we built three rules, each on one split of all 189 reviews, including the three without included reports. We call them shallow, intermediate and deep reading, by how far down the ranking humans read (median human effort of 0.19, 0.29 and 0.39 in the test reviews, with safety margins of 0.0, 1.0 and 0.75 on the logit scale added to the predicted depth). We applied them unchanged and judged each separately. There is no stopping test.

**Strategy 4, LLM-only screening.** Records selected by Jev or Qwen proceed to full-text assessment without human title-and-abstract screening.

**Comparators.** We compared the strategies with dual independent screening by two humans and with a single LLM (Jev alone or Qwen alone).

### Stopping test

Strategies 2a and 2b used a hypergeometric stopping test. When screening down the ranking, reviewers checked records in batches of 5% of all records and tested after a batch yielded no new screening-positive records. At each test, let $m$ be the number of positives already identified and $U$ the number of unchecked records. The smallest number of positives remaining that would put recall below 0.95 is $K_0 = \lfloor m/19 \rfloor + 1$. Thus, when 18 or fewer positives have been found, even one remaining positive would put recall below 0.95. If $K_0$ exceeds $U$, recall has already reached 0.95. Otherwise, we chose the smallest simple random sample without replacement for which the probability of finding zero positives, assuming $K_0$ positives among the $U$ records, was at most the test level. We stopped if the sample contained no positive and added the sampled records to the checked set regardless of the result. For repeated tests, the level at test $t$ was $0.05/2^t$, starting at $t = 1$. With error-free checking of the reconstructed title-and-abstract labels, the probability of stopping on a formal test while recall was below 0.95 was therefore at most 0.05 within a review. This bound applies only to recall of those labels. Strategy 2a also allowed stopping without a formal test.

### Human error assumptions

Individual human title-and-abstract decisions were not observed in the Cochrane reviews, whose labels are the review team's consensus. Because these labels count every included report as a screening-positive record, the team's decisions have sensitivity 1.0 by construction. We therefore simulated individual decisions. A human reviewer sent a record to full-text assessment with probability 0.87 (sensitivity 0.87) when it was an included report or, otherwise, a screening-positive record, and with probability 0.20 for all other records (specificity 0.80). The values of 0.87 for sensitivity and 0.80 for specificity were informed by a crowd-based randomized trial that reported single-reviewer sensitivity of 86.6% and specificity of 79.2% across two systematic reviews [Gartlehner 2020]. We assumed that these probabilities applied across the Cochrane reviews in our evaluation. We also assumed that a reviewer was equally likely to select an included report and any other screening-positive record, and applied the specificity to records that were not screening-positive in the reconstructed benchmark. A second reviewer adds most when its errors fall on different records from those of the first. We therefore ran two error settings. We used a Gaussian copula to simulate independent and correlated errors. In the correlated scenario, we specified latent correlations of 0.50 for the human–Jev pair and 0.25 for the human–human pair. These values describe dependence on the latent scale. Figure 3 also shows weakly correlated errors (0.25 and 0.25) and strongly correlated errors (0.75 and 0.5). We generated one pair of human decisions per review and used it for both strategy 1 and dual independent screening. We replayed strategies 2 and 3 with error-free human checking.

### Outcomes and criterion

We prespecified two thresholds for the test reviews. First, an individual review met its target if the strategy identified at least 95% of the included reports present in its reconstructed search set. Each report contributed separately, including when several reports described the same study. The choice of 0.95 as the sensitivity target was informed by the Cochrane CESAR protocol [Gartlehner 2026]. Second, for each strategy and setting, we calculated the nominal one-sided 95% Clopper–Pearson lower confidence limit for the proportion of reviews meeting this target. We required this lower limit to exceed 0.90, a criterion prespecified for the present study. With 61 reviews, at least 59 had to meet the target. For 59 of 61, the lower limit was 0.9004. We applied the reliability criterion separately to the eight strategy–setting combinations in Table 2.

Human effort was the number of human title-and-abstract decisions divided by twice the number of records, and dual independent screening gives 1.0. For strategies 2 and 3, one record checked by humans counted as two decisions, because we assumed that two humans check each such record. Human effort does not include full-text assessment, and we did not measure time.

We summarized proportions across reviews as typical-review estimates from random-effects models, and human effort as medians and quartiles. The models were binomial-normal mixed models with a random intercept for each review, fitted in R with lme4 (adaptive Gauss-Hermite quadrature, 25 points). The estimate is the proportion in a review whose random effect is zero, with a Wald interval on the logit scale. We call it the typical-review estimate. Where the model could not be estimated reliably, we show the pooled proportion. This applied when fewer than five reviews had a miss (for sensitivity), when at least 10% of the reviews had a proportion of exactly zero or one (for the other proportions), when the between-review variance was estimated as zero and when the fit gave a convergence warning.

We did not perform full-text assessment. We also report missed included reports and the share of records selected at title-and-abstract screening. We call them records sent to full-text assessment.

### Development and fixing the protocol

Before applying the strategies to the test reviews, we developed the strategies on the development reviews. The original design would have selected one of 18 LLM configurations, each used within an audit of LLM-excluded records. A calculation then showed that auditing LLM-excluded records and stopping by a stopping test makes humans check at least 95% of the remaining records in reviews with 18 or fewer screening-positive records. We therefore replaced that design with four strategies that keep humans in different places and computed them on the 186 development reviews (Results, Supplementary Table S1). The rules for preset-depth reading (strategy 3) were built on three splits of the development reviews and each was evaluated on the reviews outside its split. We report the three evaluations combined (Supplementary Table S1). Active learning that updates the ranking with human labels was not among the four strategies. Arithmetic on the development reviews, computed after the test reviews were analyzed, shows why one imperfect human would be unlikely to stop early with it (Supplementary Table S18).

We fixed the protocol (version 2.0) and the execution plan in a repository commit (private repository `2cbd2a1` and public repository `71c48fd`, 8 October 2026) before any model was run on the 61 reviews. We did not change the four strategies, their settings, the rules for preset-depth reading (strategy 3), the reliability criterion or the use of the results after seeing the results. We did not correct for multiplicity across the eight applications of the reliability criterion, and we did not select one strategy among those that met it. A commit is not a third-party timestamp. The full history, with record-level labels removed, is public (see Data availability).

### Analysis of the real-decision reviews

In the real-decision reviews we used the real decisions as observed, and only records with two decisions entered the analyses (80,661 records and 335 of 517 included reports). Dual independent screening was the union of the real decisions. For one human and for one human plus an LLM, we retained each of the two humans in turn and weighted the two cases equally. Each of the 335 included reports contributed once for each choice of reviewer, yielding 670 reviewer–report combinations. For the three rows with one human, Table 3 gives point estimates for the proportion of records referred for full-text assessment. We omit confidence intervals for these estimates because the same records contributed to both assignments. A record proceeded to full-text assessment when the human or the LLM selected it. We planned this evaluation on 8 October 2026, after the protocol was fixed, and set no reliability criterion for it. All 10 reviews reaching the sensitivity target would give a one-sided 95% Clopper–Pearson lower limit of 0.74, below the 0.90 that the reliability criterion requires.

### Analyses added after the results were seen

We added the following analyses after seeing the results of the test and real-decision reviews. The definition of each analysis was fixed in a commit before the analysis was computed or its results were read, and none changed any result against the reliability criterion in Table 2.

- Test reviews, human error assumptions: a grid of assumptions (200 simulation runs per setting, Figure 3), human errors coinciding within studies, the same imperfect human in strategies 2 and 3, and human specificity of 0.98, close to that observed in published data [Vembye 2025].
- Test reviews, strategies and the reliability criterion: human effort of audits of LLM-excluded records by number of screening-positive records, threshold curves, overlap with the development reviews and reviews sharing included studies, sensitivity counted by study instead of by report, and the ratio of full-text to title-and-abstract effort at which the second-reviewer strategy breaks even.
- Test reviews, the misses: a check of study designs, counts of unnamed-subpopulation reports, eligibility conditions not passed to Jev, and Jev reruns with the full eligibility criteria and with one general sentence.
- Real-decision reviews: robustness checks, the eight-pattern table of misses, the number of the 182 included reports without exactly two decisions that Jev and Qwen selected, counts of unnamed-subpopulation reports and re-reading of disagreements by the same human under assumed probabilities (Supplementary Table S16).

By contrast, included reports that could not be judged from the title and abstract were a planned secondary analysis, and Supplementary Table S7 gives the results by the planned strata (fewer than 20 included reports, review type and last search date). Supplementary Figure S3 shows the between-review variation in disagreement between Jev and the reference labels. Because reviews can share included studies, the overlap analyses checked whether studies that also appeared in the development reviews, or in more than one test review, affected the results.

We added one further calculation while drafting the Discussion, and no commit fixed it in advance. It concerns the audit in a published scoping review [Louw 2026] and uses none of our data except the median number of included reports. That review excluded 15,328 records with an LLM (15,096 at title-and-abstract screening and 232 at full-text screening). For a random 15% sample of these records that holds no eligible report, we calculated the largest number of missed reports among them for which the hypergeometric probability of this result exceeds 0.05. This number is 18, and it stays 18 for any number of excluded records from 1,000 to 20,000.

### Added labels

Decisions on the content of records and eligibility criteria (included reports that could not be judged from the title and abstract, unnamed-subpopulation reports and eligibility conditions not passed to Jev) were made by the first author, a physician and systematic-review methodologist, with an LLM reading each record first. For unnamed-subpopulation reports the first author confirmed only the records that the LLM marked as counting or unsure. Because no label was assigned independently by two humans, we did not measure inter-annotator agreement. The written procedures and the LLMs used are in the repository (Code availability).

### Open-weight model

Because Jev is available only through its provider, we asked whether an open-weight judging model of the same kind (Decision 2.0 Lux 9B) approached Jev. We compared it with Jev and with two conventional open-weight LLMs, Qwen and DeepSeek V4.1 Flash (Supplementary Table S17). We used seven development reviews chosen before any request, comprising 37,215 records and 209 included reports. No criterion was set and the model was not used in the four strategies.

### Randomness

Random samples and the simulated human decisions were drawn with a fixed random seed.

### Use of AI tools in preparing the manuscript

In addition to the LLMs evaluated in this study, the authors used OpenAI Codex, Anthropic Claude Code and Google Gemini for code drafting, proofreading and English editing. The authors reviewed and edited the output and take full responsibility for the content.

## Data availability

Protocol, decision log, plans and aggregate results are available at https://github.com/youkiti/tiab-llm-second-reviewer. <!-- to be made public at preprint submission --> The record-level labels of the Cochrane benchmark (Cochrane-bench) are deposited at Zenodo in three records: CC BY 4.0 (https://doi.org/10.5281/zenodo.24822161), CC BY-NC 4.0 (https://doi.org/10.5281/zenodo.24822163), and a record without a license for the 14 reviews published under a no-derivatives license (https://doi.org/10.5281/zenodo.24852474). Access to the files of all three records is restricted to avoid their use in model training and is granted on request. For the third record, access is granted only for peer review and verification of results. Together the deposits hold the labels of all 247 Cochrane reviews used here. The labels that we added to the real-decision reviews are withheld for the same reason and are available to editors and reviewers on request. The screening data used for the real-decision reviews are available from the original authors' repository [Vembye 2025].

## Code availability

The code for the simulation, the computation of the strategies and the tables and figures is available at https://github.com/youkiti/tiab-llm-second-reviewer under the MIT license. The repository also holds the prompt, the request settings, the selection of reviews, the processing of records, the labeling procedures, and run times and costs (docs/methods_details.md). <!-- to be made public at preprint submission -->

## Acknowledgements

This research was supported by AMED under Grant Number JP26rea522132 (project HOMURA, Human-Overseen Models for Unified Review Automation) and by JSPS KAKENHI Grant Number 25K13585. The funders had no role in the study design, analysis, decision to publish or preparation of the manuscript.

## Author contributions

Y.K. conceived the study, wrote the protocol and the code, ran all computations and analyses, and drafted the manuscript. R.S., Y.T., A.M., R.H., H.N., K.O. and T.A.F. checked the study design, the results and the manuscript. All authors approved the final manuscript.

## Competing interests

R.S. reports grants from the Osake-no-Kagaku Foundation and speaker's honoraria from Otsuka Pharmaceutical Co., Ltd., Nippon Shinyaku Co., Ltd., and Takeda Pharmaceutical Co., Ltd., outside the submitted work. T.A.F. has patents 2020-548587 and 2022-082495 pending, and intellectual properties for Kokoro-app licensed to Mitsubishi-Tanabe. The remaining authors declare no competing interests.

## References

<!-- Placeholders, to be numbered in order of appearance in Nature style (up to 60, not strictly enforced). -->

- Chan 2025, Res Synth Methods 16(2):308-322, doi:10.1017/rsm.2025.1
- Clark 2025, Res Synth Methods 16(4):601-619, doi:10.1017/rsm.2025.16
- Fagerberg 2026, medRxiv, doi:10.64898/2026.06.02.26354724
- Flemyng 2025, position statement on AI use in evidence synthesis, Environ Evid 14:20, doi:10.1186/s13750-025-00374-5
- Gallifant 2025, TRIPOD-LLM, Nat Med 31:60-69, doi:10.1038/s41591-024-03425-5
- Gartlehner 2020, single-reviewer screening trial
- Gartlehner 2026, CESAR protocol, medRxiv, doi:10.64898/2026.04.13.26350802
- Homiar 2025, BMJ Ment Health, doi:10.1136/bmjment-2025-301762
- Hu 2021, Res Synth Methods
- Lee 2026, J Epidemiol, doi:10.2188/jea.JE20260233
- Louw 2026, Rev Med Virol 36(6):e70223, doi:10.1002/rmv.70223
- MacDonald 2024, Campbell guidance, doi:10.1002/cl2.1433
- MECIR; Cochrane Handbook (chapters 3, 4 and 6)
- Nowak 2026, Value Health 29(Suppl 6):S311, doi:10.1016/j.jval.2026.03.1576
- Oami 2024, J Epidemiol 34(8):380-386, doi:10.2188/jea.JE20230227
- Repke 2026, Cochrane Evid Synth Methods 4(1):e70068, doi:10.1002/cesm.70068
- Sandoval-Lentisco 2025, Adv Methods Pract Psychol Sci, doi:10.1177/25152459241300113
- Silagy 2002, JAMA 287:2831-2834, doi:10.1001/jama.287.21.2831
- Thomas 2026, RAISE 2 (draft for consultation, version 4, 25 August 2026), OSF, doi:10.17605/OSF.IO/FWAUD
- van de Schoot 2021, Nat Mach Intell 3:125-133, doi:10.1038/s42256-020-00287-7
- Vembye 2025, Psychol Methods, doi:10.1037/met0000769
- Waffenschmidt 2019
- Wang 2025, TrialMind, npj Digit Med

## Figure legends

**Figure 1. What was observed and what was simulated, and the four screening strategies.** Panel a shows the data in each stage. Dashed borders mark simulated data: individual human title-and-abstract decisions were simulated in the development and test reviews and were taken as recorded in the real-decision reviews. No record was re-screened by a human for this study. Panel b shows who reads which records at title-and-abstract screening and which records proceed to full-text assessment. The LLM in strategies 1 to 3 was Jev. The audits of LLM-excluded records, the positives-first audit (2a) and the prevalence-guided audit (2b), differ in what humans check first (Methods). Human effort is the number of human title-and-abstract decisions divided by twice the number of records, and dual independent screening gives 1.0. LLM, large language model. <!-- File: docs/figures/strategies_figure1.png -->

**Figure 2. Sensitivity for included reports in each of the 61 test reviews, by strategy and setting.** Each dot is one review. Filled dots are counted by report (main analysis) and open dots by study. The dashed line marks 0.95. The right-hand columns give the number of reviews reaching the sensitivity target, of 61, by report (by study) and the median human effort. Jev: closed-weight LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B, an open-weight LLM. <!-- File: docs/figures/external61_figure1.png -->

**Figure 3. Proportion of 200 simulation runs meeting the reliability criterion under different human error assumptions (61 test reviews).** Left: the second-reviewer strategy (one human + Jev). Right: dual independent screening. Lines show the latent correlations between errors, given as human–Jev / human–human. The dotted line marks the human sensitivity assumed in the main analysis. Human specificity 0.80. <!-- File: docs/figures/posthoc_p1a.png -->

## Tables

### Table 1. Characteristics of the reviews

<!-- copied from docs/tables/table1.md -->

| Characteristic | Development (186 reviews) | Test (61 reviews) | Real-decision (10 reviews) |
| --- | --- | --- | --- |
| Reviews | 186 | 61 | 10 |
| Source of reviews | Cochrane Database of Systematic Reviews | Cochrane Database of Systematic Reviews | Campbell Collaboration 9, Norwegian Institute of Public Health for WHO 1 |
| Human title-and-abstract decisions available | Review team's consensus only | Review team's consensus only | Recorded decisions of two reviewers |
| Human decisions used in the strategies | Simulated (sensitivity 0.87, specificity 0.80) | Simulated (sensitivity 0.87, specificity 0.80) | Real, as recorded |
| Intervention reviews | 165 (88.7%) | 53 (86.9%) | 9 (90.0%) |
| Diagnostic test accuracy reviews | 12 (6.5%) | 4 (6.6%) | 0 (0.0%) |
| Qualitative evidence syntheses | 9 (4.8%) | 4 (6.6%) | 1 (10.0%) |
| Last search date, range | 2015-01-20 to 2025-09-01 | 2018-01-24 to 2025-08-07 | 2014-04 to 2022-05 |
| Last search on or after 1 January 2023 | 12 (6.5%) | 42 (68.9%) | 0 (0.0%) |
| Records | 806,749; 1,733 [589.75, 5,192.25] | 383,511; 3,015 [895, 7,171] | 90,593; 9,109.5 [4,792, 13,725] |
| Included reports | 4,579; 14 [6.75, 30] | 2,629; 20 [11.5, 50.5] | 517; 39.5 [11.25, 87.75] |
| Screening-positive records | 10,188; 38 [20, 73] | 4,840; 40 [28.5, 134.5] | 3,658; 375.5 [236.5, 478] |
| Included reports per record (%) | 1.1% [0.2%, 3.2%] | 1.0% [0.3%, 2.4%] | 0.5% [0.1%, 1.3%] |
| Reviews with fewer than 20 included reports | 115 (61.8%) | 30 (49.2%) | 3 (30.0%) |
| Reviews with 18 or fewer screening-positive records | 42 (22.6%) | 11 (18.0%) | 0 (0.0%) |

For counts, values are shown as total followed by median per review [first quartile, third quartile]. For percentages, values are median per review [first quartile, third quartile]. Review counts are shown as n (%). Real-decision reviews: 10 reviews with dual-screening decisions from published data. Of its 517 included reports, 335 had two decisions and were used in the analyses. Because the review team's consensus defines the title-and-abstract labels and the included reports in the Cochrane reviews, the simulated decisions apply to the second-reviewer strategy and to dual independent screening. Strategies 2 and 3 assume error-free human checking, which reveals the review team's title-and-abstract label. Review type in the development and test reviews followed the eligibility sections of each Cochrane review: index tests for diagnostic accuracy, phenomena of interest for qualitative, otherwise intervention. For the real-decision reviews, we read review type and the month of the last search from the published reviews. The table describes the reviews and their records, not the results of any strategy.

### Table 2. The four strategies against the reliability criterion (61 test reviews)

<!-- copied from docs/tables/table2.md -->

| Strategy | Human decisions | Reviews reaching the sensitivity target, n of 61 | Reliability criterion met (59 or more) | Human effort, median [IQR] | Included reports caught, n/N | Included reports missed, n (reviews with a miss) |
| --- | --- | --- | --- | --- | --- | --- |
| 1. One human + LLM, each reading every record (second-reviewer strategy) | Simulated, independent errors | 60 | Yes | 0.50 [0.50, 0.50] | 2,618/2,629 | 11 (8) |
| 1. One human + LLM, each reading every record (second-reviewer strategy) | Simulated, correlated errors | 57 | No | 0.50 [0.50, 0.50] | 2,593/2,629 | 36 (16) |
| 2a. Audit of LLM-excluded records (positives first) | Recorded labels, taken as error-free | 60 | Yes | 0.87 [0.69, 0.97] | 2,627/2,629 | 2 (2) |
| 2b. Audit of LLM-excluded records (prevalence-guided) | Recorded labels, taken as error-free | 61 | Yes | 0.94 [0.83, 1.00] | 2,624/2,629 | 5 (3) |
| 3. Preset-depth reading (shallow) | Recorded labels, taken as error-free | 55 | No | 0.19 [0.14, 0.40] | 2,584/2,629 | 45 (15) |
| 3. Preset-depth reading (intermediate) | Recorded labels, taken as error-free | 55 | No | 0.29 [0.17, 0.69] | 2,613/2,629 | 16 (9) |
| 3. Preset-depth reading (deep) | Recorded labels, taken as error-free | 57 | No | 0.39 [0.27, 0.60] | 2,615/2,629 | 14 (6) |
| 4. LLM-only screening (Jev or Qwen) | None | 53 | No | 0.00 [0.00, 0.00] | 2,574/2,629 | 55 (18) |
| Comparator: two humans (dual independent screening) | Simulated, independent errors | 55 | not judged | 1.00 [1.00, 1.00] | 2,578/2,629 | 51 (23) |
| Comparator: two humans (dual independent screening) | Simulated, correlated errors | 50 | not judged | 1.00 [1.00, 1.00] | 2,546/2,629 | 83 (32) |
| Comparator: Jev alone | None | 50 | not judged | 0.00 [0.00, 0.00] | 2,550/2,629 | 79 (22) |
| Comparator: Qwen alone | None | 50 | not judged | 0.00 [0.00, 0.00] | 2,537/2,629 | 92 (21) |

The strategies and their settings were fixed before they were applied to the test reviews. Each of the eight rows of strategies 1 to 4 (a strategy under one setting) was judged separately. A row met the reliability criterion when at least 59 of the 61 reviews reached the sensitivity target of 0.95, which corresponds to a one-sided 95% lower confidence limit above 0.90 for the proportion of reviews reaching the target (limits in Supplementary Table S5). The comparator rows were not judged. Human effort is relative to two humans reading every record and is shown as median [interquartile range] across reviews. Included reports were counted by report. Included reports caught and missed are pooled counts over all 61 reviews, with the number of reviews that had at least one miss in parentheses. Human title-and-abstract decisions in strategy 1 and in the two-human comparator were simulated with sensitivity 0.87 and specificity 0.80 for each human. Strategies 2a, 2b and 3 take the review team's recorded title-and-abstract labels as error-free human checking. The LLM in strategies 1 to 3 is Jev. Jev: LLM-based judging model (jev-1.13.0). Qwen: Qwen3.8 27B, an open-weight LLM.

### Table 3. The 10 real-decision reviews

<!-- copied from docs/tables/table3.md -->

| Strategy | Included reports caught, n/N (proportion) | What N counts | Reviews with a missed included report, n of 10 | Share of records sent to full-text assessment, typical-review estimate [95% CI] | Human effort |
| --- | --- | --- | --- | --- | --- |
| Comparator: two humans (a record selected by either proceeds) | 314/335 (0.94) | 335 included reports | 4 | 0.08 [0.04, 0.17] | 1.00 |
| Comparator: one human | 543/670 (0.81) | 335 included reports, once for each of the 2 reviewers | 8 | 0.06 | 0.50 |
| 1. One human + Jev (second-reviewer strategy) | 670/670 (1.00) | 335 included reports, once for each of the 2 reviewers | 0 | 0.18 | 0.50 |
| Comparator: one human + Qwen | 663/670 (0.99) | 335 included reports, once for each of the 2 reviewers | 2 | 0.12 | 0.50 |
| Comparator: Jev alone | 333/335 (0.99) | 335 included reports | 2 | 0.16 [0.10, 0.25] | 0.00 |
| 4. LLM-only screening (Jev or Qwen) | 335/335 (1.00) | 335 included reports | 0 | 0.18 [0.11, 0.28] | 0.00 |

The three rows with one human (one human, one human + Jev, one human + Qwen) count each included report once for each of the two reviewers (335 included reports and 2 reviewers give 670). For these rows the share of records is shown as a point estimate without a confidence interval, because the same records contribute once for each reviewer. In the two-human comparator, a record proceeds to full-text assessment when either reviewer selects it. In the rows with one human and an LLM, a record proceeds when either the human or the LLM selects it.

## Supplementary Information (list)

<!-- Submitted as one merged PDF. Supplementary Methods are not permitted, so the former S2 is in the main Methods. Tables and figures are numbered separately, each in order of first citation in the main text (Results, Discussion, Methods). Renumbered on 2026-11-02 and again on 2026-12-02, after the Results were rearranged and S18 was added. Large tables can go as Supplementary Data. -->

Supplementary Tables

- S1 Results of the screening strategies in the 189 development reviews
- S2 Sensitivity and share of records sent to full-text assessment, typical-review estimates (test reviews) <!-- (s22_table2_estimates.md, the two columns moved out of Table 2 on 2026-12-02) -->
- S3 Human errors coinciding within studies
- S4 Strategies 2a, 2b and 3 with the same imperfect human <!-- (s08_p1f.md) -->
- S5 Reviews sharing included studies
- S6 Sensitivity counted by study
- S7 Strata (fewer than 20 included reports, review type, last search date)
- S8 Human effort of audits of LLM-excluded records by number of screening-positive records and by route of strategy 2a <!-- (docs/tables/s09_effort_bands.md) -->
- S9 Included reports that could not be judged from the title and abstract
- S10 Unnamed-subpopulation reports (test and real-decision reviews)
- S11 Study designs of the studies still missed <!-- (s13_design_check.md) -->
- S12 Eligibility conditions not passed to Jev
- S13 Jev rerun with the full eligibility criteria <!-- (s20_full_criteria.md) -->
- S14 Human specificity of 0.98
- S15 Jev rerun with one general sentence on subpopulations <!-- (s17_operational_sentence.md) -->
- S16 Re-reading disagreements by the same human <!-- (s16_reread.md) -->
- S17 An open-weight judging model against Jev <!-- (s21_open_weight.md) -->
- S18 Arithmetic for active learning <!-- (s19_perfect_ranking.md) -->

Supplementary Figures

- S1 Threshold curves for LLM-only screening
- S2 Robustness of the real-decision reviews and the overlap of the misses
- S3 Between-review variation in disagreement between Jev and the reference labels

- TRIPOD-LLM checklist <!-- (to be prepared) -->

<!-- Also required by the journal: the Editorial Policy Checklist (before peer review) and the Nature Portfolio Reporting Summary (with the revised manuscript after peer review). -->

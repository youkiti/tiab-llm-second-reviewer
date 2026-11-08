# Large language models as the second reviewer in de novo systematic reviews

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

<!-- Follows the structure of the Nature summary paragraph; 150 words. -->

In systematic reviews, dual independent title-and-abstract screening guards against missing studies but is labour-intensive. Large language models (LLMs) find most relevant studies in completed reviews, but often with settings tuned on those same reviews. On 189 reviews we developed four strategies for humans to work with an LLM, from replacing one human to replacing both. We then evaluated them on 61 other reviews with unchanged settings. With an LLM as the second reviewer, sensitivity reached 0.95 in 98% of reviews (60/61). If human and LLM errors were correlated, this fell to 93% (57/61). In 10 further reviews with real dual-screening decisions, misses were close to those expected with uncorrelated errors, and more records went to full-text assessment than with two humans. LLM-only screening reached 0.95 sensitivity in 87% of reviews (53/61). LLMs may replace one human reviewer, but not both.

## Introduction

Systematic reviews rely on dual independent screening, in which two people read every title and abstract and either can catch a study that the other missed [Gartlehner 2020; Waffenschmidt 2019]. Reading every record twice is laborious: at a median of 17.2 minutes per 100 records for each reviewer, 3,000 records take two reviewers about 17 person-hours [Oami 2024]. Evaluations on completed reviews report that large language models (LLMs) find most of the studies included by human reviewers, although sensitivity varies across reviews [Wang 2025; Fagerberg 2026; Vembye 2025].

These evaluations summarize performance as the mean or median sensitivity across reviews. A review team, however, screens one review and needs to know whether that review will reach its target, and a mean sensitivity of 0.95 can hide reviews well below it [Fagerberg 2026; Clark 2025]. The relevant measure is therefore the proportion of reviews that reach the target. Reported sensitivity also rests on choices made with the answers in hand, such as a candidate set seeded with the known included studies [Wang 2025] or prompts and thresholds tuned on the reviews being evaluated [Vembye 2025; Clark 2025]. A de novo review starts without labels, without a list of included studies and without a known prevalence, so an LLM and its settings must be fixed on other reviews before screening begins.

How the human should work with a fixed LLM has also not been compared directly. Several roles are possible. One, proposed from evaluations with settings tuned on the same reviews, keeps a human on every record and lets an LLM replace the second reviewer. Disagreements are resolved or, if the LLM's specificity is very high, a record that either selects proceeds to full-text assessment. This second rule halves the human title-and-abstract decisions, but no further [Vembye 2025]. Priority screening tools such as ASReview rank records and let humans stop reading early [van de Schoot 2021], and humans could instead check only the records the LLM excludes. A recent simulation of 15 stopping methods in 81 datasets did not settle when humans can safely stop [Repke 2026]. Only one method, a statistical stopping test [Callaghan 2020], never stopped before its recall target. Even at a recall target of 0.95, it screened on average 34% of the records that remained once the target had been reached, and it was more conservative in smaller datasets. That simulation also left two gaps. It excluded datasets with fewer than 1,000 records or fewer than 1% relevant records. It reported each method over a range of settings, because no rule for choosing safe settings in advance could be derived. Whether any of these roles keeps each review at its target when the LLM is fixed in advance is unknown.

We aimed to determine which role for the human would let an LLM fixed in advance reach 0.95 sensitivity for final inclusions in every review, with fewer human title-and-abstract decisions than dual independent screening. We compared four strategies (Figure 1b): (1) one human and an LLM each reading every record, with a record that either selects proceeding to full-text assessment (the second-reviewer strategy), (2) humans checking LLM-negative records (the two audit strategies), (3) humans reading only the top of the LLM's ranking to a depth set in advance (set-depth rules) and (4) LLM-only screening. Jev, an LLM-based judging model, served as the second reviewer and provided the ranking. LLM-only screening combined Jev with Qwen, an open-weight LLM, and sent a record flagged by either to full-text assessment. We developed and fixed the strategies on 189 reviews used only for development (development reviews), evaluated them in 61 other reviews with simulated reviewer decisions (evaluation 1) and then against real human decisions from dual screening in 10 reviews (evaluation 2).

## Results

### Characteristics of the reviews, and what was observed and what was simulated

We used three sets of reviews (Table 1). The 189 development reviews and the 61 test reviews were Cochrane reviews. Reviews that appeared in an earlier public screening dataset [Chan 2025] were used to develop the strategies, and the other 61 were used only once, to evaluate the fixed strategies (evaluation 1). Evaluation 2 comprised 10 reviews, mostly in social science and education, with real dual-screening decisions from published data. The test reviews had a median of 3,015 records and 20 final inclusions per review, and 30 (49.2%) had fewer than 20 final inclusions, in which a single miss takes sensitivity below 0.95.

In all three sets, the records, the final inclusions and the LLM outputs (one stored run per record, classified as positive at a threshold of 0.3 fixed in advance) were observed (Figure 1a). Individual human title-and-abstract decisions were observed only in the 10 reviews of evaluation 2. In the Cochrane reviews, the only human decisions available were the review team's own. These give each record two labels, the title-and-abstract label (whether the team sent the record to full-text assessment) and the final inclusion label (whether the record was included in the review). Human checking within a strategy reveals the title-and-abstract label, whereas sensitivity is always scored against final inclusions, so the team's own decisions have sensitivity 1.0 by construction. For the second-reviewer strategy and dual independent screening we therefore simulated one imperfect reviewer (sensitivity 0.87, specificity 0.80) on top of the observed records and the stored LLM outputs, under two error settings fixed in advance, errors independent of the LLM's and errors correlated with them (Methods). The two audit strategies and the set-depth rules used the review team's title-and-abstract labels as error-free human checking. In the 10 reviews of evaluation 2, the recorded decisions of the two human reviewers were used as they were. No record was re-screened by a human for this study. Evaluation 1 therefore tests the fixed strategies against the criterion, no more than two of the 61 reviews below 0.95 sensitivity for final inclusions (Methods), under stated assumptions about human errors, and evaluation 2 tests those assumptions against real decisions.

<!-- 2026-11-08: Results restructured after the co-author's feedback (what was simulated, the link from evaluation 1 to evaluation 2, one subsection on why less human screening fell short). Headings: outline section 4, "並べ方（2026-11-08）". -->

### Development in the 189 reviews

<!-- outline 4.6 -->

We first planned to select, in the development reviews, one of 18 LLM configurations (single LLMs and combinations of them), each used within an audit of LLM-negative records that ends with a stopping test. A stopping test is a statistical test on a random sample of the unchecked records that tells humans when they may stop checking (Methods). Arithmetic then showed that, in reviews with 18 or fewer title-and-abstract positives, the test itself lets humans stop only after they have checked at least 95% of the remaining records. We therefore developed four strategies that keep humans in different places (Figure 1b) and applied them to the stored LLM outputs of the 189 development reviews, with the same simulated reviewer (Supplementary Table S1). With the second-reviewer strategy (strategy 1), human effort was 0.50 of that of dual independent screening, and five of the 186 reviews with at least one final inclusion (2.7%) fell below 0.95 sensitivity with independent human and LLM errors and 12 (6.5%) with correlated errors. The two audit strategies (strategies 2a and 2b), in which humans check down the LLM's ranking, including the records the LLM rejected, until a stopping test allows them to stop, had zero or one review (0% or 0.5%) below 0.95 sensitivity. They needed human effort of 0.92 to 0.99, close to the 1.0 of dual independent screening. The set-depth rules (strategy 3), each tested on the development reviews outside those it was built on, had six reviews (3.2%) below 0.95 sensitivity in total, and LLM-only screening (strategy 4) had 11 (5.9%). We fixed these four strategies and their settings before any model was run on the test reviews.

### Evaluation 1: 61 test reviews with simulated reviewer decisions

#### The four strategies against the criterion

<!-- outline 4.1 -->

The second-reviewer strategy was the only strategy that met the criterion with half the human effort of dual independent screening, and it did so only with independent human and LLM errors (Table 2, Figure 2). With independent errors, one review (1.6%) fell below 0.95, against four (6.6%) with correlated errors. The two audit strategies also met the criterion, the hybrid audit (strategy 2a) with one review (1.6%) below 0.95 sensitivity and the adaptive audit (strategy 2b) with none, but they needed human effort of 0.87 and 0.94, against 0.50 for the second-reviewer strategy. None of the three set-depth rules met the criterion, with six (9.8%), six (9.8%) and four (6.6%) reviews below 0.95 sensitivity, and neither did LLM-only screening, with eight (13.1%).

The review-level median sensitivity in Table 2 rounds to 1.00 for most strategies because most reviews had no miss, so Table 2 also gives the pooled count of final inclusions caught. With independent errors, the second-reviewer strategy caught 2,618 of 2,629 final inclusions and missed 11 in eight of 61 reviews (13.1%), at human effort 0.50. Dual independent screening, with the same simulated reviewers, caught 2,578 and missed 51 in 23 reviews (37.7%), at human effort 1.0. With correlated errors, the second-reviewer strategy missed 36 final inclusions and dual independent screening 83.

#### How much the verdict depends on the assumed human errors

<!-- outline 4.2 -->

Because the human decisions were simulated, these 61 reviews cannot tell whether real human errors are independent of Jev's. We therefore varied the assumptions, drawing the human title-and-abstract decisions 200 times while keeping the 61 reviews and the stored LLM outputs fixed (Figure 3). With independent errors and human sensitivity 0.87, the second-reviewer strategy met the criterion in 87% of the 200 replications. Dual independent screening, to which we applied the same criterion for comparison, met it in 3%. Under these assumptions the criterion therefore asks more than two humans achieve. With correlated errors, the second-reviewer strategy met the criterion in 10% of the replications at human sensitivity 0.87 and in 75% at human sensitivity 0.95.

Whether a strategy meets the criterion is a separate question from whether it misses fewer final inclusions than dual independent screening. At human sensitivity 0.87, the direction of this second comparison did not depend on the error setting. The second-reviewer strategy had fewer mean misses per replication than dual independent screening in every setting: 10.1 versus 44.3 with independent errors, 33.1 versus 78.2 with correlated errors (correlation 0.5), and 50.0 versus 122.6 with strongly correlated errors (correlation 0.75). Dual independent screening had fewer mean misses at human sensitivity 0.98, and at 0.95 with correlated errors. In these settings both met the criterion in most replications (the second-reviewer strategy in 75% to 100%, dual independent screening in 66% to 100%). Letting human errors coincide within the reports of one study did not change this direction (Supplementary Table S2). Whether the errors of real human reviewers are independent of Jev's was examined in evaluation 2.

#### Why strategies with less human screening fell short

<!-- outline 4.3 and the nature of the misses from 4.4 -->

No strategy that reduced human effort below one half met the criterion, and the study design of the missed studies did not explain the misses. Jev alone had 11 of 61 reviews (18.0%) below 0.95 sensitivity and missed 79 final inclusions, and LLM-only screening, the union of Jev and Qwen, had eight reviews (13.1%) below 0.95 and missed 55 (Table 2). Among thresholds in steps of 0.05 (0.3 in the main analysis), Jev alone and LLM-only screening met the criterion only at thresholds of 0.15 or lower. At 0.15, Jev alone sent 142,775 (37.2%) and LLM-only screening 144,151 (37.6%) of the 383,511 records of the 61 reviews combined to full-text assessment (Supplementary Figure S1).

Of the 79 final inclusions that Jev alone missed, 13 (16.5%) in nine reviews were inclusions not decidable from the title and abstract (abstract-undecidable inclusions): they looked excludable from the abstract and were confirmed from the full text. Twelve of these (92.3%) were secondary reports of included studies, such as secondary analyses or companion qualitative studies (Supplementary Table S7). Excluding these nine reviews did not change which strategies and settings met the criterion. The other 66 of the 79 (83.5%) did not look excludable from the abstract, and 29 of these (43.9%), in eight reviews, were subpopulation-type inclusions, whose population was a subset of the review's population that the eligibility criteria did not name (Supplementary Table S8). When misses were counted by study rather than by report, so that a study with several reports counted once, 31 studies remained missed in the reviews below 0.95 sensitivity with the set-depth rules or LLM-only screening. All 31 matched the design required by the review but differed in population or question (Supplementary Table S9).

The sections of the eligibility criteria passed to Jev did not explain the misses either. Jev received the Objectives and the Types of studies, participants and interventions sections of the eligibility criteria. In 32 of the 61 reviews (52.5%), another section held a condition affecting inclusion, most often a restriction on reported outcomes (22 of the 32 reviews, 68.8%; Supplementary Table S10). Passing the full eligibility criteria to Jev did not change its sensitivity (0.97 with these sections and 0.97 with the full criteria; Supplementary Table S11).

The two audit strategies met the criterion but saved little human effort. Their effort did not come only from the 11 of 61 reviews (18.0%) with 18 or fewer title-and-abstract positives, in which the stopping test requires checking nearly all remaining records (Methods). Most of strategy 2a's human effort came from the 42 of 61 reviews (68.9%) that entered the stopping test along the ranking (median human effort 0.86; Supplementary Table S3). When strategies 2 and 3 were given the same imperfect human as strategy 1 instead of error-free checking, each form and rule had 48 or 49 of 61 reviews (78.7% or 80.3%) below 0.95 sensitivity, with pooled sensitivity of 0.86 to 0.87 (Supplementary Table S4).

#### Robustness: review overlap and the unit of counting

<!-- outline 4.4 and the overlap analyses of outline 4.1 -->

Seventeen of the 61 test reviews (27.9%) shared some included studies with the development reviews (Methods), and removing them reduced the number of reviews below 0.95 sensitivity by at most one for any strategy. Reviews within evaluation 1 could also share studies, and keeping one review from each such cluster (all 256 combinations) did not change which strategies met the criterion (Supplementary Table S5). Counting missed studies instead of missed reports reduced the misses of every strategy, most for those involving an LLM (Supplementary Table S6). When misses were counted by study, the second-reviewer strategy had no review below 0.95 sensitivity with independent errors and two (3.3%) with correlated errors, and set-depth rule 3 had one (1.6%). Thus, the unique status of the second-reviewer strategy held only when misses were counted by report, the main unit of counting. LLM-only screening still had four reviews (6.6%) below 0.95 sensitivity by study.

#### Candidates for full-text assessment

<!-- outline 4.5 -->

We counted the records selected at title-and-abstract screening as candidates for full-text assessment. The direction of the difference in the number of candidates depended on the assumed human specificity. With the assumed human specificity of 0.80, the second-reviewer strategy made a review-level median of 0.36 of records candidates, against 0.38 for dual independent screening. With human specificity of 0.98, the share was 0.19 for the second-reviewer strategy and 0.07 for dual independent screening, about 2.8 times as high with the second-reviewer strategy (both with independent errors). The results against the criterion and the counts of misses remained unchanged (Supplementary Table S12).

### Evaluation 2: 10 reviews with real reviewer decisions

#### Final inclusions caught

<!-- outline 4.2 (real decisions) -->

Evaluation 1 left open whether the errors of a real human reviewer are independent of Jev's. In evaluation 2 we therefore used the recorded decisions of the two human reviewers of each review as they were, with no simulation (Methods). Of 90,593 records, 80,661 (89.0%) had two decisions and entered the analyses, and these held 335 of the 517 final inclusions (64.8%). The second-reviewer strategy caught all 335 final inclusions whichever of the two humans was kept (670 of 670 inclusion-human combinations). Dual independent screening, the union of the two real decisions, caught 314 of 335 (sensitivity 0.94), and one human alone caught 543 of 670 (0.81; Table 3). LLM-only screening, the union of Jev and Qwen, also caught all 335, and Jev alone caught 333 (sensitivity 0.99).

#### Overlap of the misses and the independence of errors

<!-- outline 4.2 (P3b) and 4.4 (subpopulation-type inclusions) -->

The eight patterns of misses by human A, human B and Jev were close to those expected under independent errors (Supplementary Figure S2). For example, both humans missed and Jev caught 21 final inclusions, compared with 19.1 expected, and no final inclusion was missed by Jev together with a human (0.2, 0.2 and 0.1 expected for the three such patterns). Because Jev missed only two of the 335 final inclusions, the real decisions could not distinguish independent from correlated errors. Sixty-nine of the 335 final inclusions (20.6%), in nine reviews, were subpopulation-type inclusions: dual independent screening missed seven (10.1%), Jev alone one (1.4%), and the second-reviewer strategy none (Supplementary Table S8). LLM-only screening also caught all 335 final inclusions in these 10 reviews, but 10 reviews cannot test the criterion (all 10 reaching 0.95 sensitivity gives a one-sided 95% lower limit of 0.74, Methods), and the reviews were in social science and education rather than medicine, so evaluation 2 could not test LLM-only screening against the criterion.

#### Candidates for full-text assessment

<!-- outline 4.5 -->

With the real decisions, the second-reviewer strategy made a review-level median of 0.18 of records candidates, against 0.08 for dual independent screening, about 2.3 times as high with the second-reviewer strategy (Table 3).

## Discussion

<!-- No subheadings, limitations or conclusions sections are permitted. -->

With independent human and LLM errors, screening with an LLM as the second reviewer was the only strategy that met our review-level criterion with half the human title-and-abstract decisions. The set-depth rules and LLM-only screening did not meet the criterion. We developed and fixed four strategies on development reviews and applied them once to separate reviews. Under either error assumption, this second-reviewer strategy missed fewer final inclusions than dual independent screening. Meeting the criterion, however, rested on the independence of human and LLM errors. With real dual-screening decisions, the second-reviewer strategy caught more final inclusions than dual independent screening, and the patterns of misses were close to those expected under independent errors. Jev missed too few final inclusions in these reviews to rule out correlated errors. The study design of the missed studies did not explain the final inclusions that Jev missed. Many were additional reports of included studies or belonged to subpopulations that the eligibility criteria did not name. The two audit strategies met the criterion with close to the full human effort of dual independent screening, and their stopping test saved little. These results support an LLM as the second reviewer, not as the only reviewer.

This support rests on one condition: error overlap. Error overlap is how often the human and the LLM miss the same record. With regenerated human title-and-abstract decisions, the second-reviewer strategy met the criterion in 87% of replications with independent errors and in 10% with correlated errors. These frequencies describe our fixed reviews and stored LLM outputs, not the chance of success in a new review. The real decisions matched what independence predicts. Jev missed only two of their final inclusions, however, so these decisions cannot distinguish independent from correlated errors. Correlated errors have lowered recall elsewhere: a simulation on Cochrane reviews, with a deliberately weaker non-LLM classifier, found recall below 90% with highly correlated human and model errors [Nowak 2026]. At human sensitivity 0.98, dual independent screening missed fewer final inclusions than the second-reviewer strategy, and both met the criterion in most replications.

The second-reviewer strategy stood alone only when we counted missed reports. When we counted missed studies, the second-reviewer strategy with correlated errors and one set-depth rule also met the criterion, and LLM-only screening still did not. Given the same imperfect human, the audit strategies and the set-depth rules had 48 or 49 of the 61 reviews below 0.95 sensitivity. All these counts judged each review against final inclusions, which did not depend on LLM output. This level matters. A high average sensitivity does not guarantee that every review reaches its target. One study let two LLMs exclude records from first-pass human screening, audited a sample of them, and reported a mean review-level sensitivity of 98.0% across 361 Cochrane reviews [Fagerberg 2026]. Yet 56 of these reviews still missed at least one inclusion. Ranking tools face the same limit [Howard 2020].

One human with GPT as the second reviewer has been proposed [Vembye 2025], and we validated that proposal against final inclusions. In evaluation 2, LLM-only screening caught all 335 final inclusions, but success in 10 reviews cannot meet our criterion. Our case for keeping a human rests on the 61 test reviews of evaluation 1. A human also does what a fixed prompt cannot. Review teams refine their eligibility criteria as they read records, and criteria fixed in a prompt at the outset do not follow these refinements. Guidance expects criteria to be piloted before screening, allows guidance on applying them to be updated during screening, and accepts justified changes later [Cochrane Handbook; MacDonald 2024]. Each of these steps needs a human reading records. Published reviews often change their criteria after registration [Silagy 2002; Sandoval-Lentisco 2025; Hu 2021], and studies of LLM screening report similar changes [Homiar 2025; Lee 2026]. Cochrane reviews show a similar gap between written criteria and what is included. A secondary analysis of an included trial counts as an included report, although a criterion that names randomised controlled trials does not describe it. Many final inclusions that Jev missed were of this kind or belonged to subpopulations that the eligibility criteria did not name, and a general sentence in the prompt recovered few of them (Supplementary Table S13). The results of a review alone therefore do not define a reference standard. Benchmarks for screening should state theirs and flag such records, so that users can change it to suit their purpose.

The 50% reduction applies to title-and-abstract decisions, not to total cost. Total cost also includes full-text assessment, and the direction of this effect depends on human specificity. Under our assumed value, the second-reviewer strategy and dual independent screening sent a similar share of records to full-text assessment. With a specificity close to that observed in published data, the share was about 2.8 times as high. With that specificity, and assuming that a full-text assessment takes ten times as long as a title-and-abstract decision, the second-reviewer strategy was cheaper in about half of the 61 reviews. Review teams can limit full-text assessment by having the same human re-read the records on which the human and the LLM disagree (Supplementary Table S14).

There are several limitations in our study. First, error overlap remains uncertain. The real decisions could not distinguish independent from correlated errors. They came from only 10 reviews, mostly in social science and education, so validation in other fields is needed. Second, the 250 development and test reviews came from one benchmark, and we could not rule out that Jev had seen them during training. However, we rebuilt their record sets by re-running the search strategies in PubMed, and we scored only final inclusions that these searches retrieved. Third, Jev is available only through its provider. Qwen, an open-weight LLM, alone had the same number of reviews below 0.95 sensitivity in evaluation 1, and Lux 9B reached similar aggregate accuracy in seven development reviews (Supplementary Table S15). Fourth, we replayed fixed criteria and stored LLM outputs, so we did not capture changing criteria or run-to-run variation. Fifth, fairness in this task concerns which studies reach a review, not patients. Records in the benchmark were mostly in English (92% and 94%), and we did not examine sensitivity by language or for records without an abstract. Sixth, our account of why Jev missed records, as secondary analyses of included trials or as subpopulations that the eligibility criteria did not name, rests on one author's reading after a first pass by an LLM. It cannot separate model error from the conventions of the reference standard or from how each team interpreted its criteria. Finally, we counted decisions, not time, and did not measure how the results depend on reviewer experience. Prospective validation is therefore needed to show whether this strategy improves efficiency in practice.

A prospective study should measure error overlap between humans and LLMs in de novo screening. It should take these measurements while the review team is still refining its criteria. It should also test whether one human reading every record absorbs these refinements. Eligibility criteria that name subpopulations may raise the sensitivity of humans and LLMs alike.

In summary, review teams conducting de novo systematic reviews can screen titles and abstracts with an LLM as the second reviewer instead of a second human. The human and the LLM should each read every record. Records that either selects should proceed to full-text assessment, and records without a valid LLM output should count as selected. At least one reviewer trained in title-and-abstract screening is needed. Review teams should expect more full-text assessment and should know that this evidence assumes largely independent human and LLM errors.

## Methods

<!-- The former Supplementary Methods S2 is merged here: the journal does not permit Supplementary Methods. -->

### Study design and reporting

We conducted a retrospective simulation study with a pre-specified evaluation of fixed strategies. We developed screening strategies on 189 development reviews, fixed four strategies with their settings, and applied them once to 61 test reviews that were not used in development (evaluation 1). We added a second evaluation with real dual-screening decisions in 10 reviews from published data [Vembye 2025] (evaluation 2). We report the study following TRIPOD-LLM for the evaluation and classification items [Gallifant 2025] (checklist in the Supplementary Information) and with reference to the reporting items of RAISE 2 (draft for consultation and revision, version 4, 25 August 2026) [Thomas 2026] and the position statement on AI use in evidence synthesis [Flemyng 2025]. This study used only published reviews and publicly available data and involved no human participants, so ethics committee approval was not required.

### Data

**Development reviews.** We built a benchmark from Cochrane reviews with open-access full text in PubMed Central. We used 189 reviews whose search strategies were re-run in PubMed to rebuild the screened record sets (816,035 records; 4,579 final inclusions). The split was not random: reviews present in an earlier public screening dataset went to development and the others became the test reviews of evaluation 1. The selection of reviews and the processing of records are described in the repository (Code availability).

**Test reviews (evaluation 1).** We used 61 reviews from the same benchmark that were not used in development (383,511 records; 2,629 final inclusions; Table 1). Fifty-three were intervention reviews, four diagnostic test accuracy reviews and four qualitative reviews. Forty-two had a last search on or after 1 January 2023.

**Reviews with real dual-screening decisions (evaluation 2).** From published data with real dual-screening decisions [Vembye 2025] we used the 10 reviews for which we could add final inclusions and eligibility criteria (90,593 records), mostly in social science and education. The authors of that dataset did not run GPT on these 10 reviews. We added final inclusions and eligibility criteria from the published reviews. For final inclusions, an LLM listed the included studies from each review and a script matched them to the records by DOI or exact title. The first author inspected 130 of the resulting 517 records. The other 387 were accepted without inspection because their title, first author and year matched, with the year allowed to differ by one. Whether the real decisions were made independently or after the two reviewers consulted each other cannot be told from the published data.

**Reference standard.** We scored sensitivity against final inclusions. Each record carried two labels: the title-and-abstract label (whether the review team sent it to full-text assessment) and the final inclusion label (whether it was included in the review). In the benchmark, a record found in neither the included nor the excluded studies of the review was taken as title-and-abstract negative, which was an inference. Final inclusions that the rebuilt search did not return were outside the denominator of sensitivity: 772 of 5,351 included PMIDs (14.4%) in the development reviews and 680 of 3,309 (20.6%) in the test reviews. During a strategy, human checking revealed only the title-and-abstract label. Final inclusions were never revealed to the strategies. Recall refers to title-and-abstract labels and sensitivity to final inclusions.

### Large language models

Jev (jev-1.13.0, TypeSafe AI, Inc.) is a closed-weight LLM-based judging model, available through its provider's API, that returns a value between 0 and 1 for a yes-or-no question. Qwen3.8 27B is an open-weight model, which we called through OpenRouter with temperature 0, a maximum of 16 output tokens and no seed. Jev's API has no temperature or seed setting. We refer to both as LLMs. We did not train or fine-tune either model. We ran the models between 1 and 7 October 2026 on the development reviews and on 8 October 2026 on both evaluations. We sent each record to each LLM with a fixed prompt (version 1.13) and the review's long eligibility criteria, retried requests that failed and stored one output per record. These criteria comprised the Objectives and the Types of studies, participants and interventions sections in the benchmark, and all eligibility criteria items in evaluation 2. Records without an abstract were judged on the title alone. We classified a record as LLM-positive when the output was 0.3 or higher. This is the default inclusion threshold of the TiAb Review Plugin, an open-source tool for title-and-abstract screening with Jev. We fixed it before the development runs, after a replay of 22 other Cochrane reviews at 0.3 and 0.5, did not tune it on the development reviews and applied the same value to Qwen. It is an operating default, not an optimised value. A record whose output could not be obtained counted as LLM-positive. Prompts contained no information that identifies the review (review title, authors, journal). We stored the outputs and conditioned every analysis on this single run. We started from a screening prompt used in an earlier replication and added one sentence on the principle that a record should not be excluded only because information is missing. We compared no other wording. The one comparison concerned the criteria text, in 30 development reviews, and the first author chose the long criteria because they were closer to the input the protocol required and could be extracted mechanically. No review of either evaluation was used. The prompt, request settings, run times and costs are in the repository (Code availability).

### Screening strategies

The four strategies differ in where a human stays. Human checking in strategies 2 and 3 followed a fixed ranking by Jev's output in descending order, with ties broken at random. Active learning (ASReview [van de Schoot 2021]) was not used. During a strategy, human checking revealed the title-and-abstract label. The final inclusion label was used only for scoring.

**Strategy 1, an LLM as the second reviewer.** One human reviewer and Jev each decide on every record independently, and records that either selects proceed to full-text assessment (the union rule). We call this the second-reviewer strategy. It has no stopping test.

**Strategy 2a, hybrid audit.** Humans check all Jev-positive records, then a random sample of 100 of the remaining records. If 19 or more title-and-abstract positives have been found by then, humans continue down the ranking and stop by the stopping test. If fewer than 19 have been found and the sample held no positive, screening stops without a test. If fewer than 19 have been found and the sample held a positive, the stopping test is applied to the remaining records. The cut-off of 19 is the point below which the stopping test requires checking at least 95% of the remaining records.

**Strategy 2b, adaptive audit.** Humans check a random sample of 200 Jev-positive and 200 Jev-negative records (all records of a stratum with fewer than 200). The prevalence of title-and-abstract positives is estimated from this audit and assigned to low, middle or high categories (boundaries 0.5% and 5%). When the 95% interval of the estimate spans categories, the procedure of the lowest of these categories is used. In the low category, humans check all Jev-positive records, then the stopping test is applied to the Jev-negative records. In the middle and high categories, humans check down the ranking and stop by the stopping test. We call strategies 2a and 2b the two audit strategies.

**Strategy 3, reading to a set depth.** A set-depth rule predicts the share of records that humans will check down the ranking. The rule uses six review features that require no labels: the number of records, the shares of records in two output bands, the mean of the top 1% of outputs, the share of records without an abstract, and the length of the eligibility criteria. During development, we built three rules, each on one split of the 189 development reviews and each adding a safety margin to the predicted depth (0.0, 1.0 and 0.75 on the logit scale for rules 1, 2 and 3). We applied them unchanged and judged each separately. There is no stopping test.

**Strategy 4, LLM-only screening.** Records flagged by Jev or Qwen proceed to full-text assessment without human title-and-abstract screening.

**Comparators.** We compared the strategies with dual independent screening by two humans and with a single LLM (Jev alone; Qwen alone).

### Stopping test

The stopping rule is the whole procedure of strategies 2a and 2b. The stopping test is the hypergeometric test within it. Along the ranking, humans check in steps of 5% of all records, and a test is made after a step that found no new positive. We draw a simple random sample from all unchecked records. The null hypothesis is that enough title-and-abstract positives remain unchecked to prevent recall of the title-and-abstract positives from reaching 95%. We choose the smallest sample size that permits rejection of this hypothesis if the sample contains no positive, and the test rejects only in that case. The t-th test is made at level 0.05/2^t, so the levels sum to at most 0.05 however many tests are made. A sample used in a test moves to the checked set whatever the outcome. The guarantee concerns recall of the title-and-abstract positives, not sensitivity for final inclusions, and does not cover the route of strategy 2a that stops without a test.

### Human error assumptions

Individual human title-and-abstract decisions were not observed in the Cochrane reviews, whose labels are the review team's consensus, so we simulated them. A human reviewer sent a record to full-text assessment with probability 0.87 (sensitivity 0.87) when it was a final inclusion or, otherwise, a title-and-abstract positive, and 0.20 for all other records (specificity 0.80). These values come from the single-screening arm of a randomised trial [Gartlehner 2020]. Applying its specificity to the title-and-abstract negatives and using the same probability for the two positive groups are additional assumptions without measurements. We used a Gaussian copula to model two error settings and ran both: independent errors and correlated errors. With correlated errors, the correlations were 0.5 between the human reviewer and Jev and 0.25 between the two human reviewers. Figure 3 also shows weakly correlated errors (0.25 and 0.25) and strongly correlated errors (0.75 and 0.5). We generated one pair of human decisions per review and used it for both strategy 1 and dual independent screening. We replayed strategies 2 and 3 with error-free human checking.

### Outcomes and criterion

For each review we recorded whether sensitivity for final inclusions reached 0.95. We set this target in line with the 95% sensitivity that the Cochrane platform study CESAR sets as its non-inferiority margin for AI screening tools, drawn from a survey of expectations for evidence synthesis with AI [Gartlehner 2026]. We counted final inclusions by report: a study with several reports counts once for each report. Strategy 1 was evaluated under two human error assumptions, strategy 2 has two forms (2a and 2b), strategy 3 has three set-depth rules and strategy 4 has one form, so we applied the criterion eight times (Table 2). For each strategy and setting, we calculated the one-sided 95% Clopper–Pearson lower confidence limit for the proportion of reviews reaching 0.95 sensitivity. The criterion required this limit to exceed 0.90. At most two of the 61 reviews could fall below 0.95 sensitivity. With two below, the lower limit is 0.9004. Human effort was the number of human title-and-abstract decisions divided by twice the number of records, so that dual independent screening gives 1.0. For strategies 2 and 3, one record checked by humans counted as two decisions, because we assumed that two humans check each such record. Human effort does not include full-text assessment, and we did not measure time. We summarised proportions across reviews as review-level median estimates from random-effects models, and human effort as medians and quartiles. We did not perform full-text assessment. We also report missed final inclusions and the share of records sent to full-text assessment.

### Development and fixing the protocol

Before evaluation 1 we developed the strategies on the development reviews. The original design would have selected one of 18 LLM configurations, each used within an audit of LLM-negative records. Arithmetic then showed that auditing LLM-negative records and stopping by a stopping test makes humans check at least 95% of the remaining records in reviews with 18 or fewer title-and-abstract positives. We therefore replaced that design with four strategies that keep humans in different places and replayed them on the 189 development reviews (Results; Supplementary Table S1). The set-depth rules of strategy 3 were built on three splits of the development reviews and each was evaluated on the reviews outside its split. Active learning that updates the ranking with human labels was not among the four strategies. Arithmetic on the development reviews, computed after evaluation 1, shows why one imperfect human would be unlikely to stop early with it (Supplementary Table S16).

We fixed the protocol (version 2.0) and the execution plan in a repository commit (private repository `2cbd2a1`; public repository `71c48fd`, 8 October 2026) before any model was run on the 61 reviews. We did not change the four strategies, their settings, the set-depth rules of strategy 3, the criterion or the use of the results after seeing the results. We did not correct for multiplicity across the eight applications of the criterion, and we did not select one strategy among those that met it. A commit is not a third-party timestamp. The full history, with record-level labels removed, is public (see Data availability).

### Analysis of evaluation 2

In evaluation 2 we used the real decisions as observed, and only records with two decisions entered the analyses (80,661 records; 335 of 517 final inclusions). Dual independent screening was the union of the real decisions. For one human and for one human plus an LLM, we retained each of the two humans in turn and weighted the two cases equally. This gave a denominator of 670 inclusion-human combinations. The review-level intervals for these rows are therefore too narrow. A record proceeded to full-text assessment when the human or the LLM selected it. We planned this evaluation on 8 October 2026, after the protocol was fixed, and set no criterion for it. All 10 reviews reaching 0.95 would give a one-sided 95% Clopper–Pearson lower limit of 0.74, so it cannot test the criterion.

### Analyses added after the results were seen

We added the following analyses after seeing the results of the two evaluations. The definition of each was fixed in a commit before it was computed or read, and none changed any result against the criterion in Table 2. In evaluation 1: a grid of human error assumptions (200 replications per setting; Figure 3) and human errors coinciding within studies; the same imperfect human in strategies 2 and 3; human effort of the two audit strategies by number of title-and-abstract positives; threshold curves; overlap with the development reviews and reviews sharing included studies; sensitivity counted by study instead of by report; a check of study designs among the misses; counts of subpopulation-type inclusions; eligibility conditions not passed to Jev; Jev reruns with the full eligibility criteria and with one general sentence; and human specificity of 0.98, close to that observed in published data [Vembye 2025]. In evaluation 2: robustness checks, the eight-pattern table of misses and counts of subpopulation-type inclusions. Inclusions not decidable from the title and abstract (abstract-undecidable inclusions) were a planned secondary analysis. Supplementary Table S17 gives the results by the planned strata (fewer than 20 final inclusions, review type and last search date). Supplementary Figure S3 shows the between-review variation in disagreement between Jev and the reference labels. Because reviews can share included studies, the overlap analyses checked whether studies that also appeared in the development reviews, or in more than one review of evaluation 1, affected the results.

### Added labels

Decisions on the content of missed records (abstract-undecidable inclusions, subpopulation-type inclusions and eligibility conditions not passed to Jev) were made by the first author, a physician and systematic-review methodologist, with an LLM reading each record first. For subpopulation-type inclusions the first author confirmed only the records that the LLM marked as counting or unsure. Because no label was annotated independently by two humans, we did not measure inter-annotator agreement. The written procedures and the LLMs used are in the repository (Code availability).

### Open-weight model

Because Jev is available only through its provider, we asked whether an open-weight judging model of the same kind (Decision 2.0 Lux 9B) approached Jev. We compared it with Jev and with two conventional open-weight LLMs, Qwen and DeepSeek V4.1 Flash (Supplementary Table S15). We used seven development reviews chosen before any request, comprising 37,215 records and 209 final inclusions. No criterion was set and the model was not used in the four strategies.

### Randomness

Random samples and the simulated human decisions were drawn with a fixed random seed.

### Use of AI tools in preparing the manuscript

In addition to the LLMs evaluated in this study, the authors used OpenAI Codex, Anthropic Claude Code and Google Gemini for code drafting, proofreading and English editing. The authors reviewed and edited the output and take full responsibility for the content.

## Data availability

Protocol, decision log, plans and aggregate results are available at https://github.com/youkiti/tiab-llm-second-reviewer. <!-- to be made public at preprint submission --> Record-level labels of the benchmarks are withheld to avoid their use in model training; they are available to editors and reviewers on request. The screening data used in evaluation 2 are available from the original authors' repository [Vembye 2025].

## Code availability

The code for the simulation, the replays and the tables and figures is available at https://github.com/youkiti/tiab-llm-second-reviewer under the MIT licence. The repository also holds the prompt, the request settings, the selection of reviews, the processing of records, the labelling procedures, and run times and costs (docs/methods_details.md). <!-- to be made public at preprint submission -->

## Acknowledgements

This research was supported by AMED under Grant Number JP26rea522132 (project HOMURA, Human-Overseen Models for Unified Review Automation) and by JSPS KAKENHI Grant Number 25K13585. The funders had no role in the study design, analysis, decision to publish or preparation of the manuscript.

## Author contributions

Y.K. conceived the study, wrote the protocol and the code, ran all computations and analyses, and drafted the manuscript. R.S., Y.T., A.M., R.H., H.N., K.O. and T.A.F. checked the study design, the results and the manuscript. All authors approved the final manuscript.

## Competing interests

R.S. reports grants from the Osake-no-Kagaku Foundation and speaker's honoraria from Otsuka Pharmaceutical Co., Ltd., Nippon Shinyaku Co., Ltd., and Takeda Pharmaceutical Co., Ltd., outside the submitted work. T.A.F. has patents 2020-548587 and 2022-082495 pending, and intellectual properties for Kokoro-app licensed to Mitsubishi-Tanabe. The remaining authors declare no competing interests.

## References

<!-- Placeholders, to be numbered in order of appearance in Nature style (up to 60, not strictly enforced). -->

- Callaghan 2020, Syst Rev 9:273, doi:10.1186/s13643-020-01521-4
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

**Figure 1. What was observed and what was simulated, and the four screening strategies.** Panel a shows the data. Records, LLM outputs (one stored run per record) and final inclusions were observed. Human title-and-abstract decisions were simulated in the development and test reviews (one imperfect reviewer with sensitivity 0.87 and specificity 0.80, dashed border) and taken as recorded in the 10 reviews of evaluation 2. No record was re-screened by a human for this study. Panel b shows who reads which records at title-and-abstract screening and which records proceed to full-text assessment. Dual independent screening (reference): two humans read every record, and a record selected by either proceeds. Strategy 1, the second-reviewer strategy: one human and an LLM (Jev in this study) each judge every record, and a record selected by either proceeds. Strategy 2, the two audit strategies: the LLM ranks the records, and humans check down the ranking, including records that the LLM rejected, until a stopping test allows them to stop. The hybrid audit (2a) first checks all LLM-positive records and a random sample of 100 other records, and the adaptive audit (2b) first checks random samples of LLM-positive and LLM-negative records to choose its procedure. Strategy 3, set-depth rules: humans read the top of the LLM's ranking to a depth predicted from six features of the review, with no stopping test. Strategy 4, LLM-only screening: records flagged by either of two LLMs (Jev and Qwen) proceed without human screening. A stopping test is a statistical test on a random sample of the unchecked records that allows humans to stop when the sample contains no title-and-abstract positive. Human effort is the number of human title-and-abstract decisions divided by twice the number of records, so that dual independent screening gives 1.0. The strategies were developed on the 189 development reviews and fixed before evaluation 1 (61 test reviews) and evaluation 2 (10 reviews with real dual-screening decisions). <!-- File: docs/figures/strategies_figure1.png -->

**Figure 2. Sensitivity for final inclusions in each of the 61 test reviews (evaluation 1), by strategy and setting.** Each dot is one review. Filled dots are counted by report (main analysis) and open dots by study. The dashed line marks 0.95. The right-hand columns give the number of reviews below 0.95 by report (by study) and the median human effort. Jev: closed-weight LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B, an open-weight LLM. <!-- File: docs/figures/external61_figure1.png -->

**Figure 3. Proportion of 200 replications meeting the criterion under different human error assumptions (61 test reviews).** Left: the second-reviewer strategy (one human + Jev). Right: dual independent screening. Lines show the correlation between errors. The dotted line marks the human sensitivity assumed in the main analysis. Human specificity 0.80. <!-- File: docs/figures/posthoc_p1a.png -->

## Tables

### Table 1. Characteristics of the reviews

<!-- copied from docs/tables/table1.md -->

| Characteristic | Development (189 reviews) | Test (61 reviews) | Real decisions (10 reviews) |
| --- | --- | --- | --- |
| Reviews | 189 | 61 | 10 |
| Source of reviews | Cochrane Database of Systematic Reviews | Cochrane Database of Systematic Reviews | Campbell Collaboration 9, Norwegian Institute of Public Health for WHO 1 |
| Human title-and-abstract decisions available | Review team's consensus only | Review team's consensus only | Recorded decisions of two reviewers |
| Human decisions used in the strategies | Simulated (sensitivity 0.87, specificity 0.80) | Simulated (sensitivity 0.87, specificity 0.80) | Real, as recorded |
| Intervention reviews | 166 (87.8%) | 53 (86.9%) | 9 (90.0%) |
| Diagnostic test accuracy reviews | 14 (7.4%) | 4 (6.6%) | 0 (0.0%) |
| Qualitative evidence syntheses | 9 (4.8%) | 4 (6.6%) | 1 (10.0%) |
| Last search date, range | 2015-01-20 to 2025-09-01 | 2018-01-24 to 2025-08-07 | 2014-04 to 2022-05 |
| Last search on or after 1 January 2023 | 13 (6.9%) | 42 (68.9%) | 0 (0.0%) |
| Records | 816,035; 1,698 [578.5, 5,197.5] | 383,511; 3,015 [895, 7,171] | 90,593; 9,109.5 [4,792, 13,725] |
| Final inclusions | 4,579; 14 [6, 29.5] | 2,629; 20 [11.5, 50.5] | 517; 39.5 [11.25, 87.75] |
| Title-and-abstract positives | 10,215; 36 [20, 72.5] | 4,840; 40 [28.5, 134.5] | 3,658; 375.5 [236.5, 478] |
| Final inclusions per record (%) | 1.0% [0.2%, 3.2%] | 1.0% [0.3%, 2.4%] | 0.5% [0.1%, 1.3%] |
| Reviews with fewer than 20 final inclusions | 118 (62.4%) | 30 (49.2%) | 3 (30.0%) |
| Reviews with 18 or fewer title-and-abstract positives | 44 (23.3%) | 11 (18.0%) | 0 (0.0%) |

For counts, values are shown as total followed by median per review [first quartile, third quartile]. For percentages, values are median per review [first quartile, third quartile]. Review counts are shown as n (%). Evaluation 2: 10 reviews with real dual-screening decisions from published data. Of its 517 final inclusions, 335 had two decisions and were used in the analyses. In the Cochrane reviews, the review team's consensus defines the title-and-abstract labels and the final inclusions, so the simulated decisions apply to the second-reviewer strategy and to dual independent screening. Strategies 2 and 3 assume error-free human checking, which reveals the review team's title-and-abstract label. Review type in the development and test reviews followed the eligibility sections of each Cochrane review: index tests for diagnostic accuracy, phenomena of interest for qualitative, otherwise intervention. For evaluation 2, we read review type and the month of the last search from the published reviews. Review characteristics are listed first, and the counts describe the data, not the results of any strategy.

### Table 2. The four strategies against the criterion (evaluation 1, 61 test reviews)

<!-- copied from docs/tables/table2.md -->

| Strategy | Setting | Reviews below 0.95 (of 61) | One-sided 95% lower confidence limit | Criterion met | Human effort, median [IQR] | Final inclusions caught, n/N | Sensitivity, review-level median estimate [95% CI] | Missed final inclusions, total (reviews with a miss) | Share of records that were candidates for full-text assessment, review-level median estimate [95% CI] |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Second-reviewer strategy (independent errors) | 1 | 0.92 | Yes | 0.50 [0.50, 0.50] | 2,618/2,629 | 1.00 [0.99, 1.00] | 11 (8) | 0.36 [0.33, 0.39] |
| 1 | Second-reviewer strategy (correlated errors) | 4 | 0.86 | No | 0.50 [0.50, 0.50] | 2,593/2,629 | 0.99 [0.98, 0.99] | 36 (16) | 0.33 [0.30, 0.35] |
| 2a | Hybrid audit | 1 | 0.92 | Yes | 0.87 [0.69, 0.97] | 2,627/2,629 | pooled 1.00 | 2 (2) | † |
| 2b | Adaptive audit | 0 | 0.95 | Yes | 0.94 [0.83, 1.00] | 2,624/2,629 | pooled 1.00 | 5 (3) | † |
| 3 | Set-depth rule 1 | 6 | 0.82 | No | 0.19 [0.14, 0.40] | 2,584/2,629 | 0.99 [0.98, 1.00] | 45 (15) | not computed |
| 3 | Set-depth rule 2 | 6 | 0.82 | No | 0.29 [0.17, 0.69] | 2,613/2,629 | 1.00 [0.99, 1.00] | 16 (9) | not computed |
| 3 | Set-depth rule 3 | 4 | 0.86 | No | 0.39 [0.27, 0.60] | 2,615/2,629 | 1.00 [0.99, 1.00]‡ | 14 (6) | not computed |
| 4 | LLM-only screening | 8 | 0.78 | No | 0.00 [0.00, 0.00] | 2,574/2,629 | 0.99 [0.98, 1.00] | 55 (18) | 0.19 [0.15, 0.23] |
| Ref. | Two humans (independent errors) | 6 | 0.82 | not applicable | 1.00 [1.00, 1.00] | 2,578/2,629 | pooled 0.98 | 51 (23) | 0.38 [0.37, 0.38] |
| Ref. | Two humans (correlated errors) | 11 | 0.72 | not applicable | 1.00 [1.00, 1.00] | 2,546/2,629 | pooled 0.97 | 83 (32) | 0.36 [0.35, 0.36] |
| Ref. | Jev alone | 11 | 0.72 | not applicable | 0.00 [0.00, 0.00] | 2,550/2,629 | 0.98 [0.97, 0.99] | 79 (22) | 0.16 [0.13, 0.20] |
| Ref. | Qwen alone | 11 | 0.72 | not applicable | 0.00 [0.00, 0.00] | 2,537/2,629 | 0.98 [0.97, 0.99] | 92 (21) | 0.13 [0.11, 0.17] |

The strategies and their settings were fixed before evaluation 1. The criterion was applied to the eight rows of strategies 1 to 4, not to the reference rows. Human effort is relative to two humans reading every record. Final inclusions were counted by report. Missed final inclusions are counted by report over all 61 reviews, with the number of reviews that had at least one miss in parentheses, and human effort is shown as median [interquartile range] across reviews. Final inclusions caught, n/N, is the pooled count over all 61 reviews. The review-level median estimate in the next column rounds to 1.00 for most strategies because most reviews had no miss. Human title-and-abstract decisions in strategy 1 and in dual independent screening (Two humans) were simulated with sensitivity 0.87 and specificity 0.80 for each human. Strategies 2a, 2b and 3 assume error-free human checking. Pooled values are shown where the review-level model could not be estimated reliably (few reviews with a miss, or between-review variance estimated as zero). Values rounded to 1.00 can still be below one. ‡ The estimate lies at the boundary of the parameter space and should not be read as a summary. † For strategies 2a and 2b, human checking found title-and-abstract positives in 0.02 [0.01, 0.03] of all records, a quantity not comparable with the other rows. LLM-only screening: records flagged by Jev or Qwen proceed to full-text assessment. Second-reviewer strategy: one human + Jev. Jev: LLM-based judging model (jev-1.13.0); Qwen: Qwen3.8 27B, an open-weight LLM.

### Table 3. Evaluation 2 (10 reviews with real dual-screening decisions)

<!-- copied from docs/tables/table3.md -->

| Strategy | Setting | Final inclusions caught (events/total and proportion) | Reviews with a missed final inclusion | Share of records that were candidates for full-text assessment, review-level median estimate [95% CI] | Human effort |
| --- | --- | --- | --- | --- | --- |
| Ref. | Two humans (union) | 314/335 (0.94) | 4 | 0.08 [0.04, 0.17] | 1.00 |
| Ref. | One human | 543/670 (0.81) | 8 | 0.06 [0.02, 0.12] | 0.50 |
| 1 | Second-reviewer strategy | 670/670 (1.00) | 0 | 0.18 [0.11, 0.28] | 0.50 |
| Ref. | One human + Qwen | 663/670 (0.99) | 2 | 0.12 [0.07, 0.20] | 0.50 |
| Ref. | Jev alone | 333/335 (0.99) | 2 | 0.16 [0.10, 0.25] | 0.00 |
| 4 | LLM-only screening | 335/335 (1.00) | 0 | 0.18 [0.11, 0.28] | 0.00 |

The One human, Second-reviewer strategy and One human + Qwen rows count each final inclusion once for each of the two humans (335 final inclusions and 2 humans give 670 inclusion-human combinations), so their intervals are too narrow. The Two humans row sends a record to full-text assessment when either human selects it. The Second-reviewer strategy and One human + Qwen rows send a record when either the human or the LLM selects it.

## Supplementary Information (list)

<!-- Submitted as one merged PDF. Supplementary Methods are not permitted, so the former S2 is in the main Methods. Tables and figures are numbered separately, each in order of first citation in the main text (Results, Discussion, Methods). Renumbered on 2026-11-02. Large tables can go as Supplementary Data. -->

Supplementary Tables

- S1 Results of the screening strategies in the 189 development reviews
- S2 Human errors coinciding within studies
- S3 Human effort of the two audit strategies by number of title-and-abstract positives and by route of strategy 2a <!-- (docs/tables/s09_effort_bands.md) -->
- S4 Strategies 2a, 2b and 3 with the same imperfect human <!-- (s08_p1f.md) -->
- S5 Reviews sharing included studies
- S6 Sensitivity counted by study
- S7 Abstract-undecidable inclusions
- S8 Subpopulation-type inclusions (evaluations 1 and 2)
- S9 Study designs of the studies still missed <!-- (s13_design_check.md) -->
- S10 Eligibility conditions not passed to Jev
- S11 Jev rerun with the full eligibility criteria <!-- (s20_full_criteria.md) -->
- S12 Human specificity of 0.98
- S13 Jev rerun with one general sentence on subpopulations <!-- (s17_operational_sentence.md) -->
- S14 Re-reading disagreements by the same human <!-- (s16_reread.md) -->
- S15 An open-weight judging model against Jev <!-- (s21_open_weight.md) -->
- S16 Arithmetic for active learning <!-- (s19_perfect_ranking.md) -->
- S17 Strata (fewer than 20 final inclusions, review type, last search date)

Supplementary Figures

- S1 Threshold curves for LLM-only screening
- S2 Robustness of evaluation 2 and the overlap of the misses
- S3 Between-review variation in disagreement between Jev and the reference labels

- TRIPOD-LLM checklist <!-- (to be prepared) -->

<!-- Also required by the journal: the Editorial Policy Checklist (before peer review) and the Nature Portfolio Reporting Summary (with the revised manuscript after peer review). -->

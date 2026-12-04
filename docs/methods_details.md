# Methods details

Detail behind the Methods of the manuscript. The journal does not permit Supplementary Methods, so the manuscript reports the points that bear on interpretation and this file holds the procedural detail. Dates are UTC.

## Selection of reviews

The benchmark was built from Cochrane reviews with open-access full text in PubMed Central. Of 531 parsed articles (68 CC BY, 463 CC BY-NC), 292 were completed reviews that met the benchmark's policy (protocols, superseded versions and overviews were removed). Of these, 253 had a MEDLINE or PubMed strategy that could be run to completion. Of the 39 not run, 17 have a recorded reason (six with an incomplete translation, 11 with too large a result set). The other 22 were not itemised.

Each strategy was translated to PubMed by a rule-based translator and by an LLM translator. Both were run, the records returned were combined, and the union was limited by PubMed entry date to the last MEDLINE search date of the review.

The 253 reviews were split by presence in the screening dataset of Chan and colleagues: 191 present and 62 absent. The split was not random, so that reviews used in exploration could not enter validation. Two of the 191 were removed (CD012768 with no records, and CD014513, for which inclusion could not be judged from abstracts), which left 189. One of the 62 (MR000008) proved to be in that dataset and was removed before any model was run, which left 61.

External validation 2 used published data with votes by individual reviewers (revision `321aad0` of `MikkelVembye/screen_benchmarks`). Votes and title-and-abstract labels were available for 25 reviews. We used the 10 for which final inclusions and eligibility criteria could be added. This choice was made before any performance was computed. None of the 10 overlaps with the 252 benchmark reviews.

## Processing of records

In the benchmark the unit is the PMID within a review. The build fails on a duplicate PMID within a review, and no other deduplication was applied. The same paper can appear in more than one review. PMIDs in the review's lists of included and excluded studies were resolved from the Cochrane XML and matched to the records returned. A record matched to an included study is a final inclusion. A record matched to an excluded study is a title-and-abstract positive only. Every other record is taken as title-and-abstract negative, which is an inference and not a report by the review team.

In external validation 2 the records and votes were used as published. Rows flagged as duplicates in the source are absent. Records with the same normalised title remain (6,720 records, 3,648 in excess, an upper bound because different papers can share a title).

Titles and abstracts were sent untruncated. Records without an abstract were sent with `(no abstract)` in place of the abstract. We did not compare processing across languages or other groups. By the language field of the PubMed record, 739,646 of the 806,749 records of the 186 development reviews (91.7%) and 361,682 of the 383,511 records of the 61 test reviews (94.3%) were in English. A record counts as English when `eng` is among its language codes, and every record had a language code (`scripts/count_record_languages.py`, run on the RIS files of the benchmark at revision `abd2102`, in which the number of records of every review equals the number in the review lists).

| | Development (189) | External validation 1 (61) | External validation 2 (10) |
|---|---:|---:|---:|
| Records | 816,035 | 383,511 | 90,593 |
| Records without an abstract | 65,386 (8.0%) | 14,065 (3.7%) | 2,773 (3.1%) |
| Final inclusions among them | 119 | 48 | 20 |
| Publication year of records, range (median) | 1808 to 2026 (2011) | 1847 to 2026 (2015) | not verified to 2022 (2009) |
| Last search date of the reviews | 2015-01-20 to 2025-09-01 | 2018-01-24 to 2025-08-07 | not extracted |
| No output, Jev | 0 | 0 | 9 |
| No output, Qwen | 1 | 2 | 0 |

In external validation 2, 84,259 records have a publication year and 6,334 do not. The earliest years in that source (from 1584) were not verified. Counts of records are pairs of review and record, so a paper in two reviews counts twice. In the 80,661 records with two votes, 2,293 have no abstract and nine of these are final inclusions. The nine records without a Jev output were long inputs that returned HTTP 400, and none was a title-and-abstract positive or final inclusion.

Records without an output counted as LLM-selected in strategies 1 and 4 and in the single-LLM comparators, and went first in the human checking order in strategies 2 and 3. Class imbalance was not addressed by resampling or weighting, because the criterion is evaluated review by review. In external validation 2, 182 of 517 final inclusions were left out of the main analysis (123 with three or more votes, 44 with one and 15 with none).

## LLM requests

Jev (jev-1.13.0, TypeSafe AI, Inc.) was called at `POST https://api.typesafe.ai/v1/systemone` with the title and abstract as state and one question of type `noul`. The API has no temperature or seed setting and no maximum token length was set. Every response reported this model identifier. The provider did not disclose a last date of training when checked on 1 October 2026. The output is the value in `answers.include.noul`. Values outside 0 to 1 were rejected and retried, not rounded. These values are not shown to be calibrated.

Qwen3.8 27B (`qwen/qwen3.8-27b`) was called through OpenRouter with the provider fixed to Parasail and the quantisation to fp8, with no fallback. Settings were temperature 0, `max_tokens` 16, `logprobs` true, `top_logprobs` 10, reasoning off and no seed. From the first answer token we summed the probabilities of the candidates reading as include and as exclude and divided the former by their sum. A response was unreadable if the two sums together fell below 0.5.

The prompt is in `experiments/tiab_exp/prompt.py` and `docs/probability_output_spec.md`.

| Set | Jev | Qwen |
|---|---|---|
| Development | 2026-10-01 to 10-02 | 2026-10-01 to 10-02 (30 reviews), 2026-10-07 (the others) |
| External validation 1 | 2026-10-08 | 2026-10-08 |
| External validation 2 | 2026-10-08 | 2026-10-08 |

The reruns in Supplementary Tables S13 and S15 ran on 2026-10-23 and 2026-10-21.

## Compute

Inference ran on the providers' servers through their APIs. Jev does not report cost, so its cost is estimated at US$0.038 per million input tokens. Qwen's cost is as reported by OpenRouter.

| Set | Records | Jev, US$ (estimated) | Qwen, US$ | Jev, hours | Qwen, hours |
|---|---:|---:|---:|---:|---:|
| Development | 816,035 | 47.50 | 177.23 | about 7.5 | about 10 |
| External validation 1 | 383,511 | 25.75 | 95.13 | 5.2 | 4.1 |
| External validation 2 | 90,593 | 8.47 | 23.86 | 0.4 | 1.1 |

The hours for development cover all runs on these reviews and CD014513, and for Jev also the short criteria. Median response time per record was about 0.2 s for Jev and 0.5 to 0.6 s for Qwen.

## Prompt

The prompt comes from an earlier replication with Jev. Version 1.13 added one sentence so that a record is not excluded only because information is missing. This addition followed from systematic-review principle and not from model results. No other prompt wording was compared. The one comparison concerned the criteria text, the Selection criteria section of the abstract against the long criteria, in 30 development reviews chosen at random with Jev (158,507 records). The long criteria sent 0.77 times as many records to human checking, with pooled sensitivity for final inclusions of 0.978 against 0.971. No numerical rule was set. The prompt text was not developed on review data, and no review of the external validations was used. The sentence added in Supplementary Table S15 was written after the subpopulation-type inclusions of external validation 1 had been read.

## Added labels

| Label | LLM reading first | Human |
|---|---|---|
| Abstract-undecidable inclusions (79 records, external validation 1) | GPT-6.1-Sol read all records | First author alone, under `docs/abstract_undecidable_sop.md`. Judgement corresponded to the suggestion in 63 of 77 records |
| Subpopulation-type inclusions (66 of external validation 1, 335 of external validation 2) | Claude marked each record as count, unsure or do not count | First author confirmed records marked count or unsure (29 and 69). Records marked do not count were not inspected |
| Eligibility conditions not passed to Jev (61 reviews) | Claude Opus 5.5 | First author confirmed all 61 with the LLM's reading in view |
| Study designs of the studies still missed (31) | Claude Opus 5.5 | Not needed under the rule, because none was marked as a mismatch or unsure |

In external validation 2 the matching of final inclusions to records was checked as follows. The first author inspected 132 of 519 linked records. The other 387 were accepted without inspection because title, first author and year matched (381 records) or only the year differed, by one (six records). Of the records inspected in this check, two were different documents and were removed, which left 130 inspected of 517. Sixteen were other versions of the included report and stayed.

No label was annotated independently by two humans, so inter-annotator agreement was not measured. Quotes from the LLMs were checked by code against the source text. The content of their judgements was not.

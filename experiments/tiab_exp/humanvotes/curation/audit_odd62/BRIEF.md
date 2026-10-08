# Audit brief: included studies whose search record did not pass the title/abstract stage

You are one of two independent auditors. Work only inside this folder. Do not look for another auditor's output. Do not use the network. Do not modify `items.jsonl`, `pdf_text/` or `ris_config.json`.

## Background

A benchmark was built from published systematic reviews (Campbell Collaboration). For each review we have:

- the search records that human reviewers screened on title and abstract in EPPI-Reviewer, with each reviewer's vote and the RIS file (include / exclude / other) each record was exported in;
- a list of the studies the review finally included, which a language model extracted from the review PDF, and which a script then linked to search records by exact DOI or exact normalized title. Nobody has checked these links or the extracted list.

For the reports in `items.jsonl`, at least one linked record did NOT pass the title/abstract stage (`label_ta` is 0 = in an exclude RIS file, or null = in an "other" RIS file such as `uncertainTA.ris`, or in conflicting files). We want to count studies that humans dropped at the abstract stage but that the review finally included. Before counting, each case must be checked, because any of these could explain it instead:

- the report is not actually an included study of the review (extraction error: e.g. it is in the excluded-studies list, a background reference, or "awaiting classification");
- the linked record is a different publication that happens to share the title;
- another record of the same publication passed the abstract stage (duplicate records);
- the record was not excluded but set aside (e.g. the "uncertain" file), and what happened to it afterwards has to be read from the review and the files.

## Files

- `items.jsonl`: one report per line. `citation` is what was extracted from the review PDF (`verbatim_from_extraction` is the model's transcription and may be wrong; `pdf_pages_from_extraction` are PDF page numbers where it was reported to appear). `candidates` are the linked search records, each with the full title and abstract, `label_ta`, the RIS file(s), every reviewer's vote (`decision`, the EPPI column(s) ticked, flags), and `raw_ris` (the raw RIS entry with authors, year and journal, abstract and keywords removed).
- `pdf_text/<review>.txt`: the review PDF as text. Lines `===== PDF page N of M =====` mark pages. Search this file; do not rely on the extraction.
- `ris_config.json`: how vote columns and RIS files were mapped to roles.
- `eppi_item_flag` "(I) Included" is only the item's state in the EPPI library. It is NOT an eligibility decision. Ignore it.

## What to decide for every report

1. `included_in_review`: is this report listed by the review as an included study? Find it in `pdf_text`. Answer `yes` (in the list of included studies / "references to included studies" / characteristics-of-included-studies table), `no` (found only elsewhere: excluded studies, other references, awaiting classification, ongoing), or `unclear` (not found, or the section cannot be identified). Give the PDF page number and a short verbatim quote (at most 200 characters) copied from `pdf_text` that shows where it is listed. If the review separates included studies into groups (e.g. used in the meta-analysis vs. included but not used in synthesis), name the group in `included_group`.
2. For every candidate record, `same_publication`: is the record the same publication as the cited report? Compare authors, year, journal, volume/pages in `raw_ris` and the abstract against the citation. `yes`, `no` (a different publication: say what it is, e.g. dissertation with the same title, a different paper by other authors), or `unclear`. A different edition, a conference version or a dissertation version of the same study counts as `no` for `same_publication`; mention it in the reason.
3. For every candidate record, `ta_outcome`, read from the votes and RIS files: `passed` (in the include file), `excluded_unanimous` (in an exclude file and every recorded vote is exclude), `excluded_with_include_vote` (in an exclude file but at least one reviewer voted include), `set_aside` (in an "other" file such as uncertain, not in an exclude file), `conflicting_files`, or `other` (explain).
4. `verdict` for the report, exactly one of:
   - `HUMAN_EXCLUDED`: an included study, and every record that is the same publication was excluded at the abstract stage (none passed, none merely set aside).
   - `PASSED_VIA_OTHER_RECORD`: an included study, and at least one record that is the same publication passed the abstract stage.
   - `SET_ASIDE_NOT_EXCLUDED`: an included study, no same-publication record passed, and at least one same-publication record was set aside (uncertain / other file) rather than excluded.
   - `WRONG_LINK`: an included study, but no candidate record is the same publication.
   - `NOT_INCLUDED`: the report is not an included study of the review.
   - `UNCLEAR`: cannot be decided from the material; say what is missing.
5. `confidence`: `high`, `medium` or `low`. `note`: one or two sentences in English on anything a human checker should know (e.g. "both reviewers excluded on 'not intervention'; abstract does not mention class size").

Apply the definitions literally. Do not try to make the result look better or worse. If the evidence is thin, say `unclear`; do not guess.

## Review-level question

Also answer, per review in this folder, in `review_notes.md` (free text, English, with page numbers and quotes):

- What does the review's flow diagram / search results section say about how many records were screened on title and abstract, how many went to full-text screening, and how many studies were included? Do those numbers agree with the counts of the RIS files (count the entries per file from `ris_config.json` roles only if you can; otherwise use what the items show)?
- For a review that has an "other" file (e.g. `uncertainTA.ris`, `duplicateTA.ris`): what is the most defensible reading of that file — did those records go on to full-text screening, or were they dropped? State the evidence and how sure you are.
- Does the review say that included studies were also found by routes other than the database search (citation tracking, grey literature, contact with experts, hand search)? This matters because a study excluded at the abstract stage may have re-entered by another route.

## Output

Write `audit.jsonl` in this folder: one JSON object per report, in the order of `items.jsonl`, UTF-8, exactly these keys:

```json
{"id": "...", "included_in_review": "yes|no|unclear", "included_group": "... or null", "included_evidence": {"page": 24, "quote": "..."},
 "records": [{"record_id": "...", "same_publication": "yes|no|unclear", "same_publication_reason": "...", "ta_outcome": "..."}],
 "verdict": "...", "confidence": "high|medium|low", "note": "..."}
```

Every report in `items.jsonl` must appear exactly once, and every candidate record of a report must appear in its `records`. Then write `review_notes.md`. Your final message should state the number of reports per verdict and nothing you did not check.

Practical notes: the machine console is cp932; if you run Python, start it with `PYTHONUTF8=1`. Write scripts to files rather than long inline commands. The PDF text is large (150–300 KB per review): search it by author surname and title words rather than reading it whole, but read the surrounding lines of each hit to see which section it is in.

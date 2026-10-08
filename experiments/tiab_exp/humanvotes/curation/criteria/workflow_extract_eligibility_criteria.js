export const meta = {
  name: 'extract-eligibility-criteria',
  description: 'Sonnet locates objectives and eligibility criteria by line number in 10 review texts; a script cuts the lines verbatim; Opus checks each location',
  phases: [
    { title: 'Locate', detail: 'one Sonnet agent per review names line ranges', model: 'sonnet' },
    { title: 'Verify', detail: 'one Opus agent per review checks each location and corrects it', model: 'opus' },
  ],
}

const DIR = 'C:/Users/youki/codes/tiab-screening-simulation/simulation/results/humanvotes/review_pdfs/_criteria'
const REVIEWS = [
  ['niph_who_qes_chronic_pain', 985, 'A qualitative evidence synthesis published as a journal article (BMC Geriatrics). It has no Cochrane-style "Types of ..." headings; the eligibility criteria are in the Methods section, possibly as prose plus a table.'],
  ['campbell_adult_child_ratio', 1861, 'Campbell systematic review.'],
  ['campbell_asylum', 4469, 'Campbell systematic review (older report layout, with an executive summary before the main text).'],
  ['campbell_class_size', 4736, 'Campbell systematic review (older report layout, with an executive summary before the main text). This text file has some unreadable characters shown as the replacement character; leave them as they are.'],
  ['campbell_class_size_special_edu', 1728, 'Campbell systematic review.'],
  ['campbell_foster_adoptive', 2767, 'Campbell systematic review.'],
  ['campbell_inclusion', 2336, 'Campbell systematic review.'],
  ['campbell_outreach', 1312, 'Campbell systematic review.'],
  ['campbell_service_learning', 1923, 'Campbell systematic review.'],
  ['campbell_voluntary', 1214, 'Campbell systematic review.'],
].map(([id, lines, note]) => ({ id, lines, note, text: `${DIR}/${id}.txt` }))

const FIELDS = `- "objectives": the review's objectives or research question(s), from the main-text Objectives section.
- "types_of_studies": eligible study designs.
- "types_of_participants": eligible populations.
- "types_of_interventions": eligible interventions or exposures (and the comparison, when the review describes it in the same section).
- "types_of_comparisons": the comparison condition, only when the review gives it its own section.
- "types_of_outcomes": eligible outcome measures (primary and secondary, with their sub-sections).
- "settings_and_other": other eligibility sections under the criteria heading, such as duration of follow-up, types of settings, language, publication status or years.
- "exclusion_criteria": a section or paragraph that states exclusion criteria as such, when it stands apart from the sections above.
- "eligibility_other": for a review without those separate sections, the passage (prose or table) that states the inclusion criteria as a whole. Use it only when the passage cannot be split into the fields above.`

const SPANS_FORMAT = `{
  "review_id": "<id>",
  "fields": [
    {
      "field": "<one of the field names>",
      "heading": "<the section heading as printed, or null if the passage has none>",
      "segments": [{"start_line": <int>, "end_line": <int>}],
      "first_words": "<the first 6 to 10 words of the passage, copied exactly>",
      "last_words": "<the last 6 to 10 words of the passage, copied exactly>",
      "note": "<anything a checker should know, else empty string>"
    }
  ],
  "not_found": [{"field": "<field name>", "reason": "<why this review has no such passage>"}]
}`

const RULES = `Rules for a passage:
- Line numbers are the numbers the Read tool shows for the text file (1-based). A range is inclusive.
- A passage starts at the first line of body text AFTER its heading line (do not include the heading line itself; put the heading in "heading") and ends at the last line of body text before the next heading of the same or a higher level. Sub-headings inside the section (for example "Primary outcomes") stay in.
- Use several segments to skip lines that are not part of the passage: page marker lines ("===== PDF page N of M ====="), running headers and footers (author names with "ET AL.", "| 5 of 36", journal names, page numbers), footnotes, and figure or table blocks that interrupt the prose. A passage that runs across a page break therefore has at least two segments. Blank lines inside a paragraph run may stay.
- The Objectives passage is the one in the MAIN TEXT (a numbered or capitalised "Objectives" section), not the one in the abstract, plain language summary or executive summary.
- The criteria are the ones the review applied when selecting studies ("Criteria for considering studies for this review" or the Methods section on eligibility), not the description of what was found in Results and not the protocol deviations section.
- A field with no corresponding passage goes in "not_found" with a reason. Do not stretch a neighbouring passage to fill it, and do not list the same lines under two fields.
- Do not use the web and do not use what you remember about this review. Only this text file.`

const SLICE = (r, spans, out) => `python -I -X utf8 "${DIR}/slice_spans.py" "${r.text}" "${spans}" "${out}"`

const LOCATE_SCHEMA = {
  type: 'object',
  properties: {
    spans_path: { type: 'string' },
    extracted_path: { type: 'string' },
    slicer_exit_ok: { type: 'boolean', description: 'true only if the final run of the slicer printed no PROBLEM line' },
    fields_found: { type: 'array', items: { type: 'string' } },
    fields_not_found: { type: 'array', items: { type: 'string' } },
    all_first_last_ok: { type: 'boolean', description: 'true only if every field shows first_ok=True and last_ok=True in the final slicer run' },
    notes: { type: 'string' },
  },
  required: ['spans_path', 'extracted_path', 'slicer_exit_ok', 'fields_found', 'fields_not_found', 'all_first_last_ok', 'notes'],
}

const VERIFY_SCHEMA = {
  type: 'object',
  properties: {
    verdict_path: { type: 'string' },
    final_extracted_path: { type: 'string', description: 'the extracted file a human should review: the corrected one if you wrote corrections, else the original' },
    corrected: { type: 'boolean' },
    slicer_exit_ok: { type: 'boolean', description: 'for a corrected file: true only if the final slicer run printed no PROBLEM line; true when no correction was needed' },
    fields: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          field: { type: 'string' },
          verdict: { type: 'string', enum: ['ok', 'corrected', 'added', 'removed', 'doubt'] },
          issue: { type: 'string' },
        },
        required: ['field', 'verdict', 'issue'],
      },
    },
    missing_confirmed: { type: 'array', items: { type: 'string' }, description: 'fields you confirmed are truly absent from the review' },
    summary: { type: 'string' },
  },
  required: ['verdict_path', 'final_extracted_path', 'corrected', 'slicer_exit_ok', 'fields', 'missing_confirmed', 'summary'],
}

function locatePrompt(r) {
  const spans = `${DIR}/${r.id}.spans.json`
  const out = `${DIR}/${r.id}.extracted.json`
  return `You are locating the objectives and the eligibility criteria in the text of one published systematic review, so that a script can cut those passages out VERBATIM. You do not copy or rewrite the passages: you name their line ranges, and the script cuts the lines. A second reader and then a human will check each location.

Review id: ${r.id}
${r.note}

Text file (UTF-8, ${r.lines} lines, reading-order text from the PDF; each paragraph is usually one long line; every page starts with a marker line "===== PDF page N of M ====="):
${r.text}

How to work: use the Grep tool on this file to find candidate headings (for example "Objectives", "Criteria for considering", "Types of", "Eligibility", "Inclusion criteria", "Exclusion"), then Read the surrounding lines with offset and limit to see exactly where each passage starts and ends. Read every line of every passage you name; do not guess an end line. The table of contents and the summaries repeat these headings: make sure you are in the main text.

Fields to locate:
${FIELDS}

${RULES}

Write the result with the Write tool as JSON (UTF-8) at exactly:
${spans}

Format:
${SPANS_FORMAT}

Then run the slicer in the shell:
${SLICE(r, spans, out)}

It prints one line per field with first_ok / last_ok (whether your first_words / last_words equal the start and end of the cut text) and page_marker_inside, and "PROBLEM:" lines for invalid ranges. Open ${out} and read the "text" of every field to confirm it is exactly the passage you meant: nothing missing at either end, no heading line, no header/footer or page marker inside. Fix the spans file and rerun until there is no PROBLEM line, every field has first_ok=True and last_ok=True, and no field has page_marker_inside=True. Then return the structured summary.`
}

function verifyPrompt(r, located) {
  const spans = `${DIR}/${r.id}.spans.json`
  const out = `${DIR}/${r.id}.extracted.json`
  const spans2 = `${DIR}/${r.id}.spans.v2.json`
  const out2 = `${DIR}/${r.id}.extracted.v2.json`
  const verdict = `${DIR}/${r.id}.verdict.json`
  const prior = located
    ? `The first reader reported: fields found ${JSON.stringify(located.fields_found)}, not found ${JSON.stringify(located.fields_not_found)}, slicer clean=${located.slicer_exit_ok}, first/last checks all ok=${located.all_first_last_ok}. Notes: ${located.notes.slice(0, 600)}`
    : 'The first reader FAILED and may have left no files. In that case locate the passages yourself from scratch, write them to the corrected spans path below, and treat every field as "added".'
  return `You are the second reader checking where a first reader located the objectives and eligibility criteria in the text of a published systematic review. The passages were cut verbatim by a script from line ranges the first reader named. Your job is to decide, for each passage, whether those lines are really the right place, and to correct the ranges where they are not. A human will review your result last, so say plainly what you checked and what you doubt.

Review id: ${r.id}
${r.note}

Files:
- review text (UTF-8, ${r.lines} lines, one marker line "===== PDF page N of M =====" per page): ${r.text}
- first reader's line ranges: ${spans}
- the cut passages: ${out}

${prior}

Fields:
${FIELDS}

${RULES}

What to check, for every field in the cut file. Read the passage, then Read the review text around it (at least 40 lines before the first segment and 40 lines after the last, and the lines in the gaps between segments), using offset and limit:
1. Right section: it is the main-text passage for that field (not the abstract, summary, table of contents, results or discussion), and it is filed under the right field name.
2. Start: the first line is the first body line after the heading; nothing of the passage was left above it; the heading line itself is not included.
3. End: the last line is the last body line before the next heading of the same or higher level; nothing of the passage was left below it; nothing of the next section was taken.
4. Gaps: lines skipped between segments are only page markers, running headers/footers, footnotes, or interrupting figure/table blocks. No body text of the passage was skipped.
5. Inside: no page marker, running header/footer or footnote remains inside a segment.
Then, for every field listed as not found, search the review text yourself (Grep for likely headings, then Read) and decide whether it is truly absent. Also look for an eligibility passage that the first reader did not list at all.

Do not use the web or what you remember about this review. Do not rewrite any passage text: corrections are changes to line numbers only.

If anything needs changing (a range, a field name, a field to add or remove), write the complete corrected set of ranges, including the unchanged fields, with the Write tool at:
${spans2}
in the same format as the first reader's file:
${SPANS_FORMAT}
and run:
${SLICE(r, spans2, out2)}
Rerun until it prints no PROBLEM line, every field has first_ok=True and last_ok=True, and no field has page_marker_inside=True; open ${out2} and read each corrected passage to confirm it. If nothing needs changing, do not write those two files.

Finally write your verdict with the Write tool as JSON (UTF-8) at:
${verdict}
{
  "review_id": "${r.id}",
  "corrected": <true if you wrote corrected ranges>,
  "final_extracted": "<file name a human should review: ${r.id}.extracted.v2.json if corrected, else ${r.id}.extracted.json>",
  "fields": [{"field": "...", "verdict": "ok | corrected | added | removed | doubt", "checked": "<one sentence: what you compared it against, with line numbers>", "issue": "<what was wrong or what you doubt, else empty string>"}],
  "missing_confirmed": [{"field": "...", "reason": "<why it is truly absent>"}],
  "summary": "<two or three sentences for the human reviewer>"
}
Use "doubt" when you cannot settle a point from the text (say what the human should look at). Validate the verdict file with:
python -I -X utf8 -c "import json,sys; json.load(open(sys.argv[1],encoding='utf-8')); print('ok')" "${verdict}"
Then return the structured summary.`
}

const results = await pipeline(
  REVIEWS,
  r => agent(locatePrompt(r), { label: `locate:${r.id.replace(/^(campbell|niph)_/, '')}`, phase: 'Locate', model: 'sonnet', schema: LOCATE_SCHEMA }).catch(() => null),
  (located, r) => agent(verifyPrompt(r, located), { label: `verify:${r.id.replace(/^(campbell|niph)_/, '')}`, phase: 'Verify', model: 'opus', schema: VERIFY_SCHEMA })
    .then(v => ({ review: r.id, located: located ? { found: located.fields_found, not_found: located.fields_not_found, clean: located.slicer_exit_ok && located.all_first_last_ok } : null, verified: v })),
)
const done = results.filter(Boolean)
if (done.length < REVIEWS.length) log(`${REVIEWS.length - done.length} review(s) produced no verified result`)
return done

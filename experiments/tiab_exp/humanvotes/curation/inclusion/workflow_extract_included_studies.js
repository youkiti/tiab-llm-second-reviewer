export const meta = {
  name: 'extract-included-studies',
  description: 'Sonnet reads 36 text chunks of 14 review PDFs, lists included/excluded studies, then reconciles one list per review',
  phases: [
    { title: 'Read chunks', detail: 'one Sonnet agent per chunk of at most 40 pages', model: 'sonnet' },
    { title: 'Reconcile', detail: 'one Sonnet agent per review merges its chunks into one list', model: 'sonnet' },
  ],
}

const BASE = 'C:/Users/youki/codes/tiab-screening-simulation/simulation/results/humanvotes/review_pdfs'
// [review folder, chunk file stem, total pages of the PDF, lines in the chunk file]
const CHUNKS = [
  ['campbell_adult_child_ratio', 'Campbell_Systematic_Reviews___2022___Dal_p001-028', 48, 1422],
  ['campbell_adult_child_ratio', 'Campbell_Systematic_Reviews___2022___Dal_p029-048', 48, 1100],
  ['campbell_asylum', 'Campbell_Systematic_Reviews___2015___Fil_p001-040', 105, 1727],
  ['campbell_asylum', 'Campbell_Systematic_Reviews___2015___Fil_p041-080', 105, 1676],
  ['campbell_asylum', 'Campbell_Systematic_Reviews___2015___Fil_p081-105', 105, 979],
  ['campbell_class_size_special_edu', 'CL2_19_e1345_p001-024', 36, 1319],
  ['campbell_class_size_special_edu', 'CL2_19_e1345_p025-036', 36, 650],
  ['campbell_foster_adoptive', 'CL2_18_e1209_p001-030', 70, 1493],
  ['campbell_foster_adoptive', 'CL2_18_e1209_p031-069', 70, 1934],
  ['campbell_foster_adoptive', 'CL2_18_e1209_p070-070', 70, 90],
  ['campbell_outreach', 'Campbell_Systematic_Reviews___2022___Fil_p001-024', 28, 1377],
  ['campbell_outreach', 'Campbell_Systematic_Reviews___2022___Fil_p025-028', 28, 254],
  ['campbell_service_learning', 'Campbell_Systematic_Reviews___2022___Fil_p001-025', 36, 1535],
  ['campbell_service_learning', 'Campbell_Systematic_Reviews___2022___Fil_p026-036', 36, 673],
  ['campbell_voluntary', 'Campbell_Systematic_Reviews___2020___Fil_p001-024', 30, 1337],
  ['campbell_voluntary', 'Campbell_Systematic_Reviews___2020___Fil_p025-030', 30, 447],
  ['campbell_class_size', 'Campbell_Systematic_Reviews___2018___Fil_p001-040', 110, 1634],
  ['campbell_class_size', 'Campbell_Systematic_Reviews___2018___Fil_p041-080', 110, 2024],
  ['campbell_class_size', 'Campbell_Systematic_Reviews___2018___Fil_p081-110', 110, 1427],
  ['campbell_deployment', 'Campbell_Systematic_Reviews___2018___B_g_p001-040', 130, 1760],
  ['campbell_deployment', 'Campbell_Systematic_Reviews___2018___B_g_p041-080', 130, 1601],
  ['campbell_deployment', 'Campbell_Systematic_Reviews___2018___B_g_p081-120', 130, 1992],
  ['campbell_deployment', 'Campbell_Systematic_Reviews___2018___B_g_p121-130', 130, 228],
  ['campbell_development_training', 'Campbell_Systematic_Reviews___2019___Fil_p001-023', 31, 1358],
  ['campbell_development_training', 'Campbell_Systematic_Reviews___2019___Fil_p024-031', 31, 506],
  ['campbell_inclusion', 'Campbell_Systematic_Reviews___2022___Dal_p001-024', 44, 1448],
  ['campbell_inclusion', 'Campbell_Systematic_Reviews___2022___Dal_p025-044', 44, 1249],
  ['campbell_school_reviews', 'Campbell_Systematic_Reviews___2020___Die_p001-021', 52, 1267],
  ['campbell_school_reviews', 'Campbell_Systematic_Reviews___2020___Die_p022-042', 52, 1398],
  ['campbell_school_reviews', 'Campbell_Systematic_Reviews___2020___Die_p043-052', 52, 837],
  ['campbell_school_reviews', 'Campbell_Systematic_Reviews___2021___Die_p001-022', 78, 1349],
  ['campbell_school_reviews', 'Campbell_Systematic_Reviews___2021___Die_p023-045', 78, 1503],
  ['campbell_school_reviews', 'Campbell_Systematic_Reviews___2021___Die_p046-062', 78, 1164],
  ['campbell_school_reviews', 'Campbell_Systematic_Reviews___2021___Die_p063-076', 78, 1167],
  ['campbell_school_reviews', 'Campbell_Systematic_Reviews___2021___Die_p077-078', 78, 137],
  ['niph_who_qes_chronic_pain', 'Ames_2024_BMC_Geriatrics_s12877_023_0460_p001-022', 22, 1322],
].map(([review, stem, pages, lines]) => {
  const m = stem.match(/_p(\d+)-(\d+)$/)
  return {
    review, stem, pages, lines, first: Number(m[1]), last: Number(m[2]),
    pdfKey: stem.replace(/_p\d+-\d+$/, ''),
    text: `${BASE}/_chunks/${review}/${stem}.txt`,
    out: `${BASE}/_chunks/${review}/${stem}.extract.json`,
  }
})

const NOTES = {
  campbell_school_reviews: 'This folder holds TWO separate reviews that shared one title/abstract screening: the 2020 PDF (stem contains "2020___Die") is the Grades 7-12 review and the 2021 PDF (stem contains "2021___Die") is the Grades K-6 review. Keep them apart: every item must carry which PDF it came from, and a study may be included in one review, in both, or in neither.',
  niph_who_qes_chronic_pain: 'This is a qualitative evidence synthesis published as a journal article. The list of included studies may be given in a table of study characteristics and in the numbered reference list rather than under a heading "References to included studies"; some detail may be in supplementary files that are not in this PDF (say so if the text points to one).',
}

const VALIDATE = 'python -I -X utf8 -c "import json,sys; d=json.load(open(sys.argv[1],encoding=\'utf-8\')); print(type(d).__name__, \'ok\')" "<path>"'

const CHUNK_SCHEMA = {
  type: 'object',
  properties: {
    output_path: { type: 'string' },
    json_validated: { type: 'boolean', description: 'true only if you ran the validation command on the file you wrote and it printed ok' },
    lines_read: { type: 'integer', description: 'last line number of the chunk file that you actually read' },
    reading_complete: { type: 'boolean', description: 'true only if you read every line of the chunk file' },
    n_items: { type: 'integer' },
    n_included: { type: 'integer' },
    n_excluded: { type: 'integer' },
    n_other: { type: 'integer' },
    sections_seen: { type: 'array', items: { type: 'string' } },
    stated_counts: { type: 'array', items: { type: 'object', properties: { statement: { type: 'string' }, page: { type: 'integer' } }, required: ['statement', 'page'] } },
    notes: { type: 'string' },
  },
  required: ['output_path', 'json_validated', 'lines_read', 'reading_complete', 'n_items', 'n_included', 'n_excluded', 'n_other', 'sections_seen', 'stated_counts', 'notes'],
}

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    output_path: { type: 'string' },
    json_validated: { type: 'boolean' },
    n_included_reports: { type: 'integer' },
    n_included_studies: { type: 'integer', description: 'number of distinct included studies after grouping reports of the same study; -1 if it cannot be determined' },
    n_excluded_fulltext_reports: { type: 'integer' },
    stated_included: { type: 'string', description: 'what the review text itself says about how many studies/reports were included, with page numbers' },
    agrees_with_stated: { type: 'string', enum: ['yes', 'no', 'partly', 'not_stated'] },
    discrepancies: { type: 'array', items: { type: 'string' } },
    unresolved: { type: 'array', items: { type: 'string' } },
    chunk_problems: { type: 'array', items: { type: 'string' } },
  },
  required: ['output_path', 'json_validated', 'n_included_reports', 'n_included_studies', 'n_excluded_fulltext_reports', 'stated_included', 'agrees_with_stated', 'discrepancies', 'unresolved', 'chunk_problems'],
}

function chunkPrompt(c) {
  return `You are extracting bibliographic lists from one part of a published systematic review. The goal of the whole job is to recover which studies the review finally INCLUDED (after full-text assessment), and which it explicitly EXCLUDED at full text. A human will check your output against the PDF, so accuracy and traceability matter more than polish.

## Your input

Text file (UTF-8, produced by pdftotext -layout, so two-column pages appear side by side and tables are spaced out):
${c.text}

It holds PDF pages ${c.first} to ${c.last} of a ${c.pages}-page PDF, and has about ${c.lines} lines. Every page starts with a marker line "===== PDF page N of ${c.pages} =====". Use those markers for page numbers.

Read the WHOLE file with the Read tool, in consecutive windows using both offset and limit (for example limit 500: offset 1, 501, 1001, ...) until you have passed line ${c.lines}. Do not stop early because you think you have found the list; relevant material is often spread over a results section, tables, and several reference lists. Do not read any other file. Do not use the web. Do not use what you remember about this review or its topic: report only what this text says.
${NOTES[c.review] ? '\nNote for this review: ' + NOTES[c.review] + '\n' : ''}
## What to extract

Every study or report that this text places in one of these categories:

- "included_reference_list": an entry in a reference list headed as included studies (for example "References to included studies", "Included studies").
- "included_table": a row of a table of included studies / characteristics of included studies / risk of bias of included studies / studies used in the meta-analysis.
- "included_text": a study that the running text explicitly says was included in the review (use only when the text is explicit).
- "excluded_reference_list": an entry in a list headed as excluded studies (for example "References to excluded studies", "Excluded studies").
- "excluded_table": a row of a table of excluded studies, usually with a reason.
- "awaiting_or_ongoing": listed as awaiting classification, ongoing, or not obtainable.
- "unclear": listed in a study list whose heading you cannot see in this part (for example the part begins in the middle of a reference list). Say in "context" what you can see.

Do NOT extract entries of general lists such as "Additional references", "Other references", background citations in the introduction or methods, or the review's own citation. If a reference list has no heading that separates included studies from the rest (a single numbered list), do not dump the whole list: extract only the entries that a table or the text identifies as included or excluded, and say so in "notes".

Also record every sentence or flow-diagram figure that STATES A NUMBER about the selection process (records screened, full texts assessed, studies/reports included, studies used in meta-analysis, studies excluded at full text), with its page.

## Output file

Write one JSON file (UTF-8) at exactly this path with the Write tool:
${c.out}

Structure:
{
  "chunk": {"review_id": "${c.review}", "pdf_key": "${c.pdfKey}", "first_page": ${c.first}, "last_page": ${c.last}},
  "sections_seen": [{"heading": "<heading text as printed>", "page": <int>, "kind": "<one of the category names above, or 'other'>"}],
  "stated_counts": [{"statement": "<verbatim sentence or diagram label, at most 300 characters>", "page": <int>}],
  "items": [
    {
      "category": "<one of the seven category names>",
      "page": <int, the PDF page where the entry starts>,
      "first_author": "<surname of the first author as printed, or null>",
      "year": "<year as printed, including a letter suffix such as 2004a, or null>",
      "title": "<title as printed, or null when the entry gives none (table rows often do not)>",
      "source": "<journal, book, report series, thesis, or null>",
      "doi": "<doi if printed, else null>",
      "study_label": "<the label the review uses for the study when it groups several reports under one study, such as 'Smith 2004', else null>",
      "exclusion_reason": "<reason as printed for excluded entries, else null>",
      "verbatim": "<the entry as printed, joined into one line, at most 400 characters>",
      "context": "<heading or table title under which it appears>"
    }
  ],
  "continues_from_previous_part": <true if this part starts in the middle of a list or table>,
  "continues_in_next_part": <true if this part ends in the middle of a list or table>,
  "notes": "<anything a checker should know: garbled text, two-column mixing, lists without headings, references to supplementary files>"
}

Rules:
- One item per printed entry. If the same study appears both in a table and in a reference list, record both (two items); merging is done later.
- Copy names, years and titles as printed. Do not correct, complete or translate them. Use null for anything not printed. Never invent a title or DOI.
- In two-column text the left and right columns are on the same line; take care not to splice two different references together. If you cannot separate an entry cleanly, still record it, and say so in "notes".
- If this part contains nothing to extract, still write the file with empty lists and explain in "notes".

After writing, validate the file by running this in the shell (replace <path> with the output path) and fix the file until it prints ok:
${VALIDATE}

Then return the structured summary. "reading_complete" must be true only if you really read every line up to ${c.lines}.`
}

function reviewPrompt(review, chunks, results) {
  const list = chunks.map((c, i) => {
    const r = results[i]
    const status = r ? `summary: ${r.n_items} items (${r.n_included} included, ${r.n_excluded} excluded, ${r.n_other} other), reading_complete=${r.reading_complete}, json_validated=${r.json_validated}` : 'THE CHUNK AGENT FAILED; no extract file may exist'
    return `- pages ${c.first}-${c.last} of PDF "${c.pdfKey}" (${c.pages} pages)\n  extract: ${c.out}\n  text:    ${c.text}\n  ${status}`
  }).join('\n')
  return `You are consolidating the lists of included and excluded studies of one published systematic review. Other agents each read one part of the PDF text and wrote a JSON extract. Your job is to merge those extracts into one checked list for the review. A human will verify your output against the PDF, so traceability matters: every entry must say where in the PDF it comes from.

Review id: ${review}
${NOTES[review] ? 'Note for this review: ' + NOTES[review] + '\n' : ''}
## Inputs

${list}

Read every extract file completely with the Read tool (use offset and limit for long files). You may open the text files to resolve doubts: to complete an entry that was cut at a part boundary, to find the heading of a list whose items are marked "unclear", or to re-check a count. When you read a text file, use offset and limit. Do not use the web, and do not use what you remember about this review: report only what the files say. If a chunk agent failed or reported reading_complete=false, read that part of the text yourself and extract its entries by the same categories.

## What to produce

Write one JSON file (UTF-8) with the Write tool at exactly:
${BASE}/_extracted/${review}.json

{
  "review_id": "${review}",
  "pdfs": [{"pdf_key": "<key>", "pages": <int>}],
  "stated_counts": [{"statement": "<verbatim, at most 300 characters>", "pdf_key": "<key>", "page": <int>}],
  "included_reports": [
    {
      "report_id": "<running id such as I001>",
      "study_label": "<label that groups reports of the same study, as the review prints it; if the review does not group, use first author and year>",
      "pdf_key": "<which PDF>",
      "first_author": "...", "year": "...", "title": "...", "source": "...", "doi": "...",
      "evidence": [{"category": "included_reference_list | included_table | included_text", "page": <int>}],
      "verbatim": "<the fullest printed form of the entry, at most 400 characters>",
      "confidence": "high | medium | low",
      "comment": "<why medium or low, else empty string>"
    }
  ],
  "excluded_fulltext_reports": [
    {"report_id": "<E001...>", "pdf_key": "...", "first_author": "...", "year": "...", "title": "...", "source": "...", "doi": "...", "exclusion_reason": "...", "page": <int>, "verbatim": "..."}
  ],
  "awaiting_or_ongoing": [ ...same fields as excluded, without exclusion_reason... ],
  "n_included_reports": <int>,
  "n_included_studies": <int or null>,
  "agreement_with_stated_counts": "<one or two sentences comparing your counts with what the review states>",
  "discrepancies": ["<each mismatch between your list and a stated count, or between a table and a reference list>"],
  "unresolved": ["<entries or questions you could not settle from the text>"]
}

Rules:
- An included report is one bibliographic entry (article, report, thesis, chapter). Merge the items that are the same entry seen in different places (table row and reference-list entry; an entry cut across two parts), keeping all their evidence. Do not merge different reports of the same study; link them by "study_label" instead.
- A study that appears only in a table of included studies with no matching reference entry is still listed (title null) with confidence "medium" and a comment.
- Items marked "unclear" go into the list that the heading in the text supports once you have checked it; if you cannot determine the heading, put them in "unresolved" with their page, not in "included_reports".
- Entries of general reference lists (background citations) are not included studies unless a table or the text says so.
- Copy names, years, titles as printed. Never invent or complete a title, year or DOI. Use null for what is not printed.
- Compare your totals with the numbers the review states (flow diagram, results text). Report every mismatch in "discrepancies" rather than adjusting the list to fit the number.

After writing, validate the file by running this in the shell (replace <path> with the output path) and fix the file until it prints ok:
${VALIDATE}

Then return the structured summary.`
}

const reviews = [...new Set(CHUNKS.map(c => c.review))]
log(`${CHUNKS.length} chunks, ${reviews.length} reviews`)

const out = await parallel(reviews.map(review => async () => {
  const chunks = CHUNKS.filter(c => c.review === review)
  const results = await parallel(chunks.map(c => () =>
    agent(chunkPrompt(c), { label: `read:${review.replace(/^(campbell|niph)_/, '')}:p${c.first}-${c.last}${c.review === 'campbell_school_reviews' ? ':' + c.pdfKey.match(/20\d\d/)[0] : ''}`, phase: 'Read chunks', model: 'sonnet', schema: CHUNK_SCHEMA })))
  const failed = results.filter(r => !r).length
  if (failed) log(`${review}: ${failed} of ${chunks.length} chunk agents returned nothing; the reconcile agent is told to read those parts itself`)
  const merged = await agent(reviewPrompt(review, chunks, results), { label: `reconcile:${review.replace(/^(campbell|niph)_/, '')}`, phase: 'Reconcile', model: 'sonnet', schema: REVIEW_SCHEMA })
  return { review, chunks: chunks.map((c, i) => ({ pages: `${c.pdfKey.slice(-12)} p${c.first}-${c.last}`, result: results[i] })), merged }
}))

const done = out.filter(Boolean)
if (done.length < reviews.length) log(`${reviews.length - done.length} review(s) produced no result`)
return done.map(r => ({
  review: r.review,
  merged: r.merged,
  chunks: r.chunks.map(c => c.result
    ? { pages: c.pages, items: c.result.n_items, included: c.result.n_included, excluded: c.result.n_excluded, complete: c.result.reading_complete, validated: c.result.json_validated, notes: c.result.notes.slice(0, 300) }
    : { pages: c.pages, failed: true }),
}))

# Third-party material

This repository does not redistribute titles, abstracts, model outputs, or record-level labels (screening decisions or final inclusions) of any benchmark. The files that held record-level labels or verbatim eligibility criteria were removed from the whole history before release (see `PUBLIC_RELEASE.md`).

Third-party material that remains:

- **Short quotations from Cochrane reviews and the Cochrane Handbook / MECIR standards** in `docs/` and `drafts/` (for example, eligibility-criterion sentences in `docs/tables/s13_design_check.md`, and guidance quotations in `drafts/mecir-handbook-quotes-20261021.md` and `docs/manuscript_outline.md`). Each quotation is attributed in place. Cochrane reviews used here were published under CC BY or CC BY-NC licences; the Cochrane Handbook and MECIR are copyright of The Cochrane Collaboration. Quotations are used for commentary and are not relicensed.
- **Short quotations from other published articles** (reporting guidelines, methodological studies) in `docs/manuscript_outline.md`, each with its DOI.
- **Review identifiers** (Cochrane review IDs and PMCIDs) in `docs/external61_reviews.csv` and `docs/searchbench_reviews.csv`. These are bibliographic facts; the review texts themselves are not included.
- **Metadata about the Vembye et al. (2025) screening datasets** in `experiments/tiab_exp/humanvotes/vembye_reviews.json` and `sources.json` (review names, folder names, column mappings, file hashes). The datasets themselves are not included; they are available from https://github.com/MikkelVembye/screen_benchmarks (MIT licence for the repository; the reuse terms of the third-party titles and abstracts are not stated there).
- **`citation-checker/`** is a git submodule pointing to https://github.com/SRWS-PSG/citation-checker (MIT licence).

# About this public release

This repository is the public copy of the private working repository of the study "Is one human all you need? A large language model as the second screener in de novo systematic reviews". It keeps the full commit history, so the dates at which the protocol, the plans and the code were fixed can be read from the history. Files that would let others rebuild a screening benchmark were removed from every commit before release.

## What was removed, and why

The study used published systematic reviews as test data. Record-level labels (which records were final inclusions or title/abstract inclusions) are the answer key of such a benchmark. If they were public, they could be collected for training language models, which would contaminate later evaluations on the same reviews. The following files were removed from the entire history with `git filter-repo`:

- `experiments/tiab_exp/humanvotes/vembye_final_inclusion.json` (final inclusions for the 10 Vembye reviews)
- `experiments/tiab_exp/humanvotes/vembye_audit_corrections.json` (corrections to those labels)
- `experiments/tiab_exp/humanvotes/vembye_criteria.json` (eligibility criteria copied verbatim from the 10 reviews)
- `experiments/tiab_exp/humanvotes/curation/criteria/human_decisions.json` and `curation/inclusion/human_decisions.json` (record-level curation decisions)
- `experiments/tiab_exp/humanvotes/curation/criteria/confirm_page.html` and `curation/inclusion/confirm_page.html` (review pages holding the same data)
- `experiments/tiab_exp/humanvotes/curation/audit_odd62/merged.jsonl`, `appendix_table.md`, `astra/`, `opus/` (record-level audit verdicts)
- `scripts/__pycache__/` (compiled files committed by mistake)

Model outputs, titles and abstracts, and the reconstructed benchmark datasets were never committed; they live in `simulation/results/`, which is outside version control.

Consequences: the tests that read these files (`experiments/tests/test_humanvotes.py`, `experiments/tests/test_opcrit.py`, `simulation/tests/test_posthoc_astra_checks.py`) do not run in this copy. The removed files are available to editors and peer reviewers on request.

## Commit identifiers

Removing files rewrote every commit identifier. `docs/commit_map.tsv` maps each identifier of the private repository (as cited in the documents here and in the manuscript) to its identifier in this repository. For example, the commit that fixed protocol v2.0 and the external-validation plan before any model was run on the 61 reviews is `2cbd2a1` in the private repository and `71c48fd` here (8 October 2026, 10:16 +0900). The contents of `PROTOCOL.md`, `DECISIONS.md` and `docs/experiment_plan_external61.md` at that commit are byte-identical in both repositories. One commit, which only added a compiled bytecode file, became empty and was dropped (mapped to all zeros).

A commit is not a third-party timestamp: the dates in the history are recorded by the authors. See the limitations of the manuscript.

## Licences

Code: MIT (`LICENSE`). Documents: CC BY 4.0 (`LICENSE-docs.md`). Third-party material: `NOTICE.md`.

The project notes and plans are mostly written in Japanese.

# Plan: AI readiness of IATI documents

**This is the first plan, of 7 December 2026, kept as a record.** Part B changed during the work: `METHODS.md` describes what was done. The entry on the AI-assisted review below was replaced on 16 December 2026.

Specification: Section 3 and Tables 2 to 4 of the working paper on AI readiness of IATI documents (not part of this repository).

## Data (checked 7 December 2026)

- Bulk copy: `index_created` 2026-10-30 19:57 UTC. Outputs go to `outputs/bulk_2026-10-30/`.
- Traceability outputs for the same copy: `run_manifest.json` names the same copy (same path and `index_created`). `activities_clean.parquet` has 894,287 kept activities with `publisher_group` (15 groups).
- Raw count of `document-link` elements in the bulk copy (all copies, before keeping one copy per activity):

| | Files | Links | Unique URLs | Publishers with links |
|---|---|---|---|---|
| Activity files | 11,466 | 1,601,120 | 458,168 | 869 |
| Organization files | 1,722 | 25,268 | 13,247 | 454 |

  86% of links are `https`, 15% `http`, about 4,900 have no scheme and 44 are empty. UNICEF (545,000 links), the Gates Foundation (221,000) and BMZ (118,000) publish the most. Activity URLs are spread over 1,992 hosts.

- Unique `http(s)` activity URLs by publisher group: Multilateral 311,000; Government 115,000; International NGO 15,300; Other public sector 7,600; Academic 2,300; National NGO 2,300; Public private partnership 1,600 (one publisher holds 99%); Foundation 870; Private sector 660; Regional NGO 120; Other 22; the four smallest groups 2 to 45 each.

## Part A: metadata analysis (no web access)

`part_a_metadata/a1_extract.py` reads every `document-link` from the bulk copy (activity and organization files), keeps the links of the kept activity copies (joined to `activities_clean` by publisher folder, file and position), adds 2025 spending from `transactions_clean` and `licence_id` from `datasets-minimal.json`, and computes the measures for Levels 0, 3 (metadata), 4 (metadata) and governance (metadata), overall and by publisher group, each as numerator, denominator and share.

Outputs in `outputs/bulk_2026-10-30/part_a/`: `links.parquet` (one row per link), `org_links.parquet` (organization-file links), `urls.parquet` (one row per unique URL, with the number of activities and publishers using it), `activities.parquet` (one row per kept activity), `indicators_a.csv`, `run_manifest_a.json`. A few tests on a small hand-made XML file. Also downloads the DocumentCategory and FileFormat codelists once into `reference/` (iatistandard.org, not a publisher site).

## Part B: retrieval and AI-assisted review (separate)

Reads `urls.parquet` only. Outputs in `outputs/bulk_2026-10-30/part_b/`; downloaded files and extracted text in `cache/` (not committed).

- `b1_sample_retrieve.py`: stratified sample of unique `http(s)` URLs, fixed seed. Proposed: 400 per stratum (all if fewer), at most 40 URLs per publisher, 9 strata (see `METHODS.md`), so about 3,000 URLs. One request at a time, at most one every 2 seconds per host, `robots.txt` respected, 30 s timeout, 50 MB cap, resumable cache. Estimated run time 1 to 2 hours. Tested on a local test server only. Phase 4 retrieves 50 URLs first.
- `b2_read.py`: text extraction (PDF, Word, HTML, others), Levels 2, 3 (content), 4 (content) and governance text checks.
- `b3_ai_review.py`: prepares the texts and collects the answers of the AI-assisted review. The review itself is done in Claude Code on the author's existing plan, not through a paid API, with the instructions in `prompts/review_v1.md`. 15 documents per stratum (all if fewer), 87 in all; this may be raised after a trial on 5 documents. 10 answers are checked by a person and 10 documents are reviewed twice. (The first plan was about 400 documents through a paid API.)

## Results page

`report/results.qmd` (R), with a Part A section and a Part B section that each render if only their own outputs exist.

## Decisions (7 December 2026)

Questions 1 to 6 are settled; the decisions are recorded in `METHODS.md`.

## Still open

- Contact address and notice to IATI: settled 8 December 2026 (see `METHODS.md`). Repository: `iatireport/iati-ai-readiness`.

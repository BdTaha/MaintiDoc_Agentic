# MaintiDoc · Chapter 02 — Check text, tables, OCR and photo retrieval

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use the working SAN index from Chapter 01. Retrieval can be tested independently while a model issue is pending. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only.

## Goal

Verify the manual search with a small repeatable set of questions. Fix demonstrated retrieval failures without replacing the established pipeline.

## Work

Read `extraction.py`, `indexing.py`, `storage.py`, `retrieval.py`, `app.py` and `schema.sql`. Review existing records with `.\.venv\Scripts\python.exe manage.py list`. The earlier SAN index held 26 text elements and eight images. Use the current file hash and pipeline version to interpret any differences.

1. Select real examples from the original pages. Cover a paragraph, a table row with its column heading, an exact alarm or part code, an illustration with a known page, an OCR-only label and one unanswerable request. Record the expected page or absence before searching. Use a small synthetic test PDF for missing formats in an isolated test database. Exercise a second PDF to check document isolation.
2. Use **Indexer et rechercher** to compare expected pages with ranked candidates and final evidence. Check BGE-M3 dense retrieval, French lexical search, CLIP photo or English description, reciprocal rank fusion and the multilingual reranker. Inspect extraction and the branch rankings before changing weights or cutoffs.
3. Test a known manual image as a query and then a cropped or photographed version. Confirm that an uploaded photo takes precedence over a typed visual description. Describe the result as image similarity. Check that the assistant does not infer a confirmed equipment fault from similarity alone.
4. Run the verified answer path on a text case and a visual case when available. Trace each citation to the selected document version. Change the question, document and photo to check that stale results disappear.
5. In the isolated database, repeat ingestion of the same file, then replace it with a revised test PDF using the same test ID. Verify text and images change together and failed replacement preserves the last complete version.

## Acceptance

- [ ] Return a compact table of question, modality, expected page, actual rank, selected evidence and outcome. Include failures and the exact number of answerable cases with the right page in the top five.
- [ ] Verify no cross-document or stale-version results. Show the before/after record counts for the repeat ingestion.
- [ ] Hand off one approved sample image and a reproducible text query by local path and page. Use only shareable demo material for later cloud or chat tests.

## Handoff

Stop after Chapter 02. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

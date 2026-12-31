# MaintiDoc · Chapter 01 — Get a verified answer in Streamlit

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Start here. The archived Windows environment was repaired once. Check it again before reinstalling anything. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only.

## Goal

Make the existing local assistant reliably return a cited, independently checked answer. The last live run retrieved passages and reached drafting, then exhausted the 60-second graph budget on a second attempt. A previous cold start hit the 45-second model timeout. Treat these as observations to reproduce.

## Run and diagnose

Read `README.md`, `run_app.ps1`, `run_ollama.ps1`, `app.py`, `agent_graph.py`, `answers.py` and `indexing.py`. Use the project's Python 3.11 environment. If its interpreter path is stale, restore the launcher and verify imports against the lockfile.

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
docker compose up -d --no-recreate --wait db
.\.venv\Scripts\python.exe manage.py list
```

1. Check the local Ollama endpoint on port 11435 and its cached `qwen3.5:4b-q4_K_M` model. Start `.\run_ollama.ps1` if needed. Use `MAINTIDOC_MODEL_PROVIDER=ollama` for this run. Keep the existing PostgreSQL volume and inspect `SAN-MANUAL-001`. Ingest the supplied SAN PDF only if missing and the ID is free.
2. Start `.\run_app.ps1` in a separate terminal if needed. On port 8502 use **Indexer et rechercher** to find a short factual statement in the manual. Check the original page yourself. Record a question, the expected fact and the supporting page before testing generation.
3. Click **Lancer l’assistant**. Time preparation, planning, retrieval, drafting and verification separately. Inspect the reason for a second search. Distinguish missing evidence, schema errors, unsupported claims and model latency. Reproduce the earlier timeout with “Quelle est la tension d’alimentation du SAN ?” only if the manual answers it.
4. Fix the measured bottleneck. Consider warming the local model before the timed graph, reducing duplicate context or tightening the structured prompt where justified. Keep the cooperative 60-second deadline, 45-second maximum per request, two retrievals, four tool calls, six model calls and recursion limit 20. Count cold-start time separately in the user-visible total.
5. Keep full citation resolution and the separate claim check. On failure, show an actionable French message and clear any stale answer.

## Acceptance

- [ ] Record one cold launch and two consecutive warm runs on the same answerable question. Both warm runs finish with `verified` and matching page, element ID, document ID and full content hash. Check the actual claim against the page.
- [ ] An ambiguous or out-of-scope question produces a clarification or an evidence limitation. A simulated timeout exposes no draft.
- [ ] Give the next agent the exact successful question, expected fact, source page, elapsed times and counters.

## Handoff

Stop after Chapter 01. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

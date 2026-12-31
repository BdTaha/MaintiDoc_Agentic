# MaintiDoc · Chapter 11 — Evaluate the completed assistant and rehearse the demo

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Collect the handoffs from Chapters 01–10 where available. Recheck the current project and record any deferred integrations explicitly. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only. Use only authorized accounts, destinations and demo data. If external access or permission is missing, finish the local checks and record exactly what remains.

## Goal

Prepare a reproducible demonstration of the implemented architecture. Fix remaining integration regressions, then give the owner a short runbook and an evidence-based readiness summary.

## Work

Read `README.md`, `MESSAGING.md`, the project launchers, `compose.yaml` and prior handoffs. Keep the architecture centered on Streamlit and Starlette. Use the existing database, authorized demo identities and approved test channels.

1. Verify a fresh start from the actual project folder on Windows. Document Python environment checks, database startup, index inspection, selected model, Streamlit on 8502, optional messaging on 8503 and local Ollama on 11435. Check persistence after a controlled restart and confirm the existing index is reused. Preserve the data volume.
2. Repeat the Chapter 02 cases against the final configuration. Include text, table/code, OCR, known photo, ambiguous request, absent fact, model outage and access denial. Give counts and denominators for correct-page retrieval in the top five, verified answers on answerable questions, citation matches and safe outcomes on unsupported questions. Report cold and warm timings separately.
3. Demonstrate each configured provider and channel sequentially. Confirm the same manual version, visible source references and clarification behavior. Verify the actual LangSmith project when enabled. Use a matrix with separate columns for implemented, locally exercised and confirmed live. Flag deferred items and their precise blockers.
4. Rehearse the technician’s read-only consultation, an edited draft, refusal and explicit human approval of a fictional test ticket in isolation. Check the reader denial and duplicate prevention. Keep ticket review in Streamlit.
5. Update the existing guides with the tested commands, a short French demo script, known working questions with source pages, expected outcomes, troubleshooting and safe shutdown. Correct stale machine-specific paths and any provider-specific statements that disagree with the final implementation. Keep demo media free of credentials and personal data.

## Acceptance

- [ ] A second person can follow the runbook to show a verified answer with sources, a photo search, an evidence limitation, and the human review pause.
- [ ] Report per-channel and per-provider readiness, observed measurements, active service URLs, unresolved blockers and the smallest next action for each. Credit live tests only where the real service responded.
- [ ] Give the owner a final go or hold decision for each demo segment. Preserve any working configuration and leave the project in a documented state.

## Handoff

Stop after Chapter 11. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

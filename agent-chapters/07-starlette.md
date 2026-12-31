# MaintiDoc · Chapter 07 — Test the shared Starlette messaging service

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use Chapter 01’s working question, an indexed demo manual and the access checks from Chapter 06. Live channel accounts are optional for this chapter. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only. Use only authorized accounts, destinations and demo data. If external access or permission is missing, finish the local checks and record exactly what remains.

## Goal

Verify the existing webhook service and worker locally before enrolling any platform. Keep one Uvicorn worker and one shared documentary graph.

## Work

Read `MESSAGING.md`, `messaging.py`, `run_messaging.ps1`, `agent_graph.py` and `.env.example`. Use a temporary inbox and stub provider delivery for local scenarios. Keep the real inbox and any pending events intact.

1. Check database access and the configured document using `.\.venv\Scripts\python.exe manage.py list`. Use `MAINTIDOC_CHAT_DOCUMENT_ID=SAN-MANUAL-001` when that is the approved demo index. Verify that messaging reads the current version without triggering ingestion.
2. Exercise Starlette’s lifespan and routes with isolated platform settings. Use `.\.venv\Scripts\python.exe messaging.py check-config` to check a configured environment. With actual settings, launch `.\run_messaging.ps1` and query `Invoke-RestMethod http://127.0.0.1:8503/health`. Check the worker, index and model independently of the HTTP health response.
3. Use local simulated events for each channel. Check invalid or disabled requests, allowlists, text, an optional photo, duplicate event IDs, a full queue, stale work, restart recovery and ambiguous delivery. Keep one inference job at a time. Verify that automatic resends cannot duplicate replies.
4. Confirm that a follow-up supplies the pending clarification for the same platform, conversation and user. Exercise `/help`, `/reset` and 30-minute expiry. Check media size and type restrictions, provider-host constraints, citation formatting, message length handling and payload cleanup.
5. Run one real local inference through `ask` with outbound delivery intercepted. Compare the answer, sources and failure behavior to Streamlit. Verify a chat request cannot approve or create tickets.
6. Prepare the HTTPS routing instructions for the selected host. Route only the required webhook paths to port 8503. Use a live public route only when authorized. Record how to disable the route while preserving the inbox.

## Acceptance

- [ ] Report the outcome for each simulated channel, one real inference and the duplicate-delivery scenario. Distinguish local service health from provider reachability.
- [ ] Document the listener command, allowed routes, enabled channel names, inbox behavior and outstanding live prerequisites. Omit all secrets.

## Handoff

Stop after Chapter 07. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

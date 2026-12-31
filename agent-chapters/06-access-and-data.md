# MaintiDoc · Chapter 06 — Check access and data handling before connecting chat

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use the local documentary and MCP flows from Chapters 01–03. Offline fixtures are enough to begin. Keep this review limited to the MaintiDoc demo. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only.

## Goal

Check that users can access only the intended manual, equipment and actions through each interface. Close demonstrated gaps before exposing a webhook.

## Work

Inspect `app.py`, `messaging.py`, `mcp_server.py`, `maintenance.py`, `storage.py`, `agent_graph.py`, `answers.py` and `.gitignore`.

1. Map Streamlit, the messaging worker and MCP calls to their data sources and permissions. Check the current demo profiles and record who can upload, read the indexed manual, consult equipment, edit drafts and approve. Keep Streamlit, PostgreSQL and Ollama on localhost. If a business permission decision is missing, record it for the owner.
2. Verify that an empty allowlist denies access and that authorization runs before model calls, media fetches or queued work. Check user separation across conversations, platforms and Streamlit sessions. Recheck pending clarifications when access or the selected document changes.
3. Use two disposable documents and distinct synthetic identities. Ensure chat stays bound to `MAINTIDOC_CHAT_DOCUMENT_ID` and its current hash. A request to switch manuals or read another user’s ticket must never change that scope. Test that instructions embedded in a demo PDF are treated as evidence and cannot invoke maintenance tools.
4. Inspect errors, logs, traces, screenshots, SQLite retention and source-control exclusions using dummy markers. Check that private keys, chat tokens, queued media, raw approval values and other people’s messages stay out of reports and traces. Review denial and approval audit entries for useful, minimal identifiers.
5. Patch concrete gaps and repeat each failed case. Document demo-only assumptions and any exposure that must be resolved before routing public traffic.

## Acceptance

- [ ] Return one row per role, channel and tested action with expected versus actual access. Identify which checks were exercised at the server boundary.
- [ ] Show that denied requests produce zero model calls and zero ticket changes. Verify that two users cannot share pending clarification state.
- [ ] Give a specific readiness decision for demo webhook tests and list any prerequisites that still block public exposure.

## Handoff

Stop after Chapter 06. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

# MaintiDoc · Chapter 03 — Verify MCP and human ticket approval

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use an isolated PostgreSQL test database and the supplied fictional equipment. This chapter is independent of cloud accounts. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only.

## Goal

Prove that a technician can consult records and review a ticket, and that authorization, revision binding and duplicate prevention hold through the real MCP path.

## Work

Read `mcp_client.py`, `mcp_server.py`, `maintenance.py`, `maintenance_graph.py`, `schema.sql` and the maintenance panel in `app.py`. Confirm the test database identity before running `.\.venv\Scripts\python.exe manage.py init` there. Use local test credentials privately. Use a human reviewer for the approval click.

1. Start Streamlit with the isolated configuration. Discover the three tools over the pinned MCP stdio connection. Exercise `get_equipment_history` and `get_open_tickets` through **Consulter historique et tickets ouverts**. Confirm the reader can access SAN-LAB-2000 and gets denied on SAN-LAB-3000 and creation. Check enforcement through the server as well as the UI.
2. As technician, prepare a draft with a documentary question and the current verified answer if available. Check equipment, document reference, answer provenance and history. Keep fictional maintenance context distinct from manual citations.
3. At **Point d’interruption LangGraph**, verify that the workflow waits. Refuse the first draft. For another, edit and save a new revision, confirm the checkbox resets and verify that unsaved edits disable creation. Exercise expired, wrong-owner and obsolete approval records with isolated fixtures.
4. Have the reviewer inspect the final fictional title and description, tick the checkbox and explicitly approve creation. Verify exactly one row and its audit event. Reproduce a lost response and a concurrent duplicate in isolated tests. An explicit retry with the same idempotency key must resolve to the same ticket ID.
5. Keep approval issuance inside trusted Streamlit review. Keep all three MCP tool names and the 15-second client limit. Verify normal runs stay within three tool calls and explicit retries are counted. Never automate approval of a real draft.

## Acceptance

- [ ] Provide the role/action matrix with observed results, including denial of unauthenticated access.
- [ ] Show ticket-count changes of zero for refusal and stale approvals, and one for approved creation including retries. Verify no raw credentials or approval tokens in audit rows.
- [ ] Record the exact review steps and any pending human action. Tool discovery alone covers only the connection check.

## Handoff

Stop after Chapter 03. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

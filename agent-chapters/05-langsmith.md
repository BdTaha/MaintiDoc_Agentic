# MaintiDoc · Chapter 05 — Confirm LangSmith traces and data masking

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use the documentary assistant from Chapter 01 with either working model provider. Grok is optional. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only. Use only authorized accounts, destinations and demo data. If external access or permission is missing, finish the local checks and record exactly what remains.

## Goal

Make an actual documentary run easy to find in LangSmith and verify the privacy settings. Earlier tests inspected locally captured SDK payloads. Confirm both the local and hosted behavior where authorized.

## Work

Read `agent_graph.py`, `answers.py`, `maintenance_graph.py`, `.env.example` and the LangSmith section of `README.md`. Use the project’s scoped tracing context and pinned SDK.

1. Start with tracing off. Use synthetic text, a harmless test image and placeholder identifiers. Inspect intercepted trace payloads for inputs, outputs, metadata, attachments, errors and exception strings. Check that private markers, document text, images, credentials and approval tokens cannot leak. Fix any observed exposure before live testing.
2. With an authorized private `LANGSMITH_API_KEY`, set `MAINTIDOC_LANGSMITH_TRACING=true` and `LANGSMITH_PROJECT=MaintiDoc-Agentic` in the test environment. Keep global tracing switches off. Restart Streamlit and run one approved demonstration question plus a clarification.
3. In LangSmith find **MaintiDoc documentary assistant** in the configured project. Compare node names, tool calls, retries and elapsed time with **Exécution de l’assistant**. Distinguish graph nodes from individual model calls. If essential timing is missing, add narrowly scoped, redacted instrumentation.
4. Exercise a synthetic model failure locally and a simulated tracing outage. Verify that tracing failures do not turn a valid assistant result into a failure. Confirm that an isolated maintenance review and an opt-out documentary run emit no traces.
5. Document how to find the trace, disable tracing and troubleshoot a missing project. Restore the owner’s settings.

## Acceptance

- [ ] Report which checks used intercepted payloads and which traces were actually visible in the hosted project. Supply a private run reference when available.
- [ ] Show the graph outcome with tracing on, off and unavailable. Verify the maintenance boundary and the absence of private markers.
- [ ] If the key or workspace access is missing, give the exact remaining live check and mark it pending.

## Handoff

Stop after Chapter 05. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

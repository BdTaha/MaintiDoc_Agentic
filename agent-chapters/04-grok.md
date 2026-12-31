# MaintiDoc · Chapter 04 — Validate the live Grok provider

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use Chapter 01’s known-answer case and shareable evidence from Chapter 02. This optional cloud chapter can be deferred independently. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only. Use only authorized accounts, destinations and demo data. If external access or permission is missing, finish the local checks and record exactly what remains.

## Goal

Verify xAI Grok across planning, cited drafting and claim verification. The existing integration has passed simulated API tests. Establish what works with the real service.

## Work

Read `answers.py`, `agent_graph.py`, `app.py`, `.env.example` and the Grok section of `README.md`. Confirm the current model and schema support against the provider’s documentation before changing the adapter.

1. Check for `XAI_API_KEY` by presence only. Set `MAINTIDOC_MODEL_PROVIDER=xai` and `XAI_MODEL=grok-4.7` for a temporary test process. Use an authorized test key and explicitly approved demo excerpts and images only. The provider receives the question and selected evidence, and calls may incur charges. Keep tracing disabled for this baseline.
2. Restart the test Streamlit process and check the provider label before sending any request. Keep the existing xAI Responses API and `store=false`. Confirm schema requests in all three stages and ensure only completed output text enters Pydantic validation.
3. Run the known text question, then one visual case. Inspect displayed citations against actual pages. Confirm the image payload uses selected manual evidence and that no uploaded PDF or unrelated files are sent wholesale. Compare the outcomes with the local baseline.
4. Simulate missing credentials, rejected credentials, throttling, timeout, invalid JSON and incomplete generation offline. Confirm the UI provides actionable errors, keeps secrets private and withholds unverified claims. Check that toggling providers clears stale answers and that Ollama still runs.
5. Restore the original provider settings after testing unless the owner requests Grok as default.

## Acceptance

- [ ] Show a verified live text result, the visual outcome, model ID, timing, citation match and call counts. Include only sanitized evidence.
- [ ] Demonstrate that a missing key fails before an outbound call. State any limitations of the local fallback.
- [ ] If live access is blocked, finish offline checks and list the exact configuration or authorization needed for a live rerun.

## Handoff

Stop after Chapter 04. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

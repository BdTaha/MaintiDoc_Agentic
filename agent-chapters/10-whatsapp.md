# MaintiDoc · Chapter 10 — Connect WhatsApp Business Cloud API

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use the Chapter 07 Starlette listener on 127.0.0.1:8503 and an authorized Meta test business number. The other channel chapters can run separately. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only. Use only authorized accounts, destinations and demo data. If external access or permission is missing, finish the local checks and record exactly what remains.

## Goal

Finish webhook verification, receive a user-initiated message and deliver one grounded answer to the same allowed sender.

## Work

Read `MESSAGING.md` and `whatsapp`, `graph_url`, `photo_bytes`, `process` and `send` in `messaging.py`. Use the existing Cloud API adapter.

1. Include `whatsapp` in `MAINTIDOC_CHAT_PLATFORMS` while preserving prior settings. Check the variables with prefix `MAINTIDOC_WHATSAPP_` and suffixes `PHONE_NUMBER_ID`, `ACCESS_TOKEN`, `APP_SECRET`, `VERIFY_TOKEN`, `GRAPH_VERSION` and `ALLOWED_USERS`. Confirm the Graph version supported by the test app. Use approved sender numbers in digits-only international format.
2. Run `.\.venv\Scripts\python.exe messaging.py check-config`. Start the single listener with `.\run_messaging.ps1` if needed. With isolated fixtures, test the GET challenge, correct and incorrect POST signatures, wrong phone ID, unlisted sender, status updates, duplicate messages and invalid media. Check that rejected events cannot start inference.
3. For an authorized app, configure `https://YOUR-HOST/webhooks/whatsapp` as the callback with the matching private verification token. Check the verification handshake, subscribe to messages and confirm the intended test recipient is allowed by the provider.
4. Have the approved tester initiate a conversation with the business number. Verify one text question and one shareable image with caption. Check the retrieved page, reply delivery, clarification and reset. Keep replies inside the user-initiated conversation. Use intercepted delivery to test a delivery timeout without duplicate messages.
5. Document how to disable the channel, restore the prior callback and identify credential expiry. Omit phone numbers, identifiers, access tokens, challenge strings and signed payloads from the handoff.

## Acceptance

- [ ] Return the callback and subscription status, sanitized delivery evidence and one checked citation from a live reply.
- [ ] Show that status events, duplicates and unauthorized requests trigger no extra answers. Record the photo, follow-up and simulated timeout outcomes separately. State any pending account, permission or routing step.

## Handoff

Stop after Chapter 10. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

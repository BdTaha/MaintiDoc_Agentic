# MaintiDoc · Chapter 09 — Connect the private Telegram bot

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use the Chapter 07 Starlette listener on 127.0.0.1:8503 and a dedicated authorized Telegram test bot. Discord can be completed separately. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only. Use only authorized accounts, destinations and demo data. If external access or permission is missing, finish the local checks and record exactly what remains.

## Goal

Verify private text and photo conversations through Telegram while protecting bot credentials and preserving pending updates.

## Work

Read `MESSAGING.md` and the Telegram handler, media download, queue and send functions in `messaging.py`.

1. Include `telegram` in `MAINTIDOC_CHAT_PLATFORMS` alongside previously enabled channels. Check `MAINTIDOC_TELEGRAM_BOT_TOKEN`, `MAINTIDOC_TELEGRAM_WEBHOOK_SECRET`, and numeric `MAINTIDOC_TELEGRAM_ALLOWED_USERS`. Use a private URL-safe random secret and an approved indexed demo document.
2. Run `.\.venv\Scripts\python.exe messaging.py check-config`. Start or refresh the single listener with `.\run_messaging.ps1`. Exercise local private, group, duplicate, unlisted-user and invalid-secret fixtures with outbound delivery intercepted. Confirm bot-token URLs stay out of logs.
3. Check whether the test bot has an existing webhook or poller before changing it. For an authorized bot and HTTPS origin, use `.\.venv\Scripts\python.exe messaging.py configure-telegram --public-url https://YOUR-HOST`. Confirm the callback ends in `/webhooks/telegram` and that prior updates are preserved.
4. Have the allowed tester use a private conversation. Send a known manual question and a photo with a caption. Test a follow-up to a clarification, `/reset`, and `/help`. Verify each reply’s sources and test long-answer splitting with local fixtures. Confirm group messages and unlisted users cannot invoke the assistant.
5. Record how to restore the prior webhook or disable the test bot safely. Leave unrelated channels available.

## Acceptance

- [ ] Confirm the registered callback and one cited live answer in the authorized private chat. Record delivery latency, photo outcome and clarification behavior.
- [ ] Demonstrate duplicate handling and rejection of a request without the expected secret header. Distinguish live evidence from offline checks and state any pending provider action.

## Handoff

Stop after Chapter 09. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

# MaintiDoc · Chapter 08 — Connect Discord and verify a private reply

You are the implementation agent for this chapter. Work in `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. If the project has moved, locate the copy containing `agent_graph.py`, `maintenance_graph.py`, `messaging.py` and `MESSAGING.md`. Run commands from that directory. Keep **Streamlit** for the UI and **Starlette** for webhooks. Preserve the French interface, existing data and the user's edits.

Use the Chapter 07 Starlette listener on 127.0.0.1:8503 and an authorized Discord test application. The other chat channels are independent. Check the current files and any available handoff first. Reuse working code, fix gaps within this chapter and run the checks yourself. Keep credentials in private local settings. Report missing variable names only. Use only authorized accounts, destinations and demo data. If external access or permission is missing, finish the local checks and record exactly what remains.

## Goal

Finish the Discord adapter from local verification through one live, cited response in an approved test server.

## Work

Read the Discord section of `MESSAGING.md` and `discord`, `configure`, `process` and `send` in `messaging.py`. Keep the existing slash command and ephemeral response design.

1. Add `discord` to `MAINTIDOC_CHAT_PLATFORMS`, preserving other enabled channels. Check `MAINTIDOC_DISCORD_APPLICATION_ID`, `MAINTIDOC_DISCORD_PUBLIC_KEY`, `MAINTIDOC_DISCORD_ALLOWED_USERS` and the registration-only `MAINTIDOC_DISCORD_BOT_TOKEN`. Set the approved demo document ID and verify its index.
2. Run `.\.venv\Scripts\python.exe messaging.py check-config` and launch `.\run_messaging.ps1` if needed. Locally verify the signed ping, request timestamp checks, denial of an unlisted user, deferral, duplicate suppression and private response editing using fixtures and intercepted delivery.
3. For an authorized test app, configure its interactions endpoint at `https://YOUR-HOST/webhooks/discord`. Register only the MaintiDoc command with `.\.venv\Scripts\python.exe messaging.py configure-discord --public-url https://YOUR-HOST`. Replace the host with the approved public origin. Verify the app is installed with command access in the intended server.
4. Have an allowed tester run `/maintidoc` with the known question in the `question` option. Repeat with a shareable `photo`. Test a clarification and `/reset`. Confirm that the initial deferred response becomes a single private reply, sources are present or the documented length notice appears, and text cannot trigger mentions.
5. Document how to remove this channel from service and restore any pre-existing test endpoint. Keep unrelated commands and channels intact.

## Acceptance

- [ ] Demonstrate a valid signed interaction, denial before inference and one private answer with a checked citation. Show delivery count and latency for a test question.
- [ ] Record the photo and follow-up results. Identify whether each result came from Discord or a local fixture. If blocked, give the outstanding portal step and exact retest.

## Handoff

Stop after Chapter 08. Reply with **passed**, **partial** or **blocked**, followed by files changed, reproducible commands, observed results, unresolved items and what the next agent can reuse. Label simulated checks explicitly. Omit sensitive values from commands and evidence.

# MaintiDoc · Remaining work

Send **one numbered Markdown file at a time** to an AI coding agent that has access to the project. Start with [Chapter 01](01-local-assistant.md). Attach the previous agent’s short handoff when relevant. Each brief is a complete prompt. This index is for the owner.

The active copy is `E:\Desktop Archive\Studies\IA Générative\Project\MaintiDoc_Agentic`. The chosen interfaces are **Streamlit** for local use and **Starlette** for messaging. The starting point is an existing prototype with an indexed SAN manual, a documentary LangGraph, a separate maintenance review graph, MCP tools and three messaging adapters. Local generation previously timed out. Grok and LangSmith were tested with simulations. Live channel delivery still needs evidence.

## Sending order

| Chapter | Send this file | Evidence to request |
|---|---|---|
| 01 | [Get a verified answer in Streamlit](01-local-assistant.md) | Two consecutive verified local answers |
| 02 | [Check text, tables, OCR and photo retrieval](02-multimodal-retrieval.md) | Ranked evidence checked against original pages |
| 03 | [Verify MCP and human ticket approval](03-mcp-tickets.md) | Human review and exactly one approved test ticket |
| 04 | [Validate the live Grok provider](04-grok.md) | Live cloud answer and checked citation |
| 05 | [Confirm LangSmith traces and data masking](05-langsmith.md) | A masked run visible in LangSmith |
| 06 | [Check access and data handling before connecting chat](06-access-and-data.md) | Access matrix and decision on public webhook testing |
| 07 | [Test the shared Starlette messaging service](07-starlette.md) | Local channel tests and real inference with delivery intercepted |
| 08 | [Connect Discord and verify a private reply](08-discord.md) | Private slash-command reply |
| 09 | [Connect the private Telegram bot](09-telegram.md) | Private bot reply |
| 10 | [Connect WhatsApp Business Cloud API](10-whatsapp.md) | Verified callback and user-initiated reply |
| 11 | [Evaluate the completed assistant and rehearse the demo](11-final-demo.md) | Measured results and a repeatable demo |

## How to handle a blocked chapter

- Run 01–03 first. Retrieval and ticket checks can continue while a local model issue is pending.
- Chapters 04 and 05 are independent cloud checks. Defer either while credentials are unavailable. Set keys privately in the active project’s `.env`. Share variable names and status only.
- Finish the access review in 06 and shared listener checks in 07 before public channel tests. Chapters 08–10 can then run in any order. Use the same listener and preserve previously configured channels.
- Send 11 last with the available handoffs. A pending provider stays pending until confirmed live.

## Reusable handoff

```text
Chapter and status
Files changed
Commands and settings used, with secrets removed
Observed local results
Observed live results
Pending items and exact retest
Reusable question, page reference or fixture path
```

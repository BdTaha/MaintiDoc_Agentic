# MaintiDoc — a health information assistant

You ask a health question by text, voice message or avatar call. MaintiDoc answers in French, English or standard Arabic from its own data: World Health Organization (WHO) pages on 60 topics. It shows the page it used.

**Study project. No doctor has checked the dataset or the answers. Do not use it for real medical decisions.**

## Start

Needs Windows, Python 3.11, Docker Desktop and Ollama. The first time only:

```powershell
.\setup.ps1
```

```powershell
docker compose up -d --wait
```

```powershell
.\.venv\Scripts\python.exe health.py index
```

The local models are `qwen3.5:4b-q4_K_M` (`ollama pull`) and our own `maintidoc-health` (see [training/README.md](training/README.md)).

Every time: start Docker Desktop, then run this and leave it open:

```powershell
.\run_ollama.ps1
```

Then start **one** of these in a second window:

| Command | What you get |
|---|---|
| `.\run_calls.ps1` | Voice and face calls on `http://127.0.0.1:8504` ([CALLS.md](CALLS.md)) |
| `.\run_telegram.ps1` | Telegram bot, with avatar calls inside Telegram ([MESSAGING.md](MESSAGING.md)) |
| `.\run_whatsapp.ps1` | WhatsApp bot ([MESSAGING.md](MESSAGING.md#whatsapp)) |
| `.\run_app.ps1` | Text chat on `http://127.0.0.1:8502`, which also shows the agents |

## How a question is answered

```
question → orchestrator → conversation_agent           small talk, or a subject outside health
                        → safety_agent                 emergencies and suicidal thoughts: fixed sentences, no model
                        → research_agent → health_agent
                            search through MCP   write, then check
```

1. The **orchestrator** picks the kind of request and rewrites follow-ups ("And how is it treated?") as full questions.
2. The **research agent** finds the three best passages in the caller's language, by meaning (BGE-M3) and by words (PostgreSQL), through the MCP server `mcp_knowledge.py`.
3. The **health agent** has two writers. In calls the larger model writes first because it runs on the graphics card. In Telegram and other messages our fine-tuned model writes first. The other one is the backup.
4. A **checker** compares the answer with the pages: language, numbers, units, false emergencies and unsupported statements. A rejected answer is rewritten. If nothing passes, the assistant says so and gives only the page.
5. Questions about strokes, heart attacks, sepsis, poisoning, snakes, meningitis, bites and rabies always get a fixed safety sentence.

## Our dataset

| Step | Result |
|---|---|
| WHO pages collected | 60 topics in three languages, 2,754 passages |
| Questions and answers written by the local model | 1,432 |
| Rejected by the automatic check | 230 |
| Then read one by one (by Claude, not a doctor) | 166 removed, 28 corrected, 1,036 kept |
| Used for training | 884, plus 48 written for emergencies, greetings and off-topic questions |
| Kept aside for testing | 152 |

Files: `dataset/` (scripts) and `data/health/`. Source: WHO fact sheets, CC BY-NC-SA 3.0 IGO: **non-commercial use, with credit, same licence**. This work is not endorsed by WHO.

## Measured results (24 December 2026)

| Check | Result |
|---|---|
| Right topic among the three passages, unseen questions | 146/152 |
| Exact passage among the three | 138/152 |
| Checker, on known good and bad answers | 27/27 |
| Kind of request chosen correctly | 28/29 |
| Questions our pages do not cover, refused | 8/8 |
| Covered questions answered | 11/11 |
| Time per answer | calls about 7 to 27 s, messages about 19 to 31 s |

These sets are small and several were used while tuning, so expect lower results on new questions. The checker is a small model and can still accept a weak answer: open the page.

## LangSmith

Set `MAINTIDOC_LANGSMITH_TRACING=true`, `MAINTIDOC_LANGSMITH_CONTENT=full` and `LANGSMITH_API_KEY` in `.env`. Each turn is one trace named `MaintiDoc agents`, with every agent, search and model call inside. `full` sends questions and answers to LangSmith. **Health questions are sensitive: use invented ones, or remove `full`** to send only names and timings. For another region set `LANGSMITH_ENDPOINT`.

## Optional Grok API

`MAINTIDOC_MODEL_PROVIDER=xai` and `XAI_API_KEY` replace the larger local model. Questions and passages then go to xAI, and it may cost money. Only simulated in tests.

## Files

| File | Role |
|---|---|
| `agents.py` | Orchestrator, agents and fixed safety sentences |
| `conversation.py` | The two writers and the checker |
| `health.py` | Passage index and search |
| `mcp_knowledge.py`, `mcp_client.py` | Read-only MCP server (low-level `Server` of the official MCP SDK) and its client |
| `calls.py`, `speech.py`, `web/` | Calls, speech and avatar |
| `messaging.py`, `telegram_bot.py`, `whatsapp_bot.py`, `tunnel.py` | Chat apps |
| `answers.py`, `tracing.py`, `languages.py`, `storage.py` | Model call, LangSmith, languages, database |
| `archive/san-2026-12-24/` | The previous SAN maintenance version: manual, code and database copy |

Tests: `.\.venv\Scripts\python.exe -m unittest discover -s tests -t .` (PostgreSQL must be running).

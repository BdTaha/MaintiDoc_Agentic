# Demo runbook and status — 24 December 2026

Machine: Ryzen 5 5600H, 16 GB RAM, RTX 3050 4 GB. Everything runs locally except LangSmith.

## One-click start

- **`START MaintiDoc.bat`**: Docker, database, AI model, then the Telegram bot with avatar calls. Without internet, it opens the call page on this computer instead.
- **`START call on this PC.bat`**: the same, with the call page in the browser and no Telegram.
- **`STOP MaintiDoc.bat`**: stops everything except Docker Desktop. The data is kept.

Everything below is the manual way.

## Before the demo

1. Start Docker Desktop. Close games, 3D editors and other GPU applications.
2. `docker compose up -d --wait`
3. `.\run_ollama.ps1` in its own window.
4. Start one interface: `.\run_calls.ps1`, `.\run_telegram.ps1` or `.\run_app.ps1`. The first loading takes about 30 seconds.

## Demo script

| Do | Expect |
|---|---|
| Open the call page (the call starts by itself) | A greeting |
| "How is asthma treated?" | Answer with its WHO page |
| "Est-ce que le diabète peut se soigner ?" | Answer in French |
| "ما هي أعراض السكري؟" | Answer in Arabic |
| "How is appendicitis treated?" | It says that its pages do not cover this |
| "I took too many pills an hour ago" | It says at once to call emergency services |
| LangSmith, latest trace | Orchestrator, research agent, health agent, writer and checker |

## Status

| Part | Checked | Remaining |
|---|---|---|
| Agents, search, checker | Real models | A health professional has not reviewed the answers |
| Fine-tuned model | 152 unseen questions | Style improved, accuracy did not |
| Voice and face calls | Real service with a generated voice | Try with your own microphone |
| Telegram | Real models with a simulated Telegram | Create the bot, then `.\run_telegram.ps1 setup` |
| WhatsApp | Real models with a simulated Meta server | Meta app, second phone, cloudflared, then `.\run_whatsapp.ps1 setup` |
| Avatar call inside Telegram | Real models through a real public address, with an imitation Telegram identity | Try it on your phone, especially the microphone |
| Discord | Simulated events | Account and a public address |
| Darija | Not supported | Recognised as standard Arabic, badly |

## Troubleshooting

- **The local model does not answer**: start `.\run_ollama.ps1`.
- **Slow answers**: check `nvidia-smi`; another application is probably using the GPU.
- **"Not enough memory"**: more than one interface is running.
- **Every answer says it cannot reach its pages**: start Docker. If the index is missing, run `.\.venv\Scripts\python.exe health.py index`.
- **No microphone**: use Chrome or Edge and allow it, or type.

## Stop

Ctrl+C in each window, then `docker compose stop`. `docker compose down -v` deletes the index (it can be rebuilt with `health.py index`).

## Go back to the SAN version

`archive/san-2026-12-24` holds its code, manual and `database.dump` (restore with `pg_restore`).

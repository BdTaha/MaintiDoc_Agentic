# Discord, Telegram and WhatsApp

Chat messages go to the same health agents as calls, in French, English or Arabic, and answers show their WHO page. Our fine-tuned model writes first here, so an answer takes about 20 to 30 seconds. The last turns are remembered for 30 minutes; `/reset` starts over and `/help` shows help. Photos are declined and never downloaded.

**Telegram and WhatsApp have been tried with the real models against a simulated Telegram or Meta server, never the real services. Discord has only been tested with simulated events.**

## Local setup

Use PowerShell from this directory, with Docker Desktop and `run_ollama.ps1` running. One worker answers one message at a time. For Telegram, go straight to the Telegram section.

Copy the messaging settings from `.env.example` into your existing private `.env`, keeping its database password. Enable only the platforms you configure, for example:

```dotenv
MAINTIDOC_CHAT_PLATFORMS=discord,telegram,whatsapp
```

Populate each platform's allowed user IDs. Empty allowlists deny everyone. Discord replies are ephemeral (visible to the requester); Telegram accepts private chats only. WhatsApp accepts only the configured business phone number ID and allowed senders. Protect `.env` and `data/messaging.sqlite3` with your local account permissions.

All runtime dependencies already have exact pins in `requirements-lock.txt`. For an existing environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe messaging.py check-config
.\run_messaging.ps1
```

The listener binds to `127.0.0.1:8503`. Forward a public HTTPS endpoint through your chosen reverse proxy or HTTPS tunnel to this port. Keep the database and Streamlit local. This project does not provision hosting or a tunnel. Run a single messaging process, without multiple Uvicorn workers or reload. `GET /health` checks the listener only; it does not check models, provider credentials or database readiness.

## Discord

1. Create an application in the [Discord Developer Portal](https://discord.com/developers/applications). Put its application ID and public key in `MAINTIDOC_DISCORD_APPLICATION_ID` and `MAINTIDOC_DISCORD_PUBLIC_KEY`. Put the bot token in `MAINTIDOC_DISCORD_BOT_TOKEN` for command registration. Add your Discord user ID to `MAINTIDOC_DISCORD_ALLOWED_USERS` (enable Developer Mode in Discord to copy IDs).
2. Start the listener and HTTPS forwarding. Set the application's **Interactions Endpoint URL** to `https://YOUR-HOST/webhooks/discord`. Discord's signed verification request is handled automatically.
3. Register/update just the `maintidoc` command (this does not overwrite other commands):

```powershell
.\.venv\Scripts\python.exe messaging.py configure-discord --public-url https://YOUR-HOST
```

4. Install the app to your server using its installation link with the `applications.commands` scope. Allow the intended users to use the command in the chosen channel. Global command propagation can take time.
5. Use `/maintidoc question:Quels sont les signes du diabète ?`. Put `/reset` or `/help` in the question option when needed. The webhook immediately defers the response, then edits the ephemeral reply after inference. No Message Content intent or gateway bot process is needed. Ed25519 signatures and a five-minute timestamp window authenticate incoming requests; output disables mentions.

See Discord's [interaction protocol](https://docs.discord.com/developers/interactions/receiving-and-responding) and [application commands](https://docs.discord.com/developers/interactions/application-commands).

## Telegram

The simplest way needs no public address: this computer fetches its own messages from Telegram.

1. In Telegram, open **@BotFather**, send `/newbot` and follow the steps. Keep the token private.
2. Run `.\run_telegram.ps1 setup`. It asks for the token (hidden), then shows a six-digit code. Send that code to your new bot: this links the bot to your Telegram account and to no one else. The settings are saved in `.env`.
3. With Docker Desktop and `.\run_ollama.ps1` running, start the bot with `.\run_telegram.ps1`. It answers only while this window is open.

| You send | The bot answers |
|---|---|
| Text | The same agents as calls, in French, English or Arabic, with the WHO page used |
| Voice message (30 s at most) | What it understood and its answer in writing, then a voice message |
| Photo | A polite refusal: the assistant does not examine photos |
| `/reset`, `/help` | Clears the conversation, shows help |

- **Calls with the avatar:** Telegram bots cannot receive calls, so the **Appel** button (or `/call`) opens our call page inside Telegram. See below.
- **Health questions are private:** see the storage note below before sharing the bot.
- The last six turns are kept in memory for 30 minutes. Telegram itself stores the chat, bot chats are not end-to-end encrypted, and with full LangSmith tracing the questions and answers are also sent there (without the Telegram ID).
- To let someone else in, run the setup again with the same token and have them send the code. To shut the bot down for good, use `/revoke` or `/deletebot` in @BotFather.
- Run only one of `run_telegram.ps1`, `run_whatsapp.ps1` and `run_messaging.ps1`, and close Streamlit and the call service first: each one loads its own models.

### Avatar calls inside Telegram

`run_telegram.ps1` also opens the call page at a temporary public address with `cloudflared`, and puts an **Appel** button beside the message field. The address changes at every start and closes with the bot. `.\run_telegram.ps1 --no-calls` turns this off.

- **Who can call:** only the accounts allowed to use the bot. Telegram signs the caller's identity, and the bot checks this signature before anything else. It stays valid for one hour, then the page must be reopened from Telegram.
- **Microphone:** Telegram asks for it the first time. If the phone refuses it, the page offers to continue in the normal browser.
- **Privacy:** the page and the sound pass through Cloudflare. The page also loads Telegram's own script.
- Close `run_calls.ps1` first: both use port 8504. One call at a time, and messages wait while a call is being answered.
- If the address does not open, or the connection is lost later, the bot keeps trying and puts the button back with a new address. Use the newest button. Messages work meanwhile.
- If `cloudflared` is missing, calls stay off, messages still work and the window says why.

### Telegram through a webhook

Use this instead only if you have a public HTTPS address.

1. Create a bot through Telegram's official **@BotFather**, put its token in `MAINTIDOC_TELEGRAM_BOT_TOKEN`, and add your numeric Telegram user ID to `MAINTIDOC_TELEGRAM_ALLOWED_USERS`.
2. Generate a private webhook secret (16–256 URL-safe characters) and store it in `MAINTIDOC_TELEGRAM_WEBHOOK_SECRET`. Keep it private like the bot token.
3. With the HTTPS listener running, register the webhook:

```powershell
.\.venv\Scripts\python.exe messaging.py configure-telegram --public-url https://YOUR-HOST
```

4. Open a private chat with the bot, press Start, then send a question. The service validates Telegram's `X-Telegram-Bot-Api-Secret-Token` header. Updates other than new private messages are ignored. Do not run another poller or webhook consumer for this same bot.

See the [Telegram Bot API](https://core.telegram.org/bots/api#setwebhook).

## WhatsApp

Uses Meta's official Cloud API. **Use Meta's free test number for the bot, never your personal number.** The test number can only talk to phones on its recipient list, so testing needs a second phone with WhatsApp.

1. On [developers.facebook.com](https://developers.facebook.com), create an app with WhatsApp. **WhatsApp > API Setup** then shows a test number, its **Phone number ID** and a button for an access token. Add the second phone as a recipient there.
2. Run `.\run_whatsapp.ps1 setup`. It asks for the phone number ID, the access token and the app secret (both hidden), and the second phone. Everything is saved in `.env` only. With no phone entered, the bot answers nobody.
3. WhatsApp needs a public HTTPS address. Install `cloudflared` (`winget install Cloudflare.cloudflared`), or use your own address with `--public-url https://...`.
4. With Docker Desktop and `.\run_ollama.ps1` running, start `.\run_whatsapp.ps1`. It opens a temporary address and gives it to WhatsApp.
5. The first time, WhatsApp may not know the app's webhook yet. The window then shows a callback URL and a verify token: enter them in **WhatsApp > Configuration > Webhook** and subscribe to **messages**.

| You send | The bot answers |
|---|---|
| Text | An answer with the WHO page used |
| Voice message (30 s at most) | What it understood and its answer in writing, then a voice message |
| Photo | A polite refusal; the photo is never downloaded |

- **Calls are not connected.** Use `run_calls.ps1` for those.
- The temporary token expires quickly. For longer use, create a system user token in Meta's Business Settings.
- **Meta's rule on AI:** since 15 January 2026, general-purpose AI assistants are not allowed when AI is the main product. A public MaintiDoc could fall under this rule, so keep it to a private test and read [Meta's terms](https://www.whatsapp.com/legal/business-solution-terms) before going further.
- Meta processes the messages, and with a temporary address so does Cloudflare. Use invented health questions.
- Only the signed webhook and `/health` are reachable from outside, and only while the window is open.

## Delivery and operating limits

Webhooks acknowledge after durable insertion into a local SQLite inbox; the worker then runs the agents and sends a reply. The inbox deduplicates provider event IDs for seven days. It accepts up to eight pending messages and returns busy responses when full. Pending requests older than ten minutes expire; ask again if no reply arrives. Duplicate deliveries do not trigger new model runs. A provider delivery error, process interruption during handling, or ambiguous send result is recorded as `uncertain` and never automatically resent. The user can explicitly send a new question. Exactly-once delivery across third-party APIs is not guaranteed.

The inbox stores pending message text, sender IDs and Discord interaction tokens locally until completion. Completed/uncertain payloads are erased, with event IDs retained briefly for deduplication. Queue records can be inspected locally with SQLite; avoid sharing their contents. A crash leaves unsent pending work available for restart and discards ambiguous in-progress work. Stopping the service during inference can leave a delivery uncertain.

Voice messages are downloaded only from Telegram or Meta, up to 8 MiB. Unsupported attachment types get help rather than inference. Messages over 4,000 characters are rejected. Telegram/WhatsApp long replies split into plain-text chunks. Discord replies over its content limit show a local-view notice instead of dropping citations. Model failures never expose raw exception details or unverified drafts to chats. Outbound API requests have timeouts and no automatic write retries. This local integration is not a highly available messaging service; provider account setup, access tokens and a working public HTTPS route are required for live operation.

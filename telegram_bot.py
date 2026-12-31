"""Private Telegram bot without a public address: this computer fetches its own messages.

  python telegram_bot.py setup    connect a bot created with @BotFather (asks for its token here)
  python telegram_bot.py          run the bot

It answers text and voice messages. Telegram bots cannot receive calls, so the "Appel" button opens our call page
inside Telegram instead, through a temporary public address (--no-calls turns this off).
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import nullcontext, suppress
from getpass import getpass
import os
from pathlib import Path
import re
import secrets
import socket
import sys
import threading
import time
from types import SimpleNamespace

import httpx
from starlette.exceptions import HTTPException

import messaging as msg
from tunnel import cloudflared, open_tunnel, reachable

ENV = Path(__file__).resolve().parent / ".env"
RETRY_SECONDS, CHECK_SECONDS = 10, 15
COMMANDS = [{"command": "call", "description": "Appel avec avatar / Avatar call / مكالمة"},
            {"command": "help", "description": "Aide / Help / مساعدة"},
            {"command": "reset", "description": "Nouvelle conversation / New conversation / محادثة جديدة"}]


async def telegram(client, method, **data):
    return (await msg.api(client, "POST", msg.telegram_url(method), json=data, timeout=40))["result"]


def save(values, path=ENV):
    """Update or add settings and leave every other line of the file as it is."""
    text = path.read_bytes().decode("utf-8") if path.exists() else ""
    newline = "\r\n" if "\r\n" in text else "\n"
    for name, value in values.items():
        line = f"{name}={value}"
        text, found = re.subn(rf"(?m)^{name}=[^\r\n]*", lambda _: line, text)
        if not found:
            text += ("" if not text or text.endswith("\n") else newline) + line + newline
    path.write_bytes(text.encode("utf-8"))


def merged(name, value):
    return ",".join(dict.fromkeys(filter(None, [*(x.strip() for x in os.getenv(name, "").split(",")), value])))


async def check(client):
    """Return the bot's identity. Refuse to take over a bot that already serves something else."""
    try:
        me = await telegram(client, "getMe")
    except RuntimeError as exc:
        if re.search(r"40[14]$", str(exc)):
            raise SystemExit("Telegram refuses this bot token. Run: .\\run_telegram.ps1 setup") from None
        raise
    if (await telegram(client, "getWebhookInfo")).get("url"):
        raise SystemExit("This bot already sends its messages to a web address, so it may be used elsewhere. "
                         "Use another bot, or remove that webhook first.")
    return me


async def pair(client, code, seconds=300):
    """Wait until someone sends the code shown on this screen: that person is the owner."""
    offset, deadline = 0, time.monotonic() + seconds
    while time.monotonic() < deadline:
        for update in await telegram(client, "getUpdates", offset=offset, timeout=20, allowed_updates=["message"]):
            offset = update["update_id"] + 1
            message = update.get("message") or {}
            if message.get("chat", {}).get("type") == "private" and message.get("text", "").strip() == code:
                await telegram(client, "getUpdates", offset=offset, timeout=0)  # acknowledge it
                return message["from"]
    return None


async def setup():
    print("1. In Telegram, open @BotFather, send /newbot and follow the steps.")
    print("2. Copy the token it gives you and paste it below. It stays hidden and is saved only in .env.")
    token = getpass("Bot token (Enter keeps the current one): ").strip() or os.getenv("MAINTIDOC_TELEGRAM_BOT_TOKEN", "")
    if not re.fullmatch(r"\d{5,}:[\w-]{30,}", token):
        raise SystemExit("That does not look like a bot token. It should look like 123456789:AbC...")
    os.environ["MAINTIDOC_TELEGRAM_BOT_TOKEN"] = token
    async with httpx.AsyncClient() as client:
        me = await check(client)
        code = f"{secrets.randbelow(10**6):06}"
        print(f"\nConnected to @{me['username']}.")
        print(f"3. Open https://t.me/{me['username']}, press Start, then send this code: {code}")
        owner = await pair(client, code)
        if not owner:
            raise SystemExit("No code received within five minutes. Nothing was saved; run the setup again.")
        save({"MAINTIDOC_TELEGRAM_BOT_TOKEN": token,
              "MAINTIDOC_TELEGRAM_ALLOWED_USERS": merged("MAINTIDOC_TELEGRAM_ALLOWED_USERS", str(owner["id"]))})
        await telegram(client, "setMyCommands", commands=COMMANDS)
        await telegram(client, "sendMessage", chat_id=owner["id"], text="MaintiDoc ✓")
    print("\nDone. Only your Telegram account can use the bot. Start it with: .\\run_telegram.ps1")


async def poll(inbox, client):
    """Fetch messages one batch at a time. One is acknowledged only after it is stored."""
    offset, problem = 0, ""
    while True:
        try:
            updates = await telegram(client, "getUpdates", offset=offset, timeout=25, allowed_updates=["message"])
            if problem:
                print("Connection to Telegram restored.", flush=True)
            problem = ""
        except (RuntimeError, httpx.HTTPError) as exc:
            if str(exc).endswith("401"):
                raise SystemExit("Telegram refuses this bot token. Run: .\\run_telegram.ps1 setup") from None
            reason = "another program is using this bot" if str(exc).endswith("409") else type(exc).__name__
            if reason != problem:  # the exception itself may contain the token
                print(f"Telegram unavailable ({reason}); retrying.", flush=True)
            problem = reason
            await asyncio.sleep(5)
            continue
        for update in updates:
            if event := msg.telegram_event(update):
                try:
                    inbox.add("telegram", *event)
                except HTTPException:  # queue full: Telegram keeps the rest until the next round
                    await asyncio.sleep(2)
                    break
            offset = update["update_id"] + 1


def load_state():
    """The same models and agents as the call page."""
    import calls
    state = SimpleNamespace(status="loading", error="", assistant=None, clips={})
    threading.Thread(target=calls.prepare_models, args=(state,), daemon=True).start()
    shown = ""
    while state.status == "loading":
        if state.error != shown:
            shown = state.error
            print(shown or "The local model is ready.", flush=True)
        time.sleep(0.5)
    if state.status != "ready":
        raise SystemExit(state.error)
    return state


def load_assistant():
    return load_state().assistant


class Shared:
    """Messages and calls use the same models, one at a time."""

    def __init__(self, assistant):
        self.assistant = assistant

    def reply(self, *args):
        import calls
        with calls.INFERENCE:
            return self.assistant.reply(*args)


async def menu_button(client, url=""):
    """Show the call button beside the message field of the allowed people, or remove it."""
    button = {"type": "web_app", "text": msg.CALL_BUTTON["fr"], "web_app": {"url": url}} if url else {"type": "default"}
    for user in filter(None, (x.strip() for x in os.getenv("MAINTIDOC_TELEGRAM_ALLOWED_USERS", "").split(","))):
        with suppress(RuntimeError, httpx.HTTPError):  # someone who never opened the bot
            await telegram(client, "setChatMenuButton", chat_id=int(user), menu_button=button)


async def until_lost(client, public, tunnel, serving):
    """Return when the public address stops working, for example after a change of network."""
    missed = 0
    while tunnel.poll() is None and not serving.done() and missed < 3:
        await asyncio.sleep(CHECK_SECONDS)
        try:
            missed = 0 if (await client.get(public + "/health", timeout=10)).status_code == 200 else missed + 1
        except httpx.HTTPError:
            missed += 1


async def serve_calls(state, inbox, client):
    """Serve the call page inside Telegram until the bot stops. Messages keep working if this fails."""
    import calls
    import uvicorn
    program, tunnel = cloudflared(), None
    if not program:
        print("Calls are off: cloudflared is not installed. Messages work.", flush=True)
        return
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", calls.PORT)) == 0:
            print("Calls are off: the call page is already running in another window. Close it and restart the bot.", flush=True)
            return
    gate = calls.Gate("", msg.setting("MAINTIDOC_TELEGRAM_BOT_TOKEN"), lambda user: msg.allowed("telegram", user))

    def ready(app_state):
        app_state.assistant, app_state.clips, app_state.status = state.assistant, state.clips, "ready"
    server = uvicorn.Server(uvicorn.Config(calls.create_app(ready, gate), host="127.0.0.1", port=calls.PORT, access_log=False,
                                           log_level="warning", workers=1, ws_max_size=2_500_000, timeout_graceful_shutdown=2))
    server.capture_signals = nullcontext  # Ctrl+C belongs to the bot
    serving = asyncio.create_task(server.serve())
    try:
        while not serving.done():
            try:
                tunnel, public = await asyncio.to_thread(open_tunnel, program, calls.PORT)
                gate.public = public
                if await reachable(client, public):
                    inbox.call_url = public + "/"
                    await menu_button(client, inbox.call_url)
                    print("Calls are open: use the \"Appel\" button or /call in the bot's chat.", flush=True)
                    await until_lost(client, public, tunnel, serving)
                    print("The connection for calls was lost. Opening a new one...", flush=True)
                else:
                    print("The address for calls does not answer yet. Trying again... Messages work.", flush=True)
            except RuntimeError as exc:
                print(f"Calls are not open yet: {exc} Trying again... Messages work.", flush=True)
            finally:
                if tunnel:
                    tunnel.terminate()
                tunnel = None
                if inbox.call_url:
                    inbox.call_url = ""
                    await menu_button(client)
            await asyncio.sleep(RETRY_SECONDS)
        print("Calls stopped. Restart the bot to open them again.", flush=True)
    finally:
        server.should_exit = True
        with suppress(asyncio.CancelledError, asyncio.TimeoutError):
            await asyncio.wait_for(serving, 5)


async def run(with_calls=True):
    try:
        msg.validate_telegram()
    except RuntimeError:
        raise SystemExit("No Telegram bot is connected yet. Run: .\\run_telegram.ps1 setup") from None
    async with httpx.AsyncClient() as client:
        me = await check(client)
        await menu_button(client)  # a window closed abruptly leaves a button that leads nowhere
        print("Loading the assistant (about a minute)...", flush=True)
        state = await asyncio.to_thread(load_state)
        with suppress(RuntimeError):
            await telegram(client, "setMyCommands", commands=COMMANDS)
        inbox = msg.Inbox(msg.ROOT / "data" / "messaging.sqlite3")
        print(f"Ready: write to https://t.me/{me['username']}. Press Ctrl+C to stop.", flush=True)
        try:
            jobs = [msg.worker(inbox, Shared(state.assistant)), poll(inbox, client)]
            await asyncio.gather(*jobs, *([serve_calls(state, inbox, client)] if with_calls else []))
        finally:
            inbox.db.close()


async def hide_button():
    async with httpx.AsyncClient(timeout=10) as client:
        await menu_button(client)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", nargs="?", default="run", choices=["run", "setup", "hide-button"])
    parser.add_argument("--no-calls", action="store_true", help="messages only, no public address")
    args = parser.parse_args()
    action = args.action
    # Two workers on one inbox would lose messages, so this port also serves as a lock.
    lock = socket.socket()
    try:
        lock.bind(("127.0.0.1", 8503))
    except OSError:
        sys.exit("The messaging service or the Telegram bot is already running.")
    try:
        asyncio.run({"setup": setup, "hide-button": hide_button}[action]() if action != "run" else run(not args.no_calls))
    except KeyboardInterrupt:
        print("Stopped.")
    except (RuntimeError, httpx.HTTPError) as exc:
        # Network errors can contain the token in their address.
        sys.exit(str(exc) if isinstance(exc, RuntimeError) else f"Telegram cannot be reached ({type(exc).__name__}).")
    finally:
        lock.close()


if __name__ == "__main__":
    main()

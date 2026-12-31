"""WhatsApp bot on Meta's official Cloud API, answered by this computer.

  python whatsapp_bot.py setup    save the settings of your Meta app (asks for them here)
  python whatsapp_bot.py          run the bot

WhatsApp only delivers messages to a public HTTPS address. The bot opens a temporary one with cloudflared,
or uses your own: --public-url https://...   Only the signed webhook is reachable there.
Use Meta's free test number for the bot, never your personal WhatsApp number.
"""
from __future__ import annotations

import argparse
import asyncio
from getpass import getpass
import os
import re
import secrets
import sys

import httpx

import messaging as msg
from telegram_bot import merged, save
from tunnel import cloudflared, open_tunnel, reachable

NAME = "MAINTIDOC_WHATSAPP_"
PORT = 8503
VERSION = "v27.0"


async def number_info(client):
    return await msg.api(client, "GET", msg.graph_url(msg.setting(NAME + "PHONE_NUMBER_ID")), headers=msg.whatsapp_auth(),
                         params={"fields": "display_phone_number,verified_name"})


async def setup():
    print("Open your app on https://developers.facebook.com, then WhatsApp > API Setup. Hidden answers show nothing while you paste.\n"
          "Do not enter your personal number anywhere below.\n")
    values = {}
    for key, question, hidden, pattern in (
            ("PHONE_NUMBER_ID", "Phone number ID of Meta's test number (an ID, not a phone number): ", False, r"\d{8,20}"),
            ("ACCESS_TOKEN", "Access token (hidden): ", True, r"\S{50,}"),
            ("APP_SECRET", "App secret, from App settings > Basic (hidden): ", True, r"[0-9a-f]{32}")):
        value = (getpass if hidden else input)(question).strip()
        if not re.fullmatch(pattern, value):
            raise SystemExit("That does not have the expected form. Nothing was saved; run the setup again.")
        values[NAME + key] = value
    tester = re.sub(r"[\s+().-]", "", input("Phone that may write to the bot, with country code (a second phone, or Enter to add it later): "))
    if tester and not re.fullmatch(r"[1-9]\d{7,14}", tester):
        raise SystemExit("That is not a full phone number. Nothing was saved; run the setup again.")
    values[NAME + "GRAPH_VERSION"] = VERSION
    values[NAME + "VERIFY_TOKEN"] = os.getenv(NAME + "VERIFY_TOKEN", "").strip() or secrets.token_urlsafe(24)
    os.environ.update(values)
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            info = await number_info(client)
        except RuntimeError as exc:
            raise SystemExit(f"Meta refused these settings ({exc}). Nothing was saved; check the ID and the token.") from None
    if tester:
        values[NAME + "ALLOWED_USERS"] = merged(NAME + "ALLOWED_USERS", tester)
    save(values)
    print(f"\nConnected to {info.get('verified_name', 'your number')} ({info.get('display_phone_number', '?')}). Settings saved in .env.")
    if not tester:
        print("Nobody can write to the bot yet: run the setup again when you have a phone to test with.")
    print("Start it with: .\\run_whatsapp.ps1")


async def connect(client, public, tries=20):
    """Tell WhatsApp where to deliver the messages of this number. Meta checks the address at once."""
    callback = public.rstrip("/") + "/webhooks/whatsapp"
    await reachable(client, public, tries)
    try:
        await msg.api(client, "POST", msg.graph_url(msg.setting(NAME + "PHONE_NUMBER_ID")), headers=msg.whatsapp_auth(), json={
            "webhook_configuration": {"override_callback_uri": callback, "verify_token": msg.setting(NAME + "VERIFY_TOKEN")}})
        return True
    except (RuntimeError, httpx.HTTPError):
        return False


async def run(public):
    import uvicorn
    os.environ["MAINTIDOC_CHAT_PLATFORMS"] = "whatsapp"  # nothing else is reachable from outside
    try:
        msg.validate_config()
    except RuntimeError as exc:
        raise SystemExit(f"{exc}\nRun: .\\run_whatsapp.ps1 setup") from None
    program = None if public else cloudflared()
    if not public and not program:
        raise SystemExit("WhatsApp needs a public address. Install cloudflared, or give your own with --public-url https://...")
    if public and not public.startswith("https://"):
        raise SystemExit("The public address must start with https://")
    tunnel = None
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            info = await number_info(client)
        except RuntimeError as exc:
            raise SystemExit(f"Meta refuses the access token or number ({exc}). Temporary tokens expire quickly: run the setup again.") from None
        server = uvicorn.Server(uvicorn.Config(msg.app, host="127.0.0.1", port=PORT, access_log=False, log_level="warning"))
        print("Loading the assistant (about a minute)...", flush=True)
        serving = asyncio.create_task(server.serve())
        try:
            while not server.started and not serving.done():
                await asyncio.sleep(0.3)
            if serving.done():
                raise SystemExit("The service did not start. Is another MaintiDoc bot already running?")
            if program:
                tunnel, public = await asyncio.to_thread(open_tunnel, program, PORT)
            connected = await connect(client, public)
            print(f"Ready: write to {info.get('display_phone_number', 'the test number')} on WhatsApp. Press Ctrl+C to stop." if connected else
                  "\nWhatsApp has not accepted the address yet. In your Meta app, open WhatsApp > Configuration > Webhook and enter:\n"
                  f"  Callback URL:  {public.rstrip('/')}/webhooks/whatsapp\n  Verify token:  {msg.setting(NAME + 'VERIFY_TOKEN')}\n"
                  "Then subscribe to the \"messages\" field. Leave this window open.", flush=True)
            await serving
        finally:
            if tunnel:
                tunnel.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", nargs="?", default="run", choices=["run", "setup"])
    parser.add_argument("--public-url", default="")
    args = parser.parse_args()
    try:
        asyncio.run(setup() if args.action == "setup" else run(args.public_url))
    except RuntimeError as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        print("Stopped.")
    except httpx.HTTPError as exc:
        sys.exit(f"Meta cannot be reached ({type(exc).__name__}).")


if __name__ == "__main__":
    main()

"""Signed messaging webhooks and a durable, single-worker inbox answered by the health agents.

Run one process only.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import asynccontextmanager, suppress
import hashlib
import hmac
import io
import json
import logging
import os
from pathlib import Path
import re
import sqlite3
import time
import uuid
from urllib.parse import urlparse

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
import languages
LOG = logging.getLogger("maintidoc.messaging")
# Telegram embeds its bot credential in the URL. Suppress HTTP request logging.
logging.getLogger("httpx").disabled = True
MAX_MEDIA = 8 * 1024 * 1024
MAX_VOICE_SECONDS = 30
TALK_SECONDS = 1800
MAX_QUESTION = 1000
CHAT = {
    "help": {"fr": "Bonjour, je suis MaintiDoc, une assistante IA d’information santé. Écrivez-moi ou envoyez un message vocal "
                   "(30 secondes au plus) : maladies, symptômes, traitements, prévention. Je réponds à partir de pages de l’OMS. "
                   "Je ne suis pas médecin : en cas d’urgence, appelez les secours.\n"
                   "/reset efface la conversation, /help affiche cette aide.",
             "en": "Hello, I am MaintiDoc, an AI health information assistant. Write to me or send a voice message (up to 30 seconds) "
                   "about diseases, symptoms, treatments or prevention. I answer from WHO pages. "
                   "I am not a doctor: in an emergency, call emergency services.\n"
                   "/reset clears the conversation, /help shows this help.",
             "ar": "مرحبا، أنا مينتي دوك، مساعد معلومات صحية يعمل بالذكاء الاصطناعي. اكتب لي أو أرسل رسالة صوتية (30 ثانية كحد أقصى) "
                   "عن الأمراض أو الأعراض أو العلاج أو الوقاية. أجيب من صفحات منظمة الصحة العالمية. "
                   "لست طبيبا: في حالة الطوارئ اتصل بالإسعاف.\n/reset لمسح المحادثة، /help لعرض هذه المساعدة."},
    "call": {"fr": "Touchez le bouton pour m’appeler et me voir.", "en": "Tap the button to call me and see me.", "ar": "اضغط على الزر للاتصال بي ورؤيتي."},
    "no_call": {"fr": "Les appels ne sont pas disponibles pour le moment. Envoyez-moi un message écrit ou vocal.",
                "en": "Calls are not available right now. Send me a text or voice message instead.",
                "ar": "المكالمات غير متاحة الآن. أرسل لي رسالة مكتوبة أو صوتية."},
    "reset": {"fr": "Conversation réinitialisée.", "en": "Conversation cleared.", "ar": "تم مسح المحادثة."},
    "too_long": {"fr": "Limitez votre message vocal à 30 secondes, s’il vous plaît.",
                 "en": "Please keep voice messages under 30 seconds.",
                 "ar": "يرجى ألا تتجاوز الرسالة الصوتية 30 ثانية."},
    "unheard": {"fr": "Je n’ai pas entendu de parole dans ce message. Pouvez-vous réessayer ou l’écrire ?",
                "en": "I could not hear any speech in that message. Could you try again or write it?",
                "ar": "لم أسمع كلاما في هذه الرسالة. هل يمكنك المحاولة مرة أخرى أو كتابتها؟"},
    "long": {"fr": "Votre message est trop long. Limitez-le à 1 000 caractères, s’il vous plaît.",
             "en": "Your message is too long. Please keep it under 1,000 characters.",
             "ar": "رسالتك طويلة جدا. يرجى ألا تتجاوز 1000 حرف."},
    "photo": {"fr": "Je ne peux pas examiner de photo. Décrivez votre question avec des mots, et montrez la photo à un professionnel de santé.",
              "en": "I cannot examine photos. Please ask your question in words, and show the photo to a health professional.",
              "ar": "لا أستطيع فحص الصور. اكتب سؤالك بالكلمات، واعرض الصورة على مختص صحي."},
}

CALL_BUTTON = {"fr": "Appel", "en": "Call", "ar": "اتصال"}


def setting(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Configuration manquante : {name}")
    return value


def allowed(platform, user):
    users = os.getenv(f"MAINTIDOC_{platform.upper()}_ALLOWED_USERS", "")
    return str(user) in {item.strip() for item in users.split(",") if item.strip()}


def validate_telegram():
    """Settings needed when this computer fetches the messages itself, without a public address."""
    for suffix in ("BOT_TOKEN", "ALLOWED_USERS"):
        setting(f"MAINTIDOC_TELEGRAM_{suffix}")


def validate_config():
    platforms = {x.strip() for x in setting("MAINTIDOC_CHAT_PLATFORMS").split(",")}
    required = {
        "discord": ["APPLICATION_ID", "PUBLIC_KEY"],
        "telegram": ["BOT_TOKEN", "WEBHOOK_SECRET"],
        "whatsapp": ["PHONE_NUMBER_ID", "ACCESS_TOKEN", "APP_SECRET", "VERIFY_TOKEN", "GRAPH_VERSION"],
    }
    if not platforms <= required.keys():
        raise RuntimeError("MAINTIDOC_CHAT_PLATFORMS accepts discord,telegram,whatsapp only")
    for platform in platforms:
        for suffix in required[platform] + ["ALLOWED_USERS"]:
            setting(f"MAINTIDOC_{platform.upper()}_{suffix}")
    if "discord" in platforms:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(setting("MAINTIDOC_DISCORD_PUBLIC_KEY")))
        if not setting("MAINTIDOC_DISCORD_APPLICATION_ID").isdigit():
            raise RuntimeError("Invalid Discord application ID")
    if "telegram" in platforms and not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", setting("MAINTIDOC_TELEGRAM_WEBHOOK_SECRET")):
        raise RuntimeError("Telegram webhook secret must contain 1–256 URL-safe characters")
    if "whatsapp" in platforms:
        graph_url("me")
        if not setting("MAINTIDOC_WHATSAPP_PHONE_NUMBER_ID").isdigit():
            raise RuntimeError("Invalid WhatsApp phone number ID")


class Inbox:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.call_url = ""  # address of the call page, while it is open
        self.talks = {}  # recent turns, in memory only: lost on restart and never written to disk
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS inbox (
                id INTEGER PRIMARY KEY, platform TEXT, event_id TEXT, payload TEXT,
                state TEXT DEFAULT 'pending', created REAL, UNIQUE(platform,event_id));
        """)
        # A process may have died after a provider accepted a send. Never replay it.
        self.db.execute("UPDATE inbox SET state='uncertain',payload='{}' WHERE state='processing'")
        self.db.commit()

    def add(self, platform, event_id, payload):
        if self.db.execute("SELECT 1 FROM inbox WHERE platform=? AND event_id=?",
                           (platform, event_id)).fetchone():
            return
        if self.db.execute("SELECT count(*) FROM inbox WHERE state='pending'").fetchone()[0] >= 8:
            raise HTTPException(503, "Inbox busy; retry later")
        self.db.execute("INSERT INTO inbox(platform,event_id,payload,created) VALUES(?,?,?,?)",
                        (platform, event_id, json.dumps(payload), time.time()))
        self.db.commit()

    def take(self):
        row = self.db.execute("SELECT * FROM inbox WHERE state='pending' ORDER BY id LIMIT 1").fetchone()
        if row:
            self.db.execute("UPDATE inbox SET state='processing' WHERE id=?", (row["id"],))
            self.db.commit()
        return row

    def finish(self, row_id, state):
        # Erase message text, personal IDs and Discord continuation credentials.
        self.db.execute("UPDATE inbox SET state=?,payload='{}' WHERE id=?", (state, row_id))
        self.db.execute("DELETE FROM inbox WHERE created<? AND state!='pending'", (time.time()-86400*7,))
        self.db.commit()

    def talk(self, identity, language="fr"):
        now = time.time()
        self.talks = {key: talk for key, talk in self.talks.items() if now - talk["at"] < TALK_SECONDS}
        talk = self.talks.setdefault(identity, {"history": [], "language": language, "id": uuid.uuid4().hex})
        talk["at"] = now
        return talk


async def api(client, method, url, **kwargs):
    response = await client.request(method, url, **kwargs)
    # Do not expose response bodies/URLs: Telegram URLs contain the bot token.
    if not response.is_success:
        raise RuntimeError(f"Provider HTTP {response.status_code}")
    data = response.json() if response.content else {}
    if data.get("ok") is False:
        raise RuntimeError("Provider rejected request")
    return data


def telegram_url(method):
    return f"https://api.telegram.org/bot{setting('MAINTIDOC_TELEGRAM_BOT_TOKEN')}/{method}"


def graph_url(path):
    version = setting("MAINTIDOC_WHATSAPP_GRAPH_VERSION")
    if not re.fullmatch(r"v\d+\.\d+", version):
        raise RuntimeError("Invalid Graph API version")
    return f"https://graph.facebook.com/{version}/{path}"


async def download(client, url, headers=None):
    parsed = urlparse(url)
    # Only provider-controlled media. No redirects or arbitrary URLs from user text.
    host = parsed.hostname or ""
    if parsed.scheme != "https" or host not in ("api.telegram.org", "lookaside.fbsbx.com"):
        raise ValueError("Untrusted media host")
    data = bytearray()
    async with client.stream("GET", url, headers=headers) as response:
        if response.status_code != 200:
            raise RuntimeError("Media download failed")
        async for part in response.aiter_bytes():
            data.extend(part)
            if len(data) > MAX_MEDIA:
                raise ValueError("Media exceeds 8 MiB")
    return bytes(data)


def whatsapp_auth():
    return {"Authorization": f"Bearer {setting('MAINTIDOC_WHATSAPP_ACCESS_TOKEN')}"}


async def media_bytes(client, platform, media):
    """A voice message."""
    if platform == "whatsapp":
        if not re.fullmatch(r"\d+", media["id"]):
            raise ValueError("Unexpected media ID")
        found = await api(client, "GET", graph_url(media["id"]), headers=whatsapp_auth())
        return await download(client, found["url"], whatsapp_auth())
    path = (await api(client, "POST", telegram_url("getFile"), json={"file_id": media["id"]}))["result"]["file_path"]
    return await download(client, f"https://api.telegram.org/file/bot{setting('MAINTIDOC_TELEGRAM_BOT_TOKEN')}/{path}")


async def send(client, platform, payload, text):
    # Keep Discord's deferred reply within 2000 characters .
    if platform == "discord":
        if len(text.encode("utf-16-le")) > 4000:
            text = text[:1900] + "…"
        await api(client, "PATCH", f"https://discord.com/api/v10/webhooks/{setting('MAINTIDOC_DISCORD_APPLICATION_ID')}/{payload['token']}/messages/@original",
                  json={"content": text, "allowed_mentions": {"parse": []}})
    else:
        # Plain text, no Markdown/HTML parsing. Conservative UTF-16 length budget.
        chunks, chunk = [], ""
        for char in text:
            if len((chunk + char).encode("utf-16-le")) > 7000:
                chunks.append(chunk)
                chunk = ""
            chunk += char
        chunks.append(chunk)
        for part in chunks:
            if platform == "telegram":
                await api(client, "POST", telegram_url("sendMessage"), json={
                    "chat_id": payload["chat"], "text": part,
                    "link_preview_options": {"is_disabled": True}})
            else:
                await api(client, "POST", graph_url(f"{setting('MAINTIDOC_WHATSAPP_PHONE_NUMBER_ID')}/messages"),
                    headers=whatsapp_auth(),
                    json={"messaging_product": "whatsapp", "to": payload["user"],
                          "type": "text", "text": {"body": part, "preview_url": False}})


def present(view):
    """Chat text of an answer from the agents, with the pages it relies on."""
    pages = {s["url"]: s for claim in view["claims"] for s in claim["sources"]}
    return view["text"] + "".join(f"\n\n📄 {s['title']} (OMS / WHO, {s['updated']})\n{url}" for url, s in pages.items())


class TooLong(ValueError):
    pass


def hear(data, current):
    import speech
    pcm = speech.decode_audio(data)
    if len(pcm) > 2 * speech.INPUT_RATE * (MAX_VOICE_SECONDS + 1):  # WhatsApp does not announce the duration
        raise TooLong()
    return speech.transcribe(pcm, None, current)


def speak(text, language):
    import speech
    wav, _, seconds = speech.synthesize(text, language)
    return speech.encode_voice(wav), seconds


async def send_voice(client, platform, payload, text, language):
    """The written answer has already been sent, so a voice problem is only logged."""
    try:
        audio, seconds = await asyncio.to_thread(speak, text, language)
        if platform == "whatsapp":
            number = setting("MAINTIDOC_WHATSAPP_PHONE_NUMBER_ID")
            media = await api(client, "POST", graph_url(f"{number}/media"), headers=whatsapp_auth(),
                              data={"messaging_product": "whatsapp", "type": "audio/ogg"}, files={"file": ("maintidoc.ogg", audio, "audio/ogg")})
            await api(client, "POST", graph_url(f"{number}/messages"), headers=whatsapp_auth(), json={
                "messaging_product": "whatsapp", "to": payload["user"], "type": "audio", "audio": {"id": media["id"], "voice": True}})
            return
        await api(client, "POST", telegram_url("sendVoice"), data={"chat_id": payload["chat"], "duration": round(seconds)},
                  files={"voice": ("maintidoc.ogg", audio, "audio/ogg")})
    except Exception as exc:
        LOG.warning("Voice reply not sent (%s)", type(exc).__name__)


@asynccontextmanager
async def typing(client, platform, payload):
    """Show "typing" or "recording" while the local model works."""
    async def show():
        while True:
            with suppress(Exception):  # only decoration
                await api(client, "POST", telegram_url("sendChatAction"), json={
                    "chat_id": payload["chat"], "action": "record_voice" if payload.get("voice") else "typing"})
            await asyncio.sleep(4.5)
    task = asyncio.create_task(show()) if platform == "telegram" else None
    if platform == "whatsapp" and payload.get("message"):  # also marks the message as read; WhatsApp hides it by itself
        with suppress(Exception):
            await api(client, "POST", graph_url(f"{setting('MAINTIDOC_WHATSAPP_PHONE_NUMBER_ID')}/messages"), headers=whatsapp_auth(), json={
                "messaging_product": "whatsapp", "status": "read", "message_id": payload["message"], "typing_indicator": {"type": "text"}})
    try:
        yield
    finally:
        if task:
            task.cancel()


async def process(inbox, client, row, assistant):
    """Answer one text or voice message with the health agents."""
    platform = row["platform"]
    payload = json.loads(row["payload"])
    identity = json.dumps([platform, payload["chat"], payload["user"]])
    text = payload["text"].strip()
    if not allowed(platform, payload["user"]):
        return
    speaks = payload.get("lang", "fr")
    talk = inbox.talk(identity, speaks)
    command = text.split("@", 1)[0]
    if command in ("/help", "/start"):
        await send(client, platform, payload, CHAT["help"][speaks])
        return
    if command == "/call":
        if platform == "telegram" and inbox.call_url:
            await api(client, "POST", telegram_url("sendMessage"), json={"chat_id": payload["chat"], "text": CHAT["call"][speaks],
                "reply_markup": {"inline_keyboard": [[{"text": f"📞 {CALL_BUTTON[speaks]}", "web_app": {"url": inbox.call_url}}]]}})
        else:
            await send(client, platform, payload, CHAT["no_call"][speaks])
        return
    if command == "/reset":
        inbox.talks.pop(identity, None)
        await send(client, platform, payload, CHAT["reset"][talk["language"]])
        return
    voice = payload.get("voice")
    if voice and voice["seconds"] > MAX_VOICE_SECONDS:
        await send(client, platform, payload, CHAT["too_long"][talk["language"]])
        return
    if voice:
        try:
            async with typing(client, platform, payload):
                data = await media_bytes(client, platform, voice)
                text, talk["language"] = await asyncio.to_thread(hear, data, talk["language"])
        except TooLong:
            await send(client, platform, payload, CHAT["too_long"][talk["language"]])
            return
        except Exception as exc:
            LOG.warning("Voice message not read (%s)", type(exc).__name__)
            await send(client, platform, payload, languages.say("failed", talk["language"]))
            return
        if not text:
            await send(client, platform, payload, CHAT["unheard"][talk["language"]])
            return
    language = talk["language"] = talk["language"] if voice or not text else languages.detect(text, talk["language"])
    if len(text) > MAX_QUESTION:
        await send(client, platform, payload, CHAT["long"][language])
        return
    if payload.get("media"):  # pictures are never downloaded
        await send(client, platform, payload, CHAT["photo"][language])
        return
    if not text:
        await send(client, platform, payload, CHAT["help"][language])
        return
    try:
        async with typing(client, platform, payload):
            view = await asyncio.to_thread(assistant.reply, text, talk["history"], language, talk["id"], False)
        talk["history"] = [*talk["history"], (text, view["text"])][-6:]
        response, spoken = present(view), view["text"]
    except Exception as exc:
        LOG.warning("Assistant failed (%s)", type(exc).__name__)
        response = spoken = languages.say("failed", language)
    await send(client, platform, payload, (f"🎤 « {text} »\n\n" if voice else "") + response)
    if voice:
        await send_voice(client, platform, payload, spoken, language)


async def worker(inbox, assistant):
    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
        while True:
            row = inbox.take()
            if not row:
                await asyncio.sleep(0.3)
                continue
            try:
                # Discord continuation tokens expire after 15 minutes. Old work is discarded.
                if time.time() - row["created"] > 600:
                    inbox.finish(row["id"], "expired")
                    continue
                await process(inbox, client, row, assistant)
                inbox.finish(row["id"], "done")
            except Exception as exc:
                LOG.warning("Delivery uncertain (%s); no automatic resend", type(exc).__name__)
                inbox.finish(row["id"], "uncertain")


async def body(request):
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 1_000_000:
            raise HTTPException(413, "Payload too large")
    return bytes(data)


def parse_json(raw):
    try:
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError()
        return value
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "Invalid JSON") from None


def enabled(platform):
    if platform not in {x.strip() for x in os.getenv("MAINTIDOC_CHAT_PLATFORMS", "").split(",")}:
        raise HTTPException(404)


def telegram_event(data):
    """(event id, payload) of a private message from an allowed user, otherwise None."""
    message = data.get("message") or {}
    user, chat = message.get("from", {}), message.get("chat", {})
    # Private conversations keep health questions out of group chats.
    if (chat.get("type") != "private" or user.get("is_bot") or not allowed("telegram", user.get("id"))
            or "update_id" not in data):
        return None
    photos, voice = message.get("photo") or [], message.get("voice")
    spoken = str(user.get("language_code", "fr"))[:2]
    return str(data["update_id"]), {
        "user": str(user["id"]), "chat": str(chat["id"]),
        "text": message.get("text") or message.get("caption") or "",
        "media": {"id": photos[-1]["file_id"]} if photos else None,
        "voice": {"id": voice["file_id"], "seconds": voice.get("duration", 0)} if voice else None,
        "lang": spoken if spoken in languages.NAMES else "en"}


async def telegram(request: Request):
    enabled("telegram")
    if not hmac.compare_digest(request.headers.get("x-telegram-bot-api-secret-token", ""),
                               setting("MAINTIDOC_TELEGRAM_WEBHOOK_SECRET")):
        raise HTTPException(401)
    data = parse_json(await body(request))
    if event := telegram_event(data):
        request.app.state.inbox.add("telegram", *event)
    return JSONResponse({"ok": True})


async def whatsapp(request: Request):
    enabled("whatsapp")
    if request.method == "GET":
        query = request.query_params
        if query.get("hub.mode") != "subscribe" or not hmac.compare_digest(
                query.get("hub.verify_token", ""), setting("MAINTIDOC_WHATSAPP_VERIFY_TOKEN")):
            raise HTTPException(403)
        return PlainTextResponse(query.get("hub.challenge", ""))
    raw = await body(request)
    expected = "sha256=" + hmac.new(setting("MAINTIDOC_WHATSAPP_APP_SECRET").encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(request.headers.get("x-hub-signature-256", ""), expected):
        raise HTTPException(401)
    data = parse_json(raw)
    if data.get("object") != "whatsapp_business_account":
        return JSONResponse({"ok": True})
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            if value.get("metadata", {}).get("phone_number_id") != setting("MAINTIDOC_WHATSAPP_PHONE_NUMBER_ID"):
                continue
            for message in value.get("messages", []):
                user = message.get("from", "")
                if not allowed("whatsapp", user):
                    continue
                kind = message.get("type")
                media = {"id": message["image"]["id"]} if kind == "image" else None
                voice = {"id": message["audio"]["id"], "seconds": 0} if kind == "audio" else None
                text = (message.get("text", {}).get("body", "") if kind == "text"
                        else message.get("image", {}).get("caption", ""))
                request.app.state.inbox.add("whatsapp", message["id"],
                    {"user": user, "chat": user, "text": text, "media": media, "voice": voice, "message": message["id"]})
    return JSONResponse({"ok": True})


async def discord(request: Request):
    enabled("discord")
    raw = await body(request)
    timestamp = request.headers.get("x-signature-timestamp", "")
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(setting("MAINTIDOC_DISCORD_PUBLIC_KEY")))
        key.verify(bytes.fromhex(request.headers.get("x-signature-ed25519", "")), timestamp.encode()+raw)
        if abs(time.time()-int(timestamp)) > 300:
            raise ValueError()
    except (ValueError, InvalidSignature):
        raise HTTPException(401) from None
    data = parse_json(raw)
    if data.get("type") == 1:
        return JSONResponse({"type": 1})
    def reply(text):
        return JSONResponse({"type": 4, "data": {"content": text, "flags": 64,
                                                  "allowed_mentions": {"parse": []}}})
    if data.get("application_id") != setting("MAINTIDOC_DISCORD_APPLICATION_ID"):
        raise HTTPException(403)
    user = (data.get("member", {}).get("user") or data.get("user") or {}).get("id", "")
    if not allowed("discord", user):
        return reply("Accès non autorisé.")
    command = data.get("data", {})
    if data.get("type") != 2 or command.get("name") != "maintidoc":
        return reply(CHAT["help"]["fr"])
    options = {item["name"]: item["value"] for item in command.get("options", [])}
    try:
        request.app.state.inbox.add("discord", data["id"], {
            "user": user, "chat": data.get("channel_id", user), "token": data["token"],
            "text": options.get("question", ""),
            "media": None})
    except HTTPException:
        return reply("Le service est occupé. Réessayez dans quelques instants.")
    # Defer immediately; the durable worker edits this ephemeral reply later.
    return JSONResponse({"type": 5, "data": {"flags": 64}})


@asynccontextmanager
async def lifespan(app):
    validate_config()
    app.state.inbox = Inbox(ROOT / "data" / "messaging.sqlite3")
    from telegram_bot import load_assistant
    task = asyncio.create_task(worker(app.state.inbox, await asyncio.to_thread(load_assistant)))
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        app.state.inbox.db.close()


async def health(request):
    return JSONResponse({"status": "ok"})


app = Starlette(routes=[
    Route("/health", health),
    Route("/webhooks/telegram", telegram, methods=["POST"]),
    Route("/webhooks/whatsapp", whatsapp, methods=["GET", "POST"]),
    Route("/webhooks/discord", discord, methods=["POST"]),
], lifespan=lifespan)


async def configure(platform, public_url):
    if urlparse(public_url).scheme != "https":
        raise ValueError("A public HTTPS URL is required")
    async with httpx.AsyncClient(timeout=20) as client:
        if platform == "telegram":
            await api(client, "POST", telegram_url("setWebhook"), json={
                "url": public_url.rstrip("/") + "/webhooks/telegram",
                "secret_token": setting("MAINTIDOC_TELEGRAM_WEBHOOK_SECRET"),
                "allowed_updates": ["message"], "drop_pending_updates": False})
        else:
            await api(client, "POST", f"https://discord.com/api/v10/applications/{setting('MAINTIDOC_DISCORD_APPLICATION_ID')}/commands",
                headers={"Authorization": f"Bot {setting('MAINTIDOC_DISCORD_BOT_TOKEN')}"},
                json={"name": "maintidoc", "description": "Poser une question de santé, avec des pages de l’OMS comme source",
                      "type": 1, "options": [
                          {"name": "question", "description": "Question, /reset ou /help", "type": 3}]})
    print("Configuration enregistrée. Configurez aussi l’URL du webhook dans le portail du fournisseur.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["serve", "check-config", "configure-telegram", "configure-discord"])
    parser.add_argument("--public-url")
    args = parser.parse_args()
    # httpx request logging can contain Telegram bot tokens; keep it disabled.
    logging.getLogger("httpx").disabled = True
    if args.action == "check-config":
        validate_config()
        print("Messaging configuration is complete (credentials have not been tested remotely).")
    elif args.action == "serve":
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=8503, access_log=False, workers=1)
    elif not args.public_url:
        parser.error("--public-url is required")
    else:
        try:
            asyncio.run(configure(args.action.removeprefix("configure-"), args.public_url))
        except Exception as exc:
            # HTTP exceptions may contain credential-bearing Telegram URLs.
            parser.exit(1, f"Configuration failed ({type(exc).__name__}). Check credentials and connectivity.\n")

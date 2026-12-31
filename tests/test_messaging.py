"""Simulated channel events with provider delivery intercepted. No live platform is contacted."""
import asyncio
import functools
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest import mock

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from starlette.exceptions import HTTPException
from starlette.testclient import TestClient

import tests  # noqa: F401
import messaging as msg
import telegram_bot
import whatsapp_bot

KEY = Ed25519PrivateKey.generate()
ENV = {"MAINTIDOC_CHAT_PLATFORMS": "discord,telegram,whatsapp",
       "MAINTIDOC_DISCORD_ALLOWED_USERS": "11,12", "MAINTIDOC_DISCORD_APPLICATION_ID": "99",
       "MAINTIDOC_DISCORD_PUBLIC_KEY": KEY.public_key().public_bytes_raw().hex(),
       "MAINTIDOC_TELEGRAM_ALLOWED_USERS": "21,22", "MAINTIDOC_TELEGRAM_BOT_TOKEN": "bot-secret",
       "MAINTIDOC_TELEGRAM_WEBHOOK_SECRET": "hook-secret", "MAINTIDOC_WHATSAPP_ALLOWED_USERS": "31",
       "MAINTIDOC_WHATSAPP_PHONE_NUMBER_ID": "77", "MAINTIDOC_WHATSAPP_ACCESS_TOKEN": "wa-secret",
       "MAINTIDOC_WHATSAPP_APP_SECRET": "app-secret", "MAINTIDOC_WHATSAPP_VERIFY_TOKEN": "verify",
       "MAINTIDOC_WHATSAPP_GRAPH_VERSION": "v23.0"}
VERIFIED = {"status": "verified", "text": "Oui. Il se soigne.", "mood": "explaining", "agents": ["health_agent"], "claims": [
    {"text": "Oui. Il se soigne.", "sources": [{"title": "Asthme", "url": "https://www.who.int/asthma", "updated": "2024"}] * 2}]}


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.path = Path(folder.name) / "inbox.sqlite3"
        # The test client runs the app in another thread; production uses one thread.
        connect = functools.partial(sqlite3.connect, check_same_thread=False)
        opened = mock.patch.object(msg.sqlite3, "connect", connect)
        opened.start()
        self.addCleanup(opened.stop)
        self.inbox = msg.Inbox(self.path)
        self.addCleanup(folder.cleanup)
        self.addCleanup(lambda: self.inbox.db.close())
        env = mock.patch.dict(os.environ, ENV)
        env.start()
        self.addCleanup(env.stop)
        self.sent, self.asked = [], []

    def deliver(self, *results, status=200):
        """Process everything queued. Returns the texts sent to the intercepted provider."""
        results = list(results)

        def reply(text, history, language, session_id, quick):
            self.asked.append((text, list(history), language))
            result = results.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

        def provider(request):
            if not request.url.path.endswith("sendChatAction"):  # "typing" is not a message
                self.sent.append((str(request.url), json.loads(request.content or b"{}")))
            return httpx.Response(status, json={"ok": True})

        async def run():
            async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
                while row := self.inbox.take():
                    try:
                        await msg.process(self.inbox, client, row, mock.Mock(reply=reply))
                        self.inbox.finish(row["id"], "done")
                    except RuntimeError:
                        self.inbox.finish(row["id"], "uncertain")
        asyncio.run(run())

    def put(self, text, user="21", event="1", platform="telegram", **extra):
        self.inbox.add(platform, event, {"user": user, "chat": user, "text": text, "media": None, **extra})


class Webhooks(Base):
    def setUp(self):
        super().setUp()
        msg.app.state.inbox = self.inbox
        self.web = TestClient(msg.app)  # no lifespan: the worker is driven by the tests

    def queued(self):
        return self.inbox.db.execute("SELECT count(*) FROM inbox").fetchone()[0]

    def telegram(self, user=21, chat="private", secret="hook-secret", update=1, text="q"):
        return self.web.post("/webhooks/telegram", headers={"x-telegram-bot-api-secret-token": secret}, json={
            "update_id": update, "message": {"from": {"id": user}, "chat": {"id": user, "type": chat}, "text": text}}).status_code

    def test_telegram(self):
        self.assertEqual((self.telegram(secret="bad"), self.queued()), (401, 0))
        for denied in ({"user": 5}, {"chat": "group"}):
            self.assertEqual((self.telegram(**denied), self.queued()), (200, 0))
        self.telegram(), self.telegram()
        self.assertEqual(self.queued(), 1)

    def whatsapp(self, user="31", phone="77", secret=b"app-secret", value=None):
        value = value or {"messages": [{"id": "m1", "from": user, "type": "text", "text": {"body": "q"}}]}
        raw = json.dumps({"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
            "metadata": {"phone_number_id": phone}, **value}}]}]}).encode()
        signature = "sha256=" + hmac.new(secret, raw, hashlib.sha256).hexdigest()
        return self.web.post("/webhooks/whatsapp", content=raw, headers={"x-hub-signature-256": signature}).status_code

    def test_whatsapp(self):
        query = {"hub.mode": "subscribe", "hub.challenge": "42", "hub.verify_token": "verify"}
        self.assertEqual(self.web.get("/webhooks/whatsapp", params=query).text, "42")
        self.assertEqual(self.web.get("/webhooks/whatsapp", params={**query, "hub.verify_token": "x"}).status_code, 403)
        self.assertEqual(self.whatsapp(secret=b"bad"), 401)
        for ignored in ({"user": "5"}, {"phone": "1"}, {"value": {"statuses": [{"id": "s"}]}}):
            self.whatsapp(**ignored)
        self.assertEqual(self.queued(), 0)
        self.whatsapp(), self.whatsapp()
        self.assertEqual(self.queued(), 1)
        self.whatsapp(value={"messages": [{"id": "m2", "from": "31", "type": "audio", "audio": {"id": "55", "voice": True}}]})
        self.assertEqual(self.queued(), 2)

    def discord(self, body, at=None, key=KEY):
        stamp, raw = str(int(at or time.time())), json.dumps({"application_id": "99", **body}).encode()
        return self.web.post("/webhooks/discord", content=raw, headers={
            "x-signature-timestamp": stamp, "x-signature-ed25519": key.sign(stamp.encode() + raw).hex()})

    def test_discord(self):
        self.assertEqual(self.discord({"type": 1}).json(), {"type": 1})
        self.assertEqual(self.discord({"type": 1}, key=Ed25519PrivateKey.generate()).status_code, 401)
        self.assertEqual(self.discord({"type": 1}, at=time.time() - 900).status_code, 401)
        command = {"type": 2, "id": "c1", "token": "t", "data": {"name": "maintidoc", "options": [{"name": "question", "value": "q"}]}}
        denied = self.discord({**command, "user": {"id": "5"}}).json()
        self.assertEqual((denied["type"], denied["data"]["flags"], self.queued()), (4, 64, 0))
        for _ in range(2):
            self.assertEqual(self.discord({**command, "user": {"id": "11"}}).json(), {"type": 5, "data": {"flags": 64}})
        self.assertEqual(self.queued(), 1)

    def test_empty_allowlist_and_disabled_channel(self):
        with mock.patch.dict(os.environ, {"MAINTIDOC_TELEGRAM_ALLOWED_USERS": ""}):
            self.telegram()
        self.assertEqual(self.queued(), 0)
        with mock.patch.dict(os.environ, {"MAINTIDOC_CHAT_PLATFORMS": "discord"}):
            self.assertEqual(self.telegram(), 404)


class Worker(Base):
    def test_each_channel_gets_one_cited_answer(self):
        self.put("q", "21", "a"), self.put("q", "31", "b", "whatsapp"), self.put("q", "11", "c", "discord", token="t")
        self.deliver(VERIFIED, VERIFIED, VERIFIED)
        self.assertEqual(len(self.sent), 3)
        for _, body in self.sent:
            self.assertIn("who.int/asthma", json.dumps(body))
        self.assertEqual(self.sent[2][1]["allowed_mentions"], {"parse": []})
        self.assertEqual({r["payload"] for r in self.inbox.db.execute("SELECT payload FROM inbox")}, {"{}"})

    def test_reset_and_help(self):
        for number, text in enumerate(("q", "/reset", "/help", "suite")):
            self.put(text, event=str(number))
        self.deliver(VERIFIED, VERIFIED)
        self.assertEqual([(text, len(history)) for text, history, _ in self.asked], [("q", 0), ("suite", 0)])
        self.assertIn(msg.CHAT["help"]["fr"], [body.get("text") for _, body in self.sent])

    def test_revoked_access_and_failures_are_safe(self):
        self.put("q", event="1")
        with mock.patch.dict(os.environ, {"MAINTIDOC_TELEGRAM_ALLOWED_USERS": ""}):
            self.deliver()
        self.assertEqual((self.asked, self.sent), ([], []))
        self.put("q", event="2"), self.put("q", event="3")
        self.deliver(ValueError("détail interne"), RuntimeError("détail interne"))
        self.assertEqual({body["text"] for _, body in self.sent}, {msg.languages.say("failed", "fr")})

    def test_uncertain_delivery_and_restart_never_resend(self):
        self.put("q", event="1")
        self.deliver(VERIFIED, status=500)
        self.put("q", event="1"), self.deliver()
        self.assertEqual(len(self.sent), 1)
        self.put("q", event="2"), self.put("q", event="3"), self.inbox.take()
        self.inbox.db.close()
        self.inbox = msg.Inbox(self.path)  # simulated crash and restart
        states = [r["state"] for r in self.inbox.db.execute("SELECT state FROM inbox ORDER BY id")]
        self.assertEqual(states, ["uncertain", "uncertain", "pending"])

    def test_full_queue(self):
        for i in range(8):
            self.put("q", event=str(i))
        with self.assertRaises(HTTPException) as raised:
            self.put("q", event="9")
        self.assertEqual(raised.exception.status_code, 503)

    def test_long_messages(self):
        long = {**VERIFIED, "text": "é" * 9000, "claims": []}
        self.put("q", event="1"), self.put("q", "11", "2", "discord", token="t")
        self.deliver(long, long)
        self.assertEqual(sum(len(b["text"]) for u, b in self.sent if "telegram" in u), 9000)
        self.assertLessEqual(len(self.sent[-1][1]["content"]), 2000)

    def test_media_hosts_and_size(self):
        async def fetch(url, data=b"x"):
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=data))) as client:
                return await msg.download(client, url)
        for url in ("http://api.telegram.org/x", "https://127.0.0.1/x", "https://api.telegram.org.evil.test/x", "https://cdn.discordapp.com/x"):
            with self.subTest(url), self.assertRaises(ValueError):
                asyncio.run(fetch(url))
        with self.assertRaises(ValueError):
            asyncio.run(fetch("https://api.telegram.org/x", b"x" * (msg.MAX_MEDIA + 1)))


class FakeTelegram:
    """Answers Bot API calls. `updates` is a list of batches returned by getUpdates."""
    def __init__(self, updates=(), webhook="", status=200):
        self.updates, self.webhook, self.status, self.calls = list(updates), webhook, status, []

    def __call__(self, request):
        method = request.url.path.rsplit("/", 1)[-1]
        if request.url.path.startswith("/file/"):
            return httpx.Response(200, content=b"OGG")
        body = request.content if method == "sendVoice" else json.loads(request.content or b"{}")
        self.calls.append((method, body))
        if self.status != 200:
            return httpx.Response(self.status, json={"ok": False})
        if method == "getUpdates" and not self.updates:
            raise SystemExit("no more updates")
        result = {"getUpdates": lambda: self.updates.pop(0), "getWebhookInfo": lambda: {"url": self.webhook},
                  "getMe": lambda: {"username": "bot"}, "getFile": lambda: {"file_path": "voice/1.oga"}}.get(method, dict)()
        return httpx.Response(200, json={"ok": True, "result": result})

    def named(self, method):
        return [body for name, body in self.calls if name == method]

    def client(self):
        return httpx.AsyncClient(transport=httpx.MockTransport(self))


class Assistant:
    def __init__(self, **view):
        self.view = {**VERIFIED, "text": "It can be treated.", **view}
        self.asked = []

    def reply(self, text, history, language, session_id, quick):
        self.asked.append((text, list(history), language, session_id, quick))
        return self.view


def update(number, text="q", user=21, **message):
    return {"update_id": number, "message": {"from": {"id": user, "language_code": "en"},
            "chat": {"id": user, "type": "private"}, "text": text, **message}}


class TelegramAgents(Base):
    def answer(self, assistant):
        fake = FakeTelegram()

        async def run():
            async with fake.client() as client:
                while row := self.inbox.take():
                    await msg.process(self.inbox, client, row, assistant)
        asyncio.run(run())
        return fake

    def queue(self, *updates):
        for item in updates:
            if event := msg.telegram_event(item):
                self.inbox.add("telegram", *event)

    def test_text_uses_agents_and_remembers_the_conversation(self):
        assistant = Assistant()
        self.queue(update(1, "What is asthma?"), update(2, "And what should I do?"), update(3, "Hello", user=22))
        sent = self.answer(assistant).named("sendMessage")
        self.assertEqual(sent[0]["text"], "It can be treated.\n\n📄 Asthme (OMS / WHO, 2024)\nhttps://www.who.int/asthma")
        first, second, other = assistant.asked
        self.assertEqual((first[2], second[1]), ("en", [("What is asthma?", "It can be treated.")]))
        self.assertEqual((other[1], first[4]), ([], False))      # nobody shares history, and our own model writes first
        self.assertRegex(first[3], r"^[0-9a-f]{32}$")            # a random ID: traces never carry the Telegram one
        self.queue(update(4, "/reset"), update(5, "Again?"))
        self.answer(assistant)
        self.assertEqual(assistant.asked[-1][1], [])

    def test_voice_message_gets_text_and_voice(self):
        assistant = Assistant()
        self.queue(update(1, "", voice={"file_id": "f", "duration": 4}))
        with mock.patch.object(msg, "hear", lambda data, current: ("What is asthma?", "en")), \
             mock.patch.object(msg, "speak", lambda text, language: (f"{language}:{text}".encode(), 1.5)):
            fake = self.answer(assistant)
        self.assertIn("🎤 « What is asthma? »", fake.named("sendMessage")[0]["text"])
        self.assertIn(b"en:It can be treated.", fake.named("sendVoice")[0])

    def test_call_button_only_while_calls_are_open(self):
        self.queue(update(1, "/call"))
        self.assertEqual(self.answer(Assistant()).named("sendMessage")[0]["text"], msg.CHAT["no_call"]["en"])
        self.inbox.call_url = "https://abc.trycloudflare.com/"
        self.queue(update(2, "/call"))
        button = self.answer(Assistant()).named("sendMessage")[0]["reply_markup"]["inline_keyboard"][0][0]
        self.assertEqual(button["web_app"], {"url": self.inbox.call_url})

    def test_unusable_voice_messages(self):
        assistant = Assistant()
        self.queue(update(1, "", voice={"file_id": "f", "duration": 99}), update(2, "", voice={"file_id": "f", "duration": 2}))
        with mock.patch.object(msg, "hear", lambda data, current: ("", current)):
            texts = [body["text"] for body in self.answer(assistant).named("sendMessage")]
        self.assertEqual(texts, [msg.CHAT["too_long"]["en"], msg.CHAT["unheard"]["en"]])
        self.assertEqual(assistant.asked, [])

    def test_photos_are_never_downloaded(self):
        assistant = Assistant()
        self.queue(update(1, "", caption="What is this rash?", photo=[{"file_id": "small"}, {"file_id": "large"}]))
        fake = self.answer(assistant)
        self.assertEqual((fake.named("sendMessage")[0]["text"], fake.named("getFile"), assistant.asked), (msg.CHAT["photo"]["en"], [], []))

    def test_real_audio_round_trip(self):
        import io, wave
        import numpy as np
        import speech
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setnchannels(1), wav.setsampwidth(2), wav.setframerate(22050)
            wav.writeframes((np.sin(np.arange(22050) / 20) * 9000).astype("<i2").tobytes())
        ogg = speech.encode_voice(output.getvalue())
        self.assertTrue(ogg.startswith(b"OggS") and b"OpusHead" in ogg[:100])
        self.assertAlmostEqual(len(speech.decode_audio(ogg)) / 2 / speech.INPUT_RATE, 1, delta=0.1)


class WhatsApp(Base):
    """Voice messages and setup against an imitation of Meta's API."""

    def meta(self, status=200):
        self.calls = []

        def answer(request):
            path = request.url.path
            self.calls.append((request.method, request.url.host, path, request.content, request.headers.get("authorization")))
            if status != 200:
                return httpx.Response(status, json={"error": {"message": "wa-secret"}})
            if request.url.host == "lookaside.fbsbx.com":
                return httpx.Response(200, content=b"OGG")
            return httpx.Response(200, json={"id": "900", "url": "https://lookaside.fbsbx.com/x", "display_phone_number": "+1 555", "verified_name": "Test Number"})
        return httpx.AsyncClient(transport=httpx.MockTransport(answer))

    def run_one(self, assistant, **payload):
        self.inbox.add("whatsapp", "m1", {"user": "31", "chat": "31", "text": "", "media": None, "message": "m1", **payload})

        async def run():
            async with self.meta() as client:
                await msg.process(self.inbox, client, self.inbox.take(), assistant)
        asyncio.run(run())
        return [json.loads(body) for _, _, path, body, _ in self.calls if path.endswith("/messages")]

    def test_voice_message_gets_text_and_voice(self):
        with mock.patch.object(msg, "hear", lambda data, current: ("What is asthma?", "en")), \
             mock.patch.object(msg, "speak", lambda text, language: (b"VOICE", 1.5)):
            typing, _, text, voice = self.run_one(Assistant(), voice={"id": "55", "seconds": 0})
        self.assertEqual((typing["status"], typing["message_id"]), ("read", "m1"))
        self.assertIn("🎤 « What is asthma? »", text["text"]["body"])
        self.assertEqual(voice["audio"], {"id": "900", "voice": True})
        self.assertTrue(any(b"VOICE" in body for _, _, path, body, _ in self.calls if path.endswith("/77/media")))
        self.assertEqual({auth for *_, auth in self.calls}, {"Bearer wa-secret"})

    def test_long_voice_message_is_refused(self):
        import speech
        with mock.patch.object(speech, "decode_audio", lambda data: bytes(2 * speech.INPUT_RATE * 40)):
            replies = self.run_one(assistant := Assistant(), voice={"id": "55", "seconds": 0})
        self.assertEqual((replies[-1]["text"]["body"], assistant.asked), (msg.CHAT["too_long"]["fr"], []))

    def test_address_is_registered_or_explained(self):
        for status, expected in ((200, True), (400, False)):
            async def run():
                async with self.meta(status) as client:
                    return await whatsapp_bot.connect(client, "https://x.test/", tries=0)
            self.assertEqual(asyncio.run(run()), expected)
            self.assertEqual(json.loads(self.calls[-1][3])["webhook_configuration"], {"override_callback_uri": "https://x.test/webhooks/whatsapp", "verify_token": "verify"})

    def setup_with(self, tester, status=200):
        saved, client = {}, self.meta(status)
        with mock.patch("builtins.input", side_effect=["1234567890", tester]), mock.patch.object(whatsapp_bot, "getpass", side_effect=["t" * 60, "a" * 32]), \
             mock.patch.object(whatsapp_bot, "save", saved.update), mock.patch.object(whatsapp_bot.httpx, "AsyncClient", lambda **kw: client), mock.patch("builtins.print") as shown:
            try:
                asyncio.run(whatsapp_bot.setup())
            except SystemExit as exc:
                shown(str(exc))
        self.assertNotIn("t" * 60, str(shown.call_args_list))
        return saved

    def test_setup(self):
        self.assertEqual(self.setup_with("+212 600-000-000")["MAINTIDOC_WHATSAPP_ALLOWED_USERS"], "31,212600000000")
        self.assertNotIn("MAINTIDOC_WHATSAPP_ALLOWED_USERS", self.setup_with(""))   # no number is ever assumed
        self.assertEqual(self.setup_with("12"), {})
        self.assertEqual(self.setup_with("", status=401), {})


class TelegramPolling(Base):
    def poll(self, fake):
        async def run():
            async with fake.client() as client:
                await telegram_bot.poll(self.inbox, client)
        with self.assertRaises(SystemExit) as raised:
            asyncio.run(run())
        return str(raised.exception)

    def test_messages_are_stored_before_they_are_acknowledged(self):
        fake = FakeTelegram([[update(7), update(8, user=5), {"update_id": 9}], [update(7)]])
        self.poll(fake)
        self.assertEqual([body["offset"] for body in fake.named("getUpdates")], [0, 10, 8])
        self.assertEqual(self.inbox.db.execute("SELECT count(*) FROM inbox").fetchone()[0], 1)

    def test_full_queue_leaves_messages_with_telegram(self):
        fake = FakeTelegram([[update(n) for n in range(1, 11)]])
        with mock.patch.object(telegram_bot.asyncio, "sleep", mock.AsyncMock()):
            self.poll(fake)
        self.assertEqual(fake.named("getUpdates")[-1]["offset"], 9)

    def test_refused_token_stops_without_showing_it(self):
        message = self.poll(FakeTelegram(status=401))
        self.assertIn("setup", message)
        self.assertNotIn("bot-secret", message)

    def test_bot_keeps_working_when_calls_cannot_open(self):
        fake = FakeTelegram()

        async def run():
            async with fake.client() as client:
                await telegram_bot.serve_calls(None, self.inbox, client)
        with mock.patch.object(telegram_bot, "cloudflared", return_value=None), mock.patch("builtins.print"):
            asyncio.run(run())
        # No address, then one that never answers, then one that works and is lost: each time, it tries again.
        stop, tunnels, shown = asyncio.Event(), [mock.Mock(), mock.Mock()], []

        async def lost(*_):
            shown.append(self.inbox.call_url)
            stop.set()
        with mock.patch.object(telegram_bot, "cloudflared", return_value="x"), mock.patch.object(telegram_bot, "RETRY_SECONDS", 0.01), \
             mock.patch.object(telegram_bot, "open_tunnel", side_effect=[RuntimeError("no address"), *((t, "https://abc.trycloudflare.com") for t in tunnels)]), \
             mock.patch.object(telegram_bot, "reachable", mock.AsyncMock(side_effect=[False, True])), mock.patch.object(telegram_bot, "until_lost", lost), \
             mock.patch.object(telegram_bot, "socket", mock.MagicMock()) as probe, mock.patch("uvicorn.Server") as server, mock.patch("builtins.print"):
            probe.socket.return_value.__enter__.return_value.connect_ex.return_value = 1
            server.return_value.serve = stop.wait
            asyncio.run(run())
        for tunnel in tunnels:
            tunnel.terminate.assert_called_once()
        self.assertEqual(shown, ["https://abc.trycloudflare.com/"])
        self.assertEqual([body["menu_button"]["type"] for body in fake.named("setChatMenuButton")], ["web_app"] * 2 + ["default"] * 2)  # two allowed people
        self.assertEqual(self.inbox.call_url, "")

    def test_a_bot_in_use_elsewhere_is_left_alone(self):
        async def run():
            async with FakeTelegram(webhook="https://example.test").client() as client:
                await telegram_bot.check(client)
        with self.assertRaises(SystemExit):
            asyncio.run(run())

    def test_only_the_person_with_the_code_is_paired(self):
        fake = FakeTelegram([[update(1, "000000", user=5), update(2, "123456", user=21)], []])

        async def run():
            async with fake.client() as client:
                return await telegram_bot.pair(client, "123456")
        self.assertEqual(asyncio.run(run())["id"], 21)

    def test_settings_file_keeps_other_lines(self):
        path = self.path.with_name("env")
        path.write_bytes(b"A=1\r\nMAINTIDOC_TELEGRAM_BOT_TOKEN=\r\n# note\r\nB=2")
        telegram_bot.save({"MAINTIDOC_TELEGRAM_BOT_TOKEN": "1:x\\1", "NEW": "3"}, path)
        self.assertEqual(path.read_bytes(), b"A=1\r\nMAINTIDOC_TELEGRAM_BOT_TOKEN=1:x\\1\r\n# note\r\nB=2\r\nNEW=3\r\n")


if __name__ == "__main__":
    unittest.main()

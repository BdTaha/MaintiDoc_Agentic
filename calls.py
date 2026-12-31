"""Local voice and face calls over one WebSocket, answered by the health agents.

Answers come from our health pages. Nothing said in a call is stored by this service.
Alone, it only serves this computer. The Telegram bot can also serve it at a public address, as a page inside Telegram:
every call must then prove that it comes from an allowed Telegram account.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
from contextlib import asynccontextmanager
import json
import logging
import os
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import parse_qsl, urlparse
import uuid

from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocketDisconnect

import agents
import answers
import conversation
import languages
import speech

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
LOG = logging.getLogger("maintidoc.calls")
PORT = int(os.getenv("MAINTIDOC_CALL_PORT", "8504"))
ORIGINS = {f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"}
MAX_AUDIO = speech.INPUT_RATE * 2 * speech.MAX_UTTERANCE_SECONDS
MAX_QUESTION = 1000
IDLE_SECONDS = 600
SIGN_IN_SECONDS = 10
PASS_SECONDS = 3600        # how long the identity given by Telegram stays valid
PATIENCE_SECONDS = 4.0     # say something if a reply takes longer than this
RESET_WORDS = {"/reset", "recommencer", "recommence", "recommencez", "start over", "ابدأ من جديد"}
# A thread cannot be cancelled when a caller hangs up, so inference is serialized process-wide.
INFERENCE = threading.Lock()


def wait_for_model(state, warm, pause=3):
    """The two windows can be started in any order: keep trying until the local model answers."""
    while True:
        try:
            warm()
            state.error = ""
            return
        except RuntimeError as exc:
            state.error = str(exc)  # shown to callers while the status stays "loading"
            time.sleep(pause)


def prepare_models(state):
    """Load everything once at startup so that the first caller does not wait for it."""
    try:
        from answers import warm_model
        from storage import VectorStore
        with VectorStore().connection() as conn:
            if conn.execute("SELECT to_regclass('health_passages') AS ready").fetchone()["ready"] is None:
                raise RuntimeError("Indexez les pages de santé avant de lancer les appels (python health.py index).")
        speech.load_recognizer()
        wait_for_model(state, warm_model)
        state.assistant = agents.Orchestrator()
        state.assistant.prime()
        for language in languages.NAMES:
            for key in ("greeting", "waiting"):
                text = languages.say(key, language)
                state.clips[language, text] = speech.synthesize(text, language)
        state.status = "ready"
    except Exception as exc:
        LOG.warning("Preparation failed (%s)", type(exc).__name__)
        state.status = "error"
        state.error = str(exc) if isinstance(exc, RuntimeError) else f"Préparation impossible ({type(exc).__name__})."


def telegram_user(data, token, now=None):
    """The user ID signed by Telegram for this bot, or "". https://core.telegram.org/bots/webapps"""
    try:
        pairs = parse_qsl(data, keep_blank_values=True, strict_parsing=True)
        fields = dict(pairs)
        if len(fields) != len(pairs):
            return ""
        given = fields.pop("hash")
        key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        lines = "\n".join(f"{name}={fields[name]}" for name in sorted(fields))
        if not hmac.compare_digest(given.encode(), hmac.new(key, lines.encode(), hashlib.sha256).hexdigest().encode()):
            return ""
        age = (now or time.time()) - int(fields["auth_date"])
        return str(json.loads(fields["user"])["id"]) if -60 < age < PASS_SECONDS else ""
    except (KeyError, TypeError, ValueError):
        return ""


class Gate:
    """Who may call through the public address."""

    def __init__(self, public, token, allowed):
        self.public, self.token, self.allowed = public.rstrip("/"), token, allowed
        self.passes = {}        # lets the same person continue in a normal browser if Telegram blocks the microphone
        self.waiting = 0

    def admit(self, event):
        """The user ID, or "" for a stranger."""
        now = time.monotonic()
        self.passes = {key: value for key, value in self.passes.items() if value[1] > now}
        user = telegram_user(str(event.get("telegram", "")), self.token) or self.passes.get(str(event.get("pass", "")), ("", 0))[0]
        return user if user and self.allowed(user) else ""

    def new_pass(self, user):
        value = secrets.token_urlsafe(32)
        self.passes[value] = (user, time.monotonic() + PASS_SECONDS)
        return value

    async def check(self, socket):
        """The first message must prove who is calling. It is not put in the address, which could be logged."""
        if self.waiting >= 20:
            return ""
        self.waiting += 1
        try:
            event = json.loads(await asyncio.wait_for(socket.receive_text(), SIGN_IN_SECONDS))
            return self.admit(event) if isinstance(event, dict) and event.get("type") == "sign_in" else ""
        except (asyncio.TimeoutError, WebSocketDisconnect, KeyError, ValueError):
            return ""
        finally:
            self.waiting -= 1


class Call:
    def __init__(self, socket):
        self.socket = socket
        self.state = socket.app.state
        self.turn = None
        self.closed = False
        chosen = socket.query_params.get("lang", "")
        self.fixed = chosen if chosen in languages.NAMES else None  # None: detect at every sentence
        hint = socket.query_params.get("last", "")  # language of the previous call from this browser
        self.language = self.fixed or (hint if hint in languages.NAMES else languages.DEFAULT)
        self.heard_before = hint in languages.NAMES
        self.id = uuid.uuid4().hex
        self.history = []       # (caller, assistant) turns, kept only for this call
        self.before = []        # the same, before the last question: a corrected question replaces it
        self.stop = threading.Event()

    async def send(self, kind, **data):
        if not self.closed:
            await self.socket.send_json({"type": kind, **data})

    async def say(self, text, language=None):
        language = language or self.language
        clip = self.state.clips.get((language, text)) or await asyncio.to_thread(speech.synthesize, text, language)
        wav, cues, duration = clip
        await self.send("audio", text=text, wav=base64.b64encode(wav).decode("ascii"),
                        cues=cues, step=speech.CUE_SECONDS, duration=duration)

    async def hear(self, pcm):
        await self.send("state", value="transcribing")
        text, language = await asyncio.to_thread(speech.transcribe, pcm, self.fixed,
                                                 self.language if self.heard_before else None)
        if not text:
            await self.send("state", value="listening")
            return
        self.language, self.heard_before = language, True
        await self.respond(text)

    def converse(self, text, language, stop):
        answers.STOP.set(stop)  # only in this thread's own context
        with INFERENCE:
            if stop.is_set():
                raise answers.Stopped
            return self.state.assistant.reply(text, self.history, language, self.id)

    def prime(self):
        """Reload the model while the greeting plays, if it was unloaded."""
        try:
            with INFERENCE:
                self.state.assistant.prime()
        except Exception as exc:
            LOG.warning("Priming failed (%s)", type(exc).__name__)

    async def patience(self, language):
        await asyncio.sleep(PATIENCE_SECONDS)
        await self.say(languages.say("waiting", language))

    async def respond(self, text):
        language, self.before, self.stop = self.language, self.history, threading.Event()
        await self.send("heard", text=text, language=language)
        if text.strip().casefold().rstrip(".!") in RESET_WORDS:
            self.history = []
            await self.send("answer", status="reset", text=languages.say("reset", language), claims=[], language=language)
            await self.say(languages.say("reset", language))
            await self.send("state", value="listening")
            return
        await self.send("state", value="thinking")
        waiting = asyncio.create_task(self.patience(language))
        started = time.monotonic()
        try:
            view = await asyncio.to_thread(self.converse, text, language, self.stop)
        except Exception as exc:
            LOG.warning("Assistant failed (%s)", type(exc).__name__)
            view = {"status": "failed", "text": languages.say("failed", language), "claims": [],
                    "language": language, "voice": language}
        finally:
            waiting.cancel()
        if view["status"] != "failed":
            self.history = [*self.history, (text, view["text"])][-conversation.MAX_TURNS:]
        await self.send("answer", **view, seconds=round(time.monotonic() - started, 1))
        # One clip per claim lets speech start before the whole answer is synthesized.
        for part in [claim["text"] for claim in view["claims"]] or [view["text"]]:
            for sentence in conversation.sentences(part):
                await self.say(sentence, view["voice"])
        await self.send("state", value="listening")

    async def edit(self):
        """The caller corrects the last question: drop its answer and wait for the new text."""
        self.stop.set()
        if self.busy:
            self.turn.cancel()
            await asyncio.wait([self.turn])
        self.history = self.before
        await self.send("state", value="editing")

    def start(self, coroutine):
        async def guarded():
            try:
                await coroutine
            except Exception as exc:
                LOG.warning("Call turn failed (%s)", type(exc).__name__)
                if not self.closed:
                    await self.send("error", text="Incident pendant l’appel. Réessayez.")
                    await self.send("state", value="listening")
        self.turn = asyncio.create_task(guarded())

    @property
    def busy(self):
        return self.turn is not None and not self.turn.done()

    async def receive(self, message):
        if (data := message.get("bytes")) is not None:
            if len(data) > MAX_AUDIO or len(data) % 2:
                await self.send("error", text="Phrase trop longue. Reformulez plus brièvement.")
            elif not self.busy:  # speech heard while an answer is being prepared is ignored
                self.start(self.hear(data))
            return
        try:
            event = json.loads(message.get("text") or "")
            kind = event["type"]
        except (ValueError, KeyError, TypeError):
            await self.send("error", text="Message invalide.")
            return
        if kind == "text":
            text = str(event.get("text", "")).strip()
            if not text or len(text) > MAX_QUESTION:
                await self.send("error", text=f"Écrivez une question de 1 à {MAX_QUESTION} caractères.")
            elif self.busy:
                await self.send("error", text="Une réponse est déjà en préparation.")
            else:
                self.language = self.fixed or languages.detect(text, self.language)
                self.start(self.respond(text))
        elif kind == "edit":
            await self.edit()
        elif kind == "resume":  # nothing to correct after all
            if not self.busy:
                await self.send("state", value="listening")
        elif kind == "language":
            chosen = event.get("value")
            self.fixed = chosen if chosen in languages.NAMES else None
            self.language = self.fixed or self.language
        else:
            await self.send("error", text="Message invalide.")


async def call(socket):
    # Browsers always send Origin. Refuse other sites that try to reach this local service.
    state = socket.app.state
    gate = state.gate
    if socket.headers.get("origin") not in ({gate.public} if gate else ORIGINS):
        await socket.close(1008)
        return
    await socket.accept()
    user = ""
    if gate and not (user := await gate.check(socket)):
        try:
            await socket.send_json({"type": "unavailable", "text": "Appel réservé. Fermez cette page et rouvrez-la avec le bouton « Appel » de votre bot Telegram."})
            await socket.close(1008)
        except (RuntimeError, WebSocketDisconnect):
            pass  # already gone
        return
    if state.status != "ready":
        await socket.send_json({"type": "unavailable", "text": getattr(state, "error", "") or
                                "Les modèles se chargent encore. Rappelez dans un instant."})
        await socket.close(1013)
        return
    if state.active:
        await socket.send_json({"type": "unavailable", "text": "Un autre appel est déjà en cours."})
        await socket.close(1013)
        return
    state.active = True
    current = Call(socket)
    threading.Thread(target=current.prime, daemon=True).start()
    try:
        await current.send("ready", **({"pass": gate.new_pass(user)} if gate else {}))
        await current.send("answer", status="greeting", text=languages.say("greeting", current.language),
                           claims=[], language=current.language)
        await current.say(languages.say("greeting", current.language))
        await current.send("state", value="listening")
        while True:
            message = await asyncio.wait_for(socket.receive(), timeout=IDLE_SECONDS)
            if message["type"] == "websocket.disconnect":
                break
            await current.receive(message)
    except asyncio.TimeoutError:
        await current.send("unavailable", text="Appel terminé après dix minutes sans activité.")
        await socket.close(1000)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        current.closed = True
        current.stop.set()
        if current.busy:
            current.turn.cancel()
        state.active = False


async def health(request):
    state = request.app.state
    if state.gate:
        return JSONResponse({"status": state.status})
    return JSONResponse({"status": state.status, "error": state.error, "in_call": state.active})


async def index(request):
    # In Telegram, the page runs in Telegram's own window and uses its script.
    gate = request.app.state.gate
    scripts, frames, sockets = ("'self' https://telegram.org", "https://web.telegram.org", f"'self' wss://{urlparse(gate.public).netloc}") if gate else ("'self'", "'none'", "'self'")
    return FileResponse(ROOT / "web" / "call.html", headers={
        "Content-Security-Policy": f"default-src 'self'; script-src {scripts}; style-src 'self'; img-src 'self' blob: data:; "
                                   f"media-src 'self' blob:; connect-src {sockets}; frame-ancestors {frames}",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-cache"})


def create_app(prepare=prepare_models, gate=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.gate = gate
        app.state.clips = {}
        app.state.assistant = None
        app.state.status, app.state.error, app.state.active = "loading", "", False
        threading.Thread(target=prepare, args=(app.state,), daemon=True).start()
        yield

    return Starlette(lifespan=lifespan, routes=[
        Route("/", index), Route("/health", health),
        WebSocketRoute("/ws", call), Mount("/static", StaticFiles(directory=ROOT / "web")),
    ], middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", *(["*.trycloudflare.com"] if gate else [])])])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(), host="127.0.0.1", port=PORT, access_log=False, workers=1,
                ws_max_size=2_500_000)

"""Call protocol checks with stub speech and answers. No model, microphone or network."""
import hashlib
import hmac
import json
import threading
import time
from types import SimpleNamespace
import unittest
from unittest import mock
from urllib.parse import urlencode

from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import tests  # noqa: F401
import calls
import languages
import speech
from tests.test_messaging import VERIFIED

ORIGIN = {"origin": "http://127.0.0.1:8504"}


class CallCase(unittest.TestCase):
    def setUp(self):
        self.asked, self.results = [], []

        case = self

        class Stub:
            def prime(self):
                pass

            def reply(self, text, history, language, session_id):
                case.asked.append((text, len(history), language))
                result = case.results.pop(0)
                if isinstance(result, Exception):
                    raise result
                return {**result, "language": language, "voice": language}

        def ready(state):
            state.assistant, state.status = Stub(), "ready"
        for name, value in (("synthesize", lambda text, language="fr": (b"wav", [[0, 0]], 0.1)), ("transcribe", lambda pcm, language=None, current=None: ("Quels signes ?" if any(pcm) else "", language or "fr"))):
            patch = mock.patch.object(speech, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.ready = ready

    def client(self, prepare=None):
        client = TestClient(calls.create_app(prepare or self.ready), base_url="http://127.0.0.1:8504")
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        return client

    @staticmethod
    def until(socket, value="listening"):
        events = []
        while not events or events[-1].get("value") != value:
            events.append(socket.receive_json())
        return events


class Calls(CallCase):
    def test_other_sites_and_hosts_are_refused(self):
        client = self.client()
        for headers in ({}, {"origin": "https://evil.test"}):
            with self.assertRaises(WebSocketDisconnect), client.websocket_connect("ws://127.0.0.1:8504/ws", headers=headers):
                pass
        self.assertEqual(client.get("/", headers={"host": "evil.test"}).status_code, 400)

    def test_spoken_question_gets_spoken_cited_answer(self):
        self.results = [VERIFIED]
        with self.client().websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            greeting = self.until(socket)
            self.assertIn("audio", [e["type"] for e in greeting])
            socket.send_bytes(b"\x01\x00" * 8000)
            events = self.until(socket)
        self.assertEqual([e["text"] for e in events if e["type"] == "heard"], ["Quels signes ?"])
        answer = next(e for e in events if e["type"] == "answer")
        self.assertEqual((answer["status"], answer["claims"][0]["sources"][0]["title"]), ("verified", "Asthme"))
        self.assertEqual([e["text"] for e in events if e["type"] == "audio"], ["Oui.", "Il se soigne."])

    def test_silence_never_reaches_the_assistant(self):
        with self.client().websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            self.until(socket)
            socket.send_bytes(bytes(16000))
            self.assertEqual([e["type"] for e in self.until(socket)], ["state", "state"])
        self.assertEqual(self.asked, [])

    def test_history_language_and_reset(self):
        self.results = [VERIFIED] * 4
        with self.client().websocket_connect("ws://127.0.0.1:8504/ws?last=en", headers=ORIGIN) as socket:
            self.until(socket)
            for text in ("What is asthma?", "Is it serious?", "/reset", "Quels sont les signes ?"):
                socket.send_json({"type": "text", "text": text})
                self.until(socket)
            socket.send_json({"type": "language", "value": "ar"})
            socket.send_json({"type": "text", "text": "ok"})
            self.until(socket)
        self.assertEqual(self.asked, [("What is asthma?", 0, "en"), ("Is it serious?", 1, "en"), ("Quels sont les signes ?", 0, "fr"), ("ok", 1, "ar")])

    def test_correcting_a_question(self):
        """During the search, then after the answer: the wrong question must leave no answer and no memory."""
        started, stopped = threading.Event(), []

        def slow(text, history, language, session_id):
            self.asked.append((text, len(history), language))
            if text == "wrong":
                started.set()
                stopped.append(calls.answers.STOP.get().wait(5))
                raise calls.answers.Stopped
            return {**VERIFIED, "language": language, "voice": language}
        client = self.client()
        client.app.state.assistant.reply = slow
        with client.websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            self.until(socket)
            socket.send_json({"type": "text", "text": "wrong"})
            started.wait(5)
            socket.send_json({"type": "edit"})
            self.assertNotIn("answer", [e["type"] for e in self.until(socket, "editing")])
            socket.send_json({"type": "text", "text": "right"})
            self.assertIn("answer", [e["type"] for e in self.until(socket)])
            socket.send_json({"type": "edit"})
            self.until(socket, "editing")
            socket.send_json({"type": "text", "text": "better"})
            self.until(socket)
            socket.send_json({"type": "text", "text": "next"})
            self.until(socket)
            socket.send_json({"type": "edit"})
            self.until(socket, "editing")
            socket.send_json({"type": "resume"})
            self.until(socket)
        self.assertEqual(([(text, turns) for text, turns, _ in self.asked], stopped), ([("wrong", 0), ("right", 0), ("better", 0), ("next", 1)], [True]))

    def test_a_dropped_answer_stops_the_model(self):
        class Client:
            closed = False

            def chat(self, stream=False, **request):
                def words():
                    try:
                        for word in ("a", "b", "c"):
                            yield SimpleNamespace(message=SimpleNamespace(content=word), done_reason="stop")
                            if word == "b" and request.get("drop"):
                                stop.set()
                    finally:
                        self.closed = True
                return words() if stream else "whole"
        stop, client = threading.Event(), Client()
        self.assertEqual(calls.answers.chat(client), "whole")
        token = calls.answers.STOP.set(stop)
        self.addCleanup(calls.answers.STOP.reset, token)
        self.assertEqual(calls.answers.chat(client).message.content, "abc")
        client.closed = False
        for _ in range(2):  # stopped in the middle, then before starting
            with self.assertRaises(calls.answers.Stopped):
                calls.answers.chat(client, drop=True)
        self.assertTrue(client.closed)

    def test_failures_reveal_nothing(self):
        self.results = [ValueError("détail interne"), RuntimeError("détail interne")]
        with self.client().websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            self.until(socket)
            for _ in range(2):
                socket.send_json({"type": "text", "text": "q"})
                events = self.until(socket)
                self.assertNotIn("détail interne", str(events))
                self.assertIn(languages.say("failed", "fr"), [e.get("text") for e in events])

    def test_invalid_input(self):
        with self.client().websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            self.until(socket)
            socket.send_bytes(b"\x01" * 3)
            socket.send_bytes(b"\x01" * (calls.MAX_AUDIO + 2))
            socket.send_text("[]")
            for event in ({"type": "text", "text": "x" * 1001}, {"type": "photo"}, {"type": "create_ticket"}):
                socket.send_json(event)
            self.assertEqual([socket.receive_json()["type"] for _ in range(6)], ["error"] * 6)
        self.assertEqual(self.asked, [])

    def test_one_call_at_a_time_and_line_is_freed(self):
        client = self.client()
        with client.websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            self.until(socket)
            with client.websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as second:
                self.assertEqual(second.receive_json()["type"], "unavailable")
        with client.websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            self.assertEqual(socket.receive_json()["type"], "ready")

    def test_calls_wait_for_models(self):
        with self.client(prepare=lambda state: None).websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            self.assertEqual(socket.receive_json()["type"], "unavailable")


def signed(user=21, token="1:bot", age=0, **extra):
    """What Telegram gives to a page opened from the bot."""
    fields = {"auth_date": str(int(time.time() - age)), "query_id": "q", "user": json.dumps({"id": user, "first_name": "Zoé & Co"}), **extra}
    key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(key, "\n".join(f"{k}={fields[k]}" for k in sorted(fields)).encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


class InsideTelegram(CallCase):
    PUBLIC = "https://abc.trycloudflare.com"

    def setUp(self):
        super().setUp()
        gate = calls.Gate(self.PUBLIC, "1:bot", {"21"}.__contains__)
        self.web = TestClient(calls.create_app(self.ready, gate), base_url=self.PUBLIC)
        self.web.__enter__()
        self.addCleanup(self.web.__exit__, None, None, None)

    def first(self, message, origin=PUBLIC):
        with self.web.websocket_connect("wss://abc.trycloudflare.com/ws", headers={"origin": origin}) as socket:
            socket.send_text(message if isinstance(message, str) else json.dumps(message))
            return socket.receive_json()

    def test_only_an_allowed_signed_account_gets_in(self):
        good = signed()
        self.assertEqual(self.first({"type": "sign_in", "telegram": good})["type"], "ready")
        for name, data in (("stranger", signed(user=5)), ("another bot", signed(token="2:other")), ("expired", signed(age=calls.PASS_SECONDS + 5)), ("future", signed(age=-600)),
                           ("changed user", good.replace("21", "22", 1)), ("no hash", good.split("&hash")[0]), ("repeated field", good + "&user=5"), ("empty", ""), ("nonsense", "a=b&hash=é")):
            with self.subTest(name):
                self.assertEqual(self.first({"type": "sign_in", "telegram": data})["type"], "unavailable")
        for message in ("not json", "[]", "3", {"type": "text", "text": "hello"}, {"type": "sign_in"}, {"type": "sign_in", "pass": "x"}, {"type": "sign_in", "telegram": None}):
            self.assertEqual(self.first(message)["type"], "unavailable")
        self.assertEqual(self.asked, [])

    def test_the_pass_works_in_a_browser_and_expires(self):
        given = self.first({"type": "sign_in", "telegram": signed()})["pass"]
        self.assertEqual(self.first({"type": "sign_in", "pass": given})["type"], "ready")
        with mock.patch.object(calls.time, "monotonic", return_value=time.monotonic() + calls.PASS_SECONDS + 1):
            self.assertEqual(self.first({"type": "sign_in", "pass": given})["type"], "unavailable")

    def test_other_sites_and_silent_visitors(self):
        for origin in ("https://evil.test", "http://127.0.0.1:8504"):
            with self.assertRaises(WebSocketDisconnect):
                self.first({"type": "sign_in", "telegram": signed()}, origin)
        with mock.patch.object(calls, "SIGN_IN_SECONDS", 0.05), self.web.websocket_connect("wss://abc.trycloudflare.com/ws", headers={"origin": self.PUBLIC}) as socket:
            self.assertEqual(socket.receive_json()["type"], "unavailable")
        self.assertEqual(self.web.get("/health").json(), {"status": "ready"})
        self.assertIn("frame-ancestors https://web.telegram.org", self.web.get("/").headers["content-security-policy"])

    def test_local_page_needs_no_sign_in_and_stays_closed_to_telegram(self):
        client = self.client()
        self.assertIn("frame-ancestors 'none'", client.get("/").headers["content-security-policy"])
        with client.websocket_connect("ws://127.0.0.1:8504/ws", headers=ORIGIN) as socket:
            self.assertEqual(socket.receive_json(), {"type": "ready"})


class Startup(unittest.TestCase):
    def test_service_recovers_when_the_model_starts_late(self):
        state = mock.Mock()
        warm = mock.Mock(side_effect=[RuntimeError("Lancez le modèle"), RuntimeError("Lancez le modèle"), 0.1])
        calls.wait_for_model(state, warm, pause=0)
        self.assertEqual((warm.call_count, state.error), (3, ""))


class Languages(CallCase):
    def test_chosen_language_sets_greeting(self):
        with self.client().websocket_connect("ws://127.0.0.1:8504/ws?lang=ar", headers=ORIGIN) as socket:
            self.assertIn(languages.say("greeting", "ar"), [e.get("text") for e in self.until(socket)])

    def test_detection(self):
        for text, expected in (("What is asthma?", "en"), ("Que faire contre l'asthme ?", "fr"), ("ما هو الربو؟", "ar"), ("Asthma", "en")):
            self.assertEqual(languages.detect(text, "en"), expected)


class LanguageChoice(unittest.TestCase):
    def pick(self, probabilities, texts, current=None):
        return speech.choose_language(probabilities, lambda name: (texts[name], -0.4), current)

    def test_english_heard_as_mixed_arabic(self):
        texts = {"ar": "هل يمكنك أخبرني more about these documents؟", "en": "Can you tell me more about this document?", "fr": "Quel aliment ?"}
        self.assertEqual(self.pick({"ar": 0.95, "en": 0.04, "fr": 0.01}, texts), (texts["en"], "en"))

    def test_english_words_heard_as_french(self):
        texts = {"fr": "Can you tell me more about this", "en": "Can you tell me more about this?", "ar": "كان"}
        self.assertEqual(self.pick({"fr": 0.95, "en": 0.04, "ar": 0.01}, texts)[1], "en")

    def test_call_language_wins_close_calls_but_can_change(self):
        texts = {"fr": "Que signifie le code ?", "en": "What does the code mean?", "ar": "ما معنى الرمز"}
        self.assertEqual(self.pick({"fr": 0.5, "en": 0.45, "ar": 0.05}, texts, "en")[1], "en")
        self.assertEqual(self.pick({"fr": 0.99, "en": 0.005, "ar": 0.005}, texts, "en")[1], "fr")


class SpokenText(unittest.TestCase):
    def test_names_and_acronyms(self):
        self.assertEqual(speech.normalize("Bonjour Minty Dock, la tension du sang ?"), "Bonjour MaintiDoc, la tension du sang ?")
        self.assertNotRegex(speech.spoken_text("MaintiDoc وفيروس HIV", "ar"), "[A-Za-z]")
        self.assertEqual(speech.spoken_text("et/ou"), "et ou ou")


if __name__ == "__main__":
    unittest.main()

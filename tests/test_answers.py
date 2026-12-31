"""The model call and tracing. Every model reply is stubbed and nothing leaves this computer."""
import os
import unittest
from unittest import mock

import httpx

import tests  # noqa: F401
import agents
import answers

MARKER = "TEXTE-PRIVE"


class Sentences(unittest.TestCase):
    def test_only_a_cut_sentence_is_dropped(self):
        for text, kept in (("Oui. Mais il fau", "Oui."), ("نعم. هل تريد المزيد؟", "نعم. هل تريد المزيد؟"), ("Sans point", "Sans point")):
            self.assertEqual(answers.complete_sentences(text), kept)


class Grok(unittest.TestCase):
    ENV = {"MAINTIDOC_MODEL_PROVIDER": "xai", "XAI_API_KEY": "cle-secrete-test"}

    def chat(self, **reply):
        with mock.patch.dict(os.environ, self.ENV), mock.patch.object(answers.httpx, "post", **reply) as post:
            try:
                return answers._chat(messages=[{"role": "user", "content": "q"}],
                                     schema={"type": "object"}, max_output_tokens=9), post
            except Exception as exc:
                self.assertNotIn("cle-secrete-test", str(exc))
                raise

    @staticmethod
    def response(code=200, **body):
        return httpx.Response(code, json=body, request=httpx.Request("POST", answers.XAI_RESPONSES_URL))

    def test_only_completed_text_is_returned_and_nothing_is_stored(self):
        output = [{"type": "reasoning", "content": []},
                  {"type": "message", "content": [{"type": "output_text", "text": "{}"}]}]
        text, post = self.chat(return_value=self.response(status="completed", output=output))
        payload = post.call_args.kwargs["json"]
        self.assertEqual((text, payload["store"], payload["text"]["format"]["type"]), ("{}", False, "json_schema"))

    def test_errors_are_safe(self):
        for reply, error in (({"return_value": self.response(401)}, RuntimeError), ({"return_value": self.response(429)}, RuntimeError),
                             ({"return_value": self.response(status="incomplete", output=[])}, RuntimeError),
                             ({"return_value": self.response(status="completed")}, RuntimeError),
                             ({"side_effect": httpx.ReadTimeout("x")}, TimeoutError),
                             ({"side_effect": httpx.ConnectError("x")}, RuntimeError)):
            with self.subTest(reply=str(reply)[:60]), self.assertRaises(error):
                self.chat(**reply)

    def test_missing_key_fails_before_any_request(self):
        with mock.patch.dict(os.environ, {**self.ENV, "XAI_API_KEY": ""}), mock.patch.object(answers.httpx, "post") as post:
            with self.assertRaisesRegex(RuntimeError, "XAI_API_KEY"):
                answers._chat(messages=[], schema={}, max_output_tokens=1)
        post.assert_not_called()

    def test_warm_up_never_contacts_the_cloud(self):
        with mock.patch.dict(os.environ, self.ENV), mock.patch.object(answers, "_client") as client:
            self.assertEqual(answers.warm_model(), 0.0)
        client.assert_not_called()


class Tracing(unittest.TestCase):
    """Intercepted payloads only; nothing reaches LangSmith."""

    def run_traced(self, handler, enabled="true", content="", failure=None):
        real, session = agents.tracing.Client, mock.Mock()
        session.request.side_effect = handler
        agents.tracing.client.cache_clear()
        self.addCleanup(agents.tracing.client.cache_clear)
        plan = agents.Plan(request="talk", search=MARKER)
        with mock.patch.dict(os.environ, {"MAINTIDOC_LANGSMITH_TRACING": enabled, "LANGSMITH_API_KEY": "cle-trace-test", "MAINTIDOC_LANGSMITH_CONTENT": content}), \
             mock.patch.object(agents, "ask", side_effect=[plan, failure or agents.Chat(reply="Bonjour !")]), \
             mock.patch.object(agents.tracing, "Client", lambda **kw: real(session=session, auto_batch_tracing=False, **kw)):
            view = agents.Orchestrator().reply(f"{MARKER} bonjour", [], "fr")
        return view, session.request.call_args_list

    @staticmethod
    def accept(*args, **kwargs):
        reply = mock.Mock(status_code=200, text="{}", content=b"{}")
        reply.json.return_value = {}
        return reply

    def test_traces_are_masked(self):
        for failure in (None, RuntimeError(f"{MARKER} erreur")):
            _, sent = self.run_traced(self.accept, failure=failure)
            for name in ("MaintiDoc agents", "orchestrator", "conversation_agent"):
                self.assertIn(name, repr(sent))
            self.assertNotIn(MARKER, repr(sent))

    def test_full_mode_shows_content_without_secrets(self):
        with mock.patch.dict(os.environ, {"MAINTIDOC_DB_PASSWORD": "mot-de-passe-test"}):
            _, sent = self.run_traced(self.accept, content="full")
            self.assertIn(MARKER, repr(sent))
            value = agents.tracing.scrub({"credential": "x", "text": "a mot-de-passe-test b", "image": b"123", "n": 1, "long": "z" * 9000})
        self.assertEqual((value["credential"], value["text"], value["image"], value["n"]), ("[removed]", "a [removed] b", "[3 bytes removed]", 1))
        self.assertLess(len(value["long"]), 4100)

    def test_disabled_or_unavailable_tracing_keeps_the_answer(self):
        view, sent = self.run_traced(self.accept, enabled="false")
        self.assertEqual((view["text"], sent), ("Bonjour !", []))
        view, _ = self.run_traced(ConnectionError("hors ligne"))
        self.assertEqual(view["text"], "Bonjour !")


if __name__ == "__main__":
    unittest.main()

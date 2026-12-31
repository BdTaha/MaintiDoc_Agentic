"""Routing, sources and refusals of the agents, and the rules of the checker. Models and MCP are stubbed."""
import json
import unittest
from unittest import mock

import tests  # noqa: F401
import agents
import conversation

PAGE = {"passage_id": "p", "topic": "diabetes", "title": "Diabetes", "section": "Symptoms", "url": "https://www.who.int/diabetes", "updated": "2024",
        "content": "Symptoms include feeling very thirsty. Drink within 7 days. Children 12-23 months.", "similarity": 0.8}
GOOD = "Symptoms include feeling very thirsty."


class Routing(unittest.TestCase):
    def ask(self, request, language="en", large=(GOOD,), tuned=(GOOD,), checks=("",), similarity=0.8, quick=True, reply="Hello!"):
        plan = request if isinstance(request, Exception) else agents.Plan(request=request, search="Signs of diabetes?")
        self.checked = mock.Mock(side_effect=list(checks))
        with mock.patch.object(agents, "ask", side_effect=[plan, agents.Chat(reply=reply)]), \
             mock.patch.object(agents, "find_pages", side_effect=similarity if isinstance(similarity, Exception) else None,
                               return_value=[{**PAGE, "similarity": similarity}]) as self.find, \
             mock.patch.object(conversation, "write", side_effect=list(large)) as self.large, \
             mock.patch.object(conversation, "write_tuned", side_effect=list(tuned)) as self.tuned, \
             mock.patch.object(conversation, "check", self.checked):
            return agents.Orchestrator().reply("Its signs?", [], language, "id", quick)

    def test_checked_answer_shows_its_page(self):
        view = self.ask("health")
        self.assertEqual((view["agents"], view["status"], view["text"]), (["research_agent", "health_agent"], "verified", GOOD))
        self.assertEqual(view["claims"][0]["sources"], [{"title": "Diabetes", "url": PAGE["url"], "updated": "2024"}])
        self.assertEqual(self.find.call_args.args, ("en", "Signs of diabetes?"))
        self.tuned.assert_not_called()

    def test_our_model_writes_first_in_messages(self):
        self.ask("health", quick=False)
        self.assertEqual((self.tuned.call_count, self.large.call_count), (1, 0))

    def test_a_rejected_answer_is_rewritten_by_the_fast_model(self):
        view = self.ask("health", large=("Wrong.", GOOD), checks=("bad", ""))
        self.assertEqual((view["status"], self.large.call_args.args[3], self.tuned.called), ("verified", "bad", False))

    def test_the_other_model_takes_over(self):
        for large, checks in (((ValueError("x"),) * 2, ("",)), (("Wrong.",) * 2, ("bad", "bad", ""))):
            view = self.ask("health", large=large, checks=checks)
            self.assertEqual((view["status"], self.tuned.call_count), ("verified", 1))
        self.assertEqual(self.ask("health", tuned=("",), quick=False)["status"], "verified")

    def test_a_call_does_not_wait_when_nothing_is_found(self):
        self.assertEqual((self.ask("health", large=("",))["status"], self.tuned.called), ("not_covered", False))

    def test_unverified_answer_is_never_published(self):
        view = self.ask("health", large=("Wrong one.",) * 2, tuned=("Wrong two.",), checks=("bad",) * 3)
        self.assertEqual((view["status"], view["text"]), ("unsure", agents.tell("unsure", "en")))
        self.assertEqual(view["claims"][0]["sources"][0]["url"], PAGE["url"])

    def test_another_illness_or_no_page_is_not_covered(self):
        other = f"{conversation.OTHER_SUBJECT} (x)"
        self.assertEqual(self.ask("health", large=(GOOD,) * 2, checks=(other,) * 3)["status"], "not_covered")
        view = self.ask("health", similarity=0.3)
        self.assertEqual((view["status"], view["claims"], self.large.called), ("not_covered", [], False))

    def test_personal_question_sends_to_a_professional(self):
        for language in ("fr", "en", "ar"):
            self.assertIn(agents.tell("personal", language), self.ask("personal", language)["text"])

    def test_danger_needs_no_search_and_no_model(self):
        for kind in ("emergency", "crisis"):
            for language in ("fr", "en", "ar"):
                view = self.ask(kind, language)
                self.assertEqual((view["text"], view["agents"]), (agents.tell(kind, language), ["safety_agent"]))
                self.find.assert_not_called()

    def test_dangerous_subjects_always_carry_a_warning(self):
        for question, kind, language in (("Signs of a stroke?", "urgent", "en"), ("Les signes d’un AVC ?", "urgent", "fr"), ("ما أعراض السكتة الدماغية؟", "urgent", "ar"),
                                         ("Is rabies deadly?", "bite", "en"), ("Un chien m’a mordu", "bite", "fr"), ("عضني كلب", "bite", "ar")):
            self.assertIn(agents.tell(kind, language), agents.warnings(question, "Oui.", language))
        for question in ("Signs of diabetes?", "Comment éviter l’asthme ?", "Are mosquito nets useful?", "ما هو الربو؟"):
            self.assertEqual(agents.warnings(question, "", "en"), "")
        self.assertEqual(agents.warnings("Signs of a stroke?", "Call an ambulance.", "en"), "")

    def test_talk_and_outside(self):
        self.assertEqual(self.ask("talk")["text"], "Hello!")
        self.assertEqual(self.ask("talk", reply="Take 500 pills.")["text"], agents.tell("talk", "en"))
        self.assertEqual(self.ask("outside")["text"], agents.tell("outside", "en"))

    def test_failures_stay_polite(self):
        self.assertEqual(self.ask(ValueError("x"))["agents"], ["research_agent", "health_agent"])
        view = self.ask("health", similarity=RuntimeError("secret detail"))
        self.assertEqual((view["status"], view["text"]), ("failed", agents.tell("unavailable", "en")))

    def test_fixed_sentences_exist_in_three_languages(self):
        for texts in agents._T.values():
            self.assertEqual(set(texts), {"fr", "en", "ar"})


class Checker(unittest.TestCase):
    def problem(self, answer, source=PAGE["content"], language="en"):
        return conversation.rule_problem(answer, [{"title": "", "content": source}], language)

    def test_rules(self):
        for answer, source, language, wrong in (
                ("Drink within 7 days.", PAGE["content"], "en", False), ("Drink within 7 weeks.", PAGE["content"], "en", True),
                ("Drink within 9 days.", PAGE["content"], "en", True), ("Between 12 and 23 years.", PAGE["content"], "en", True),
                ("بين 12 و23 عاماً", "(12-23 شهراً)", "ar", True), ("بين ١٢ و٢٣ شهراً", "(12-23 شهراً)", "ar", False),
                ("694000 décès", "694 000 décès", "fr", False), ("Bonjour à vous", "", "en", False), ("نعم بالتأكيد", "", "en", True), ("Yes it is", "", "ar", True),
                ("طفرات BRCA1 وBRCA2 خطيرة جدا على النساء", "BRCA1 BRCA2", "ar", False), ("هذا تConsult مع الطبيب", "", "ar", True), ("اسأل طبيب眼科 العيون", "", "ar", True),
                ("The passages do not say.", "", "en", True), ("Nasal passages swell.", "", "en", False), ("Go to the emergency room.", "An eye infection can be treated.", "en", True), ("Go to the emergency room.", "It is a medical emergency.", "en", False)):
            with self.subTest(answer):
                self.assertEqual(bool(self.problem(answer, source, language)), wrong)

    def test_model_verdict(self):
        verdict = {"asked_about": "a", "pages_about": "b", "same_subject": True, "problem": "none", "supported": True}
        for change, expected in (({}, ""), ({"supported": False, "problem": "obesity"}, "obesity"), ({"same_subject": False}, conversation.OTHER_SUBJECT)):
            with mock.patch.object(conversation.answers, "_chat", return_value=json.dumps({**verdict, **change})):
                result = conversation.check("q", [PAGE], GOOD, "en")
                self.assertTrue(result.startswith(expected) and bool(result) == bool(expected), result)
        with mock.patch.object(conversation.answers, "_chat", return_value="{"):
            self.assertTrue(conversation.check("q", [PAGE], GOOD, "en"))


if __name__ == "__main__":
    unittest.main()

"""The knowledge MCP server over real stdio, on the real index. Needs PostgreSQL; no model."""
import unittest

import tests  # noqa: F401
import mcp_client
from mcp_client import call_knowledge


class Knowledge(unittest.TestCase):
    def test_topics_and_search_in_three_languages(self):
        for language, words in (("fr", "symptômes du diabète"), ("en", "symptoms of diabetes"), ("ar", "أعراض السكري")):
            topics, found = call_knowledge([("list_health_topics", {"language": language}),
                                            ("search_health_pages", {"language": language, "question": words, "embedding": [0.01] * 1024})])
            self.assertGreater(len(topics["topics"]), 50)
            self.assertEqual(len(found["passages"]), 3)
            for row in found["passages"]:
                self.assertTrue(row["url"].startswith("https://www.who.int/") and row["content"] and row["updated"])

    def test_refusals(self):
        for arguments in ({"language": "de"}, {"question": " "}, {"embedding": [0.1]}):
            with self.subTest(arguments), self.assertRaisesRegex(RuntimeError, "Expected fr"):
                call_knowledge([("search_health_pages", {"language": "fr", "question": "q", "embedding": [0.01] * 1024, **arguments})])
        with self.assertRaisesRegex(ValueError, "registered tools"):
            call_knowledge([("create_ticket", {})])

    def test_a_dead_server_is_replaced(self):
        call_knowledge([("list_health_topics", {"language": "fr"})])
        mcp_client._server.broken = True
        self.assertTrue(call_knowledge([("list_health_topics", {"language": "fr"})])[0]["topics"])


if __name__ == "__main__":
    unittest.main()

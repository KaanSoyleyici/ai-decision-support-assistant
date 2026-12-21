"""Exercise the chat with synthetic, in-memory data only."""
import os
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class ChatTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, DEMO_POSTGRES_DSN="", GROQ_API_KEY="", GROQ_MODEL="")
        env.start()
        self.addCleanup(env.stop)
        self.app = AppTest.from_file("app.py", default_timeout=15).run()

    def ask(self, question):
        self.app.chat_input[0].set_value(question).run()
        self.assertFalse(self.app.exception)

    def test_history_and_reset(self):
        app = self.app
        app.button(key="example_0").click().run()
        app.button(key="follow_By region").click().run()
        self.assertEqual(len(app.chat_message), 5)
        self.assertEqual([len(table.value) for table in app.dataframe], [12, 4])
        self.ask("Add people")
        self.assertIn("people", app.session_state["prior"].metrics)
        self.assertEqual(len(app.dataframe), 3)
        next(b for b in app.button if b.label == "New chat").click().run()
        self.assertEqual(len(app.chat_message), 1)
        self.assertNotIn("prior", app.session_state)
        self.assertFalse(app.dataframe)

    def test_failed_request_and_repeated_questions(self):
        self.ask("Show monthly people for Atlas")
        self.ask("Show credits in 2024")
        self.assertIn("interpret", self.app.session_state["messages"][-1][1]["text"])
        self.ask("By region")
        self.ask("By region")
        self.assertEqual(self.app.session_state["prior"].program, "Atlas")
        self.assertEqual(len(self.app.dataframe), 3)
        self.assertEqual(len(self.app.chat_message), 9)


if __name__ == "__main__":
    unittest.main()

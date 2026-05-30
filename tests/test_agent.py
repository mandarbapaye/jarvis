import tempfile
import unittest

from jarvis.agent import JarvisAgent, MessageContext
from jarvis.messaging import parse_twilio_form, twilio_inbound_message, twiml_response
from jarvis.storage import JarvisStore
from jarvis.tools import HouseholdTools


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.store = JarvisStore(f"{self.tempdir.name}/jarvis.sqlite3")
        self.store.initialize()
        self.agent = JarvisAgent(HouseholdTools(self.store))
        self.context = MessageContext(channel="sms", sender="+15551234567")

    def tearDown(self):
        self.tempdir.cleanup()

    def test_add_and_list_grocery_item(self):
        reply = self.agent.handle_message("add milk to grocery list", self.context)
        self.assertEqual(reply.intent, "grocery.add")
        self.assertIn("Added milk", reply.text)

        reply = self.agent.handle_message("what is on the grocery list", self.context)
        self.assertEqual(reply.intent, "grocery.list")
        self.assertIn("milk", reply.text)

    def test_complete_grocery_item(self):
        self.agent.handle_message("we need apples", self.context)
        reply = self.agent.handle_message("bought apples", self.context)
        self.assertEqual(reply.intent, "grocery.complete")
        self.assertIn("Marked apples", reply.text)

    def test_log_chore(self):
        reply = self.agent.handle_message("log chore dishes by Mandar", self.context)
        self.assertEqual(reply.intent, "chores.log")
        self.assertIn("dishes", reply.text)
        self.assertIn("Mandar", reply.text)

    def test_save_and_search_article(self):
        self.agent.handle_message(
            "save article https://example.com/meals Meal planning", self.context
        )
        reply = self.agent.handle_message("find articles meals", self.context)
        self.assertEqual(reply.intent, "articles.search")
        self.assertIn("Meal planning", reply.text)


class MessagingTests(unittest.TestCase):
    def test_twilio_form_parsing(self):
        params = parse_twilio_form(b"From=whatsapp%3A%2B1555&Body=hello&MessageSid=SM1")
        inbound = twilio_inbound_message(params)
        self.assertEqual(inbound.channel, "whatsapp")
        self.assertEqual(inbound.body, "hello")
        self.assertEqual(inbound.external_id, "SM1")

    def test_twiml_escapes_text(self):
        xml = twiml_response("Milk & eggs")
        self.assertIn("Milk &amp; eggs", xml)


if __name__ == "__main__":
    unittest.main()

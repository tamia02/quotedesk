"""Unit tests for extraction, scoring, decisions and composition."""
import json
import unittest

import quotedesk as qd


class ExtractTests(unittest.TestCase):
    def test_budget_and_service(self):
        f = qd.extract("We need the WhatsApp automation, budget is Rs 18,000, this week")
        self.assertEqual(f["service"], "automation")
        self.assertEqual(f["budget_amount"], 18000)
        self.assertEqual(f["budget_band"], "10k_25k")
        self.assertEqual(f["timeline"], "this_week")

    def test_nothing_invented(self):
        f = qd.extract("hello there")
        self.assertIsNone(f["service"])
        self.assertEqual(f["budget_band"], "unknown")
        self.assertEqual(f["timeline"], "unknown")
        self.assertFalse(f["asks_for_call"])

    def test_hinglish(self):
        f = qd.extract("Bhai catalog chahiye, budget Rs 12000 hai")
        self.assertEqual(f["language"], "hi-en")
        self.assertEqual(f["service"], "catalog")


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.clf = qd.train()
        self.rate = json.load(open("rate_card.json", encoding="utf-8"))

    def test_not_interested_closes(self):
        text = "Please stop messaging me and remove my number"
        fields = qd.extract(text)
        intent = qd.resolve(self.clf, text)
        scored = qd.score_lead(fields, intent)
        self.assertEqual(intent["intent"], "not_interested")
        self.assertEqual(qd.decide(fields, intent, scored), "CLOSE_POLITELY")

    def test_call_asks_offer_slots(self):
        text = "Can we do a call tomorrow? Budget is Rs 18000 for automation"
        fields = qd.extract(text)
        intent = qd.resolve(self.clf, text)
        scored = qd.score_lead(fields, intent)
        self.assertEqual(qd.decide(fields, intent, scored), "OFFER_SLOTS")
        draft = qd.compose("OFFER_SLOTS", dict(fields, intent=intent["intent"]), scored, self.rate)
        self.assertEqual(draft["status"], "DRAFT - not sent")

    def test_score_bounds(self):
        for text in ["hi", "buy now pay today Rs 50000 call me"]:
            fields = qd.extract(text)
            intent = qd.resolve(self.clf, text)
            scored = qd.score_lead(fields, intent)
            self.assertGreaterEqual(scored["score"], 0)
            self.assertLessEqual(scored["score"], 100)

    def test_price_objection_uses_rate_card(self):
        text = "bahut zyada hai, thoda sasta kuch batao"
        fields = qd.extract(text)
        intent = qd.resolve(self.clf, text)
        scored = qd.score_lead(fields, intent)
        action = qd.decide(fields, intent, scored)
        self.assertEqual(action, "SEND_OPTIONS")
        draft = qd.compose(action, dict(fields, intent=intent["intent"]), scored, self.rate)
        self.assertNotIn("Rs 0", draft["body"])


if __name__ == "__main__":
    unittest.main()

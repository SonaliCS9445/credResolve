import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from credresolve.backend import create_app
from credresolve.knowledge import calling, retrieve
from tests.test_support import TestClient
from credresolve.reasoning import Assessment, reconcile


def report(text):
    return dict(kind="message", text=text)


class CallingTests(unittest.TestCase):
    def test_sources(self):
        for team, status in [("North", "policy"), ("South", "configuration"),
                             ("East", "suspected_bug"), ("West", "conflict"),
                             ("Central", "stale")]:
            with self.subTest(team=team):
                result = calling([report(f"Calls blocked after 7 PM. {team} 2026-12-01")])
                self.assertEqual(result["status"], status)
                if team == "North":
                    self.assertFalse(result["policies"][0]["applicable"])
                    self.assertEqual(result["log"]["reason"], "time_window")

    def test_model_question_after_scope(self):
        events = [dict(report("Calls blocked after 7 PM"), version=1),
                  dict(report("North team 2026-12-01"), version=3)]
        raw = Assessment(category="unknown", next_step="investigate", rationale="Check the rule.",
                         evidence=[1, 3], missing=[], question="Which team?")
        result = reconcile(events, raw)
        self.assertIsNone(result.question)
        self.assertEqual(result._audit["raw"]["question"], "Which team?")

    def test_uncertain_scope(self):
        initial = report("The system is not allowing agents to call customers after 7 PM. Please fix this.")
        self.assertEqual(calling([initial])["status"], "missing_scope")
        self.assertEqual(calling([initial, report("North and East 2026-12-01")])["status"], "missing_scope")
        self.assertEqual(calling([initial, report("North 2026-12-03")])["status"], "missing_log")
        self.assertIsNone(calling([report("Improve our calling dashboard")]))


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.sqlite"
        self.client = TestClient(create_app(self.path))
        env = patch.dict(os.environ, CRED_PROVIDER="offline", CRED_LLAMA_LOCAL="", CRED_OLLAMA_MODEL="")
        env.start()
        self.addCleanup(env.stop)

    def chat(self, text):
        return self.client.post("/chat", json=dict(actor="Sam", text=text)).raise_for_status().json()

    def review(self, case, category, outcome="correction", actor="Reviewer", status=200):
        data = dict(actor=actor, version=case["version"], category=category,
                    outcome=outcome, previous=len(case["feedback"]), note="Verified export behavior.")
        response = self.client.post("/cases/" + case["id"] + "/feedback", json=data)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def test_feedback_and_repeat(self):
        text = "PDF invoices downloaded from the portal are blank"
        original = self.chat(text)
        repeated = self.chat(text)
        self.assertEqual(repeated["category"], "duplicate")
        self.review(original, "bug", actor="Sam", status=403)
        reviewed = self.review(original, "bug", "confirmed_resolution")
        self.review(original, "bug", status=409)
        self.client = TestClient(create_app(self.path))
        new = self.chat(text)
        self.assertEqual(new["category"], "bug")
        self.assertIn("Verified export", new["events"][-1]["text"])
        self.assertEqual(new["next_step"], "clarify")
        match = retrieve(new, [reviewed], datetime(2099, 1, 1, tzinfo=timezone.utc))[0]
        self.assertFalse(match["feedback"]["current"])
        self.review(repeated, "operational")
        self.assertEqual(self.chat(text)["next_step"], "escalate")

    def test_prior_document(self):
        first = self.chat("We need AI for agents who spend 10 minutes on manual notes. Target 5 minutes.")
        self.assertEqual(first["next_step"], "await_approval")
        other = self.chat("We need AI for agents who spend 10 minutes on manual notes. Target 4 minutes.")
        self.assertEqual(other["events"][-1]["prd"]["target"], "4 minutes")
        related = other["events"][-2]["assessment"]["model_review"]["related"]
        self.assertEqual(related[0]["prd"]["target"], "5 minutes")
        self.assertFalse(related[0]["exact"])

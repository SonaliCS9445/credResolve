import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from tests.test_support import TestClient
from credresolve.backend import create_app
from credresolve.ownership import reminders


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.sqlite"
        self.client = TestClient(create_app(self.path))
        with patch.dict(os.environ, CRED_PROVIDER="offline", CRED_LLAMA_LOCAL="", CRED_OLLAMA_MODEL=""):
            draft = self.client.post("/chat", json=dict(actor="Sam", text=(
                "We need AI to improve agent productivity. Agents spend 10 minutes "
                "on manual notes. Target 5 minutes."))).json()
        self.url = "/cases/" + draft["id"]
        self.assertEqual(self.inbox("Reviewer")[0]["title"], "Review the PRD")
        self.case = self.client.post(self.url + "/approve",
                                     json=dict(actor="Reviewer", version=draft["version"])).json()

    def inbox(self, actor):
        return self.client.get("/follow-ups", params={"actor": actor}).json()

    def update(self, index, operation, actor="Lee", expected=200, **fields):
        body = dict(version=self.case["version"], actor=actor, operation=operation, note="Test evidence")
        body.update(fields)
        url = self.url + "/tickets/" + self.case["tickets"][index]["id"]
        response = self.client.post(url, json=body)
        self.assertEqual(response.status_code, expected, response.text)
        if expected == 200:
            self.case = response.json()

    def test_block_verify_reopen(self):
        self.assertEqual(len(self.inbox("Sam")), 2)
        self.update(0, "assign", "Sam", owner="Lee")
        self.update(1, "assign", "Sam", owner="Lee")
        self.update(1, "start", expected=409)
        self.update(0, "start", "Sam", expected=403)
        self.update(0, "start")
        self.update(0, "block", note="Missing pilot access")
        self.assertIn("Missing pilot access", self.inbox("Sam")[0]["title"])
        self.assertTrue(self.inbox("Lee")[0]["attention"])
        self.update(0, "start")
        self.update(0, "deliver")
        self.update(0, "accept", expected=403)
        self.update(0, "reopen", "Sam", note="Notes still missing")
        self.assertEqual(self.case["tickets"][0]["status"], "reopened")
        for i in range(2):
            self.update(i, "start")
            self.update(i, "deliver")
            self.update(i, "accept", "Sam")
        self.assertEqual(self.case["next_step"], "closed")
        self.assertEqual(self.inbox("Sam"), [])
        self.client = TestClient(create_app(self.path))
        self.assertEqual(self.client.get(self.url).json(), self.case)
        self.update(0, "reopen", "Sam")
        self.assertEqual(self.case["next_step"], "track_tickets")
        self.assertEqual(self.case["tickets"][1]["status"], "reopened")
        self.update(1, "start", expected=409)

    def test_reassessment_pauses_updates(self):
        self.case = self.client.post(self.url + "/messages", json=dict(
            actor="Sam", text="Revisit the pilot target", version=self.case["version"])).json()
        self.assertTrue(self.client.get("/tickets").json()[0]["paused"])
        self.update(0, "assign", "Sam", owner="Lee", expected=409)

    def test_overdue_and_stale(self):
        self.update(0, "assign", "Sam", owner="Lee")
        self.update(0, "start", expected=409, version=1)
        tasks = reminders(self.case, datetime(2099, 1, 1, tzinfo=timezone.utc))
        self.assertTrue(all(t["overdue"] for t in tasks))
        self.assertEqual(self.inbox("Lee"), self.inbox("Lee"))
        self.assertEqual(self.client.get("/tickets").json()[0]["owner"], "Lee")

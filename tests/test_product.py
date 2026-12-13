import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.test_support import TestClient
from credresolve.backend import create_app


class ProductTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "cases.sqlite"
        env = patch.dict(os.environ, CRED_PROVIDER="offline", CRED_OLLAMA_MODEL="", CRED_LLAMA_LOCAL="")
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(create_app(self.path))
        self.case = self.client.post("/chat", json=dict(actor="Sam", text=(
            "We need AI to improve agent productivity. Agents spend 10 minutes "
            "on manual notes. Target 5 minutes. Agents must review drafts."
        ))).raise_for_status().json()
        self.url = "/cases/" + self.case["id"]

    def post(self, route, actor="Reviewer", **body):
        return self.client.post(self.url + "/" + route,
                                json=dict(actor=actor, version=self.case["version"], **body))

    def update(self, route, **body):
        self.case = self.post(route, **body).raise_for_status().json()
        return self.case["events"][-1]

    def test_approval(self):
        doc = self.case["events"][-1]["prd"]
        self.assertEqual((doc["baseline"], doc["target"]), ("10 minutes", "5 minutes"))
        self.assertEqual(self.post("approve", actor="Lee").status_code, 403)
        event = self.post("approve").raise_for_status().json()["events"][-1]
        self.assertEqual(self.post("approve").status_code, 409)
        self.assertEqual(len(event["approval"]["tickets"]), 2)
        self.assertEqual(event["approval"]["prd_version"], self.case["version"])
        restored = TestClient(create_app(self.path)).get(self.url).json()
        self.assertEqual(restored["events"][-1], event)

    def test_conflicts(self):
        old = self.case["version"]
        doc = self.update("chat", actor="Lee", text="Target 3 minutes. Agents must not review drafts.")["prd"]
        self.assertEqual(set(doc["conflicts"]), {"target", "rule: review drafts"})
        self.assertEqual(self.post("approve").status_code, 409)
        self.assertEqual(self.post("resolve-conflict", field="target", value="9 minutes",
                                   reason="Guess").status_code, 422)
        self.update("resolve-conflict", field="target", value="5 minutes", reason="Agreed pilot")
        self.assertEqual(self.post("approve").status_code, 409)
        doc = self.update("resolve-conflict", field="rule: review drafts", value="require",
                          reason="Quality review")["prd"]
        self.assertEqual(len(doc["decisions"]), 2)
        self.assertEqual(doc["revision"], 4)
        self.assertEqual(self.case["next_step"], "await_approval")
        stale = self.client.post(self.url + "/approve", json=dict(actor="Reviewer", version=old))
        self.assertEqual(stale.status_code, 409)
        self.update("approve")
        doc = self.update("chat", actor="Lee", text="Include offline use.")["prd"]
        self.assertEqual(doc["target"], "5 minutes")
        self.assertEqual(self.case["next_step"], "await_approval")
        self.assertEqual(len(doc["decisions"]), 2)
        self.update("chat", actor="Lee", text="Target 2 minutes.")
        self.assertEqual(self.case["next_step"], "resolve_conflict")

    def test_missing_target(self):
        case = self.client.post("/chat", json=dict(actor="Sam", text=(
            "We need to improve manual notes. Agents spend 10 minutes. Target unknown."
        ))).json()
        self.assertEqual(case["next_step"], "clarify")
        self.assertTrue(case["events"][-1]["prd"]["open_questions"])

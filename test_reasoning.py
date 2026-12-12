import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from backend import create_app


class ChatTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.client = TestClient(create_app(Path(temp.name) / "db.sqlite"))
        env = patch.dict(os.environ, CRED_OLLAMA_MODEL="")
        env.start()
        self.addCleanup(env.stop)

    def chat(self, text, case=None):
        body = dict(actor="Sam", text=text)
        url = "/chat"
        if case:
            body["version"] = case["version"]
            url = "/cases/" + case["id"] + url
        return self.client.post(url, json=body).raise_for_status().json()

    def test_dashboard(self):
        case = self.chat("The collection dashboard is showing incorrect numbers.")
        self.assertEqual(case["next_step"], "clarify")
        case = self.chat("North on 2026-12-01. Expected 1200 but got 1500.", case)
        self.assertEqual(case["next_step"], "investigate")
        self.assertEqual(case["events"][-1]["assessment"]["evidence"], [1, 3])

    def test_requirement(self):
        case = self.chat("We need AI to improve agent productivity.")
        case = self.chat("Agents spend 10 minutes on manual notes.", case)
        self.assertEqual(case["events"][-1]["assessment"]["missing"], ["goal"])
        case = self.chat("Target 5 minutes.", case)
        self.assertEqual(case["next_step"], "draft_prd")

    def test_policy(self):
        case = self.chat("The system is not allowing agents to call after 7 PM.")
        self.assertEqual(case["category"], "unknown")
        case = self.chat("Our team policy has a 7 PM cutoff.", case)
        self.assertEqual(case["category"], "operational")

    def test_repetition(self):
        case = self.chat("Dashboard broken")
        self.assertEqual(self.chat("I don't know", case)["next_step"], "escalate")

    @patch("reasoning.httpx.post")
    def test_model_recovery(self, post):
        os.environ["CRED_OLLAMA_MODEL"] = "fixture"
        post.side_effect = httpx.ReadTimeout("offline")
        case = self.chat("CSV export failed")
        self.assertIn("assessment_error", case)
        url = "/cases/" + case["id"] + "/assess"
        post.side_effect = None
        for evidence, status in [([99], 502), ([1], 200)]:
            answer = dict(category="bug", next_step="investigate", rationale="Export failed",
                          evidence=evidence, missing=[], question=None)
            post.return_value.json.return_value = {"message": {"content": json.dumps(answer)}}
            self.assertEqual(self.client.post(url).status_code, status)
        self.assertEqual(self.client.post(url).json()["version"], 2)
        self.assertEqual(post.call_count, 3)


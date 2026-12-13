import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from tests.test_support import TestClient
from credresolve.backend import create_app


class ChatTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.client = TestClient(create_app(Path(temp.name) / "db.sqlite"))
        env = patch.dict(os.environ, CRED_PROVIDER="offline", CRED_OLLAMA_MODEL="", CRED_LLAMA_LOCAL="")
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
        self.assertEqual(case["next_step"], "review_fix")
        self.assertEqual(case["events"][-3]["assessment"]["evidence"], [1, 3])

        finding = next(e["investigation"] for e in reversed(case["events"]) if e["kind"] == "investigation")
        self.assertEqual(finding["effect_of_removal"], {"pending": 300})
        url = "/cases/" + case["id"]
        self.assertEqual(self.client.get(url).json(), case)
        self.assertEqual(self.client.post(url + "/assess").json(), case)

        report = case["events"][-1]["resolution"]
        first, second = report["attempts"]
        self.assertFalse(first["passed"])
        self.assertEqual(first["replay_actual"], 1200)
        self.assertEqual(first["counterexample_statuses"], ["reversed"])
        self.assertEqual(first["failures"][0]["actual"], 700)
        self.assertTrue(second["passed"])
        self.assertIn("+    return settled_only(rows)", report["patch"])

    def test_exhaustion(self):
        with patch("credresolve.sandbox.settled_only", return_value=0):
            case = self.chat("Collection dashboard wrong North 2026-12-01 expected 1200")
        report = case["events"][-1]["resolution"]
        self.assertEqual(case["next_step"], "escalate")
        self.assertNotIn("patch", report)
        self.assertEqual(len(report["attempts"]), 2)
        self.assertTrue(all(a["failures"] for a in report["attempts"]))

    def test_validation_outage(self):
        with patch("credresolve.sandbox.validate", side_effect=RuntimeError):
            case = self.chat("Collection dashboard wrong North 2026-12-01 expected 1200")
        self.assertEqual(case["next_step"], "escalate")
        report = case["events"][-1]["resolution"]
        self.assertEqual(report["attempts"][0]["error"], "RuntimeError")
        self.assertNotIn("patch", report)

    def test_investigation_outcomes(self):
        for example, outcome in [
            ("North 2026-12-02 expected 500 got 700", "reproduced"),
            ("South 2026-12-01 expected 700 got 700", "not_reproduced"),
            ("South 2026-12-02 expected 500 got 700", "no_records"),
            ("North 2026-12-01 expected 1200 saw 1700", "report_mismatch"),
            ("North and South 2026-12-01 expected 1200", "ambiguous_scope"),
            ("North 2026-12-01 expected 1200 or expected 1500", "conflicting_totals"),
        ]:
            with self.subTest(example=example):
                case = self.chat("Collection dashboard wrong. " + example)
                finding = next(e["investigation"] for e in reversed(case["events"]) if e["kind"] == "investigation")
                self.assertEqual(finding["status"], outcome)
                if outcome == "reproduced":
                    self.assertEqual(finding["effect_of_removal"], {"reversed": 200})
                else:
                    self.assertEqual(case["next_step"], "clarify")

    def test_corrected_scope(self):
        case = self.chat("Collection dashboard wrong North and South 2026-12-01 expected 1200")
        self.assertEqual(self.chat("Unsure", case)["next_step"], "escalate")
        case = self.chat("Correction: North 2026-12-01 expected 1,200 saw 1,500",
                         self.client.get("/cases/" + case["id"]).json())
        self.assertEqual(case["next_step"], "review_fix")
        self.assertEqual(next(e["investigation"] for e in reversed(case["events"]) if e["kind"] == "investigation")["reported_actual"], [1500])

    def test_unrelated_bug(self):
        case = self.chat("Email failed for North on 2026-12-01. Expected a receipt.")
        self.assertEqual(case["next_step"], "investigate")
        self.assertEqual(case["version"], 2)

    def test_sandbox_retry(self):
        with patch("credresolve.sandbox.records", side_effect=RuntimeError):
            case = self.chat("Collection dashboard wrong North 2026-12-01 expected 1200")
        self.assertEqual(case["version"], 1)
        case = self.client.post("/cases/" + case["id"] + "/assess").json()
        self.assertEqual(case["next_step"], "review_fix")

    def test_requirement(self):
        case = self.chat("We need AI to improve agent productivity.")
        case = self.chat("Agents spend 10 minutes on manual notes.", case)
        self.assertEqual(case["events"][-1]["assessment"]["missing"], ["goal"])
        case = self.chat("Target 5 minutes.", case)
        self.assertEqual(case["next_step"], "await_approval")

    def test_policy(self):
        case = self.chat("The system is not allowing agents to call after 7 PM.")
        self.assertEqual(case["category"], "unknown")
        case = self.chat("North team on 2026-12-01", case)
        self.assertEqual(case["events"][-1]["investigation"]["status"], "policy")
        self.assertEqual(case["category"], "operational")

    def test_repetition(self):
        case = self.chat("Dashboard broken")
        self.assertEqual(self.chat("I don't know", case)["next_step"], "escalate")

    @patch("credresolve.reasoning.httpx.post")
    def test_model_recovery(self, post):
        os.environ["CRED_OLLAMA_MODEL"] = "fixture"
        os.environ["CRED_PROVIDER"] = "ollama"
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

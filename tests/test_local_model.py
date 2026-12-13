import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_support import TestClient
from credresolve.backend import create_app
from credresolve.reasoning import Assessment


class LocalTests(unittest.TestCase):
    @patch.dict(os.environ, CRED_PROVIDER="llama", CRED_LLAMA_LOCAL="1")
    @patch("credresolve.reasoning.llama_model")
    def test_guard_records_original(self, model):
        model.return_value = Assessment(category="bug", next_step="verify", rationale="Wrong totals",
                                        evidence=[1], missing=["date"], question=None)
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp) / "test.sqlite"))
            case = client.post("/chat", json=dict(actor="Sam", text="Incorrect collection dashboard")).json()
            self.assertEqual(case["next_step"], "clarify")
            audit = case["events"][-1]["assessment"]["model_review"]
            self.assertEqual(audit["raw"]["next_step"], "verify")
            self.assertTrue(audit["intervention"])
            model.return_value.evidence = [99]
            case = client.post("/chat", json=dict(actor="Sam", text="Invalid evidence")).json()
            self.assertEqual(case["version"], 1)
            self.assertIn("assessment_error", case)

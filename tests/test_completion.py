import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import json

from credresolve.backend import create_app
from tests.test_support import TestClient


class CompletionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'cases.sqlite'

    def test_default_provider(self):
        with patch.dict('os.environ', {'CRED_PROVIDER': ''}, clear=True):
            client = TestClient(create_app(self.path))
            self.assertEqual(client.get('/auth/status').json().get('provider'), 'codex')

    def test_invalid_live_evidence_preserves_intake_for_retry(self):
        client = TestClient(create_app(self.path, provider="codex"))
        answer = dict(kind="clarify", category="unknown", rationale="One detail is missing.",
                      message_ids=[99], evidence_ids=[], missing=["date"], candidate=None,
                      question="When did this happen?", proposal=None)
        with patch("credresolve.agent.decide", return_value=(json.dumps(answer), {})):
            case = client.post("/chat", json={"actor": "Sam", "text": "The export is empty."}).json()
        self.assertEqual(case["next_step"], "assess")
        self.assertEqual(len(case["events"]), 1)
        answer["message_ids"] = [1]
        with patch("credresolve.agent.decide", return_value=(json.dumps(answer), {})):
            saved = client.post(f"/cases/{case['id']}/assess").raise_for_status().json()
        self.assertEqual(saved["next_step"], "clarify")
        self.assertEqual([e["kind"] for e in saved["events"]], ["message", "decision"])

    def test_conflict_routes_to_reviewer_even_when_model_asks_requester(self):
        with patch.dict('os.environ', {'CRED_PROVIDER': 'offline'}):
            client = TestClient(create_app(self.path))
            case = client.post('/chat', json={'actor': 'Sam', 'text': 'We need AI to improve agent productivity.'}).json()
            url = f"/cases/{case['id']}/chat"
            case = client.post(url, json={'actor': 'Sam', 'version': case['version'],
                'text': 'Agents spend 10 minutes on manual notes. Target 5 minutes.'}).json()
        raw = dict(kind="clarify", category="feature", rationale="Two targets disagree.",
                   message_ids=[case["version"] + 1], evidence_ids=[], missing=["target"],
                   candidate=None, question="Which target should we pick?", proposal=None)
        with (patch.dict('os.environ', {'CRED_PROVIDER': 'codex'}),
              patch("credresolve.agent.decide", return_value=(json.dumps(raw), {}))):
            case = client.post(url, json={'actor': 'Lee', 'version': case['version'],
                                         'text': 'Target 3 minutes.'}).raise_for_status().json()
        self.assertEqual(case["next_step"], "resolve_conflict")
        self.assertEqual(set(case["events"][-1]["prd"]["conflicts"]["target"]), {"3 minutes", "5 minutes"})

    def test_failure_fixture_escalates_without_patch(self):
        with patch.dict('os.environ', {'CRED_PROVIDER': 'offline'}):
            client = TestClient(create_app(self.path))
            result = client.post('/chat', json={
                'actor': 'Sam', 'text': 'Collection dashboard wrong North 2026-12-01 expected 1200 got 1500',
                'fixture': 'failed_repair',
            }).raise_for_status().json()
        self.assertEqual(result['next_step'], 'escalate')
        report = result['events'][-1]['resolution']
        self.assertEqual(len(report['attempts']), 2)
        self.assertTrue(all(attempt['failures'] for attempt in report['attempts']))
        self.assertNotIn('patch', report)

    def test_completed_failed_checks_escalate_without_another_model_response(self):
        client = TestClient(create_app(self.path, provider="codex"))
        common = dict(category="bug", rationale="Inspect reconciled totals.",
                      message_ids=[1], evidence_ids=[], missing=[], candidate=None,
                      question=None, proposal=None)
        actions = [
            dict(common, kind="investigate"),
            dict(common, kind="test", evidence_ids=["E1"], candidate="exclude_pending"),
            dict(common, kind="test", evidence_ids=["E1", "E2"], candidate="settled_only"),
            dict(common, kind="decide", evidence_ids=["E1", "E3"]),
        ]
        replies = [(json.dumps(action), {"output_tokens": 20}) for action in actions]
        with patch("credresolve.agent.decide", side_effect=replies):
            case = client.post("/chat", json={"actor": "Sam", "fixture": "failed_repair",
                "text": "Collection dashboard wrong North 2026-12-01 expected 1200 got 1500"}).json()
        self.assertEqual(case["next_step"], "escalate")
        self.assertEqual(len(case["events"][-1]["resolution"]["attempts"]), 2)
        self.assertNotIn("patch", case["events"][-1]["resolution"])

    def test_engineer_review_then_requester_verification(self):
        with patch.dict('os.environ', {'CRED_PROVIDER': 'offline'}):
            client = TestClient(create_app(self.path))
            case = client.post('/chat', json={'actor': 'Sam',
                'text': 'Collection dashboard wrong North 2026-12-01 expected 1200 got 1500'}).raise_for_status().json()
            url = '/cases/' + case['id'] + '/outcome'
            body = {'version': case['version'], 'operation': 'accept_patch', 'note': 'Reviewed the passing tests.'}
            self.assertEqual(client.post(url, json={**body, 'actor': 'Sam'}).status_code, 403)
            case = client.post(url, json={**body, 'actor': 'Lee'}).raise_for_status().json()
            self.assertEqual(case['next_step'], 'verify')
            body.update(version=case['version'], operation='confirm', note='The total now matches.')
            self.assertEqual(client.post(url, json={**body, 'actor': 'Reviewer'}).status_code, 403)
            case = client.post(url, json={**body, 'actor': 'Sam'}).raise_for_status().json()
            self.assertEqual(case['next_step'], 'closed')

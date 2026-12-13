import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.test_support import TestClient
from credresolve.backend import create_app


class CaseTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.sqlite"
        self.client = TestClient(create_app(self.path))
        result = self.client.post("/cases", json=dict(actor="Sam", text="Calls fail after 7 PM"))
        self.assertEqual(result.status_code, 201)
        self.url = "/cases/" + result.json()["id"]

    def test_revision_survives_restart(self):
        self.client.post(self.url + "/decisions", json=dict(
            version=1, actor="Reviewer", text="Possible dialer failure",
            category="bug", next_step="investigate")).raise_for_status()
        reply = self.client.post(self.url + "/messages", json=dict(
            version=2, actor="Lee", text="Tenant cutoff is set to 7 PM"))
        self.assertEqual(reply.json()["next_step"], "assess")
        self.client.post(self.url + "/decisions", json=dict(
            version=3, actor="Reviewer", text="Cutoff matches configuration",
            category="operational", next_step="verify")).raise_for_status()
        restarted = TestClient(create_app(self.path))
        case = restarted.get(self.url).json()
        self.assertEqual(case["category"], "operational")
        self.assertEqual(case["events"][1]["category"], "bug")
        self.assertEqual(restarted.get("/cases").json()[0]["version"], 4)

    def test_stale_write(self):
        data = dict(version=1, actor="Lee", text="Check policy")
        for expected in (200, 409):
            response = self.client.post(self.url + "/messages", json=data)
            self.assertEqual(response.status_code, expected)
        self.assertEqual(self.client.get(self.url).json()["version"], 2)

    def test_invalid_requests(self):
        self.assertEqual(self.client.get("/cases/missing").status_code, 404)
        result = self.client.post("/cases", json=dict(actor="Sam", text="  "))
        self.assertEqual(result.status_code, 422)

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from credresolve.backend import create_app
from tests.test_support import PASSWORDS


class AccountTests(unittest.TestCase):
    def test_private_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp) / "auth.sqlite"))
            for route in ("/cases", "/tickets", "/follow-ups"):
                self.assertEqual(client.get(route).status_code, 401)
            self.assertEqual(client.post("/chat", json={"actor":"Sam", "text":"Hi"}).status_code, 401)
            setup = dict(passwords=PASSWORDS)
            self.assertEqual(client.post("/auth/setup", json=setup).status_code, 200)
            self.assertEqual(client.post("/auth/setup", json=setup).status_code, 409)
            client.post("/auth/login", json=dict(name="Sam", password=PASSWORDS["Sam"])).raise_for_status()
            self.assertEqual(client.get("/follow-ups?actor=Lee").status_code, 403)
            self.assertEqual(client.post("/cases", json=dict(actor="Lee", text="Hi")).status_code, 403)
            case = client.post("/cases", json=dict(actor="Sam", text="Hi")).json()
            for name in ("Reviewer", "Sam"):
                response = client.post("/cases/" + case["id"] + "/approve",
                                       json=dict(actor=name, version=1))
                self.assertEqual(response.status_code, 403)
            client.post("/auth/logout").raise_for_status()
            self.assertEqual(client.get("/cases").status_code, 401)
            self.assertIsNone(client.get("/auth/status").json()["user"])

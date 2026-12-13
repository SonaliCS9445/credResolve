"""Synthetic accounts for isolated test databases only."""
import secrets
from fastapi.testclient import TestClient as Client
from credresolve.accounts import ROLES

PASSWORDS = {name: secrets.token_urlsafe(18) for name in ROLES}


class TestClient(Client):
    __test__ = False

    def __init__(self, app):
        super().__init__(app)
        if not self.get("/auth/status").json()["ready"]:
            super().post("/auth/setup", json={"passwords": PASSWORDS}).raise_for_status()
        self.sign_in("Sam")

    def sign_in(self, name):
        super().post("/auth/login", json=dict(name=name, password=PASSWORDS[name])).raise_for_status()
        self.name = name

    def post(self, url, **kwargs):
        actor = kwargs.get("json", {}).get("actor")
        if actor and actor != self.name:
            self.sign_in(actor)
        return super().post(url, **kwargs)

    def get(self, url, **kwargs):
        actor = kwargs.get("params", {}).get("actor")
        if actor and actor != self.name:
            self.sign_in(actor)
        return super().get(url, **kwargs)

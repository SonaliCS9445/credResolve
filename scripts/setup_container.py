"""One-time setup inside the container. Credentials are entered in the terminal."""
from getpass import getpass

import httpx

from credresolve.accounts import ROLES


def setup():
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=60) as client:
        if client.get("/auth/status").raise_for_status().json()["ready"]:
            print("The workspace is already configured.")
            return
        values = {}
        for name, role in ROLES.items():
            value = getpass(f"{name} ({role}) password, 12 to 128 characters - ")
            if not 12 <= len(value.strip()) <= 128 or value in values.values():
                raise SystemExit("Choose distinct passwords of the indicated length.")
            if value != getpass("Repeat password - "):
                raise SystemExit("Passwords differ. Run setup again.")
            values[name] = value
        client.post("/auth/setup", json={"passwords": values}).raise_for_status()
        print("Workspace ready. Sign in at http://127.0.0.1:8080/")


if __name__ == "__main__":
    setup()

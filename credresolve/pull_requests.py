"""Publish a tested fixture change to an explicitly configured GitHub sandbox."""
import base64
import os
import re
from pathlib import Path
from urllib.parse import quote

import httpx

from credresolve.resolution import revised_source


def target():
    repo = os.getenv("CRED_GITHUB_REPOSITORY", "")
    base = os.getenv("CRED_GITHUB_BASE", "main")
    if (re.fullmatch(r"[\w.-]+/[\w.-]+", repo) and re.fullmatch(r"[\w.-]+", base)
            and os.getenv("CRED_GITHUB_TOKEN")):
        return {"repository": repo, "base": base}
    return None


def publish(config, case_id, candidate, source_path):
    repository, base = config["repository"], config["base"]
    owner, _ = repository.split("/")
    branch = f"credresolve-{case_id}"
    original = Path(source_path).read_bytes()
    updated = revised_source(candidate, original.decode("utf-8")).encode("utf-8")
    path = "/contents/credresolve/sandbox.py"
    with httpx.Client(base_url=f"https://api.github.com/repos/{repository}",
                      follow_redirects=False, timeout=15, trust_env=False,
                      headers={"Authorization": f"Bearer {os.environ['CRED_GITHUB_TOKEN']}",
                               "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28"}) as client:
        def call(method, url, body=None, params=None, allowed=()):
            response = client.request(method, url, json=body, params=params)
            if response.status_code in allowed:
                return None
            return response.raise_for_status().json()

        def content(value):
            return base64.b64decode(value["content"])

        def existing_drafts():
            return call("GET", "/pulls", params={"head": f"{owner}:{branch}",
                                                 "base": base, "state": "open"})

        base_ref = call("GET", f"/git/ref/heads/{quote(base, safe='')}")
        sha = base_ref["object"]["sha"]
        if content(call("GET", path, params={"ref": sha})) != original:
            raise ValueError("The configured base does not contain the expected sandbox source.")
        if call("GET", f"/git/ref/heads/{branch}", allowed=(404,)) is None:
            call("POST", "/git/refs", {"ref": f"refs/heads/{branch}", "sha": sha}, allowed=(422,))
        current = call("GET", path, params={"ref": branch})
        if content(current) != updated:
            if content(current) != original:
                raise ValueError("The case branch contains a conflicting sandbox change.")
            call("PUT", path, {"message": "Repair synthetic collections totals", "branch": branch,
                              "sha": current["sha"], "content": base64.b64encode(updated).decode("ascii")})
        existing = existing_drafts()
        result = existing[0] if existing else call("POST", "/pulls", {
            "title": "Repair synthetic collections totals", "base": base, "head": branch, "draft": True,
            "body": "This fixture change passed the CredResolve collection replay and regression checks. "
                    "Review the sandbox diff and validate the outcome before merging."
        }, allowed=(422,))
        if result is None:
            result = next(iter(existing_drafts()), {})
        number = result.get("number")
        if (not isinstance(number, int) or result.get("draft") is not True or
                result.get("html_url") != f"https://github.com/{repository}/pull/{number}"):
            raise ValueError("GitHub did not return the expected draft PR.")
        return {"url": result["html_url"], "number": number}

import base64
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import httpx

from credresolve import sandbox, pull_requests
from credresolve.providers import bedrock, ProviderError


class IntegrationTests(unittest.TestCase):
    def test_bedrock_uses_ergo_cross_region_profile_and_parses_usage(self):
        def respond(request):
            self.assertEqual(request.url.host, "bedrock-runtime.us-west-2.amazonaws.com")
            self.assertEqual(request.url.path, "/openai/v1/chat/completions")
            self.assertEqual(request.headers["authorization"], "Bearer test-value")
            data = json.loads(request.content)
            self.assertEqual(data["model"], "global.amazon.ergo-1.0")
            self.assertEqual(data["messages"][-1]["content"], "Synthetic case")
            return httpx.Response(200, json={
                "choices": [{"message": {"role": "assistant", "content": '{"kind":"clarify"}'}}],
                "usage": {"prompt_tokens": 30, "completion_tokens": 7},
            })

        with (httpx.Client(transport=httpx.MockTransport(respond)) as transport,
              patch("credresolve.providers.httpx.post", lambda url, **kw: transport.post(
                  url, **{k: v for k, v in kw.items() if k != "trust_env"})),
              patch.dict(os.environ, {"AWS_BEARER_TOKEN_BEDROCK": "test-value", "AWS_REGION": "us-west-2"},
                         clear=True)):
            content, usage = bedrock("Synthetic case", {"type": "object"}, 10)
        self.assertEqual(json.loads(content), {"kind": "clarify"})
        self.assertEqual(usage["completion_tokens"], 7)

    def test_bedrock_needs_explicit_credentials(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(ProviderError):
            bedrock("Synthetic case", {"type": "object"}, 10)

    def test_github_publishes_only_tested_file_once(self):
        original = Path(sandbox.__file__).read_bytes()
        state = {"branch": False, "source": original, "draft": None, "commits": 0}

        def respond(request):
            route = request.url.path.removeprefix("/repos/example/synthetic")
            method = request.method
            if route == "/git/ref/heads/main":
                return httpx.Response(200, json={"object": {"sha": "base-sha"}})
            if route == "/git/ref/heads/credresolve-example":
                return httpx.Response(200 if state["branch"] else 404, json={})
            if route == "/git/refs" and method == "POST":
                self.assertEqual(json.loads(request.content)["sha"], "base-sha")
                state["branch"] = True
                return httpx.Response(201, json={})
            if route == "/contents/credresolve/sandbox.py":
                if method == "GET":
                    source = original if request.url.params["ref"] == "base-sha" else state["source"]
                    return httpx.Response(200, json={"sha": "blob", "content": base64.b64encode(source).decode()})
                body = json.loads(request.content)
                self.assertEqual(body["branch"], "credresolve-example")
                state["source"] = base64.b64decode(body["content"])
                state["commits"] += 1
                return httpx.Response(200, json={})
            if route == "/pulls":
                if method == "GET":
                    return httpx.Response(200, json=[state["draft"]] if state["draft"] else [])
                self.assertEqual(json.loads(request.content)["draft"], True)
                state["draft"] = {"draft": True, "number": 7,
                                  "html_url": "https://github.com/example/synthetic/pull/7"}
                return httpx.Response(201, json=state["draft"])
            self.fail(f"Unexpected GitHub call {method} {route}")

        real_client = httpx.Client
        with (patch("credresolve.pull_requests.httpx.Client",
                    side_effect=lambda **kw: real_client(transport=httpx.MockTransport(respond), **kw)),
              patch.dict(os.environ, {"CRED_GITHUB_TOKEN": "test-value"})):
            config = {"repository": "example/synthetic", "base": "main"}
            first = pull_requests.publish(config, "example", "settled_only", sandbox.__file__)
            self.assertEqual(pull_requests.publish(config, "example", "settled_only", sandbox.__file__), first)
        self.assertEqual(first["number"], 7)
        self.assertEqual(state["commits"], 1)
        self.assertEqual(state["source"], original.replace(b"return sum(p.amount for p in rows)\n",
                                                            b"return settled_only(rows)\n", 1))

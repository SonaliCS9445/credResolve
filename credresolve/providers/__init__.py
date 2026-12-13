"""Model transports. The application alone runs case tools and changes state."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import httpx


class ProviderError(RuntimeError):
    pass


def active_provider():
    name = os.getenv("CRED_PROVIDER")
    if not name:
        name = ("llama" if os.getenv("CRED_LLAMA_LOCAL") == "1" else
                "ollama" if os.getenv("CRED_OLLAMA_MODEL") else "codex")
    if name not in {"codex", "bedrock", "offline", "llama", "ollama"}:
        raise ValueError("CRED_PROVIDER must be codex, bedrock, offline, llama or ollama.")
    return name


def codex(prompt, schema, timeout):
    with tempfile.TemporaryDirectory(prefix="credresolve-model-") as folder:
        output = Path(folder) / "response.json"
        shape = Path(folder) / "schema.json"
        shape.write_text(json.dumps(schema), encoding="utf-8")
        args = [os.getenv("CRED_CODEX_BIN") or "codex", "exec",
                "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules",
                "--ephemeral", "--disable", "shell_tool", "--sandbox", "read-only",
                "-c", 'web_search="disabled"', "-c", "mcp_servers={}",
                "-c", 'approval_policy="never"', "-c", 'model_reasoning_effort="low"',
                "--output-schema", str(shape), "--output-last-message", str(output), "--json"]
        if model := os.getenv("CRED_CODEX_MODEL"):
            args.extend(["--model", model])
        # Keep case data out of process arguments and prevent other providers' secrets
        # from reaching the CLI. Sign-in continues to use the CLI's own auth store.
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AWS_", "CRED_GITHUB_"))}
        try:
            run = subprocess.run([*args, "-"], input=prompt, capture_output=True,
                                 text=True, encoding="utf-8", cwd=folder, timeout=timeout, env=env)
        except FileNotFoundError as exc:
            raise ProviderError("Install Codex CLI and run codex login, then retry.") from exc
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ProviderError("Codex CLI could not finish. Check its connection and retry.") from exc
        if run.returncode != 0 or not output.is_file():
            raise ProviderError("Codex CLI could not assess the case. Check codex login status and retry.")
        usage = {}
        for line in run.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") == "turn.completed":
                usage = event.get("usage") or {}
        return output.read_text(encoding="utf-8"), usage


def bedrock(prompt, schema, timeout):
    token = os.getenv("AWS_BEARER_TOKEN_BEDROCK", "").strip()
    if not token:
        raise ProviderError("Set AWS_BEARER_TOKEN_BEDROCK on the server, then retry.")
    region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-west-2"
    if not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-\d", region):
        raise ProviderError("Set AWS_REGION to a supported Bedrock Region.")
    model = os.getenv("CRED_BEDROCK_MODEL") or "global.amazon.ergo-1.0"
    if model not in {"global.amazon.ergo-1.0", "us.amazon.ergo-1.0"}:
        raise ProviderError("Select the global or US Ergo-1.0 inference profile.")
    endpoint = f"https://bedrock-runtime.{region}.amazonaws.com/openai/v1/chat/completions"
    try:
        response = httpx.post(endpoint, headers={"Authorization": f"Bearer {token}"},
            json={"model": model, "reasoning_effort": "low", "max_completion_tokens": 8192,
                  "messages": [
                      {"role": "system", "content": "Return only one JSON object matching this schema: "
                                                   + json.dumps(schema)},
                      {"role": "user", "content": prompt},
                  ]}, timeout=timeout, trust_env=False)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        raise ProviderError(f"Bedrock returned HTTP {code}. Check access, model profile and Region, then retry.") from exc
    except httpx.RequestError as exc:
        raise ProviderError("Bedrock could not finish. Check its connection and retry.") from exc
    data = response.json()
    return data["choices"][0]["message"]["content"], data.get("usage") or {}


def decide(provider, prompt, schema, timeout):
    return {"codex": codex, "bedrock": bedrock}[provider](prompt, schema, timeout)

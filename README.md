# CredResolve

CredResolve is an operations desk for synthetic cases. It takes an ambiguous report through investigation or a product requirements document (PRD), routes it to the appropriate reviewer, and records the requester’s response. The case timeline links to evidence, tested repair candidates, approvals and delivery history.

[Watch the narrated walkthrough](docs/CredResolve-demo.mp4) · [Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/EVALUATION.md) · [Demo guide](docs/WALKTHROUGH.md)

## Run locally

Use Python 3.14 and a signed-in [Codex CLI](https://developers.openai.com/codex/cli/). Create a virtual environment, activate it, and install the runtime dependencies.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
codex login status
python -m uvicorn credresolve.backend:create_app --factory --host 127.0.0.1 --port 8000
```

On Windows, use PowerShell and activate with `& .\.venv\Scripts\Activate.ps1`. If needed, run `codex login`. Open [the local desk](http://127.0.0.1:8000), set three distinct passwords, and sign in as Sam to create a case, Lee to review repairs and deliver work, or Reviewer to approve product requirements. [Account setup](docs/ACCESS.md)

The active provider appears in the header. Set `CRED_PROVIDER` before starting the server:

| Provider | Configuration |
| --- | --- |
| Codex CLI | Default. Set `CRED_CODEX_BIN` or `CRED_CODEX_MODEL` only if needed. |
| Amazon Ergo‑1.0 | Set `CRED_PROVIDER=bedrock`, `AWS_BEARER_TOKEN_BEDROCK`, and optionally `AWS_REGION` (default `us-west-2`). The default profile is `global.amazon.ergo-1.0`. Set `CRED_BEDROCK_MODEL=us.amazon.ergo-1.0` for US routing from a supported US Region. |
| Offline rehearsal | Set `CRED_PROVIDER=offline` to run the local deterministic workflow without model calls. |
| Local alternatives | See the [Qwen and Ollama guide](docs/LOCAL_AI.md). |

Export variables in your shell or use PowerShell’s `$env:` syntax. [.env.example](.env.example) is a reference for variable names. See the [AWS Ergo model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-ergo-1-0.html) for supported Regions and access. Use synthetic case content with hosted providers. A provider error preserves the last message for **Retry assessment**.

The default SQLite file is `cases.sqlite` at the repository root, including for existing installations. For a clean rehearsal, set `CRED_DATABASE` to a new path in a writable directory.

## Demonstrate and verify

Use the five sample cards in **New case**, then open **Evidence** or **Requirements** to inspect the result. [Inputs and expected outcomes](docs/WALKTHROUGH.md)

```sh
python -m unittest discover -v
python -m scripts.evaluate --mode offline
python -m scripts.evaluate --mode default --out evaluation.json
```

Install `requirements-demo.txt` and run `python -m scripts.browser_check` for the Chrome check. The [submission video](docs/CredResolve-demo.mp4) is a continuous browser recording with separately edited narration. On macOS, `python -m scripts.record_demo --out demo-local.mp4` generates a separate still-frame walkthrough in a temporary offline workspace. Use `--voice` to select an installed macOS voice for that walkthrough.

### Optional draft pull requests

Seed a separate authorized sandbox repository with the exact current `credresolve/sandbox.py` at that path. Set `CRED_GITHUB_REPOSITORY`, `CRED_GITHUB_BASE` (default `main`), and `CRED_GITHUB_TOKEN` with Contents and Pull requests write access to that sandbox. Restart. Lee can confirm the displayed target on a passing case and create a draft PR. **Download patch** works without GitHub.

### Docker

Docker Compose binds to loopback on port 8080 and persists the case database and the container’s Codex sign-in in separate volumes. Run `docker compose up -d --build --wait`, `docker compose exec app codex login --device-auth`, and `docker compose exec app python -m scripts.setup_container`. Pass `CRED_PROVIDER=offline` or Bedrock settings through the shell before starting Compose if needed. The container build requires Docker verification.

## Submission contents

| Deliverable | Location |
| --- | --- |
| Local application, source, and sandbox | [Application package](credresolve/) and repository history |
| Setup and sample cases | [Local setup](#run-locally), [configuration example](.env.example), and [walkthrough](docs/WALKTHROUGH.md) |
| Architecture, decision log, and limitations | [Architecture notes](docs/ARCHITECTURE.md) |
| Evaluation runner, test suite, and live results | [Evaluation notes](docs/EVALUATION.md), [runner](scripts/evaluate.py), and [tests](tests/) |
| Narrated UI demonstration | [MP4 walkthrough](docs/CredResolve-demo.mp4) |

## Layout

| Directory | Contents |
| --- | --- |
| `credresolve/` | FastAPI app, workflows, providers, fixtures and browser assets |
| `tests/` | Isolated workflow, provider and integration tests |
| `scripts/` | Scenario evaluation, browser checks, demo recording and container setup |
| `docs/` | Current walkthrough, evaluation and historical artifacts |

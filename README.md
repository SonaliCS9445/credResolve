# credResolve

CredResolve is a local product and engineering agent for synthetic operations cases. It collects evidence, tests proposed dashboard changes, drafts product requirements and follows approved work through requester verification.

**Start here** &middot; [Captioned walkthrough](CredResolve-demo.mp4) | [Architecture and decision log](ARCHITECTURE.md) | [Evaluation](EVALUATION.md) | [Interview guide](WALKTHROUGH.md)

## Run on Windows

From a clean checkout with Python 3.14, open PowerShell in the project directory.

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m uvicorn backend:create_app --factory --host 127.0.0.1 --port 8000

Visit [the dashboard](http://127.0.0.1:8000/). On first use set three different local passwords (12 to 128 characters each). Sign in as Sam to start a case. Lee is the engineer and Reviewer approves requirements. All accounts share a single workspace. See [account setup](ACCESS.md). Use only synthetic information.

This command starts the offline rules baseline. For model-generated assessment and questions follow [local AI setup](LOCAL_AI.md). The live dashboard runs on port 8001 with a separate llama.cpp process. The 1.12 GB model, runtime binaries, accounts and database are excluded from the submission. The model requires no paid API key.

## Five evaluation scenarios

| Scenario | What to enter or do | What to inspect |
| --- | --- | --- |
| 1. Ambiguous bug | As Sam, send "The collection dashboard is showing incorrect numbers." Then "North on 2026-12-01 expected 1200 got 1500". | Ledger evidence identifies INR 300 pending. |
| 2. Ambiguous requirement | Start another case with "We need AI to improve agent productivity." Then "Agents spend 10 minutes on manual notes." Then "Target 5 minutes." | Requirements shows the problem, proposal, alternatives, constraints and metrics. |
| 3. Incorrect initial diagnosis | Report "The system is not allowing agents to call customers after 7 PM. Please fix this." Then "North team on 2026-12-01." | Inspect the applicable rule and sample denial. Compare South, East and West in the [policy guide](KNOWLEDGE.md). |
| 4. Conflict | Return to case 2 as Lee and send "Target 3 minutes." As Reviewer, choose a target, record a reason and approve the new revision. | The earlier target survives in revision history. Approval creates two tickets. |
| 5. Failed resolution | In case 1 expand exclude_pending and settled_only. Run the exhaustion test in the [evaluation guide](EVALUATION.md). | The first fix fails on a reversed payment. If both fail, the agent escalates without a patch. |

After approval follow the [ownership demo](OWNERSHIP.md). The Knowledge tab shows linked prior reports. An exact repeated report can trigger a duplicate check. For a clean demonstration, set CRED_DATABASE to a new file in an existing directory before launching. Leave the original database in place.

## Docker Compose

These files target a local Docker installation with Linux containers. Docker was unavailable on the development machine. The container build is unverified. The app binds to host loopback on port 8080 and uses a named volume for SQLite. For the baseline run

    docker compose up -d --build --wait
    docker compose exec app python setup_container.py

First-run provisioning must run inside the container because the setup API accepts loopback clients. Open [the container dashboard](http://127.0.0.1:8080/). Use a separate browser profile if the native app is also signed in. Stop with docker compose down. The named volume persists.

For optional local inference, place the verified GGUF at .local-model/qwen.gguf as described in LOCAL_AI.md. In PowerShell run

    $env:CRED_LLAMA_LOCAL="1"
    docker compose --profile ai up -d --build
    docker compose logs model

Wait for model readiness before sending a message. If starting from an empty volume run the provisioning command above. The model shares the app network namespace and listens on port 8091 inside that namespace only. Stop with docker compose --profile ai down. The server image uses a moving tag and can differ from the tested Windows build.

## Verification and boundaries

Run the tests and replay the recorded intake evaluation without a model.

    .\.venv\Scripts\python.exe -m unittest discover -v
    .\.venv\Scripts\python.exe evaluate_live.py --replay

For optional Chrome checks install requirements-demo.txt and run browser_check.py. To rebuild the captioned walkthrough run record_demo.py with the local model enabled. It captures real dashboard states from a temporary workspace and edits out waiting time. Recording replaces CredResolve-demo.mp4.

The sandbox produces a reviewable diff using predefined Python candidates. It never applies the change or opens a remote PR. PRDs use templates. Tickets, reminders and escalations remain local. Authentication is for a trusted single-computer demo. See [limitations](ARCHITECTURE.md#limitations) before evaluating deployment beyond localhost.

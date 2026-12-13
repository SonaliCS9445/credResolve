# Architecture and decision log

The browser calls the FastAPI application with a local session. SQLite stores versioned case events, assessments, feedback, and an optional scenario setting. On startup, the app creates the case settings table if necessary. Existing cases keep their original event history and use the standard fixture unless configured otherwise.

```mermaid
flowchart LR
  U[Operations desk] --> A[FastAPI and local roles]
  A --> DB[(Versioned SQLite events)]
  A --> L[Bounded decision loop]
  L --> M[Codex CLI or Bedrock]
  M --> L
  L --> V[Validate action and evidence]
  V --> T[Knowledge, ledger, policy and candidate checks]
  T --> L
  V --> DB
  A --> H[Engineer review or PRD approval]
  H --> F[Requester verification]
  H --> G[Optional sandbox draft PR]
```

## Decisions and recovery

| Area | Design and trade-off |
| --- | --- |
| Provider | Codex CLI is the default. Bedrock uses Ergo‑1.0 through an explicit server setting. A shared action schema validates output, while the offline rehearsal uses the deterministic baseline. |
| Tools | Python exposes read-only synthetic knowledge, policy and ledger tools, plus two fixed repair candidates. The model sees recent case context and registered outputs, with at most five decisions per turn. Once it selects an allowed repair, the sandbox runs the checks, tries the other applicable candidate after a failure, and records review or escalation from the results. There is no additional model call after the checks finish. |
| Case writes | A user message commits before inference. Inference runs outside the write transaction. The final append checks the case version and saves the decision, evidence and repair result together. Retrying a pending assessment does not resend the message. |
| Product review | Case messages supply the baseline, target and constraints. The model can suggest a solution. The requirements view keeps both stakeholder positions and prior revisions, with approval restricted to the current conflict-free draft. |
| Ownership | The requester assigns linked tickets, the engineer delivers, and the requester confirms or reopens. The follow-up inbox derives reminders from stored events. |
| GitHub | The engineer can confirm a separately configured sandbox target. The app reruns the candidate and compares the expected sandbox source to the base. It writes the single tested file to a case-specific branch and reconciles an existing draft on retry. |

## Limits

- The project is a local demo with three password-protected roles in one shared workspace. Hosted identity, tenant isolation, login throttling and scheduled outbound reminders are outside its current design.
- The policy, ledger, regression checks and settlement control are synthetic. Candidate edits are limited to two Python functions. Passing checks support human review of the sample.
- This is a small workflow evaluation. Case wording, model responses and latency can vary. A provider error leaves the latest message saved with the case awaiting retry.
- The Bedrock and GitHub adapters have simulated HTTP coverage. Live use needs credentials and appropriate model or sandbox access.

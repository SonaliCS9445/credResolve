# Architecture and decision log

## Case lifecycle

```mermaid
flowchart TD
  UI[Browser dashboard] --> API[FastAPI and session checks]
  API --> DB[(SQLite case events and feedback)]
  API --> A[Assessment]
  A --> R[Offline prior]
  A --> L[Optional local Qwen or Ollama]
  R --> V[Validate evidence and action]
  L --> V
  V --> K[Historical cases and calling policies]
  K --> B[Collections investigation]
  K --> P[Product draft and conflicts]
  K --> Q[Clarification or escalation]
  B --> T[Replay and regression checks]
  T --> H[Review patch or escalate]
  P --> G[Reviewer approval]
  G --> W[Ticket owners and blockers]
  W --> F[Requester verification]
  F -->|Rejected| W
  F -->|Accepted| C[Closed]
  API --> UI
```

The diagram shows the branches the application can take. All results return through the API. Model output cannot execute arbitrary tools. The model influences classification, questions and proposed actions. Python selects supported tools, validates preconditions and records the result.

## Where the decisions live

| Source | Responsibility |
| --- | --- |
| accounts.py | One-time provisioning, password verification, browser sessions and role checks |
| backend.py | HTTP contract, event writes, workflow coordination and retries |
| reasoning.py | Offline baseline, structured model calls, citation checks and interventions |
| knowledge.py | Word overlap, reviewer evidence, policy validity and sample logs |
| investigation.py and sandbox.py | Scope extraction, synthetic records, counterfactual replay and checks |
| resolution.py | Bounded attempts and review diff |
| product.py | Attributed requirements, conflicting options, revision decisions and tickets |
| ownership.py | Ticket projection, dependencies, requester acceptance and reminders |
| web/ | Dashboard and forms served from the same application |

## Persistence and recovery

A case is an ordered sequence of events keyed by case ID and version. Structured results share that key in the assessments table. Account and session data live separately. Reviewer annotations carry the exact case version and their own sequence. PRD revision numbers count drafts and can differ from event versions.

1. A message commits before inference. A timed-out model leaves a pending case. Retry POST /cases/{case_id}/assess after recovery. Avoid resending the message.
2. Inference runs outside a SQLite write lock. BEGIN IMMEDIATE serializes the final version check and append. A stale write is rejected or the latest snapshot is returned. Clients refresh before retrying.
3. A reproduced bug records an investigation before attempting a fix. A pending propose_fix can resume. Completed assessments are idempotent. New case creation has no client idempotency key.
4. Approval and local ticket creation share an event. Only the exact latest draft can be approved. New intake pauses the current batch. Ticket updates are replayed to derive the board, so reloading does not create duplicate tasks.

## Decision log

| Decision | Alternative considered | Reason and trade-off |
| --- | --- | --- |
| FastAPI with plain browser JavaScript | Separate Next.js service | One process simplifies local setup. Client rendering needs careful escaping and browser tests. |
| SQLite and ordered events | Postgres and a job queue | Easy to reproduce on one laptop. The app replays histories and scans cases, limiting scale. |
| Local Qwen with a rules prior | Unassisted small model or hosted model | Raw classification was biased toward bugs. The prior improves known flows but can reinforce mistakes. Local execution avoids an API key at the cost of CPU latency. |
| Read-only tools and approved candidate functions | Execute generated patches | The fixture is reproducible and isolated. New defects outside the candidate set require human work. |
| Versioned PRDs with explicit conflict options | Latest statement wins | Keeps decisions attributable. Only supported conflict patterns are recognized. |
| Retrieval and annotations | Fine-tuning on all messages | Corrections are inspectable and reversible. The current 90-day validity period is a demo default. |
| Derived inbox | Scheduled external notifications | No background worker or duplicate delivery. A user must open the app to see reminders. |

## Limitations

- The English rules and templates cover a narrow set of workflows. A high score on development examples does not establish generalization. The model can make unsupported inferences and context length is finite.
- Policy versions and transaction data are fictional. Real logs, databases, source repositories, CI, external issue trackers and PR creation require authorized integrations.
- The patch is a suggestion. Only the supplied candidate functions run. The app does not deploy, merge or independently confirm that a real-world bug was fixed.
- All users see the same workspace. There is no tenant isolation, password recovery, login throttling or hosted identity provider. Use only trusted local development data.
- The case history is an application audit trail. There is no tamper-proof archive, distributed tracing, notification service or scheduled escalation worker.
- Reminder dates are calculated from stored UTC events. The dashboard refreshes its inbox every minute. A blocker or missed target still depends on a person reporting it.
- Deployment files are supplied for local use. Container execution and public hosting have not been verified.

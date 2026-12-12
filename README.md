# CredResolve

The agent owns a case from an ambiguous report through verified resolution.
The original requester can reject the result and reopen the case.

## Seven-day build plan

1. Build a synthetic collections sandbox with reproducible failures and independent regression checks. Add SQLite cases and append-only events for messages, actors, evidence and decisions.
2. Connect a model to a chat UI. Have it propose a classification, evidence references, unknowns and one next action. Validate these proposals in Python. Replay history across sessions and test whether new facts change the classification without repeating questions.
3. Integrate read-only investigation tools. Compare dashboard totals to the ledger for the same date and team (scenario 1). For blocked calls after 7 PM, check applicable policy versions and tenant settings before diagnosing a defect (scenario 3). Surface missing or conflicting evidence.
4. Test isolated changes, record failed assertions, revise the hypothesis and limit retries (scenario 5). Escalate with reproduction, evidence and attempts on exhaustion. Only offer a review PR after passing tests. Never deploy to production.
5. For agent productivity (scenario 2), elicit affected users, bottleneck, baseline and target before selecting a solution. Draft a versioned PRD with alternatives, dependencies, edge cases, acceptance tests and metrics. Preserve conflicting stakeholder statements (scenario 4), block approval until resolved and bind approval to the exact revision before creating tickets.
6. Track owners, dependencies, due reminders, approvals and requester verification. Retrieve prior cases and documentation with source and date. Test duplicate detection, human corrections, role checks, restart recovery and repeated actions.
7. Run all five scenarios and unseen variants. Report decision accuracy, redundant questions, forbidden actions, latency and token usage. Package deployment, architecture notes, limitations and a short demo video. Rehearse a workflow change.

## Decision log

- Start with Python and SQLite for a single-instance demo. A distributed queue and multiple services add recovery work before we have measured demand. Persist tool outcomes and use idempotency keys before adding retries.
- Let the model select the next question or tool from evidence. A fixed questionnaire would fail on unseen requests. Enforce permissions and approval gates in code because model outputs can be wrong.
- Start with synthetic data and deterministic regression checks. Live customer data is unnecessary to reproduce an aggregation defect. The sandbox tests measure software behavior only. Agent evaluations will need separate conversation traces.

## Current scope

Only the standalone sandbox is implemented. Run with Python 3.10+ from this folder.

    python sandbox.py
    python -m unittest discover -v

Synthetic amounts are integer rupees. A collection counts only when settled.
Compare the original calculation, a partial correction and a reference solution.
The partial correction matches the reported case but fails on reversed payments.
These examples are fixtures for future tool integration. No model selects or writes fixes yet.

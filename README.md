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

- Store each case as ordered events. A message triggers reassessment while retaining the last classification. SQLite serializes writes and the API rejects stale versions. Reading the entire history is acceptable for short demo conversations but will need pagination for long cases.

## Local setup

Tested on Python 3.14 in PowerShell. From the repository root run

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m unittest discover -v
    .\.venv\Scripts\python.exe -m uvicorn backend:create_app --factory --host 127.0.0.1

Open http://127.0.0.1:8000/docs and try POST /cases with

    {"actor":"Sam","text":"Calls fail after 7 PM"}

Use the returned id in POST /cases/{case_id}/decisions with

    {"version":1,"actor":"Reviewer","text":"Check the tenant cutoff before assuming a defect","category":"unknown","next_step":"investigate"}

POST /cases/{case_id}/messages accepts actor, text and the latest version.
On HTTP 409 fetch GET /cases/{case_id} and reconcile changes before retrying.
GET /cases lists reports. Data persists in cases.sqlite with UTC timestamps.

## Current scope

Local demo only. Actor names are self-reported and anyone with access can read or append events. Use synthetic data only. Manual decisions and automatic assessment are available. Authentication and production integrations remain pending.

Run python sandbox.py separately. Synthetic amounts are integer rupees. Only settled payments count. The partial fix passes the original case but fails on reversed payments. The reference solution passes all checks.

## Assessment and chat

POST /chat starts a case and assesses the report. Try this in /docs.

    {"actor":"Sam","text":"The collection dashboard shows incorrect numbers."}

POST /cases/{case_id}/chat continues the conversation using the returned id and version.

    {"actor":"Sam","version":2,"text":"North on 2026-12-01. Expected 1200 but saw 1500."}

The latest decision contains assessment.question, missing facts, a rationale and evidence as message version numbers. For dashboard investigations the decision is followed by an investigation event. Product decisions can generate a PRD. Other investigation types remain recommendations.

By default offline-rules uses English keyword patterns and canned questions. It can misread negation, corrections and conflicts. It is a development baseline and does not meet the dynamic reasoning requirement alone.

For model-generated questions set $env:CRED_OLLAMA_MODEL to an installed model name before starting Uvicorn. This requires a separately running local Ollama server on port 11434 with structured output support. The complete case history goes to that server. Live inference is unverified. Tests simulate model responses and do not measure real model accuracy.

## Decision log update

Chat saves the message before inference so interruptions cannot lose the report. A failed chat assessment returns the saved case with assessment_error. Retry POST /cases/{case_id}/assess without resending the message. The service never silently switches a configured model to offline rules. Schema and citation checks reject malformed answers and unknown message references, but cannot prove a cited message supports a claim. Repeated identical questions trigger review. Semantic repetition can still slip through.

## Collections investigation

Try the two chat requests above. Read the investigation event's investigation field and use the returned case version for further messages. On North, 2026-12-01 the sandbox shows INR 1500 against INR 1200 settled. Removing pending payments reduces the displayed amount by INR 300. On North, 2026-12-02 reversed payments explain INR 200. The next step propose_fix indicates a reproduced discrepancy. No patch is applied.

Only a bug assessment requesting investigation with "collection dashboard" or "collections dashboard" in user messages activates this tool. It recognizes North or South, ISO dates and simple labeled whole-rupee amounts such as "expected 1200 saw 1500". Unrecognized amounts may be omitted. Findings describe only the synthetic records. No production logs, external APIs or customer data are queried.

If details conflict, send a complete replacement example such as "Correction: North 2026-12-01 expected 1200 saw 1500". Earlier examples remain in the history. An identical clarification triggers escalation for human review. This is a state change only.

The application runs a fixed read-only calculation after assessment and records both events atomically. This keeps arithmetic independently testable and prevents model output from selecting arbitrary code. A tool outage leaves the message available for retry through /assess.

## Failed fix and recovery (scenario 5)

After a reproduced discrepancy, the API automatically evaluates at most two trusted functions. The final resolution event links to the investigation version and records each hypothesis, replay result and regression failure. POST /cases/{case_id}/assess resumes a pending propose_fix after a restart. Repeating it after completion leaves the history unchanged.

For North on 2026-12-01, excluding pending payments fixes the example but leaves the 2026-12-02 reversal in the total (700 versus 500). The resolver then tries counting settled payments only. A report involving reversals directly skips the pending-only hypothesis. Passing the original example and all four independent checks produces a unified diff in resolution.patch and moves the case to review_fix. No change is applied and no remote PR is opened.

Run the failure demonstrations from PowerShell with

    .\.venv\Scripts\python.exe -m unittest -v test_reasoning.ChatTests.test_dashboard test_reasoning.ChatTests.test_exhaustion test_reasoning.ChatTests.test_validation_outage

The exhaustion test substitutes a broken second candidate. The outage test interrupts validation. Both should produce escalate without a patch. Escalation is recorded locally for engineering review.

Decision log update: Use a bounded set of trusted candidate functions so the demo can exercise real regression failures without executing model-generated code. This limits the resolver to the synthetic dashboard. Candidate selection and the retry policy are deterministic. The generated patch delegates to the tested function. It still requires human review.

## Product demo (scenarios 2 and 4)

Use /docs. Each follow-up uses the latest case version, distinct from the PRD revision number. The examples assume offline mode and a fresh case.

1. POST /chat with {"actor":"Sam","text":"We need AI to improve agent productivity."}
2. POST /cases/{case_id}/chat with {"actor":"Sam","version":2,"text":"Agents spend 10 minutes on manual notes."}
3. Use the same chat route with {"actor":"Sam","version":4,"text":"Target 5 minutes."} Inspect the PRD at version 7. The editable draft is a proposal for review. No AI solution has been agreed.
4. Add {"actor":"Lee","version":7,"text":"Target 3 minutes."} The new PRD at version 10 preserves both targets and blocks approval.
5. POST /cases/{case_id}/resolve-conflict with {"actor":"Sam","version":10,"field":"target","value":"5 minutes","reason":"The pilot team agreed on five minutes."}
6. POST /cases/{case_id}/approve with {"actor":"Sam","version":11}. The approval event contains two local tickets. Repeating approval returns 409. New input requires a fresh review. Previous approvals and tickets remain in history.

Decision log update: For the prototype the original requester reviews the PRD. Actor names are self-reported, so this is a workflow demonstration without authenticated access control. Record the exact case version, options and rationale to retain agreed decisions across revisions. A change to the conflicting evidence reopens review. Approval and ticket creation share a transaction.

Draft generation uses English patterns and templates even when Ollama assesses the conversation. It supports a single time or percentage metric and detects different baseline or target values and matching actions with opposing must or should rules. It can miss paraphrases and misread different roles or units. Verify the source messages, proposed scope, dependencies and acceptance criteria before approval. Ticket tracking and external tracker sync are pending.

## Browser dashboard

After starting Uvicorn as above, open http://127.0.0.1:8000/ in a browser. FastAPI serves the HTML, CSS and JavaScript directly. This keeps local startup to one process and avoids a separate frontend build.

- Choose Investigate a bug and send the prefilled message. Reply with "North on 2026-12-01 expected 1200 got 1500". Expand the ledger evidence, failed candidate and proposed patch.
- Start a new product idea as Sam. Follow the product demo above using the chat box. Switch the sidebar demo identity to Lee to add a competing target. Switch back to Sam and open Requirements to resolve and approve. The version is supplied automatically.
- Open Tickets to see local tickets from all approved revisions. This board is read-only. Earlier tickets remain visible after a new revision. Use Activity for individual case events. Reload a case to pick up changes from another browser.

The optional browser check needs installed Chrome, Playwright and free port 8731. It runs with a temporary database in offline mode.

    .\.venv\Scripts\python.exe -m pip install playwright
    .\.venv\Scripts\python.exe browser_check.py

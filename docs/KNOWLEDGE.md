# Knowledge and calling investigation

## Demo for scenario 3

Sign in as Sam. Start a new case with "The system is not allowing agents to call customers after 7 PM. Please fix this." Reply "North team on 2026-12-01." Expand the calling evidence in Conversation. Assessment details also preserve the proposed classification before policy review.

All times, policies and records are fictional sandbox examples. The fixture includes a denied call at 19:05 local time on 2026-12-01. Repeat the demo with a different team to compare the following outcomes.

| Team | Evidence | Expected response |
| --- | --- | --- |
| North | The 2025 rule expired. The 2026 cutoff and setting are 19:00. | Verify an intentional restriction with Operations |
| South | The policy says 20:00 but the setting says 19:00. | Escalate for configuration review |
| East | Both windows allow 19:05 but the time check denied the call. | Escalate a suspected defect |
| West | Two active policy documents disagree. | Escalate the policy conflict |
| Central | Only an expired rule exists. | Ask Operations for dated evidence |

Use one team and an ISO date. A reply starting with "Correction:" replaces ambiguous scope. Other dates lack matching call records. A matching example does not identify a particular customer's call. The tool makes no configuration changes. Escalation is a local workflow state.

## Reviewer feedback

1. As Sam report "PDF invoices downloaded from the portal are blank". Submit the same text in another new case to see a possible duplicate. No records are merged.
2. As Reviewer open the original case, select Knowledge and record a correction with supporting evidence. Use confirmed resolution only after verification outside the app.
3. As Sam submit the same initial report again. The agent cites the earlier finding and asks for confirmation. A new message can change the assessment. Contradictory current classifications trigger human review.

The Knowledge tab captures up to five matches at assessment time. Initial reports are compared by word overlap (Jaccard similarity of at least 0.45 with three shared terms) or exact normalized text. Historical PRDs remain linked proposals. Only exact initial matches can supply classification guidance. The latest reviewer entry must match the current case version and be under 90 days old. Older feedback remains visible. The calling tool takes priority over previous reports.

The reviewer API appends feedback separately so a note does not invalidate an approved PRD. POST /cases/{case_id}/feedback requires actor, case version, previous feedback count, category, outcome and note. The count and version are checked together. The app preserves the original assessment and all revisions.

## Trade-offs

Local retrieval is auditable and uses no external embedding service. It scans the shared workspace and can miss paraphrases or overmatch generic wording. The 90-day window and overlap threshold are demo defaults. This is retrieval and explicit feedback, with no model weight updates. Calling policies live in knowledge.py and require a code update to change. Confirmation of historical fixes relies on the reviewer. Real policy repositories, telephony logs, external notifications and semantic search remain outside this prototype.

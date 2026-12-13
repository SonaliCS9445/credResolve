# Demo and interview notes

## Present the reasoning

The [narrated video](CredResolve-demo.mp4) shows all five scenarios in the current UI, using a fresh offline rehearsal workspace. The [evaluation notes](EVALUATION.md) record the separate live Codex run. For a live demo, launch with the default provider and allow time for inference between steps.

| Demo moment | Detail to point out |
| --- | --- |
| Dashboard | Choose **Reconcile the dashboard**. Reply that North on 2026-12-01 expected ₹1,200 and saw ₹1,500. The ledger identifies ₹300 pending. Lee can accept the passing candidate and Sam can confirm the result. |
| Failed repair | Choose **Escalate a failed repair** and provide the same scope. The injected extra settlement makes both candidates fail. Read their checks before handing off the open case. |
| Calling | Choose **Check the calling cutoff**. Supply North, 2026-12-01, 19:05 Asia/Kolkata. Repeat for South or East to see configuration and suspected defect outcomes. |
| Product | Choose **Draft a productivity brief**. Explain who writes after-call notes, the 10-minute baseline, the 5-minute target, and the manual review requirement. |
| Conflict | Return to the productivity case as Lee and say “Target 3 minutes.” Sign in as Reviewer, choose one target with a reason, and approve the latest revision. |
| Delivery | The implementation is submitted, yet the requester reopens it because eight minutes misses the five-minute goal. |

## Questions to rehearse

**What is autonomous?** The app persists the message, assesses intent, checks policy evidence, runs approved local tools and evaluates candidates without a separate command at each step. Human decisions still control approval and outcome verification. A patch is never automatically published.

**Where can it be wrong?** In the [older Qwen intake experiment](archive/live_results.json), the blank-invoice report stayed unclassified. Validation changed the proposed action from verification to clarification. The [live Codex evaluation](evaluation-release-codex.json) covers five separate workflow scenarios. Measuring general accuracy would require unseen examples and human grading of the questions.

**Why retain both raw and final decisions?** It lets you distinguish model errors from errors in the prior, validators or tool routing. Open Assessment details and compare the model review with the persisted action.

**Why avoid a long database transaction around inference?** A local model call can take several seconds. The version check catches updates from another stakeholder while the model runs.

**How does feedback change later cases?** Reviewer annotations are separate from the original decision. Exact repeats can use recent evidence as a hypothesis. Similar wording alone only suggests a link.

## Live change rehearsal

1. Run `python -m unittest -v tests.test_knowledge.CallingTests` in the active virtual environment.
2. In a disposable checkout, change the South dialer cutoff in `credresolve/knowledge.py` from 19 to 20. Leave its denied 19:05 log and policy unchanged.
3. Rerun the tests. The previous configuration expectation should fail because neither source explains the denial. Inspect the suspected defect branch.
4. Explain why updating the expectation is justified only if the fixture change is intentional. Keep this exercise out of the submitted baseline.

For a second exercise, change the reminder duration in ownership.deadline and add a boundary test with an injected UTC time. Explain why the derived inbox needs no database migration.

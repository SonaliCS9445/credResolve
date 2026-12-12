# Demo and interview notes

## Present the reasoning

Start with the case the user actually reported. Ask the evaluator to follow one decision from the user message to the evidence to the next step. The [video](CredResolve-demo.mp4) uses a fresh synthetic workspace, local inference, captioned browser captures and edited timing. The five cases are connected across roles. No external systems are contacted.

| Demo moment | Detail to point out |
| --- | --- |
| Dashboard | The agent needs scope. Removing INR 300 of pending payments explains the discrepancy. |
| Failed attempt | The first fix leaves INR 200 of reversed payments. The report records the counterexample. |
| Calling | The applicable North policy is v2. Another team can produce a different outcome for the same symptom. |
| Product | The target comes from the stakeholder. The editable draft is only a proposed solution. |
| Conflict | The reviewer sees both source messages. The selected value and rationale appear in the next revision. |
| Delivery | The implementation is submitted, yet the requester reopens it because eight minutes misses the five-minute goal. |

## Questions to rehearse

**What is autonomous?** The app persists the message, assesses intent, checks policy evidence, runs approved local tools and evaluates candidates without a separate command at each step. Human decisions still control approval and outcome verification. A patch is never automatically published.

**Where can it be wrong?** Inspect the blank invoice trace. The model could not classify a novel symptom. The guard replaced verify with clarify. A general model benchmark would require unseen scenarios and human grading of each question.

**Why retain both raw and final decisions?** It lets you distinguish model errors from errors in the prior, validators or tool routing. Open Assessment details and compare the model review with the persisted action.

**Why avoid a long database transaction around inference?** A local model call can take several seconds. The version check catches updates from another stakeholder while the model runs.

**How does feedback change later cases?** Reviewer annotations are separate from the original decision. Exact repeats can use recent evidence as a hypothesis. Similar wording alone only suggests a link.

## Live change rehearsal

1. Run python -m unittest -v test_knowledge.CallingTests in the active virtual environment.
2. In a disposable checkout, change the South dialer cutoff in knowledge.py from 19 to 20. Leave its denied 19:05 log and policy unchanged.
3. Rerun the tests. The previous configuration expectation should fail because neither source explains the denial. Inspect the suspected defect branch.
4. Explain why updating the expectation is justified only if the fixture change is intentional. Keep this exercise out of the submitted baseline.

For a second exercise, change the reminder duration in ownership.deadline and add a boundary test with an injected UTC time. Explain why the derived inbox needs no database migration.

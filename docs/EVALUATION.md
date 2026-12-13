# Evaluation

The evaluator drives the authenticated FastAPI routes with a fresh SQLite database for each of the five synthetic scenarios. It records the provider, submitted messages, workflow outcomes, evidence, run time, model steps, and available token usage.

```sh
python -m unittest discover -v
python -m scripts.evaluate --mode offline
python -m scripts.evaluate --mode default --out evaluation.json
python -m scripts.evaluate --mode bedrock --case dashboard
python -m scripts.browser_check
```

## Pass criteria

| Scenario | Required outcome |
| --- | --- |
| Dashboard discrepancy | Ask for scope, reconcile ₹1,500 against ₹1,200, pass an isolated candidate, and close after engineer review and requester confirmation. |
| Productivity request | Ask for missing facts, then draft a PRD with a 10-minute reported baseline and the separate 5-minute target. |
| Calling cutoff | The same report follows the policy for North, flags the configuration difference for South, and flags a suspected defect for East. |
| Stakeholder conflict | Preserve the competing 5- and 3-minute targets. The reviewer resolves the conflict before approval creates two dependent tickets. |
| Failed repair | Both candidate tests fail the synthetic fixture. Escalate with evidence and leave the case open. |

## Recorded checks

- [Offline scenario results](evaluation-offline.json) passed all five. This tests the application and sandbox without model inference.
- Live Codex passed all five scenarios across two checks. The [full run](evaluation-codex.json) passed dashboard, productivity, calling, and failed repair. The [focused conflict rerun](evaluation-codex-conflict.json) passed after the workflow began routing attributed conflicts directly to the Reviewer. The [first run](archive/evaluation-codex-first-pass.json) is retained for comparison.
- The Chrome check uses the offline provider with a fresh test database. The [captioned walkthrough](CredResolve-demo.mp4) is also an offline rehearsal.
- HTTP tests simulate the Bedrock response and GitHub writes. No live Bedrock request or real draft publication is included in these results.

The [original Qwen intake traces](archive/live_results.json) and [earlier unassisted traces](archive/initial_results.json) remain available for comparison. They describe an older intake-only experiment with seven synthetic snapshots. The workflow runs above measure different behavior.

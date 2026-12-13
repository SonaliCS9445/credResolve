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

## Submission check

On 13 December 2026, all five scenarios passed together in one run from a clean local checkout of commit `347dde1`. The provider was the default signed-in Codex CLI. Each scenario recorded nonzero output tokens. The evaluator created a fresh database for each scenario. [Live results](evaluation-release-codex.json)

| Scenario | Elapsed | Model calls |
| --- | ---: | ---: |
| Dashboard discrepancy | 30.30 s | 3 |
| Productivity request | 34.18 s | 3 |
| Calling cutoff across three teams | 84.53 s | 9 |
| Stakeholder conflict | 48.32 s | 4 |
| Failed repair | 27.19 s | 3 |

**40 automated tests passed**, along with **5/5 offline scenarios** and the Chrome workflows at desktop and phone widths. The [3:23 narrated walkthrough](CredResolve-demo.mp4) records the current UI and includes chapters for the five scenarios. It uses a separate offline rehearsal workspace. The [offline results](evaluation-release-offline.json) measure the application and sandbox without model inference.

The [initial clean run](archive/evaluation-clean-first-pass.json) passed four scenarios and stopped on a rejected model response during the failed-repair turn. The repair flow now records review or escalation directly from the completed sandbox checks. Earlier [live](evaluation-codex.json), [focused conflict](evaluation-codex-conflict.json), and [offline](evaluation-offline.json) results remain available.

Bedrock and GitHub publishing were checked with simulated HTTP responses. Live Bedrock, actual draft publication, and a Docker image build remain outside this verification.

The [original Qwen intake traces](archive/live_results.json) and [earlier unassisted traces](archive/initial_results.json) remain available for comparison. They describe an older intake-only experiment with seven synthetic snapshots. The workflow runs above measure different behavior.

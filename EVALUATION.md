# Evaluation report

## Live intake

Qwen2.5 1.5B Instruct Q4_K_M ran locally on CPU with llama.cpp, four threads, one slot, an 8192-token context and temperature zero. Seven synthetic message histories were assessed sequentially. Each row is one inference. The model receives a preliminary rule-based hint where available. The final column uses the supplied local tokenizer counts returned by the server.

| Case | Expected category and next step | Observed after validation | Seconds | Tokens |
| --- | --- | --- | ---: | ---: |
| Ambiguous dashboard | bug / clarify | Match | 5.34 | 295 |
| Dashboard with scope | bug / investigate | Match | 4.98 | 317 |
| Productivity request | feature / clarify | Match | 4.69 | 284 |
| Measured goal | feature / draft_prd | Match | 4.64 | 349 |
| Evening restriction | unknown / clarify | Match | 5.31 | 301 |
| Reported team policy | operational / investigate | Match | 3.20 | 283 |
| Blank invoice download | bug / clarify | unknown / clarify | 5.21 | 268 |

Six of seven passed (85.7%). Median latency was 4.98 seconds. Total usage was 2,097 tokens across the seven calls. There were no billed API tokens. Local CPU time, memory and electricity still have cost. Latency excludes loading weights, later tool calls and browser rendering.

A pass requires the expected category and action plus a nonempty question and missing facts exactly when clarification is required. The raw and reconciled outputs both scored 6/7. Validation shortened the dashboard question and prevented an unsupported verification on the invoice report. The invoice classification still fails. These checks do not judge the completeness of the rationale or whether a question is useful.

The snapshots were used during development. They are not a held-out accuracy estimate. They exercise the intake layer before knowledge retrieval. For example, a user statement about a cutoff can prompt investigation while the policy tool still needs an applicable team, date and evidence. The separate Chrome and API tests exercise those later steps.

## Reproduce

Run from the project root after the [setup steps](README.md). Live evaluation requires the [local model](LOCAL_AI.md). Replay uses the saved predictions, retaining timings and token counts. Both commands write live_results.json. Copy the original if comparing runs.

    .\.venv\Scripts\python.exe evaluate_live.py --replay
    .\.venv\Scripts\python.exe evaluate_live.py

Inspect [current traces](live_results.json) for the expected action, raw answer, intervention and final answer. [Early traces](initial_results.json) preserve the original small-model bias toward bug classification. The prompts changed between runs.

## Workflow verification

Run all 31 automated tests and the optional Chrome check.

    .\.venv\Scripts\python.exe -m unittest discover -v
    .\.venv\Scripts\python.exe -m pip install -r requirements-demo.txt
    .\.venv\Scripts\python.exe browser_check.py

| Concern | Check |
| --- | --- |
| Recovery | Model timeout keeps the message. Fabricated citations fail validation. Reassessment after success adds no event. |
| Failed autonomous fix | The pending-only candidate passes the example and fails a reversal. The settlement rule passes all checks. Exhaustion or validator outage leaves no patch. |
| Repeated questions | The rules baseline escalates identical clarifications. The checks do not detect semantic paraphrases. |
| Evidence quality | Expired or conflicting policies cannot determine a diagnosis. Conflicting reviewer feedback triggers escalation. |
| Approval and roles | Signed-out reads and mismatched actors are rejected. Old drafts cannot be approved. One approval yields two tickets. |
| Ownership | A missed outcome reopens work. Dependent measurements wait for redelivery. Accepted work survives restart. |

To demonstrate the all-candidates-fail branch without editing the application run

    .\.venv\Scripts\python.exe -m unittest -v test_reasoning.ChatTests.test_exhaustion test_reasoning.ChatTests.test_validation_outage

The tests substitute a faulty candidate and a failing validator in isolated databases. The browser check runs the baseline in temporary storage. The accompanying captioned walkthrough was captured with Qwen enabled. Neither uses the developer's accounts.

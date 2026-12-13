# Local model demo

The local runtime and weights are already installed on the development machine.
They are excluded from Git. To reproduce on Windows x64, download these files
and match the SHA-256 digests before use.

- [llama.cpp b13171 CPU](https://github.com/ggml-org/llama.cpp/releases/download/b13171/llama-b13171-bin-win-cpu-x64.zip) unpacked into .local-model/runtime
  (5d91f747a77f5418ba825ec7f6b7a51c31fdbada720a51ad6ba3c3982525fbef)
- [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf) saved as .local-model/qwen.gguf
  (6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e)

After installing the README dependencies, run these commands in separate
PowerShell terminals from the project directory. Skip servers already running.

    .\.local-model\runtime\llama-server.exe -m .\.local-model\qwen.gguf -c 8192 -np 1 -t 4 --host 127.0.0.1 --port 8091 --alias qwen-local --log-disable

    $env:CRED_PROVIDER="llama"
    .\.venv\Scripts\python.exe -m uvicorn credresolve.backend:create_app --factory --host 127.0.0.1 --port 8001

Open http://127.0.0.1:8001/ and look for llama.cpp/qwen-local on the decision.
Use synthetic inputs only. This instance shares the local cases database with
the offline instance. The flag takes precedence over Ollama. Model failure
leaves the message available for retry. Long histories can exceed the context
window. PRD templates, sandbox fixes and approvals still run in Python.

## Evaluation and decision log

    .\.venv\Scripts\python.exe -m scripts.evaluate_live
    .\.venv\Scripts\python.exe -m scripts.evaluate_live --replay

The first command writes qwen-evaluation.json. Replay reads the archive and runs the current
validation logic on stored raw predictions and preserves original timings.
Initial unassisted results in initial_results.json showed a strong bias toward
bugs. A later experiment fed the model complete rule outputs and it copied the
sample questions. The implemented approach passes provisional categories, steps
and gaps for recognized requests but withholds questions and rationales. The
model writes those. Python checks citations and favors recognized workflows
on disagreement. See Assessment details for raw output and interventions.
This can preserve errors in the rules. No paid inference service is required.

Six of seven synthetic intake snapshots matched the expected category, next
step and presence of a question and missing facts. Median request time was 4.98 s.
These development cases informed prompt changes. They do not measure general
accuracy, semantic question quality or autonomous tool completion. The blank
invoice case remained unknown. A replayed guard now asks for clarification
instead of verifying an unresolved case. The score still counts this as a miss.
The model can ask redundant questions and make unsupported assumptions.

For Ollama set `CRED_PROVIDER=ollama` and `CRED_OLLAMA_MODEL`. It connects to the local Ollama API on port 11434.

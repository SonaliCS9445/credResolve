"""Exercise local inference on synthetic conversations without touching case data."""
import json
from pathlib import Path
from time import perf_counter

from credresolve.reasoning import Assessment, llama_model, reconcile
import sys

ARCHIVE = Path(__file__).resolve().parents[1] / "docs" / "archive"

SCENARIOS = [
    ("dashboard", ["The collection dashboard is showing incorrect numbers."], "bug", "clarify"),
    ("reproduction", ["The collection dashboard is showing incorrect numbers.",
                      "North on 2026-12-01 expected 1200 got 1500."], "bug", "investigate"),
    ("product", ["We need AI to improve agent productivity."], "feature", "clarify"),
    ("draft", ["We need AI to improve agent productivity.", "Agents spend 10 minutes on manual notes.",
               "Target 5 minutes."], "feature", "draft_prd"),
    ("restriction", ["The system is not allowing agents to call customers after 7 PM. Please fix this."],
     "unknown", "clarify"),
    ("policy", ["Agents cannot call customers after 7 PM.", "Our team policy has a 7 PM cutoff."],
     "operational", "investigate"),
    ("new_issue", ["Invoices downloaded from the portal are blank."], "bug", "clarify"),
]


def run():
    path = ARCHIVE / "live_results.json"
    cache = {r['name']: r for r in json.loads(path.read_text())} if '--replay' in sys.argv else {}
    results = []
    for name, texts, category, step in SCENARIOS:
        events = [dict(version=2*i+1, kind="message", actor="Sam", text=t) for i,t in enumerate(texts)]
        start = perf_counter()
        row = dict(name=name, expected_category=category, expected_step=step)
        try:
            raw = Assessment(**cache[name]["raw"]) if cache else llama_model(events)
            row["usage"] = cache[name].get("usage", {}) if cache else raw._usage
            row["raw"] = raw.model_dump()
            final = reconcile(events, raw)
            row["final"] = final.model_dump()
            row["intervention"] = final._audit["intervention"]
            for key, value in (("raw", raw), ("final", final)):
                row[key + "_pass"] = (value.category == category and value.next_step == step
                                      and bool(value.question) == (step == "clarify")
                                      and bool(value.missing) == (step == "clarify"))
        except Exception as error:
            row["error"] = type(error).__name__
        row["seconds"] = cache[name]["seconds"] if cache else round(perf_counter() - start, 2)
        results.append(row)
        print(row, flush=True)
    for key in ("raw_pass", "final_pass"):
        print(key, sum(bool(row.get(key)) for row in results), "/", len(results))
    if not cache:
        Path("qwen-evaluation.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    run()

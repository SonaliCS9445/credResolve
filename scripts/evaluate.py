"""Drive each assignment scenario through the authenticated application API."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from credresolve.backend import create_app
from tests.test_support import TestClient

COLLECTIONS = "The collection dashboard is showing incorrect numbers."
SCOPE = "North on 2026-12-01. The payments ledger should show 1200 but the dashboard showed 1500."
PRODUCT = "We need AI to improve agent productivity."
DETAILS = "Operations agents spend 10 minutes on manual after-call notes. Target 5 minutes. Agents must review drafts."
CALL = "The system is not allowing agents to call customers after 7 PM. Please fix this."
NAMES = ("dashboard", "product", "calling", "conflict", "failed-repair")


def scenario(name, mode):
    started = monotonic()
    cases = []
    outputs = []

    def post(route, **body):
        response = client.post(route, json=body)
        data = response.json()
        outputs.append(dict(route=route, input=body, status=response.status_code,
                            step=data.get("next_step"), error=data.get("assessment_error") or data.get("detail")))
        response.raise_for_status()
        cases.append(data)
        if data.get("assessment_error"):
            raise AssertionError(data["assessment_error"])
        return data

    def chat(text, case=None, actor="Sam", fixture="standard"):
        if case is None:
            return post("/chat", actor=actor, text=text, fixture=fixture)
        return post(f"/cases/{case['id']}/chat", actor=actor, text=text, version=case["version"])

    def require(condition, explanation):
        if not condition:
            raise AssertionError(explanation)

    error = None
    with TemporaryDirectory() as folder:
        client = TestClient(create_app(Path(folder) / "evaluate.sqlite", provider=mode))
        actual_provider = client.get("/auth/status").json()["provider"]
        try:
            if name in {"dashboard", "failed-repair"}:
                fixture = "failed_repair" if name == "failed-repair" else "standard"
                require((start := chat(COLLECTIONS, fixture=fixture))["next_step"] == "clarify",
                        "An ambiguous discrepancy should ask for scope.")
                result = chat(SCOPE, start)
                report = next((e["resolution"] for e in reversed(result["events"]) if e.get("resolution")), {})
                if name == "failed-repair":
                    require(result["next_step"] == "escalate" and not report.get("patch"), "Failed repair must escalate.")
                    require(len(report["attempts"]) == 2 and all(a["failures"] for a in report["attempts"]),
                            "Both candidates must run and fail real checks.")
                else:
                    require(result["next_step"] == "review_fix" and report.get("patch"), "Expected a passing review.")
                    require(any(a["passed"] and a["replay_actual"] == 1200 for a in report["attempts"]),
                            "Passing candidate must reconcile to INR 1,200.")
                    result = post(f"/cases/{result['id']}/outcome", actor="Lee", version=result["version"],
                                  operation="accept_patch", note="Reviewed the fixture and passing checks.")
                    result = post(f"/cases/{result['id']}/outcome", actor="Sam", version=result["version"],
                                  operation="confirm", note="Confirmed the reported ledger discrepancy is addressed.")
                    require(result["next_step"] == "closed", "Requester confirmation should close the case.")
            elif name in {"product", "conflict"}:
                first = chat(PRODUCT)
                require(first["next_step"] == "clarify", "An ambiguous idea should prompt discovery.")
                case = chat(DETAILS, first)
                require(case["next_step"] == "await_approval", "A measurable draft should be ready for review.")
                doc = case["events"][-1]["prd"]
                require(doc["baseline"] == "10 minutes" and doc["target"] == "5 minutes", "Keep baseline and target distinct.")
                if name == "conflict":
                    case = chat("Target 3 minutes.", case, actor="Lee")
                    require(case["next_step"] == "resolve_conflict", "A competing target must pause approval.")
                    root = f"/cases/{case['id']}"
                    case = post(root + "/resolve-conflict", actor="Reviewer", version=case["version"],
                                field="target", value="5 minutes", reason="Keep the requester-approved pilot target.")
                    case = post(root + "/approve", actor="Reviewer", version=case["version"])
                    require(len(case["tickets"]) == 2 and case["tickets"][1]["depends_on"] == case["tickets"][0]["id"],
                            "The exact approved revision should create two dependent tickets.")
            else:
                for team, expected in (("North", "policy"), ("South", "configuration"), ("East", "suspected_bug")):
                    first = chat(CALL)
                    require(first["next_step"] == "clarify", "An unscoped call report should prompt clarification.")
                    case = chat(f"{team} team, 2026-12-01. Denied at 19:05 Asia/Kolkata.", first)
                    evidence = next((e["investigation"] for e in reversed(case["events"]) if e.get("investigation")), {})
                    require(evidence.get("status") == expected, f"{team} must be classified from its own evidence.")
        except Exception as exc:
            error = str(exc)
    last_by_id = {row["id"]: row for row in cases if "id" in row}
    evidence = [event for case in last_by_id.values() for event in case["events"]
                if event["kind"] in {"decision", "investigation", "resolution", "prd", "approval", "outcome"}]
    model_steps = [step for event in evidence if event.get("assessment")
                   for step in (event["assessment"].get("model_review") or {}).get("steps", [])]
    return dict(scenario=name, provider=actual_provider, passed=error is None, error=error,
                elapsed_seconds=round(monotonic() - started, 2), model_steps=len(model_steps),
                observations=outputs, evidence=evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["default", "offline", "codex", "bedrock"], default="default")
    parser.add_argument("--case", choices=NAMES, action="append")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    results = []
    for name in args.case or NAMES:
        result = scenario(name, None if args.mode == "default" else args.mode)
        results.append(result)
        status = "PASS" if result["passed"] else f"FAIL ({result['error']})"
        print(f"{name}: {status} [{result['provider']}, {result['elapsed_seconds']}s, "
              f"{result['model_steps']} model steps]", flush=True)
    if args.out:
        args.out.write_text(json.dumps(dict(started_mode=args.mode, recorded_at=datetime.now(timezone.utc).isoformat(),
                                            synthetic=True, results=results), indent=2) + "\n", encoding="utf-8")
    return 0 if all(row["passed"] for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

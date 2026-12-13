"""Evaluate trusted sandbox functions without executing generated code."""
from difflib import unified_diff
from pathlib import Path

from credresolve import sandbox


def revised_source(name, source):
    if name not in {"exclude_pending", "settled_only"}:
        raise ValueError("Unknown candidate.")
    original = "def dashboard(rows):\n    return sum(p.amount for p in rows)"
    if source.count(original) != 1:
        raise ValueError("Dashboard source changed")
    return source.replace(original, f"def dashboard(rows):\n    return {name}(rows)")


def review_patch(name):
    source = Path(sandbox.__file__).read_text(encoding="utf-8")
    revised = revised_source(name, source)
    return "".join(unified_diff(source.splitlines(True), revised.splitlines(True),
                                fromfile="a/credresolve/sandbox.py", tofile="b/credresolve/sandbox.py"))


def candidate_names(finding):
    if set(finding["effect_of_removal"]) == {"pending"}:
        return ("exclude_pending", "settled_only")
    return ("settled_only",)


def resolve(finding, version, fixture="standard", selection=None):
    attempts = []
    report = dict(investigation_version=version, reproduction=finding["summary"],
                  attempts=attempts, next_step="escalate",
                  summary="No validated fix. Engineering review required.")
    rows = [sandbox.Payment(**row) for row in finding["records"]]
    if sandbox.dashboard(rows) != finding["displayed"] or not sandbox.CHECKS:
        report["summary"] = "Baseline changed or regression checks missing. Reproduce again."
        return report

    candidates = {
        "exclude_pending": (sandbox.exclude_pending, "Test whether excluding pending payments is sufficient."),
        "settled_only": (sandbox.settled_only, "Apply the settlement rule to every payment status."),
    }

    for name in candidate_names(finding):
        if selection and name != selection:
            continue
        calculate, hypothesis = candidates[name]
        attempt = dict(candidate=name, hypothesis=hypothesis, passed=False)
        attempts.append(attempt)
        try:
            actual = calculate(rows)
            failures = sandbox.validate(calculate)
            if fixture == "failed_repair":
                # The settlement export contains an extra unverified settled row.
                # Neither status-only candidate can reconcile it to the control total.
                stress = [*rows, sandbox.Payment(rows[0].day, rows[0].team, 200, "settled")]
                stress_actual = calculate(stress)
                if stress_actual != finding["settled"]:
                    failures.append(dict(check="settlement_control_total",
                                         expected=finding["settled"], actual=stress_actual,
                                         reason="Unverified settled row requires ledger reconciliation."))
            attempt.update(replay_expected=finding["settled"], replay_actual=actual,
                           regression_count=len(sandbox.CHECKS) + (fixture == "failed_repair"),
                           failures=failures)
            if failures or actual != finding["settled"]:
                attempt["reason"] = "Candidate failed the original example or a regression check."
                if failures:
                    failed = failures[0]
                    statuses = sorted({p.status for p in sandbox.records(failed["day"], failed["team"])
                                       if p.status != "settled"}) if "day" in failed else []
                    attempt["counterexample_statuses"] = statuses
                continue
            attempt["passed"] = True
            patch = review_patch(name)
        except Exception as exc:
            # A tool error is not evidence against a candidate. Stop for review.
            attempt["error"] = type(exc).__name__
            report["summary"] = "Validation or patch preparation failed. Inspect the sandbox."
            return report
        report.update(next_step="review_fix", patch=patch, candidate=name,
                      summary=f"{name} passed the reported example and {len(sandbox.CHECKS)} "
                              "regression checks. Review the proposed patch before applying.")
        return report
    return report


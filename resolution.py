"""Evaluate trusted sandbox functions without executing generated code."""
from difflib import unified_diff
from pathlib import Path

import sandbox


def review_patch(name):
    source = Path(sandbox.__file__).read_text(encoding="utf-8")
    original = "def dashboard(rows):\n    return sum(p.amount for p in rows)"
    if source.count(original) != 1:
        raise ValueError("Dashboard source changed")
    revised = source.replace(original, f"def dashboard(rows):\n    return {name}(rows)")
    return "".join(unified_diff(source.splitlines(True), revised.splitlines(True),
                                fromfile="a/sandbox.py", tofile="b/sandbox.py"))


def resolve(finding, version):
    attempts = []
    report = dict(investigation_version=version, reproduction=finding["summary"],
                  attempts=attempts, next_step="escalate",
                  summary="No validated fix. Engineering review required.")
    rows = [sandbox.Payment(**row) for row in finding["records"]]
    if sandbox.dashboard(rows) != finding["displayed"] or not sandbox.CHECKS:
        report["summary"] = "Baseline changed or regression checks missing. Reproduce again."
        return report

    candidates = []
    if set(finding["effect_of_removal"]) == {"pending"}:
        candidates.append(("exclude_pending", sandbox.exclude_pending,
                           "Test whether excluding pending payments is sufficient."))
    candidates.append(("settled_only", sandbox.settled_only,
                       "Apply the settlement rule to every payment status."))

    for name, calculate, hypothesis in candidates:
        attempt = dict(candidate=name, hypothesis=hypothesis, passed=False)
        attempts.append(attempt)
        try:
            actual = calculate(rows)
            failures = sandbox.validate(calculate)
            attempt.update(replay_expected=finding["settled"], replay_actual=actual,
                           regression_count=len(sandbox.CHECKS), failures=failures)
            if failures or actual != finding["settled"]:
                attempt["reason"] = "Candidate failed the original example or a regression check."
                if failures:
                    failed = failures[0]
                    statuses = sorted({p.status for p in sandbox.records(failed["day"], failed["team"])
                                       if p.status != "settled"})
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


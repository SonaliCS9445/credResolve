"""Synthetic collection dashboard. The original defect is intentional."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Payment:
    day: str
    team: str
    amount: int
    status: str


LEDGER = (
    Payment("2026-12-01", "North", 1200, "settled"),
    Payment("2026-12-01", "North", 300, "pending"),
    Payment("2026-12-01", "South", 700, "settled"),
    Payment("2026-12-02", "North", 500, "settled"),
    Payment("2026-12-02", "North", 200, "reversed"),
)


def records(day, team):
    return [p for p in LEDGER if p.day == day and p.team == team]


def dashboard(rows):
    return sum(p.amount for p in rows)


def exclude_pending(rows):
    return sum(p.amount for p in rows if p.status != "pending")


def settled_only(rows):
    return sum(p.amount for p in rows if p.status == "settled")


# Independently reconciled totals. Keep these fixed when testing candidates.
CHECKS = (
    ("2026-12-01", "North", 1200),
    ("2026-12-02", "North", 500),
    ("2026-12-01", "South", 700),
    ("2026-12-02", "South", 0),
)


def validate(calculate):
    failures = []
    for day, team, expected in CHECKS:
        actual = calculate(records(day, team))
        if actual != expected:
            failures.append(dict(day=day, team=team, expected=expected, actual=actual))
    return failures


if __name__ == "__main__":
    for candidate in (dashboard, exclude_pending, settled_only):
        failures = validate(candidate)
        print(candidate.__name__, "FAILED" if failures else "PASSED")
        for failure in failures:
            print(" ", failure)


"""Read-only tools for the synthetic collections application."""
import re
from collections import Counter
from dataclasses import asdict

from credresolve import sandbox


def amounts(text, labels):
    pattern = (rf"\b(?:{labels})\b\s*(?:is|was|of|:|=)?\s*"
               r"(?:rs\.?|inr|\u20b9)?\s*(\d[\d,]*)(?![\d,]|\.\d|[-/])")
    return sorted({int(s.replace(",", "")) for s in re.findall(pattern, text)
                   if len(s) <= 15})


def investigate(events, assessment):
    if assessment.category != "bug" or assessment.next_step != "investigate":
        return None
    messages = [e for e in events if e["kind"] == "message"]
    text = " ".join(e["text"] for e in messages).lower()
    if not re.search(r"\bcollections?\s+dashboard\b", text):
        return None

    # Explicit corrections supersede the example, while retaining the original audit trail.
    for index in range(len(messages) - 1, -1, -1):
        if messages[index]["text"].lower().startswith("correction:"):
            messages = messages[index:]
            text = " ".join(e["text"] for e in messages).lower()
            break

    days = sorted(set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text)))
    teams = sorted(set(t.title() for t in re.findall(r"\b(north|south)\b", text)))
    expected = amounts(text, "expected|should be")
    actual = amounts(text, "actual|saw|got|shows|showed|showing|displayed")
    evidence = dict(source="sandbox", messages=[e["version"] for e in messages],
                    days=days, teams=teams, reported_expected=expected, reported_actual=actual)

    def result(status, step, summary):
        if step == "clarify" and any(e["kind"] == "investigation" and e["text"] == summary
                                     for e in events):
            step = "escalate"
            summary = "The same discrepancy remains unresolved after clarification. Request human review."
        return dict(**evidence, status=status, next_step=step, summary=summary)

    if len(days) != 1 or len(teams) != 1:
        return result("ambiguous_scope", "clarify",
                      "Which single team (North or South) and date (YYYY-MM-DD) should I check?")
    if len(actual) > 1 or len(expected) > 1:
        return result("conflicting_totals", "clarify",
                      "Which expected and displayed totals apply to this report?")

    day, team = days[0], teams[0]
    rows = sandbox.records(day, team)
    evidence["records"] = [asdict(row) for row in rows]
    if not rows:
        return result("no_records", "clarify",
                      "No sandbox payments match. Can you confirm the team and date?")

    totals = Counter()
    for row in rows:
        totals[row.status] += row.amount
    displayed = sandbox.dashboard(rows)
    settled = totals["settled"]
    evidence.update(by_status=dict(totals), displayed=displayed, settled=settled,
                    difference=displayed - settled, rule="Only settled payments count")
    summary = f"{team} on {day}: dashboard INR {displayed}, settled INR {settled}. "
    if (actual and actual != [displayed]) or (expected and expected != [settled]):
        return result("report_mismatch", "clarify", summary +
                      "The reported figures differ. Which filters and reporting period did you use?")
    if displayed == settled:
        return result("not_reproduced", "clarify", summary +
                      "The totals match here. Can you share a different example or filter?")
    # Change one input status at a time and rerun the real dashboard calculation.
    effects = {}
    for status in totals:
        if status != "settled":
            without = sandbox.dashboard([r for r in rows if r.status != status])
            effects[status] = displayed - without
    evidence["effect_of_removal"] = effects
    if sum(effects.values()) != displayed - settled or not all(
            effect == totals[status] for status, effect in effects.items()):
        return result("unexplained", "escalate", summary +
                      "Removing non-settled payments did not explain the discrepancy.")
    explanation = ", ".join(f"{status} INR {amount}" for status, amount in effects.items())
    return result("reproduced", "propose_fix", summary +
                  f"The sandbox dashboard includes {explanation}. "
                  "Removing those payments reconciles the total.")

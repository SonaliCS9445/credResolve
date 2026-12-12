"""Evidence retrieval for one shared workspace. Calling fixtures are fictional."""
from datetime import datetime, timedelta, timezone
import re

# Each document has an inclusive validity range. Overlapping sources can disagree.
POLICIES = [
    ("OPS-01 v1", "North", "2025-01-01", "2025-12-31", 20),
    ("OPS-01 v2", "North", "2026-01-01", "2026-12-31", 19),
    ("OPS-02 v1", "South", "2026-01-01", "2026-12-31", 20),
    ("OPS-03 v1", "East", "2026-01-01", "2026-12-31", 20),
    ("OPS-04 v1", "West", "2026-01-01", "2026-12-31", 19),
    ("OPS-05 v1", "West", "2026-11-01", "2026-12-31", 20),
    ("OPS-06 v1", "Central", "2025-01-01", "2025-12-31", 19),
]
SETTINGS = {"North": 19, "South": 19, "East": 20, "West": 19, "Central": 19}
SAMPLE_DAY = "2026-12-01"
LOGS = {team: dict(id=f"call-{team}-001", timestamp=SAMPLE_DAY + "T19:05:00+05:30",
                   outcome="denied", reason="time_window") for team in SETTINGS}


def calling(events):
    notes = [e["text"].lower() for e in events if e["kind"] == "message"]
    text = " ".join(notes)
    if not (re.search(r"\b(call|calling|calls|dialer|dial)\b", text)
            and re.search(r"\b(?:7(?::00)?\s*p\.?m|19:00)\b", text)
            and re.search(r"not allow|block|unable|cannot|can't|denied|restrict|prevent|cutoff|fail", text)):
        return None
    scope = text.rsplit("correction:", 1)[-1]
    teams = [t for t in SETTINGS if re.search(rf"\b{t.lower()}\b", scope)]
    dates = set(re.findall(r"\b\d{4}-\d\d-\d\d\b", scope))
    evidence = dict(source="fictional calling sandbox", teams=teams, dates=sorted(dates))

    def result(status, category, step, summary):
        return dict(**evidence, status=status, category=category, next_step=step, summary=summary)

    if len(teams) != 1 or len(dates) != 1:
        question = "Which single team and date (YYYY-MM-DD) should I check?"
        if len(teams) == 1:
            question = f"On which date did the {teams[0]} team see the restriction (YYYY-MM-DD)?"
        if len(dates) == 1:
            question = "Which single team should I check?"
        if not teams:
            question += " Sample teams are North, South, East, West and Central."
        return result("missing_scope", "unknown", "clarify", question)
    team, day = teams[0], next(iter(dates))
    docs = [dict(source=source, start=start, end=end, cutoff=cutoff, applicable=start <= day <= end)
            for source, name, start, end, cutoff in POLICIES if team == name]
    evidence.update(policies=docs, team=team, day=day)
    valid = {d["cutoff"] for d in docs if d["applicable"]}
    if not valid:
        return result("stale", "unknown", "escalate", "No applicable policy. Request a dated policy from Operations.")
    if len(valid) > 1:
        return result("conflict", "unknown", "escalate", "Applicable policies disagree. Operations must reconcile them.")
    if day != SAMPLE_DAY:
        return result("missing_log", "unknown", "escalate", "No matching dialer snapshot or call log for this date.")
    policy, configured, log = next(iter(valid)), SETTINGS[team], LOGS[team]
    evidence.update(setting=dict(source="dialer snapshot", cutoff=configured), log=log)
    hour = datetime.fromisoformat(log["timestamp"]).hour
    summary = (f"{team} sandbox at 19:05 local time: a call was denied. "
               f"Policy cutoff {policy}:00, dialer cutoff {configured}:00. ")
    if hour >= policy:
        return result("policy", "operational", "verify", summary +
                      "The policy requires the restriction. Confirm the case with Operations.")
    if hour >= configured:
        return result("configuration", "operational", "escalate", summary +
                      "The dialer stops earlier than policy. Request a settings review.")
    return result("suspected_bug", "bug", "escalate", summary +
                  "Both windows permit this example. Investigate time-window enforcement.")


def normalized(text):
    return " ".join(text.casefold().split()).rstrip(" .!?")


def tokens(text):
    return set(re.findall(r"\w+", normalized(text))) - set("the a an is for on to of and we i".split())


def retrieve(case, history, now=None):
    now = now or datetime.now(timezone.utc)
    report = case["events"][0]["text"]
    query = tokens(report)
    if not query:
        return []
    matches = []
    for other in history:
        if other["id"] == case["id"]:
            continue
        original = other["events"][0]["text"]
        words = tokens(original)
        similarity = len(query & words) / len(query | words)
        exact = normalized(report) == normalized(original)
        if not exact and (similarity < .45 or len(query & words) < 3):
            continue
        feedback = other["feedback"][-1] if other["feedback"] else None
        if feedback:
            stamp = datetime.fromisoformat(feedback["created_at"]).replace(tzinfo=timezone.utc)
            feedback = dict(feedback, current=feedback["version"] == other["version"]
                            and now - stamp < timedelta(days=90))
        prd = next((e["prd"] for e in reversed(other["events"]) if "prd" in e), None)
        matches.append(dict(id=other["id"], report=original[:250], similarity=round(similarity, 3),
                            exact=exact, category=other["category"], step=other["next_step"],
                            version=other["version"], feedback=feedback,
                            prd=({k: prd[k] for k in ("revision", "target", "proposed_solution")}
                                 if prd else None)))
    return sorted(matches, key=lambda m: (m["exact"], m["similarity"]), reverse=True)


def enrich(case, assessment, matches):
    audit = dict(assessment._audit)
    audit["related"] = matches[:5]
    finding = calling(case["events"])
    changes = {}
    if finding:
        audit["before_policy"] = assessment.model_dump()
        changes = dict(category=finding["category"], next_step=finding["next_step"],
                       rationale="Checking the reported calling restriction against sandbox evidence.",
                       missing=[], question=None)
        if finding["next_step"] == "clarify":
            repeated = any(e["kind"] == "decision" and finding["summary"] in e["text"]
                           for e in case["events"])
            if repeated:
                changes.update(next_step="escalate", rationale="The calling scope remains unclear. Ask Operations to review.")
            else:
                changes.update(missing=["team or date"], question=finding["summary"])
            finding = None
    elif case["version"] == 1:
        exact = [m for m in matches if m["exact"]]
        reviewed = [m for m in exact if m["feedback"] and m["feedback"]["current"]]
        categories = {m["feedback"]["category"] for m in reviewed}
        if len(categories) > 1:
            changes = dict(category="unknown", next_step="escalate", rationale=
                           "Reviewers disagree on matching reports. Reconcile the evidence before acting.")
        elif reviewed:
            ref = reviewed[0]
            feedback = ref["feedback"]
            changes = dict(category=feedback["category"], next_step="clarify",
                           rationale=f"Reviewer guidance from #{ref['id'][:8]}: " + feedback["note"][:900],
                           question="Does this earlier finding apply here, or what has changed?",
                           missing=["confirmation"])
        elif exact and not exact[0]["feedback"] and len(tokens(exact[0]["report"])) >= 4 and exact[0]["step"] != "closed":
            changes = dict(category="duplicate", next_step="clarify",
                           rationale=f"The initial report matches case #{exact[0]['id'][:8]}.",
                           question="Is this the same incident or a separate occurrence?",
                           missing=["incident identity"])
    if changes:
        changes.setdefault("missing", [])
        changes.setdefault("question", None)
        assessment = assessment.model_copy(update=changes)
    assessment._audit = audit
    return assessment, finding

"""Project current work and in-app reminders from immutable case events."""
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException


def deadline(timestamp):
    return (datetime.fromisoformat(timestamp).replace(tzinfo=timezone.utc)
            + timedelta(hours=24)).isoformat()


def active_tickets(events):
    tickets = {}
    for event in events:
        if event["kind"] == "approval":
            batch = event["approval"]["tickets"]
            tickets = {t["id"]: dict(t, paused=False, owner=None, note="", due=deadline(event["created_at"]),
                                     depends_on=batch[0]["id"] if i else None)
                       for i, t in enumerate(batch)}
        elif event["kind"] == "ticket":
            item = event["ticket"]
            tickets[item["id"]].update(item, due=deadline(event["created_at"]))
            for dependent in tickets.values():
                if dependent["depends_on"] != item["id"]:
                    continue
                if item["operation"] == "deliver":
                    dependent["due"] = deadline(event["created_at"])
                if item["operation"] == "reopen" and dependent["status"] in (
                        "in_progress", "delivered", "accepted"):
                    dependent.update(status="reopened", note="Pilot reopened. Measure the revised delivery.")
        elif tickets:
            for ticket in tickets.values():
                ticket["paused"] = True
    for t in tickets.values():
        parent = tickets.get(t["depends_on"])
        t["waiting_for"] = parent["title"] if parent and parent["status"] not in (
            "delivered", "accepted") else None
    return list(tickets.values())


def change(case, ticket_id, action):
    items = case["tickets"]
    item = next((t for t in items if t["id"] == ticket_id), None)
    if not item:
        raise HTTPException(404, "Ticket is not part of the current approval")
    if item["paused"]:
        raise HTTPException(409, "Case under review. Wait for a new approval.")
    owner, status = item["owner"], item["status"]
    requester = case["requester"]
    op = action.operation
    allowed = {
        "assign": ("open", "in_progress", "blocked", "reopened"),
        "start": ("open", "blocked", "reopened"),
        "block": ("open", "in_progress", "reopened"),
        "deliver": ("in_progress",),
        "accept": ("delivered",),
        "reopen": ("delivered", "accepted"),
    }
    if status not in allowed[op]:
        raise HTTPException(409, "Action does not apply to the current ticket status")
    reviewer = op in ("assign", "accept", "reopen")
    if action.actor != (requester if reviewer else owner):
        raise HTTPException(403, "This action belongs to the requester or assigned owner")
    if op == "assign":
        if not action.owner:
            raise HTTPException(422, "Specify the owner")
        owner = action.owner
    if op in ("start", "deliver", "accept") and item["waiting_for"]:
        raise HTTPException(409, "Waiting for " + item["waiting_for"])
    status = dict(assign=status, start="in_progress", block="blocked", deliver="delivered",
                  accept="accepted", reopen="reopened")[op]
    update = dict(id=ticket_id, operation=op, owner=owner, status=status, note=action.note)
    item.update(update)
    states = {t["status"] for t in items}
    if states == {"accepted"}:
        step = "closed"
    elif "blocked" in states:
        step = "blocked"
    elif "delivered" in states:
        step = "verify_delivery"
    else:
        step = "track_tickets"
    summary = f"{item['title']} / {status.replace('_', ' ')} / {owner}. {action.note}"
    return update, step, summary


def reminders(case, now=None):
    now = now or datetime.now(timezone.utc)
    requester = case["requester"]
    events = case["events"]
    tasks = []

    def add(actor, title, due, immediate=False):
        overdue = datetime.fromisoformat(due) <= now
        tasks.append(dict(case_id=case["id"], actor=actor, title=title, due=due,
                          overdue=overdue, attention=immediate or overdue,
                          report=events[0]["text"]))

    pending = {"await_approval": ("Reviewer", "Review the PRD"),
               "clarify": (requester, "Answer the open question"),
               "resolve_conflict": ("Reviewer", "Resolve conflicting requirements"),
               "review_fix": ("Lee", "Review the patch"),
               "verify": (requester, "Verify the case outcome"),
               "escalate": ("Lee" if case["category"] == "bug" else "Reviewer",
                            "Review the escalation evidence")}
    if case["next_step"] in pending:
        assignee, title = pending[case["next_step"]]
        add(assignee, title, deadline(events[-1]["created_at"]), case["next_step"] in {"verify", "escalate"})
    for t in case["tickets"]:
        title, due, owner = t["title"], t["due"], t["owner"]
        if t["paused"] or t["status"] == "accepted":
            continue
        if not owner:
            add(requester, "Assign " + title, due, True)
        elif t["status"] == "blocked":
            for person in sorted({owner, requester}):
                add(person, f"Unblock {title}: {t['note']}", due, True)
        elif t["waiting_for"]:
            continue
        elif t["status"] == "delivered":
            add(requester, "Verify " + title, due, True)
        else:
            add(owner, f"{title} / {t['status'].replace('_', ' ')}", due, t["status"] == "reopened")
    return tasks

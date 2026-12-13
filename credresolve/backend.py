import os
import json
from credresolve.agent import run as agent_run
from credresolve.investigation import investigate
from credresolve.resolution import resolve
from credresolve.product import draft, tickets
import httpx
from credresolve.reasoning import Category, Step, assess
from credresolve.providers import ProviderError, active_provider
from credresolve import pull_requests
from credresolve import sandbox
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal
from credresolve.knowledge import enrich, retrieve
from credresolve.ownership import active_tickets, change, reminders
from uuid import uuid4

from fastapi import FastAPI, HTTPException, APIRouter, Depends, Request
from credresolve.accounts import install, require, ROLES
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]



class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: Text
    version: int = Field(ge=1)


class TicketAction(Review):
    operation: Literal["assign", "start", "block", "deliver", "accept", "reopen"]
    owner: Text | None = None
    note: Text


class Choice(Review):
    field: Text
    value: Text
    reason: Text


class Feedback(Review):
    category: Category
    outcome: Literal["correction", "confirmed_resolution"]
    note: Text
    previous: int = Field(ge=0)


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: Text
    text: Text


class Intake(Message):
    fixture: Literal["standard", "failed_repair"] = "standard"


class Outcome(Review):
    operation: Literal["accept_patch", "confirm", "reopen"]
    note: Text


class Publish(Review):
    repository: Text
    base: Text
    confirm: Literal[True]


class Reply(Message):
    version: int = Field(ge=1)


class Decision(Reply):
    category: Category
    next_step: Step


def snapshot(db, case_id):
    events = [dict(row) for row in db.execute(
        "SELECT * FROM events LEFT JOIN assessments USING(case_id, version) WHERE case_id=? ORDER BY version", (case_id,)
    )]
    for event in events:
        if event['assessment']:
            event['assessment'] = json.loads(event['assessment'])
        if event["kind"] in ("investigation", "resolution", "prd", "approval", "ticket", "outcome", "draft_pr"):
            event[event["kind"]] = event.pop("assessment")
    if not events:
        raise HTTPException(404, "Case not found")
    settings = db.execute("SELECT fixture FROM case_settings WHERE case_id=?", (case_id,)).fetchone()
    decision = next((e for e in reversed(events) if e["kind"] == "decision"), None)
    feedback = [dict(row) for row in db.execute(
        "SELECT * FROM feedback WHERE case_id=? ORDER BY id", (case_id,))]
    return dict(id=case_id, feedback=feedback, version=len(events), requester=events[0]["actor"],
                category=decision["category"] if decision else "unknown",
                next_step=events[-1]["next_step"], events=events, tickets=active_tickets(events),
                fixture=settings["fixture"] if settings else "standard")


def create_app(path=None, provider=None):
    if path is None:
        path = os.getenv("CRED_DATABASE") or Path(__file__).resolve().parents[1] / "cases.sqlite"
    api = FastAPI(title="CredResolve local prototype")
    selected_provider = (lambda: provider) if provider else active_provider
    selected_provider()

    def connect():
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        return db

    with closing(connect()) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS events (
            case_id TEXT NOT NULL, version INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            kind TEXT NOT NULL, actor TEXT NOT NULL, text TEXT NOT NULL,
            category TEXT, next_step TEXT NOT NULL,
            PRIMARY KEY(case_id, version)
        )""")

        db.execute("""CREATE TABLE IF NOT EXISTS assessments (
            case_id TEXT, version INTEGER, assessment TEXT NOT NULL,
            PRIMARY KEY(case_id, version)
        )""")

        db.execute("""CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, version INTEGER NOT NULL,
            actor TEXT NOT NULL, category TEXT NOT NULL, outcome TEXT NOT NULL,
            note TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS feedback_case ON feedback(case_id)")
        db.execute("CREATE TABLE IF NOT EXISTS case_settings (case_id TEXT PRIMARY KEY, fixture TEXT NOT NULL)")

    private = APIRouter(dependencies=[Depends(install(api, connect, selected_provider))])

    @private.get("/settings")
    def settings():
        return {"provider": selected_provider(), "github_target": pull_requests.target()}

    def append(case_id, event, assessment=None, finding=None, report=None):
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = 0
            if isinstance(event, Reply):
                current = snapshot(db, case_id)
                previous = current["version"]
                if previous != event.version:
                    raise HTTPException(409, "Read the latest case before submitting")
                if current["next_step"] == "closed":
                    raise HTTPException(409, "This case is closed.")
            if isinstance(event, Intake):
                db.execute("INSERT INTO case_settings VALUES (?, ?)", (case_id, event.fixture))
            decision = isinstance(event, Decision)
            db.execute("""INSERT INTO events
                (case_id, version, kind, actor, text, category, next_step)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (case_id, previous + 1, "decision" if decision else "message",
                 event.actor, event.text, event.category if decision else None,
                 event.next_step if decision else "assess"))
            if assessment:
                db.execute("INSERT INTO assessments VALUES (?, ?, ?)",
                           (case_id, previous + 1, json.dumps({**assessment.model_dump(), "model_review": assessment._audit})))
            if finding:
                db.execute("""INSERT INTO events
                    (case_id, version, kind, actor, text, category, next_step)
                    VALUES (?, ?, 'investigation', 'sandbox', ?, ?, ?)""",
                    (case_id, previous + 2, finding["summary"], event.category, finding["next_step"]))
                db.execute("INSERT INTO assessments VALUES (?, ?, ?)",
                           (case_id, previous + 2, json.dumps(finding)))
            if report:
                version = previous + (3 if finding else 2)
                db.execute("""INSERT INTO events
                    (case_id, version, kind, actor, text, category, next_step)
                    VALUES (?, ?, 'resolution', 'sandbox', ?, ?, ?)""",
                    (case_id, version, report["summary"], event.category, report["next_step"]))
                db.execute("INSERT INTO assessments VALUES (?, ?, ?)", (case_id, version, json.dumps(report)))
            return snapshot(db, case_id)

    @private.post("/cases", status_code=201)
    def create(request: Request, message: Intake):
        require(request, message.actor, "requester")
        return append(str(uuid4()), message)

    @private.get("/cases")
    def list_cases():
        with closing(connect()) as db:
            return [dict(row) for row in db.execute("""
                SELECT first.case_id AS id, first.actor AS requester, first.text AS report,
                       last.version, last.next_step
                FROM events first JOIN events last ON first.case_id=last.case_id
                WHERE first.version=1 AND last.version=(
                    SELECT MAX(version) FROM events WHERE case_id=first.case_id
                ) ORDER BY last.rowid DESC""")]

    @private.get("/cases/{case_id}")
    def read(case_id: str):
        with closing(connect()) as db:
            return snapshot(db, case_id)

    @private.post("/cases/{case_id}/messages")
    def reply(request: Request, case_id: str, message: Reply):
        require(request, message.actor)
        return append(case_id, message)

    @private.post("/cases/{case_id}/decisions")
    def decide(request: Request, case_id: str, decision: Decision):
        require(request, decision.actor, "approver")
        return append(case_id, decision)

    def save_product(case, actor, kind, payload, step, summary):
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if snapshot(db, case["id"])["version"] != case["version"]:
                raise HTTPException(409, "Case changed. Review the latest revision.")
            version = case["version"] + 1
            db.execute("""INSERT INTO events
                (case_id, version, kind, actor, text, category, next_step)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (case["id"], version, kind, actor, summary, case["category"], step))
            db.execute("INSERT INTO assessments VALUES (?, ?, ?)",
                       (case["id"], version, json.dumps(payload)))
            return snapshot(db, case["id"])

    def publish_draft(case, choice=None):
        doc = draft(case["events"], choice)
        assessment = next((e["assessment"] for e in reversed(case["events"])
                           if e.get("assessment") and e["kind"] == "decision"), {})
        proposal = (assessment.get("model_review") or {}).get("proposal")
        if proposal and not doc["open_questions"] and not doc["conflicts"] and not choice:
            doc["agent_proposal"] = proposal[:1200]
        if doc["conflicts"]:
            step = "resolve_conflict"
            summary = "Resolve conflicting requirements: " + ", ".join(doc["conflicts"])
        elif doc["open_questions"]:
            step = "clarify"
            summary = doc["open_questions"][0]
        else:
            step = "await_approval"
            summary = f"PRD revision {doc['revision']} is ready for review."
        return save_product(case, choice["actor"] if choice else "product", "prd", doc, step, summary)

    def review(case_id, action):
        case = read(case_id)
        latest = case["events"][-1]
        if case["version"] != action.version or latest["kind"] != "prd":
            raise HTTPException(409, "Review the current PRD before acting")
        return case, latest["prd"]

    @private.post("/cases/{case_id}/resolve-conflict")
    def resolve_conflict(request: Request, case_id: str, action: Choice):
        require(request, action.actor, "approver")
        case, doc = review(case_id, action)
        options = doc["conflicts"].get(action.field, {})
        if action.value not in options:
            raise HTTPException(422, "Select one of the conflicting values")
        return publish_draft(case, dict(**action.model_dump(), options=options))

    @private.post("/cases/{case_id}/approve")
    def approve(request: Request, case_id: str, action: Review):
        require(request, action.actor, "approver")
        case, doc = review(case_id, action)
        if doc["open_questions"] or doc["conflicts"] or case["next_step"] != "await_approval":
            raise HTTPException(409, "Resolve open questions and conflicts first")
        payload = dict(prd_version=case["version"], revision=doc["revision"],
                       tickets=tickets(case_id, doc))
        return save_product(case, action.actor, "approval", payload, "track_tickets",
                            f"Approved revision {doc['revision']} and created local tickets.")


    def run_resolution(case):
        if case["next_step"] == "draft_prd" and case["category"] in ("feature", "enhancement"):
            return publish_draft(case)
        if case["next_step"] != "propose_fix":
            return case
        version = case["version"]
        report = resolve(case["events"][-1]["investigation"], version, case["fixture"])
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = snapshot(db, case["id"])
            if current["version"] != version:
                return current
            db.execute("""INSERT INTO events
                (case_id, version, kind, actor, text, category, next_step)
                VALUES (?, ?, 'resolution', 'sandbox', ?, ?, ?)""",
                (case["id"], version + 1, report["summary"], case["category"], report["next_step"]))
            db.execute("INSERT INTO assessments VALUES (?, ?, ?)",
                       (case["id"], version + 1, json.dumps(report)))
            return snapshot(db, case["id"])

    @private.post("/cases/{case_id}/assess")
    def evaluate(case_id: str):
        case = read(case_id)
        if case["next_step"] != "assess":
            return run_resolution(case)
        engine = selected_provider()
        matches = retrieve(case, all_snapshots())
        report = None
        try:
            if engine in {"codex", "bedrock"}:
                result, finding, report = agent_run(engine, case, matches)
            else:
                result, engine = assess(case["events"], engine)
                result, policy_finding = enrich(case, result, matches)
                finding = policy_finding or investigate(case["events"], result)
        except ProviderError as exc:
            raise HTTPException(503, str(exc)) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(503, "Model unavailable. Retry assessment later.") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(502, "Invalid model response. Case is pending assessment.") from exc
        except (OSError, RuntimeError) as exc:
            raise HTTPException(503, "Sandbox unavailable. Retry assessment later.") from exc
        text = result.rationale
        if result.question:
            text += "\n" + result.question
        event = Decision(actor=engine, version=case["version"], text=text,
                         category=result.category, next_step=result.next_step)
        return run_resolution(append(case_id, event, result, finding, report))

    @private.post("/chat")
    def start_chat(request: Request, message: Intake):
        return respond(create(request, message))

    @private.post("/cases/{case_id}/chat")
    def continue_chat(request: Request, case_id: str, message: Reply):
        return respond(reply(request, case_id, message))

    def respond(case):
        try:
            return evaluate(case["id"])
        except HTTPException as exc:
            if exc.status_code not in (409, 502, 503):
                raise
            return dict(read(case["id"]), assessment_error=exc.detail)

    @private.post("/cases/{case_id}/outcome")
    def outcome(request: Request, case_id: str, action: Outcome):
        require(request, action.actor, "engineer" if action.operation == "accept_patch" else "requester")
        case = read(case_id)
        if case["version"] != action.version:
            raise HTTPException(409, "Review the latest case before acting.")
        step = case["next_step"]
        if action.operation == "accept_patch":
            report = next((e["resolution"] for e in reversed(case["events"]) if e.get("resolution")), {})
            if step != "review_fix" or not report.get("patch"):
                raise HTTPException(409, "A passing candidate is required.")
            next_step = "verify"
        else:
            if action.actor != case["requester"]:
                raise HTTPException(403, "Only the original requester can verify.")
            if step != "verify":
                raise HTTPException(409, "This case is not waiting for verification.")
            next_step = "closed" if action.operation == "confirm" else "escalate"
        return save_product(case, action.actor, "outcome", action.model_dump(), next_step, action.note)

    @private.post("/cases/{case_id}/publish")
    def publish(request: Request, case_id: str, action: Publish):
        require(request, action.actor, "engineer")
        case = read(case_id)
        config = pull_requests.target()
        if config != {"repository": action.repository, "base": action.base}:
            raise HTTPException(409, "Confirm the configured sandbox repository and base.")
        if case["version"] != action.version or case["next_step"] != "review_fix":
            raise HTTPException(409, "Review the current passing candidate before publishing.")
        last = case["events"][-1]
        if last["kind"] == "draft_pr":
            return case
        report = last.get("resolution", {})
        finding = next((e["investigation"] for e in reversed(case["events"])
                        if e["version"] == report.get("investigation_version") and e.get("investigation")), None)
        if not finding or not report.get("patch"):
            raise HTTPException(409, "This candidate has no current passing evidence.")
        check = resolve(finding, report["investigation_version"], case["fixture"], report["candidate"])
        if check.get("patch") != report["patch"]:
            raise HTTPException(409, "The candidate changed or failed revalidation.")
        try:
            draft_pr = pull_requests.publish(config, case_id, report["candidate"], sandbox.__file__)
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(502, "Could not publish the draft. Check the sandbox base and GitHub access.") from exc
        return save_product(case, action.actor, "draft_pr", draft_pr, "review_fix",
                            f"Published sandbox draft PR #{draft_pr['number']}.")

    def all_snapshots():
        with closing(connect()) as db:
            db.execute("BEGIN")
            for row in db.execute("SELECT case_id FROM events WHERE version=1 ORDER BY rowid DESC"):
                yield snapshot(db, row["case_id"])

    @private.post("/cases/{case_id}/feedback")
    def record_feedback(request: Request, case_id: str, action: Feedback):
        require(request, action.actor, "approver")
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            case = snapshot(db, case_id)
            if action.version != case["version"] or action.previous != len(case["feedback"]):
                raise HTTPException(409, "Review the latest case and feedback")
            db.execute("""INSERT INTO feedback(case_id,version,actor,category,outcome,note)
                VALUES (?,?,?,?,?,?)""", (case_id, action.version, action.actor,
                                           action.category, action.outcome, action.note))
            return snapshot(db, case_id)

    @private.get("/tickets")
    def tickets_board():
        return [dict(t, case_id=c["id"], report=c["events"][0]["text"],
                     requester=c["requester"], version=c["version"])
                for c in all_snapshots() for t in c["tickets"]]

    @private.get("/follow-ups")
    def follow_ups(request: Request, actor: str | None = None):
        actor = require(request, actor)
        tasks = [t for c in all_snapshots() for t in reminders(c) if t["actor"] == actor.strip()]
        return sorted(tasks, key=lambda t: (not t["attention"], t["due"]))

    @private.post("/cases/{case_id}/tickets/{ticket_id}")
    def update_ticket(request: Request, case_id: str, ticket_id: str, action: TicketAction):
        require(request, action.actor)
        case = read(case_id)
        if action.version != case["version"]:
            raise HTTPException(409, "Reload the ticket before updating it")
        if action.operation == "assign" and ROLES.get(action.owner) != "engineer":
            raise HTTPException(422, "Select an engineer")
        require(request, role="requester" if action.operation in ("assign", "accept", "reopen") else "engineer")
        update, step, summary = change(case, ticket_id, action)
        return save_product(case, action.actor, "ticket", update, step, summary)
    web = Path(__file__).with_name("web")
    api.mount("/assets", StaticFiles(directory=web), name="assets")

    @api.get("/", include_in_schema=False)
    def home():
        return FileResponse(web / "index.html")

    api.include_router(private)
    return api

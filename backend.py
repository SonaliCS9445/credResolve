import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
Category = Literal["unknown", "bug", "feature", "enhancement", "operational", "duplicate"]


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: Text
    text: Text


class Reply(Message):
    version: int = Field(ge=1)


class Decision(Reply):
    category: Category
    next_step: Literal["clarify", "investigate", "draft_prd", "escalate", "verify"]


def snapshot(db, case_id):
    events = [dict(row) for row in db.execute(
        "SELECT * FROM events WHERE case_id=? ORDER BY version", (case_id,)
    )]
    if not events:
        raise HTTPException(404, "Case not found")
    decision = next((e for e in reversed(events) if e["kind"] == "decision"), None)
    return dict(id=case_id, version=len(events), requester=events[0]["actor"],
                category=decision["category"] if decision else "unknown",
                next_step=events[-1]["next_step"], events=events)


def create_app(path=Path(__file__).with_name("cases.sqlite")):
    api = FastAPI(title="CredResolve local prototype")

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

    def append(case_id, event):
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = 0
            if isinstance(event, Reply):
                previous = snapshot(db, case_id)["version"]
                if previous != event.version:
                    raise HTTPException(409, "Read the latest case before submitting")
            decision = isinstance(event, Decision)
            db.execute("""INSERT INTO events
                (case_id, version, kind, actor, text, category, next_step)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (case_id, previous + 1, "decision" if decision else "message",
                 event.actor, event.text, event.category if decision else None,
                 event.next_step if decision else "assess"))
            return snapshot(db, case_id)

    @api.post("/cases", status_code=201)
    def create(message: Message):
        return append(str(uuid4()), message)

    @api.get("/cases")
    def list_cases():
        with closing(connect()) as db:
            return [dict(row) for row in db.execute("""
                SELECT first.case_id AS id, first.actor AS requester, first.text AS report,
                       last.version, last.next_step
                FROM events first JOIN events last ON first.case_id=last.case_id
                WHERE first.version=1 AND last.version=(
                    SELECT MAX(version) FROM events WHERE case_id=first.case_id
                ) ORDER BY last.rowid DESC""")]

    @api.get("/cases/{case_id}")
    def read(case_id: str):
        with closing(connect()) as db:
            return snapshot(db, case_id)

    @api.post("/cases/{case_id}/messages")
    def reply(case_id: str, message: Reply):
        return append(case_id, message)

    @api.post("/cases/{case_id}/decisions")
    def decide(case_id: str, decision: Decision):
        return append(case_id, decision)

    return api


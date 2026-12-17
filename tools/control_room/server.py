"""Append-only SQLite control room. Run with uvicorn tools.control_room.server:app."""

import json
import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

GO = "2026-12-17T05:12:00.000000Z"
STATES = ("To Do", "In Progress", "In Review", "Verified", "Merged")
STORIES = (
    ("overage-rating", "Overage rating", "rule"),
    ("tax-base", "Tax base", "rule"),
    ("proration", "Proration", "rule"),
    ("promo-credit-expiry", "Promo credit expiry", "rule"),
    ("suspension-credit", "Suspension credit", "rule"),
    ("invoice-rounding", "Invoice rounding", "rule"),
    ("multi-line-discount", "Multi-line discount", "verify"),
    ("late-fee-grace", "Late-fee grace", "verify"),
)
STATIC = Path(__file__).parent / "static"


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Auditor(StrictModel):
    branch: str = Field(min_length=1, max_length=300)
    differing: int = Field(ge=0)
    total: int = Field(ge=1)
    regressions: int = Field(ge=0)
    details: str = Field(default="", max_length=10000)

    @model_validator(mode="after")
    def valid_counts(self):
        if self.differing > self.total:
            raise ValueError("differing cannot exceed total")
        return self


class StoryUpdate(StrictModel):
    type: Literal["story.update"]
    story_id: str
    state: Literal["To Do", "In Progress", "In Review", "Verified", "Merged"] | None = None
    spec: str | None = Field(default=None, max_length=20000)
    session_url: HttpUrl | None = None
    pr_url: HttpUrl | None = None
    auditor: Auditor | None = None
    blocked_finance: bool | None = None

    @model_validator(mode="after")
    def valid_story(self):
        if self.story_id not in {s[0] for s in STORIES}:
            raise ValueError("unknown story_id")
        if not (self.model_fields_set - {"type", "story_id"}):
            raise ValueError("provide at least one story field")
        if "state" in self.model_fields_set and self.state is None:
            raise ValueError("state cannot be null")
        if "blocked_finance" in self.model_fields_set and self.blocked_finance is None:
            raise ValueError("blocked_finance cannot be null")
        return self


class DecisionUpdate(StrictModel):
    type: Literal["decision.upsert"]
    decision_id: str = Field(min_length=1, max_length=150)
    title: str = Field(min_length=1, max_length=1000)
    status: Literal["open", "resolved"]
    waiting_on: str = Field(max_length=1000)
    details: str = Field(default="", max_length=20000)


class Activity(StrictModel):
    type: Literal["activity"]
    message: str = Field(min_length=1, max_length=20000)


class ScoreboardUpdate(StrictModel):
    type: Literal["scoreboard.update"]
    differing: int = Field(ge=0)
    total: int = Field(ge=1)

    @model_validator(mode="after")
    def valid_counts(self):
        if self.differing > self.total:
            raise ValueError("differing cannot exceed total")
        return self


class Event(StrictModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=150)
    at: str = Field(default_factory=utcnow)
    data: Annotated[StoryUpdate | DecisionUpdate | Activity | ScoreboardUpdate, Field(discriminator="type")]

    @field_validator("at")
    @classmethod
    def timestamp(cls, value):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError("timestamp requires timezone")
            normalized = parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
            if normalized < GO or parsed > datetime.now(timezone.utc):
                raise ValueError("timestamp must be between go and now")
            return normalized
        except (ValueError, TypeError) as exc:
            raise ValueError("at must be an ISO 8601 timestamp with timezone, between go and now") from exc


class Store:
    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        # State must survive rebuilds and checkouts, not live in the source tree.
        root = Path(__file__).resolve().parents[2]
        if self.path == root or root in self.path.parents:
            raise RuntimeError("CONTROL_ROOM_DB must be outside the repository/build directory")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT UNIQUE NOT NULL,
                at TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                data TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS events_at ON events(at, seq)")
            # Each seed ID is idempotent, including after a restart or redeploy.
            for story_id, _, _ in STORIES:
                db.execute("INSERT OR IGNORE INTO events(event_id,at,recorded_at,data) VALUES(?,?,?,?)",
                           (f"seed:{story_id}", GO, GO, json.dumps({"type": "story.update", "story_id": story_id, "state": "To Do"})))
            db.execute("INSERT OR IGNORE INTO events(event_id,at,recorded_at,data) VALUES(?,?,?,?)",
                       ("seed:go", GO, GO, json.dumps({"type": "activity", "message": "Go — Meridian → Vantage billing consolidation started."})))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def append(self, event):
        data = json.dumps(event.data.model_dump(mode="json", exclude_unset=True), sort_keys=True)
        with self.connect() as db:
            old = db.execute("SELECT * FROM events WHERE event_id=?", (event.event_id,)).fetchone()
            if old:
                if old["at"] != event.at or json.loads(old["data"]) != json.loads(data):
                    raise HTTPException(409, "event_id already exists with different content; retries must use the original timestamp")
                return {"event_id": old["event_id"], "at": old["at"], "recorded_at": old["recorded_at"], "duplicate": True}
            if event.event_id.startswith("seed:"):
                raise HTTPException(422, "seed: event IDs are reserved")
            recorded = utcnow()
            try:
                db.execute("INSERT INTO events(event_id,at,recorded_at,data) VALUES(?,?,?,?)", (event.event_id, event.at, recorded, data))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "concurrent duplicate; retry with the same event_id and timestamp")
        return {"event_id": event.event_id, "at": event.at, "recorded_at": recorded, "duplicate": False}

    def snapshot(self):
        with self.connect() as db:
            events = [dict(row) for row in db.execute("SELECT * FROM events ORDER BY at, seq")]
        stories = {sid: {"id": sid, "title": title, "kind": kind, "state": "To Do", "spec": None,
                         "session_url": None, "pr_url": None, "auditor": None, "blocked_finance": False,
                         "updated_at": GO} for sid, title, kind in STORIES}
        decisions, activity, history = {}, [], []
        scoreboard = {"differing": None, "total": None, "at": None}
        for row in events:
            data = row["data"] = json.loads(row["data"])
            kind = data["type"]
            if kind == "story.update":
                story = stories[data["story_id"]]
                story.update({k: v for k, v in data.items() if k not in ("type", "story_id")})
                story["updated_at"] = row["at"]
                if "auditor" in data and data["auditor"]:
                    story["auditor_at"] = row["at"]
                if "state" in data and story["kind"] == "rule":
                    counts = {state: sum(s["state"] == state for s in stories.values() if s["kind"] == "rule") for state in STATES}
                    point = {"at": row["at"], "counts": counts}
                    if history and history[-1]["at"] == row["at"]:
                        history[-1] = point
                    else:
                        history.append(point)
                changed = ", ".join(k.replace("_", " ") for k in data if k not in ("type", "story_id"))
                message = f"{story['title']} → {data['state']}" if "state" in data else f"{story['title']}: {changed} updated"
            elif kind == "decision.upsert":
                decisions[data["decision_id"]] = {**data, "at": row["at"]}
                message = f"Decision {data['status']}: {data['title']}"
            elif kind == "scoreboard.update":
                scoreboard = {"differing": data["differing"], "total": data["total"], "at": row["at"]}
                message = f"Parity scoreboard: {data['differing']}/{data['total']} differing"
            else:
                message = data["message"]
            if not row["event_id"].startswith("seed:") or row["event_id"] == "seed:go":
                activity.append({"event_id": row["event_id"], "at": row["at"], "recorded_at": row["recorded_at"], "message": message, "type": kind})
        rules = [s for s in stories.values() if s["kind"] == "rule"]
        scoreboard.update({"specs": sum(bool(s["spec"]) for s in rules), "prs": sum(bool(s["pr_url"]) for s in rules),
                           "verified": sum(s["state"] in ("Verified", "Merged") for s in rules), "merged": sum(s["state"] == "Merged" for s in rules)})
        return {"go": GO, "now": utcnow(), "states": STATES, "stories": list(stories.values()), "history": history,
                "decisions": list(decisions.values()), "activity": list(reversed(activity)), "scoreboard": scoreboard,
                "event_count": len(events), "last_recorded_at": max(row["recorded_at"] for row in events)}


def create_app(db_path=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(db_path or os.environ.get("CONTROL_ROOM_DB", "~/.local/share/consolidation-control-room/events.sqlite3"))
        yield

    app = FastAPI(title="Consolidation control room", lifespan=lifespan)

    @app.middleware("http")
    async def browser_safety(request: Request, call_next):
        # Authentication is supplied by the Devin App proxy. Never deploy this
        # server on an unauthenticated public host. Require a custom header to
        # prevent cross-site form submissions; CORS is deliberately not enabled.
        if request.method == "POST":
            if request.headers.get("x-control-room-writer") != "1":
                from fastapi.responses import JSONResponse
                return JSONResponse({"detail": "X-Control-Room-Writer: 1 is required"}, status_code=403)
            if request.headers.get("sec-fetch-site") == "cross-site":
                from fastapi.responses import JSONResponse
                return JSONResponse({"detail": "Cross-site writes are forbidden"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'"
        return response

    @app.get("/api/snapshot")
    def snapshot(request: Request):
        return request.app.state.store.snapshot()

    @app.get("/api/events")
    def events(request: Request):
        with request.app.state.store.connect() as db:
            return [{**dict(row), "data": json.loads(row["data"])} for row in db.execute("SELECT * FROM events ORDER BY at,seq")]

    @app.post("/api/events")
    def append(event: Event, request: Request):
        return request.app.state.store.append(event)

    @app.post("/api/writer-check")
    def writer_check():
        return {"ok": True, "message": "Authenticated proxy + writer header accepted. No event created."}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()

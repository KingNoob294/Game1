"""Controlled in-process execution and isolated memory for registered agents."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sqlite3
from typing import Callable
from uuid import uuid4

from .agents import AgentProfile, get_agent_profile


class AgentRuntimeError(RuntimeError):
    """Base error for agent runtime contract violations."""


class CapabilityDenied(AgentRuntimeError):
    """Raised when an agent requests a capability outside its profile."""


class InvalidRunState(AgentRuntimeError):
    """Raised when a run attempts an invalid state transition."""


class ToolBrokerUnavailable(AgentRuntimeError):
    """Raised when an agent requests a tool without an injected broker."""


class AgentRuntimeStore:
    """SQLite persistence for agent-private memory and execution records."""

    def __init__(self, path=".nick/nick.sqlite3"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS agent_memory(
                    agent_id TEXT NOT NULL,
                    memory_key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY(agent_id, memory_key)
                );
                CREATE TABLE IF NOT EXISTS tool_audit(
                    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    capability TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                        ('started', 'completed', 'denied', 'unavailable', 'failed')),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    finished_at TEXT
                );
                CREATE TABLE IF NOT EXISTS agent_runs(
                    run_id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    task TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                        ('queued', 'running', 'completed', 'failed')),
                    output TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    started_at TEXT,
                    finished_at TEXT
                );
            """)

    def _db(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def remember(self, agent_id: str, key: str, value: str) -> None:
        _require_text(agent_id, "agent_id")
        _require_text(key, "key")
        if not isinstance(value, str):
            raise TypeError("Memory value must be text.")
        with self._db() as db:
            db.execute(
                """INSERT INTO agent_memory(agent_id,memory_key,value)
                   VALUES(?,?,?)
                   ON CONFLICT(agent_id,memory_key) DO UPDATE SET
                     value=excluded.value, updated_at=CURRENT_TIMESTAMP""",
                (agent_id, key, value),
            )

    def recall(self, agent_id: str, key: str) -> str | None:
        _require_text(agent_id, "agent_id")
        _require_text(key, "key")
        with self._db() as db:
            row = db.execute(
                "SELECT value FROM agent_memory WHERE agent_id=? AND memory_key=?",
                (agent_id, key),
            ).fetchone()
        return row[0] if row else None

    def memories(self, agent_id: str) -> list[tuple[str, str]]:
        _require_text(agent_id, "agent_id")
        with self._db() as db:
            return db.execute(
                "SELECT memory_key,value FROM agent_memory WHERE agent_id=? ORDER BY memory_key",
                (agent_id,),
            ).fetchall()

    def create_run(self, agent_id: str, task: str) -> str:
        _require_text(agent_id, "agent_id")
        _require_text(task, "task")
        run_id = uuid4().hex
        with self._db() as db:
            db.execute(
                "INSERT INTO agent_runs(run_id,agent_id,task,status) VALUES(?,?,?,'queued')",
                (run_id, agent_id, task),
            )
        return run_id

    def start_run(self, run_id: str) -> None:
        self._transition(run_id, "queued", "running",
                         "started_at=CURRENT_TIMESTAMP")

    def complete_run(self, run_id: str, output: str) -> None:
        if not isinstance(output, str):
            raise TypeError("Agent output must be text.")
        self._transition(run_id, "running", "completed",
                         "output=?, finished_at=CURRENT_TIMESTAMP", (output,))

    def fail_run(self, run_id: str) -> None:
        self._transition(run_id, "running", "failed",
                         "finished_at=CURRENT_TIMESTAMP")

    def get_run(self, run_id: str) -> dict | None:
        with self._db() as db:
            row = db.execute(
                """SELECT run_id,agent_id,task,status,output,created_at,started_at,finished_at
                   FROM agent_runs WHERE run_id=?""", (run_id,)
            ).fetchone()
        if row is None:
            return None
        return dict(zip(
            ("run_id", "agent_id", "task", "status", "output",
             "created_at", "started_at", "finished_at"), row
        ))

    def begin_tool_audit(self, agent_id: str, capability: str) -> int:
        _require_text(agent_id, "agent_id")
        _require_text(capability, "capability")
        with self._db() as db:
            cursor = db.execute(
                "INSERT INTO tool_audit(agent_id,capability,status) VALUES(?,?,'started')",
                (agent_id, capability),
            )
            return int(cursor.lastrowid)

    def finish_tool_audit(self, audit_id: int, status: str) -> None:
        if type(audit_id) is not int or audit_id < 1:
            raise ValueError("audit_id must be a positive integer")
        if status not in {"completed", "denied", "unavailable", "failed"}:
            raise ValueError("invalid terminal audit status")
        with self._db() as db:
            cursor = db.execute(
                """UPDATE tool_audit SET status=?, finished_at=CURRENT_TIMESTAMP
                   WHERE audit_id=? AND status='started'""",
                (status, audit_id),
            )
            if cursor.rowcount != 1:
                raise InvalidRunState("tool audit entry does not exist or is already finished")

    def tool_audit_events(self, agent_id: str | None = None, limit: int = 100) -> list[dict]:
        if agent_id is not None:
            _require_text(agent_id, "agent_id")
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        limit = min(limit, 1000)
        query = (
            "SELECT audit_id,agent_id,capability,status,created_at,finished_at "
            "FROM tool_audit"
        )
        params: tuple = ()
        if agent_id is not None:
            query += " WHERE agent_id=?"
            params = (agent_id,)
        query += " ORDER BY audit_id DESC LIMIT ?"
        params += (limit,)
        with self._db() as db:
            rows = db.execute(query, params).fetchall()
        keys = ("audit_id", "agent_id", "capability", "status", "created_at", "finished_at")
        return [dict(zip(keys, row)) for row in rows]

    def _transition(self, run_id: str, expected: str, target: str,
                    assignments: str, values: tuple = ()) -> None:
        _require_text(run_id, "run_id")
        with self._db() as db:
            cursor = db.execute(
                f"UPDATE agent_runs SET status=?, {assignments} "
                "WHERE run_id=? AND status=?",
                (target, *values, run_id, expected),
            )
            if cursor.rowcount != 1:
                raise InvalidRunState(
                    f"Run {run_id!r} does not exist or cannot transition "
                    f"from {expected!r} to {target!r}."
                )


def _require_text(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")


@dataclass(frozen=True)
class AgentExecutionContext:
    """Agent identity, private memory, and optional host-owned tool broker."""

    profile: AgentProfile
    store: AgentRuntimeStore
    tool_broker: object | None = None

    @property
    def agent_id(self) -> str:
        return self.profile.agent_id

    def require(self, capability: str) -> None:
        _require_text(capability, "capability")
        if capability not in self.profile.capabilities:
            raise CapabilityDenied(
                f"{self.agent_id} is not permitted to use {capability!r}."
            )

    def call_tool(self, capability: str, **arguments) -> object:
        self.require(capability)
        if self.tool_broker is None:
            raise ToolBrokerUnavailable("No host tool broker was injected.")
        invoke = getattr(self.tool_broker, "invoke", None)
        if not callable(invoke):
            raise TypeError("tool_broker must provide invoke().")
        return invoke(self.profile, capability, **arguments)

    def remember(self, key: str, value: str) -> None:
        self.store.remember(self.agent_id, key, value)

    def recall(self, key: str) -> str | None:
        return self.store.recall(self.agent_id, key)

    def memories(self) -> list[tuple[str, str]]:
        return self.store.memories(self.agent_id)


class PersistentAuditBroker:
    """Persist tool lifecycle events without recording arguments or results."""

    def __init__(self, broker: object, store: AgentRuntimeStore):
        if not callable(getattr(broker, "invoke", None)):
            raise TypeError("broker must provide invoke()")
        self._broker = broker
        self._store = store

    def invoke(self, profile: AgentProfile, capability: str, **arguments):
        audit_id = self._store.begin_tool_audit(profile.agent_id, capability)
        try:
            result = self._broker.invoke(profile, capability, **arguments)
        except CapabilityDenied:
            self._store.finish_tool_audit(audit_id, "denied")
            raise
        except Exception as exc:
            status = "unavailable" if type(exc).__name__ == "ToolNotRegistered" else "failed"
            self._store.finish_tool_audit(audit_id, status)
            raise
        self._store.finish_tool_audit(audit_id, "completed")
        return result

    @property
    def audit_events(self):
        return getattr(self._broker, "audit_events", ())


class AgentRunner:
    """Run one trusted in-process handler under one registered agent identity.

    This runner does not create an OS process, model session, sandbox, or worker.
    """

    def __init__(self, store: AgentRuntimeStore):
        self.store = store

    def run(self, agent_id: str, task: str,
            handler: Callable[[AgentExecutionContext, str], str],
            tool_broker: object | None = None) -> tuple[str, str]:
        profile = get_agent_profile(agent_id)
        if not callable(handler):
            raise TypeError("handler must be callable.")
        run_id = self.store.create_run(agent_id, task)
        context = AgentExecutionContext(profile, self.store, tool_broker)
        self.store.start_run(run_id)
        try:
            output = handler(context, task)
            if not isinstance(output, str):
                raise TypeError("Agent handler must return text.")
            self.store.complete_run(run_id, output)
            return run_id, output
        except Exception:
            self.store.fail_run(run_id)
            raise

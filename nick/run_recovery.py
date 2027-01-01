"""Host-controlled inspection and recovery for persisted NICK agent runs.

Recovery is explicit: callers must provide run IDs known to belong to an
interrupted execution. This module never guesses that a live run is stale.
"""
from __future__ import annotations

from pathlib import Path
import sqlite3


class RunRecoveryError(RuntimeError):
    """A run recovery request violates its state or input contract."""


class AgentRunRecovery:
    """Bounded read-only run listing and explicit running-to-failed recovery."""

    ALLOWED_STATUSES = {"queued", "running", "completed", "failed"}

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)

    def list_runs(self, status: str | None = None, limit: int = 100) -> list[dict]:
        if status is not None and status not in self.ALLOWED_STATUSES:
            raise ValueError("unsupported run status")
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        limit = min(limit, 500)
        query = (
            "SELECT run_id,agent_id,status,created_at,started_at,finished_at "
            "FROM agent_runs"
        )
        params: tuple = ()
        if status is not None:
            query += " WHERE status=?"
            params = (status,)
        query += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        params += (limit,)
        with sqlite3.connect(self.database_path) as db:
            rows = db.execute(query, params).fetchall()
        keys = ("run_id", "agent_id", "status", "created_at", "started_at", "finished_at")
        return [dict(zip(keys, row)) for row in rows]

    def mark_interrupted(self, run_ids: list[str] | tuple[str, ...]) -> list[str]:
        if not isinstance(run_ids, (list, tuple)) or not run_ids:
            raise ValueError("at least one explicit run ID is required")
        if len(run_ids) > 100:
            raise ValueError("at most 100 run IDs may be recovered at once")
        if any(not isinstance(run_id, str) or not run_id.strip() for run_id in run_ids):
            raise ValueError("run IDs must be non-empty text")
        unique_ids = tuple(dict.fromkeys(run_ids))
        recovered: list[str] = []
        with sqlite3.connect(self.database_path, timeout=5) as db:
            db.execute("BEGIN IMMEDIATE")
            for run_id in unique_ids:
                cursor = db.execute(
                    """UPDATE agent_runs
                       SET status='failed', finished_at=CURRENT_TIMESTAMP
                       WHERE run_id=? AND status='running'""",
                    (run_id,),
                )
                if cursor.rowcount == 1:
                    recovered.append(run_id)
                else:
                    exists = db.execute(
                        "SELECT status FROM agent_runs WHERE run_id=?", (run_id,)
                    ).fetchone()
                    if exists is None:
                        raise RunRecoveryError("one or more run IDs do not exist")
                    if exists[0] != "failed":
                        raise RunRecoveryError("only running or already failed runs can be recovered")
            db.commit()
        return recovered

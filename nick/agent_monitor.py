"""Read-only health snapshots for persisted NICK agent runs."""
from __future__ import annotations

from pathlib import Path
import sqlite3


class AgentMonitor:
    """Report run counts and stale-running candidates without mutating state.

    A stale candidate is only a diagnostic signal. Recovery remains an explicit
    host action because a long-running model or tool request may still be live.
    """

    STATUSES = ("queued", "running", "completed", "failed")

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)

    def snapshot(
        self, *, stale_after_seconds: int = 300, limit: int = 100
    ) -> dict:
        if type(stale_after_seconds) is not int or stale_after_seconds < 1:
            raise ValueError("stale_after_seconds must be a positive integer")
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        limit = min(limit, 500)

        with sqlite3.connect(self.database_path, timeout=5) as db:
            rows = db.execute(
                "SELECT status, COUNT(*) FROM agent_runs GROUP BY status"
            ).fetchall()
            counts = {status: 0 for status in self.STATUSES}
            for status, count in rows:
                if status in counts:
                    counts[status] = int(count)

            stale_rows = db.execute(
                """SELECT run_id, agent_id, started_at,
                          CAST((julianday('now') - julianday(started_at)) * 86400
                               AS INTEGER) AS age_seconds
                   FROM agent_runs
                   WHERE status='running' AND started_at IS NOT NULL
                     AND (julianday('now') - julianday(started_at)) * 86400 >= ?
                   ORDER BY started_at ASC, rowid ASC
                   LIMIT ?""",
                (stale_after_seconds, limit),
            ).fetchall()

        stale = [
            {
                "run_id": run_id,
                "agent_id": agent_id,
                "started_at": started_at,
                "age_seconds": max(0, int(age_seconds or 0)),
            }
            for run_id, agent_id, started_at, age_seconds in stale_rows
        ]
        return {
            "counts": counts,
            "total": sum(counts.values()),
            "stale_after_seconds": stale_after_seconds,
            "stale_candidates": stale,
            "stale_candidate_count": len(stale),
            "recovery_is_automatic": False,
        }

"""Host-only unified operations facade for NICK run monitoring and recovery."""
from __future__ import annotations

from pathlib import Path

from .agent_monitor import AgentMonitor
from .run_recovery import AgentRunRecovery


class AgentOperations:
    """Expose bounded monitoring and explicit recovery over one runtime database.

    This facade never performs automatic recovery and is not exposed as a model
    tool. The host must supply exact run IDs for every state-changing operation.
    """

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.monitor = AgentMonitor(self.database_path)
        self.recovery = AgentRunRecovery(self.database_path)

    def snapshot(self, *, stale_after_seconds: int = 300, limit: int = 100) -> dict:
        return self.monitor.snapshot(
            stale_after_seconds=stale_after_seconds, limit=limit
        )

    def list_runs(self, status: str | None = None, limit: int = 100) -> list[dict]:
        return self.recovery.list_runs(status=status, limit=limit)

    def recover_interrupted(self, run_ids: list[str] | tuple[str, ...]) -> list[str]:
        """Mark only explicitly named running runs as failed, transactionally."""
        return self.recovery.mark_interrupted(run_ids)

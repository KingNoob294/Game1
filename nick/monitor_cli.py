"""Print a read-only health snapshot of persisted NICK agent runs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agent_monitor import AgentMonitor


def main() -> None:
    parser = argparse.ArgumentParser(prog="nick-monitor")
    parser.add_argument(
        "--database", default=".nick/agents.sqlite3",
        help="path to the NICK SQLite runtime database",
    )
    parser.add_argument(
        "--stale-after", type=int, default=300,
        help="report running entries at least this many seconds old",
    )
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()

    snapshot = AgentMonitor(Path(args.database)).snapshot(
        stale_after_seconds=args.stale_after, limit=args.limit
    )
    print(json.dumps(snapshot, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

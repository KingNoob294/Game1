"""Host CLI for NICK run status, history, and explicit recovery."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agent_operations import AgentOperations


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nick-ops")
    parser.add_argument(
        "--database", default=".nick/agents.sqlite3",
        help="path to the NICK SQLite runtime database",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    status = commands.add_parser("status", help="show aggregate run health")
    status.add_argument("--stale-after", type=int, default=300)
    status.add_argument("--limit", type=int, default=100)

    runs = commands.add_parser("runs", help="list run metadata without task/output")
    runs.add_argument(
        "--state", choices=("queued", "running", "completed", "failed")
    )
    runs.add_argument("--limit", type=int, default=100)

    recover = commands.add_parser(
        "recover", help="explicitly mark named running runs as failed"
    )
    recover.add_argument("run_ids", nargs="+")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    operations = AgentOperations(Path(args.database))
    if args.command == "status":
        result = operations.snapshot(
            stale_after_seconds=args.stale_after, limit=args.limit
        )
    elif args.command == "runs":
        result = operations.list_runs(status=args.state, limit=args.limit)
    else:
        result = {
            "recovered_run_ids": operations.recover_interrupted(args.run_ids),
            "automatic_recovery": False,
        }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

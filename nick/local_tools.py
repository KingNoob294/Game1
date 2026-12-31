"""Bounded, host-owned local tools for NICK's capability broker.

Only repository-contained reads and a fixed Python unit-test command are
exposed. No arbitrary shell, write, delete, network, or user-supplied command.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


class LocalToolError(RuntimeError):
    """A local tool request violates its bounded contract."""


class WorkspaceReader:
    def __init__(self, root: str | Path, max_read_bytes: int = 256_000):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("workspace root must be a directory")
        self.max_read_bytes = max(1, min(int(max_read_bytes), 1_000_000))

    def _resolve(self, relative_path: str) -> Path:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ValueError("path must be non-empty relative text")
        candidate = Path(relative_path)
        if candidate.is_absolute():
            raise LocalToolError("absolute paths are not permitted")
        resolved = (self.root / candidate).resolve(strict=True)
        if not resolved.is_relative_to(self.root):
            raise LocalToolError("path escapes the configured workspace")
        return resolved

    def read(self, path: str, max_bytes: int | None = None) -> dict:
        target = self._resolve(path)
        if not target.is_file():
            raise LocalToolError("workspace.read accepts files only")
        limit = self.max_read_bytes if max_bytes is None else max(1, min(int(max_bytes), self.max_read_bytes))
        with target.open("rb") as stream:
            data = stream.read(limit + 1)
        clipped = len(data) > limit
        data = data[:limit]
        return {"path": target.relative_to(self.root).as_posix(),
                "content": data.decode("utf-8", errors="replace"),
                "truncated": clipped, "bytes_read": len(data)}

    def list(self, path: str = ".", max_entries: int = 200) -> list[dict]:
        target = self.root if path == "." else self._resolve(path)
        if not target.is_dir():
            raise LocalToolError("workspace.list accepts directories only")
        limit = max(1, min(int(max_entries), 500))
        entries = sorted(target.iterdir(), key=lambda item: item.name)[:limit]
        return [{"name": item.name, "kind": "directory" if item.is_dir() else "file"}
                for item in entries]


class FixedPythonTestRunner:
    """Run only the repository's fixed unittest discovery command."""

    def __init__(self, root: str | Path, max_timeout_seconds: int = 180):
        self.root = Path(root).resolve(strict=True)
        if not (self.root / "tests").is_dir():
            raise ValueError("workspace has no tests directory")
        self.max_timeout_seconds = max(1, min(int(max_timeout_seconds), 300))

    def run(self, timeout_seconds: int = 120) -> dict:
        timeout = max(1, min(int(timeout_seconds), self.max_timeout_seconds))
        command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
        clean_env = {"PATH": os.defpath, "PYTHONIOENCODING": "utf-8"}
        try:
            completed = subprocess.run(
                command, cwd=self.root, env=clean_env, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                timeout=timeout, check=False, shell=False, close_fds=True,
            )
            output = completed.stdout[-30_000:]
            return {"command": "python -m unittest discover -s tests -v",
                    "returncode": completed.returncode,
                    "passed": completed.returncode == 0,
                    "timed_out": False, "output": output}
        except subprocess.TimeoutExpired as exc:
            raw = exc.stdout or ""
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", errors="replace")
            return {"command": "python -m unittest discover -s tests -v",
                    "returncode": None, "passed": False, "timed_out": True,
                    "output": raw[-30_000:]}


def create_local_tool_broker(root: str | Path):
    """Create the explicit broker used by the CLI; handlers remain host-owned."""
    from .tool_broker import ToolBroker

    workspace = WorkspaceReader(root)
    tests = FixedPythonTestRunner(root)
    return ToolBroker({
        "workspace.read": workspace.read,
        "workspace.list": workspace.list,
        "tests.run": tests.run,
    })

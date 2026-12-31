"""Read-only validation of workspace changes before CI/review.

Task scope is supplied by the trusted host, never by a model tool argument.
Without a configured scope, the validator reports that scope was not checked.
"""
from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path, PurePosixPath


class WorkspaceChangeValidator:
    """Inspect Git changes for path hygiene, conflicts, and optional task scope."""

    BLOCKED_PARTS = {".git", ".nick"}
    BLOCKED_NAMES = {
        ".env", ".env.local", ".env.production", "credentials",
        "credentials.json", "secrets", "secrets.json", "id_rsa",
        "id_ed25519",
    }

    def __init__(self, root: str | Path, allowed_paths: tuple[str, ...] | list[str] | None = None,
                 max_timeout_seconds: int = 20, max_changed_paths: int = 500):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("workspace root must be a directory")
        if allowed_paths is not None:
            if not isinstance(allowed_paths, (tuple, list)):
                raise TypeError("allowed_paths must be a tuple, list, or None")
            normalized = []
            for item in allowed_paths:
                if not isinstance(item, str) or not item.strip():
                    raise ValueError("scope paths must be non-empty relative text")
                path = PurePosixPath(item)
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError("scope paths must stay inside the workspace")
                normalized.append(path.as_posix().rstrip("/"))
            self.allowed_paths = tuple(normalized)
        else:
            self.allowed_paths = None
        self.max_timeout_seconds = max(1, min(int(max_timeout_seconds), 30))
        self.max_changed_paths = max(1, min(int(max_changed_paths), 2_000))

    def _within_scope(self, path: str) -> bool:
        if self.allowed_paths is None:
            return True
        return any(path == item or path.startswith(item + "/")
                   for item in self.allowed_paths)

    def _unsafe_path_reason(self, relative: str) -> str | None:
        path = PurePosixPath(relative)
        if path.is_absolute() or ".." in path.parts:
            return "path escapes workspace"
        if any(part in self.BLOCKED_PARTS for part in path.parts):
            return "protected internal path changed"
        name = path.name.lower()
        if name in self.BLOCKED_NAMES or name.startswith(".env."):
            return "secret-like path changed"
        current = self.root
        for part in path.parts:
            current = current / part
            try:
                mode = current.lstat().st_mode
            except FileNotFoundError:
                return None
            except OSError:
                return "path could not be inspected"
            if stat.S_ISLNK(mode):
                return "symlink path changed"
        return None

    def validate(self, timeout_seconds: int = 10) -> dict:
        timeout = max(1, min(int(timeout_seconds), self.max_timeout_seconds))
        env = {
            "PATH": os.defpath,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
            "LC_ALL": "C",
        }
        command = ["git", "-c", "core.fsmonitor=false", "-c",
                   "core.untrackedCache=false", "status", "--porcelain=v1",
                   "-z", "--untracked-files=all"]
        try:
            result = subprocess.run(
                command, cwd=self.root, env=env, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, timeout=timeout, check=False,
                shell=False, close_fds=True,
            )
        except subprocess.TimeoutExpired:
            return {"available": False, "passed": False, "timed_out": True,
                    "reason": "git status timed out"}
        if result.returncode != 0:
            return {"available": False, "passed": False,
                    "reason": "git status failed",
                    "error": result.stderr[:2_000].decode("utf-8", errors="replace")}

        records = result.stdout.split(b"\0")
        if records and records[-1] == b"":
            records.pop()
        changed: list[tuple[str, str]] = []
        index = 0
        while index < len(records):
            raw = records[index]
            index += 1
            if len(raw) < 4 or raw[2:3] != b" ":
                return {"available": False, "passed": False,
                        "reason": "unrecognized Git status record"}
            status = raw[:2].decode("ascii", errors="replace")
            path = raw[3:].decode("utf-8", errors="replace")
            if "R" in status or "C" in status:
                index += 1
            changed.append((status, path))

        if len(changed) > self.max_changed_paths:
            return {"available": True, "passed": False, "truncated": True,
                    "changed_count": len(changed),
                    "reason": "changed path count exceeds validation limit",
                    "scope_checked": self.allowed_paths is not None,
                    "findings": ["change set exceeds configured path limit"]}

        findings: list[str] = []
        paths = []
        for status, path in changed:
            paths.append({"status": status, "path": path})
            if "U" in status:
                findings.append(f"merge conflict: {path}")
            reason = self._unsafe_path_reason(path)
            if reason:
                findings.append(f"{reason}: {path}")
            if self.allowed_paths is not None and not self._within_scope(path):
                findings.append(f"out-of-scope change: {path}")

        return {
            "available": True,
            "passed": not findings,
            "changed_count": len(paths),
            "changed_paths": paths,
            "findings": findings,
            "scope_checked": self.allowed_paths is not None,
            "scope_status": "checked" if self.allowed_paths is not None else "not_configured",
            "truncated": False,
        }

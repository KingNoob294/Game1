"""Bounded, host-owned local tools for NICK's capability broker.

Only bounded workspace operations and fixed Python/Godot test commands are
exposed. No arbitrary shell, delete, network, or user-supplied command.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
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
        if candidate.is_absolute() or ".." in candidate.parts:
            raise LocalToolError("absolute and parent-traversal paths are not permitted")
        current = self.root
        for part in candidate.parts:
            if part in {"", "."}:
                continue
            current = current / part
            try:
                mode = current.lstat().st_mode
            except FileNotFoundError:
                raise LocalToolError("workspace path does not exist") from None
            if stat.S_ISLNK(mode):
                raise LocalToolError("symlink path components are not permitted")
        resolved = current.resolve(strict=True)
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


class FixedGodotTestRunner:
    """Run only the repository's fixed Godot core simulation test script."""

    SCRIPT = "res://tests/test_simulation.gd"

    def __init__(self, root: str | Path, executable: str = "godot",
                 max_timeout_seconds: int = 180, max_output_bytes: int = 30_000):
        self.root = Path(root).resolve(strict=True)
        if not (self.root / "project.godot").is_file():
            raise ValueError("workspace has no Godot project")
        if not (self.root / "tests" / "test_simulation.gd").is_file():
            raise ValueError("workspace has no fixed Godot core test script")
        if not isinstance(executable, str) or not executable.strip():
            raise ValueError("Godot executable must be non-empty text")
        self.executable = shutil.which(executable)
        self.max_timeout_seconds = max(1, min(int(max_timeout_seconds), 300))
        self.max_output_bytes = max(1_024, min(int(max_output_bytes), 100_000))

    def run(self, timeout_seconds: int = 120) -> dict:
        if self.executable is None:
            return {"available": False, "passed": False,
                    "reason": "Godot executable was not found on PATH"}
        timeout = max(1, min(int(timeout_seconds), self.max_timeout_seconds))
        command = [self.executable, "--headless", "--path", str(self.root),
                   "--script", self.SCRIPT]
        clean_env = {"PATH": os.defpath, "HOME": str(self.root),
                     "GODOT_SILENCE_ROOT_WARNING": "1"}
        try:
            completed = subprocess.run(
                command, cwd=self.root, env=clean_env, text=False,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                timeout=timeout, check=False, shell=False, close_fds=True,
            )
            raw = completed.stdout or b""
            clipped = len(raw) > self.max_output_bytes
            output = raw[:self.max_output_bytes].decode("utf-8", errors="replace")
            return {"available": True, "command": "godot --headless --path <workspace> "
                    "--script res://tests/test_simulation.gd",
                    "returncode": completed.returncode,
                    "passed": completed.returncode == 0,
                    "timed_out": False, "truncated": clipped,
                    "bytes_returned": min(len(raw), self.max_output_bytes),
                    "output": output}
        except subprocess.TimeoutExpired as exc:
            raw = exc.stdout or b""
            if isinstance(raw, str):
                raw = raw.encode("utf-8", errors="replace")
            clipped = len(raw) > self.max_output_bytes
            return {"available": True, "passed": False, "returncode": None,
                    "timed_out": True, "truncated": clipped,
                    "bytes_returned": min(len(raw), self.max_output_bytes),
                    "output": raw[:self.max_output_bytes].decode("utf-8", errors="replace")}


class WorkspaceWriter:
    """Bounded atomic UTF-8 writes with explicit create/update preconditions."""

    ALLOWED_SUFFIXES = {
        ".py", ".gd", ".gdshader", ".tscn", ".tres", ".json", ".toml",
        ".md", ".yml", ".yaml", ".cfg", ".txt", ".xml", ".svg",
    }
    BLOCKED_PARTS = {".git", ".nick"}
    BLOCKED_NAMES = {
        ".env", ".env.local", ".env.production", "credentials",
        "credentials.json", "secrets", "secrets.json", "id_rsa",
        "id_ed25519",
    }

    def __init__(self, root: str | Path, max_write_bytes: int = 256_000):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("workspace root must be a directory")
        self.max_write_bytes = max(1, min(int(max_write_bytes), 1_000_000))
        self._lock = threading.RLock()

    def _target(self, relative_path: str) -> Path:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ValueError("path must be non-empty relative text")
        candidate = Path(relative_path)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise LocalToolError("absolute and parent-traversal paths are not permitted")
        if any(part in self.BLOCKED_PARTS for part in candidate.parts):
            raise LocalToolError("protected workspace paths are not writable")
        if candidate.name.lower() in self.BLOCKED_NAMES or candidate.name.lower().startswith(".env."):
            raise LocalToolError("secret-like files are not writable")
        if candidate.suffix.lower() not in self.ALLOWED_SUFFIXES:
            raise LocalToolError("file extension is not allowed for text writes")
        parent = self.root
        for part in candidate.parts[:-1]:
            parent = parent / part
            try:
                mode = parent.lstat().st_mode
            except FileNotFoundError:
                raise LocalToolError("parent directory does not exist") from None
            if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
                raise LocalToolError("symlink or non-directory path component rejected")
        target = parent / candidate.name
        try:
            mode = target.lstat().st_mode
        except FileNotFoundError:
            return target
        if stat.S_ISLNK(mode) or not stat.S_ISREG(mode):
            raise LocalToolError("target must be a regular non-symlink file")
        if not target.resolve(strict=True).is_relative_to(self.root):
            raise LocalToolError("target escapes the configured workspace")
        return target

    def write(self, path: str, content: str, expected_sha256: str | None = None,
              create: bool = False) -> dict:
        if not isinstance(content, str):
            raise TypeError("content must be UTF-8 text")
        if type(create) is not bool:
            raise TypeError("create must be a boolean")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_write_bytes:
            raise LocalToolError("content exceeds the configured write limit")
        if create and expected_sha256 is not None:
            raise LocalToolError("create requests must not include expected_sha256")
        if not create and (not isinstance(expected_sha256, str)
                           or len(expected_sha256) != 64
                           or any(ch not in "0123456789abcdef" for ch in expected_sha256)):
            raise LocalToolError("updates require a lowercase SHA-256 precondition")
        with self._lock:
            target = self._target(path)
            exists = target.exists()
            if create and exists:
                raise LocalToolError("create target already exists")
            if not create and not exists:
                raise LocalToolError("update target does not exist")
            old_mode = None
            if exists:
                old = target.read_bytes()
                actual = hashlib.sha256(old).hexdigest()
                if actual != expected_sha256:
                    raise LocalToolError("SHA-256 precondition failed; file changed")
                old_mode = stat.S_IMODE(target.stat().st_mode)
            fd, temporary = tempfile.mkstemp(prefix=".nick-write-", dir=target.parent)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(encoded)
                    stream.flush()
                    os.fsync(stream.fileno())
                if old_mode is not None:
                    os.chmod(temporary, old_mode)
                os.replace(temporary, target)
            finally:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass
        return {
            "path": target.relative_to(self.root).as_posix(),
            "created": create,
            "bytes_written": len(encoded),
            "sha256": hashlib.sha256(encoded).hexdigest(),
        }



class WorkspaceDiffInspector:
    """Read-only, fixed-command Git status/diff inspection with strict bounds."""

    def __init__(self, root: str | Path, max_output_bytes: int = 32_000,
                 max_timeout_seconds: int = 20):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("workspace root must be a directory")
        self.max_output_bytes = max(1_024, min(int(max_output_bytes), 100_000))
        self.max_timeout_seconds = max(1, min(int(max_timeout_seconds), 30))

    def inspect(self, timeout_seconds: int = 10) -> dict:
        timeout = max(1, min(int(timeout_seconds), self.max_timeout_seconds))
        clean_env = {
            "PATH": os.defpath,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
            "LC_ALL": "C",
        }
        commands = (
            ["git", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
             "status", "--short", "--untracked-files=all"],
            ["git", "diff", "--no-ext-diff", "--no-textconv", "--no-color",
             "--unified=3", "HEAD", "--"],
        )
        outputs = []
        try:
            for command in commands:
                completed = subprocess.run(
                    command, cwd=self.root, env=clean_env, text=False,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    timeout=timeout, check=False, shell=False, close_fds=True,
                )
                if completed.returncode != 0:
                    error = completed.stderr[:2_000].decode("utf-8", errors="replace")
                    return {
                        "available": False,
                        "reason": "git inspection command failed",
                        "returncode": completed.returncode,
                        "error": error,
                    }
                outputs.append(completed.stdout)
        except subprocess.TimeoutExpired:
            return {"available": False, "reason": "git inspection timed out",
                    "timed_out": True}

        status = outputs[0].decode("utf-8", errors="replace")
        diff = outputs[1].decode("utf-8", errors="replace")
        combined = ("STATUS\n" + status + "\nDIFF (tracked changes vs HEAD)\n" + diff).encode("utf-8")
        truncated = len(combined) > self.max_output_bytes
        if truncated:
            combined = combined[:self.max_output_bytes]
        rendered = combined.decode("utf-8", errors="replace")
        return {
            "available": True,
            "tracked_diff_included": True,
            "untracked_files_listed_only": True,
            "truncated": truncated,
            "bytes_returned": len(combined),
            "output": rendered,
        }


def create_local_tool_broker(root: str | Path, allowed_paths: tuple[str, ...] | list[str] | None = None):
    """Create the explicit broker used by the CLI; handlers remain host-owned."""
    from .tool_broker import ToolBroker
    from .change_validation import WorkspaceChangeValidator

    workspace = WorkspaceReader(root)
    tests = FixedPythonTestRunner(root)
    writer = WorkspaceWriter(root)
    diff = WorkspaceDiffInspector(root)
    godot_tests = FixedGodotTestRunner(root)
    change_validator = WorkspaceChangeValidator(root, allowed_paths=allowed_paths)
    return ToolBroker({
        "workspace.read": workspace.read,
        "workspace.list": workspace.list,
        "tests.run": tests.run,
        "workspace.write": writer.write,
        "workspace.diff": diff.inspect,
        "godot.test": godot_tests.run,
        "workspace.validate": change_validator.validate,
    })

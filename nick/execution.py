"""Bounded, allowlisted validation runner for a local NICK workspace."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

_OUTPUT_LIMIT = 12_000
_ALLOWED_ENV = (
    "PATH", "SYSTEMROOT", "WINDIR", "TMP", "TEMP", "TMPDIR",
    "HOME", "USERPROFILE", "LANG", "LC_ALL",
)


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str
    returncode: int | None
    duration_seconds: float
    stdout: str
    stderr: str

    def to_dict(self):
        return asdict(self)


class ExecutionError(RuntimeError):
    pass


def _safe_environment():
    env = {key: os.environ[key] for key in _ALLOWED_ENV if key in os.environ}
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _run(name, argv, root: Path, timeout: int) -> CheckResult:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            argv,
            cwd=str(root),
            env=_safe_environment(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            shell=False,
        )
        status = "PASS" if completed.returncode == 0 else "FAIL"
        return CheckResult(
            name, status, completed.returncode, round(time.monotonic() - started, 3),
            completed.stdout[-_OUTPUT_LIMIT:], completed.stderr[-_OUTPUT_LIMIT:],
        )
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        return CheckResult(
            name, "TIMEOUT", None, round(time.monotonic() - started, 3),
            stdout[-_OUTPUT_LIMIT:], stderr[-_OUTPUT_LIMIT:],
        )
    except OSError as exc:
        return CheckResult(
            name, "FAIL", None, round(time.monotonic() - started, 3), "", str(exc)
        )


def run_checks(workspace, timeout=60, store=None, include_godot=True):
    """Run only fixed Python checks and, when present, a headless Godot import.

    This is a bounded test runner, not an OS security sandbox. It does not execute
    arbitrary proposals, shell strings, or commands supplied by a model.
    """
    if not isinstance(timeout, int) or timeout < 1 or timeout > 600:
        raise ExecutionError("timeout must be an integer from 1 through 600 seconds.")
    root = Path(workspace).expanduser().resolve()
    if not root.is_dir():
        raise ExecutionError("workspace must be an existing directory.")

    commands = [
        ("python-compile", [sys.executable, "-m", "compileall", "-q", "nick", "tests"]),
        ("python-unit-tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]),
        ("project-metadata", [
            sys.executable, "-c",
            "import tomllib; tomllib.load(open('pyproject.toml', 'rb'))",
        ]),
    ]
    results = []
    for name, argv in commands:
        result = _run(name, argv, root, timeout)
        results.append(result)
        if store is not None:
            store.record_test_run(name, result.status, result.returncode, result.duration_seconds,
                                  result.stdout, result.stderr)

    if include_godot:
        project_file = root / "project.godot"
        godot = shutil.which("godot") or shutil.which("godot4")
        if project_file.is_file() and godot:
            result = _run(
                "godot-headless-editor",
                [godot, "--headless", "--path", str(root), "--editor", "--quit"],
                root, timeout,
            )
        else:
            reason = "project.godot not found" if not project_file.is_file() else "Godot executable not found"
            result = CheckResult("godot-headless-editor", "SKIPPED", None, 0.0, "", reason)
        results.append(result)
        if store is not None:
            store.record_test_run(result.name, result.status, result.returncode,
                                  result.duration_seconds, result.stdout, result.stderr)
    return results

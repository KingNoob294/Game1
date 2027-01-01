"""Host-configured spawned-process execution with bounded JSON IPC.

This is process separation, not an OS security sandbox. The child retains the
user's operating-system privileges and may access resources available to it.
Only trusted, host-supplied, importable callables may be configured as targets.
"""
from __future__ import annotations

import json
import multiprocessing
from multiprocessing.connection import Connection
from typing import Callable


class ProcessSupervisorError(RuntimeError):
    """Base error for supervised worker execution."""


class ProcessWorkerFailed(ProcessSupervisorError):
    """The worker failed or returned an invalid result."""


class ProcessWorkerTimeout(ProcessSupervisorError):
    """The worker exceeded its host-configured wall-clock deadline."""


class ProcessProtocolError(ProcessSupervisorError):
    """The worker violated the bounded JSON message contract."""


def _encode_message(value: object, limit: int) -> bytes:
    try:
        encoded = json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProcessProtocolError("message must be JSON-serializable") from exc
    if len(encoded) > limit:
        raise ProcessProtocolError("message exceeds configured byte limit")
    return encoded


def _worker_entry(
    sender: Connection,
    target: Callable[[dict], dict],
    payload: bytes,
    max_result_bytes: int,
) -> None:
    """Spawn target. All IPC uses bytes containing JSON, never pickle messages."""
    try:
        request = json.loads(payload.decode("utf-8"))
        result = target(request)
        if not isinstance(result, dict):
            raise TypeError("worker result must be an object")
        response = _encode_message({"ok": True, "result": result}, max_result_bytes)
    except BaseException:
        # Do not serialize exception text, traceback, arguments, or environment.
        response = _encode_message(
            {"ok": False, "error": "worker execution failed"}, max_result_bytes
        )
    try:
        sender.send_bytes(response)
    finally:
        sender.close()


class ProcessSupervisor:
    """Run one trusted host-registered callable in a fresh spawned interpreter.

    Enforces JSON request/response byte limits and a wall-clock timeout. It does
    not impose memory/CPU quotas, filesystem/network restrictions, or a reduced
    OS identity; those require a platform-specific sandbox backend.
    """

    def __init__(
        self,
        target: Callable[[dict], dict],
        *,
        max_payload_bytes: int = 256_000,
        max_result_bytes: int = 256_000,
        default_timeout_seconds: float = 30,
        max_timeout_seconds: float = 300,
        terminate_grace_seconds: float = 1,
    ):
        if not callable(target):
            raise TypeError("target must be a host-configured callable")
        self.target = target
        self.max_payload_bytes = max(1, min(int(max_payload_bytes), 1_000_000))
        self.max_result_bytes = max(1, min(int(max_result_bytes), 1_000_000))
        self.max_timeout_seconds = max(0.1, min(float(max_timeout_seconds), 900))
        self.default_timeout_seconds = max(
            0.1, min(float(default_timeout_seconds), self.max_timeout_seconds)
        )
        self.terminate_grace_seconds = max(
            0.1, min(float(terminate_grace_seconds), 5)
        )

    def run(
        self, payload: dict, timeout_seconds: float | None = None
    ) -> dict:
        if not isinstance(payload, dict):
            raise TypeError("payload must be a JSON object")
        request = _encode_message(payload, self.max_payload_bytes)
        timeout = (
            self.default_timeout_seconds
            if timeout_seconds is None
            else float(timeout_seconds)
        )
        if timeout <= 0:
            raise ValueError("timeout_seconds must be positive")
        timeout = min(timeout, self.max_timeout_seconds)

        context = multiprocessing.get_context("spawn")
        receiver, sender = context.Pipe(duplex=False)
        process = context.Process(
            target=_worker_entry,
            args=(sender, self.target, request, self.max_result_bytes),
        )
        try:
            process.start()
        except Exception:
            receiver.close()
            sender.close()
            raise ProcessWorkerFailed("worker process could not be started") from None
        sender.close()

        try:
            if not receiver.poll(timeout):
                self._stop(process)
                raise ProcessWorkerTimeout("worker exceeded its wall-clock timeout")
            try:
                raw = receiver.recv_bytes(self.max_result_bytes)
            except (OSError, EOFError):
                self._stop(process)
                raise ProcessProtocolError("worker response was missing or oversized") from None
            process.join(self.terminate_grace_seconds)
            if process.is_alive():
                self._stop(process)
            try:
                response = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ProcessProtocolError("worker returned invalid JSON") from None
            if not isinstance(response, dict) or type(response.get("ok")) is not bool:
                raise ProcessProtocolError("worker response envelope is invalid")
            if not response["ok"]:
                raise ProcessWorkerFailed("worker execution failed")
            result = response.get("result")
            if not isinstance(result, dict):
                raise ProcessProtocolError("worker result must be a JSON object")
            return result
        finally:
            receiver.close()
            if process.is_alive():
                self._stop(process)
            process.close()

    def _stop(self, process) -> None:
        if process.is_alive():
            process.terminate()
            process.join(self.terminate_grace_seconds)
        if process.is_alive():
            process.kill()
            process.join(self.terminate_grace_seconds)

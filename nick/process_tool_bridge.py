"""Bidirectional JSON IPC for parent-authorized agent tool calls.

The child receives a host-registered worker callable and a narrow IPC client.
The broker and registered AgentProfile remain in the parent process.
"""
from __future__ import annotations

import json
import multiprocessing
import time
from multiprocessing.connection import Connection
from typing import Callable

from .agents import get_agent_profile


class ProcessToolBridgeError(RuntimeError):
    """Base error for the process-to-host tool bridge."""


class ProcessToolCallRejected(ProcessToolBridgeError):
    """The host denied or could not complete a tool request."""


class ProcessToolProtocolError(ProcessToolBridgeError):
    """A worker violated the bounded IPC protocol."""


def _encode(value: object, limit: int) -> bytes:
    try:
        data = json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise ProcessToolProtocolError("IPC message must be JSON-compatible") from None
    if len(data) > limit:
        raise ProcessToolProtocolError("IPC message exceeds the configured limit")
    return data


def _decode(data: bytes) -> dict:
    try:
        value = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProcessToolProtocolError("IPC message is not valid JSON") from None
    if not isinstance(value, dict):
        raise ProcessToolProtocolError("IPC message must be a JSON object")
    return value


class ProcessToolClient:
    """Child-side request client; contains no broker, profile, or credentials."""

    def __init__(self, connection: Connection, max_message_bytes: int):
        self._connection = connection
        self._max_message_bytes = max_message_bytes
        self._next_id = 1

    def invoke(self, capability: str, **arguments) -> object:
        if not isinstance(capability, str) or not capability.strip():
            raise ValueError("capability must be non-empty text")
        if not isinstance(arguments, dict):
            raise TypeError("tool arguments must be an object")
        request_id = self._next_id
        self._next_id += 1
        self._connection.send_bytes(_encode({
            "type": "tool_call",
            "id": request_id,
            "capability": capability,
            "arguments": arguments,
        }, self._max_message_bytes))
        if not self._connection.poll(300):
            raise ProcessToolCallRejected("host tool response timed out")
        response = _decode(self._connection.recv_bytes(self._max_message_bytes))
        if set(response) != {"type", "id", "ok", "result", "error"}:
            raise ProcessToolProtocolError("host tool response envelope is invalid")
        if response.get("type") != "tool_result" or response.get("id") != request_id:
            raise ProcessToolProtocolError("host tool response does not match request")
        if type(response.get("ok")) is not bool:
            raise ProcessToolProtocolError("host tool response status is invalid")
        if not response["ok"]:
            raise ProcessToolCallRejected("host denied or failed the tool request")
        return response["result"]


def _worker_entry(
    connection: Connection,
    target: Callable[[dict, ProcessToolClient], dict],
    payload: bytes,
    max_message_bytes: int,
) -> None:
    try:
        request = _decode(payload)
        client = ProcessToolClient(connection, max_message_bytes)
        result = target(request, client)
        if not isinstance(result, dict):
            raise TypeError("worker result must be an object")
        message = {"type": "worker_result", "result": result}
    except BaseException:
        # Never send exception text, tracebacks, environment, or local arguments.
        message = {"type": "worker_error", "error": "worker execution failed"}
    try:
        connection.send_bytes(_encode(message, max_message_bytes))
    finally:
        connection.close()


class ParentToolProcessRunner:
    """Run a trusted worker while dispatching all tool calls in the parent.

    agent_id and broker are host arguments. The child receives neither the
    AgentProfile nor the broker. The parent resolves identity from the fixed
    registry and invokes broker.invoke(profile, capability, **arguments).
    """

    def __init__(
        self,
        *,
        max_message_bytes: int = 256_000,
        max_timeout_seconds: float = 300,
        terminate_grace_seconds: float = 1,
        max_tool_calls: int = 8,
    ):
        self.max_message_bytes = max(1, min(int(max_message_bytes), 1_000_000))
        self.max_timeout_seconds = max(0.1, min(float(max_timeout_seconds), 900))
        self.terminate_grace_seconds = max(0.1, min(float(terminate_grace_seconds), 5))
        self.max_tool_calls = max(1, min(int(max_tool_calls), 64))

    def run(
        self,
        agent_id: str,
        payload: dict,
        target: Callable[[dict, ProcessToolClient], dict],
        broker: object,
        *,
        timeout_seconds: float = 30,
    ) -> dict:
        if not isinstance(agent_id, str):
            raise TypeError("agent_id must be registered text")
        profile = get_agent_profile(agent_id)
        if not callable(target):
            raise TypeError("target must be a host-configured callable")
        if not callable(getattr(broker, "invoke", None)):
            raise TypeError("broker must provide invoke()")
        if not isinstance(payload, dict):
            raise TypeError("payload must be a JSON object")
        request = _encode(payload, self.max_message_bytes)
        if type(timeout_seconds) not in (int, float) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        timeout = min(float(timeout_seconds), self.max_timeout_seconds)

        context = multiprocessing.get_context("spawn")
        parent_connection, child_connection = context.Pipe(duplex=True)
        process = context.Process(
            target=_worker_entry,
            args=(child_connection, target, request, self.max_message_bytes),
        )
        try:
            process.start()
        except Exception:
            parent_connection.close()
            child_connection.close()
            raise ProcessToolBridgeError("worker process could not be started") from None
        child_connection.close()

        deadline = time.monotonic() + timeout
        expected_request_id = 1
        tool_calls = 0
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not parent_connection.poll(remaining):
                    self._stop(process)
                    raise ProcessToolBridgeError("worker exceeded its wall-clock timeout")
                try:
                    message = _decode(
                        parent_connection.recv_bytes(self.max_message_bytes)
                    )
                except (OSError, EOFError):
                    self._stop(process)
                    raise ProcessToolProtocolError("worker IPC channel closed unexpectedly") from None

                message_type = message.get("type")
                if message_type == "worker_result":
                    if set(message) != {"type", "result"} or not isinstance(message["result"], dict):
                        raise ProcessToolProtocolError("worker result envelope is invalid")
                    process.join(self.terminate_grace_seconds)
                    if process.is_alive():
                        self._stop(process)
                        raise ProcessToolProtocolError("worker did not exit after its result")
                    return message["result"]

                if message_type == "worker_error":
                    if set(message) != {"type", "error"}:
                        raise ProcessToolProtocolError("worker error envelope is invalid")
                    raise ProcessToolBridgeError("worker execution failed")

                if message_type != "tool_call" or set(message) != {
                    "type", "id", "capability", "arguments"
                }:
                    raise ProcessToolProtocolError("unknown or malformed worker message")
                request_id = message["id"]
                capability = message["capability"]
                arguments = message["arguments"]
                if type(request_id) is not int or request_id != expected_request_id:
                    raise ProcessToolProtocolError("tool request sequence is invalid")
                if not isinstance(capability, str) or not capability.strip():
                    raise ProcessToolProtocolError("tool capability is invalid")
                if not isinstance(arguments, dict):
                    raise ProcessToolProtocolError("tool arguments must be an object")
                expected_request_id += 1
                tool_calls += 1

                if tool_calls > self.max_tool_calls:
                    self._stop(process)
                    raise ProcessToolProtocolError("worker exceeded the host tool-call limit")
                try:
                    result = broker.invoke(profile, capability, **arguments)
                    # Validate and bound the result before returning it to the child.
                    _encode(result, self.max_message_bytes)
                    ok, error = True, None
                except Exception:
                    # Do not disclose handler exceptions, arguments, or secrets.
                    ok, result, error = False, None, "tool request denied or failed"

                response = _encode({
                    "type": "tool_result",
                    "id": request_id,
                    "ok": ok,
                    "result": result,
                    "error": error,
                }, self.max_message_bytes)
                parent_connection.send_bytes(response)
        finally:
            parent_connection.close()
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

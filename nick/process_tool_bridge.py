"""Bidirectional bounded JSON IPC for parent-authorized model and tool calls."""
from __future__ import annotations

import json
import multiprocessing
import time
from multiprocessing.connection import Connection
from typing import Callable

from .agents import get_agent_profile


class ProcessToolBridgeError(RuntimeError):
    """Base error for the process bridge."""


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
    """Child-side narrow client; it never contains provider, broker, or profile."""

    def __init__(self, connection: Connection, max_message_bytes: int):
        self._connection = connection
        self._max_message_bytes = max_message_bytes
        self._next_id = 1

    def _request(self, request_type: str, fields: dict, response_type: str):
        request_id = self._next_id
        self._next_id += 1
        self._connection.send_bytes(_encode({
            "type": request_type, "id": request_id, **fields,
        }, self._max_message_bytes))
        if not self._connection.poll(300):
            raise ProcessToolCallRejected("host response timed out")
        response = _decode(self._connection.recv_bytes(self._max_message_bytes))
        if set(response) != {"type", "id", "ok", "result", "error"}:
            raise ProcessToolProtocolError("host response envelope is invalid")
        if response.get("type") != response_type or response.get("id") != request_id:
            raise ProcessToolProtocolError("host response does not match request")
        if type(response.get("ok")) is not bool:
            raise ProcessToolProtocolError("host response status is invalid")
        if not response["ok"]:
            raise ProcessToolCallRejected("host denied or failed the request")
        return response["result"]

    def invoke(self, capability: str, **arguments) -> object:
        if not isinstance(capability, str) or not capability.strip():
            raise ValueError("capability must be non-empty text")
        return self._request(
            "tool_call", {"capability": capability, "arguments": arguments},
            "tool_result",
        )

    def generate(self, prompt: str) -> str:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be non-empty text")
        result = self._request("model_call", {"prompt": prompt}, "model_result")
        if not isinstance(result, str) or not result.strip():
            raise ProcessToolProtocolError("host returned an invalid model response")
        return result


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
        message = {"type": "worker_error", "error": "worker execution failed"}
    try:
        connection.send_bytes(_encode(message, max_message_bytes))
    finally:
        connection.close()


class ParentToolProcessRunner:
    """Run a trusted worker; parent owns role identity, model, and tool dispatch."""

    def __init__(
        self,
        *,
        max_message_bytes: int = 256_000,
        max_timeout_seconds: float = 300,
        terminate_grace_seconds: float = 1,
        max_tool_calls: int = 8,
        max_model_calls: int = 8,
    ):
        self.max_message_bytes = max(1, min(int(max_message_bytes), 1_000_000))
        self.max_timeout_seconds = max(0.1, min(float(max_timeout_seconds), 900))
        self.terminate_grace_seconds = max(0.1, min(float(terminate_grace_seconds), 5))
        self.max_tool_calls = max(1, min(int(max_tool_calls), 64))
        self.max_model_calls = max(1, min(int(max_model_calls), 32))

    def run(
        self,
        agent_id: str,
        payload: dict,
        target: Callable[[dict, ProcessToolClient], dict],
        broker: object | None,
        *,
        model_handler: Callable[[str], str] | None = None,
        timeout_seconds: float = 30,
    ) -> dict:
        if not isinstance(agent_id, str):
            raise TypeError("agent_id must be registered text")
        profile = get_agent_profile(agent_id)
        if not callable(target):
            raise TypeError("target must be a host-configured callable")
        if broker is not None and not callable(getattr(broker, "invoke", None)):
            raise TypeError("broker must provide invoke()")
        if model_handler is not None and not callable(model_handler):
            raise TypeError("model_handler must be callable")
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
        model_calls = 0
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
                    raise ProcessToolProtocolError(
                        "worker IPC channel closed unexpectedly"
                    ) from None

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

                request_id = message.get("id")
                if type(request_id) is not int or request_id != expected_request_id:
                    raise ProcessToolProtocolError("request sequence is invalid")
                expected_request_id += 1

                if message_type == "tool_call" and set(message) == {
                    "type", "id", "capability", "arguments"
                }:
                    capability = message["capability"]
                    arguments = message["arguments"]
                    if not isinstance(capability, str) or not capability.strip():
                        raise ProcessToolProtocolError("tool capability is invalid")
                    if not isinstance(arguments, dict):
                        raise ProcessToolProtocolError("tool arguments must be an object")
                    tool_calls += 1
                    if tool_calls > self.max_tool_calls:
                        self._stop(process)
                        raise ProcessToolProtocolError("worker exceeded the host tool-call limit")
                    try:
                        if broker is None:
                            raise ProcessToolCallRejected("no host tool broker is configured")
                        result = broker.invoke(profile, capability, **arguments)
                        _encode(result, self.max_message_bytes)
                        ok, error = True, None
                    except Exception:
                        ok, result, error = False, None, "tool request denied or failed"
                    response_type = "tool_result"

                elif message_type == "model_call" and set(message) == {
                    "type", "id", "prompt"
                }:
                    prompt = message["prompt"]
                    if not isinstance(prompt, str) or not prompt.strip():
                        raise ProcessToolProtocolError("model prompt is invalid")
                    model_calls += 1
                    if model_calls > self.max_model_calls:
                        self._stop(process)
                        raise ProcessToolProtocolError("worker exceeded the host model-call limit")
                    try:
                        if model_handler is None:
                            raise ProcessToolCallRejected("no host model handler is configured")
                        result = model_handler(prompt)
                        if not isinstance(result, str) or not result.strip():
                            raise ValueError("host model returned invalid text")
                        _encode(result, self.max_message_bytes)
                        ok, error = True, None
                    except Exception:
                        ok, result, error = False, None, "model request denied or failed"
                    response_type = "model_result"
                else:
                    raise ProcessToolProtocolError("unknown or malformed worker message")

                parent_connection.send_bytes(_encode({
                    "type": response_type, "id": request_id,
                    "ok": ok, "result": result, "error": error,
                }, self.max_message_bytes))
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

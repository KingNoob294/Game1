"""Capability-enforced dispatch for trusted NICK tools.

Handlers are registered by the host, never by model output. Authorization is
checked against the canonical registry, not caller-supplied profile metadata.
This is an in-process authorization boundary and audit layer, not an OS sandbox.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping

from .agents import AGENT_PROFILES, AgentProfile
from .agent_runtime import CapabilityDenied


class ToolBrokerError(RuntimeError):
    """Base class for tool dispatch failures."""


class ToolNotRegistered(ToolBrokerError):
    """No host handler is registered for the requested capability."""


@dataclass(frozen=True)
class ToolAuditEvent:
    agent_id: str
    capability: str
    status: str


class ToolBroker:
    """Dispatch only host-registered handlers after canonical authorization."""

    def __init__(self, handlers: Mapping[str, Callable[..., object]] | None = None):
        self._handlers: dict[str, Callable[..., object]] = {}
        self._audit: list[ToolAuditEvent] = []
        for capability, handler in (handlers or {}).items():
            self.register(capability, handler)

    def register(self, capability: str, handler: Callable[..., object]) -> None:
        if not isinstance(capability, str) or not capability.strip():
            raise ValueError("capability must be non-empty text.")
        if not callable(handler):
            raise TypeError("tool handler must be callable.")
        if capability in self._handlers:
            raise ValueError(f"tool handler already registered: {capability}")
        self._handlers[capability] = handler

    def invoke(self, profile: AgentProfile, capability: str, **arguments) -> object:
        if not isinstance(profile, AgentProfile):
            raise TypeError("profile must be an AgentProfile.")
        if not isinstance(capability, str) or not capability.strip():
            raise ValueError("capability must be non-empty text.")

        canonical = AGENT_PROFILES.get(profile.agent_id)
        if canonical is None or profile != canonical:
            self._audit.append(ToolAuditEvent(profile.agent_id, capability, "denied"))
            raise CapabilityDenied("Agent profile is not the canonical registered profile.")

        if capability not in canonical.capabilities:
            self._audit.append(ToolAuditEvent(canonical.agent_id, capability, "denied"))
            raise CapabilityDenied(
                f"{canonical.agent_id} is not permitted to use {capability!r}."
            )

        handler = self._handlers.get(capability)
        if handler is None:
            self._audit.append(ToolAuditEvent(canonical.agent_id, capability, "unavailable"))
            raise ToolNotRegistered(f"No host tool is registered for {capability!r}.")
        try:
            result = handler(**arguments)
        except Exception:
            self._audit.append(ToolAuditEvent(canonical.agent_id, capability, "failed"))
            raise
        self._audit.append(ToolAuditEvent(canonical.agent_id, capability, "completed"))
        return result

    @property
    def audit_events(self) -> tuple[ToolAuditEvent, ...]:
        return tuple(self._audit)

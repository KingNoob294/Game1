"""Host-owned per-agent workspace path scopes for NICK.

Scopes constrain writes and validate changed paths. Model arguments cannot
supply or widen a scope. Read access remains governed by role capabilities.
"""
from __future__ import annotations

from pathlib import PurePosixPath

from .agent_runtime import CapabilityDenied
from .tool_broker import ToolAuditEvent


# Derived from the repository tree at Stage 18. GAME_ART is limited to the
# existing scenes/docs paths until a dedicated assets/ tree is introduced.
DEFAULT_AGENT_WRITE_SCOPES: dict[str, tuple[str, ...]] = {
    "CORE": (),
    "RESEARCH": (),
    "ARCHITECT": ("docs/",),
    "DEVELOPER": ("nick/", "tests/", "docs/", ".github/", "pyproject.toml", "README.md"),
    "GAME_ANDROID": ("game/", "scenes/", "tests/", "docs/", "project.godot"),
    "GAME_ART": ("scenes/", "docs/"),
    "QA": (),
    "SECURITY": (),
}


def _normalize_path(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("workspace path must be non-empty text")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("workspace path must be relative and stay in the workspace")
    normalized = path.as_posix().rstrip("/")
    if normalized in {"", "."}:
        raise ValueError("workspace root is not a writable file path")
    return normalized


def _within(path: str, scopes: tuple[str, ...]) -> bool:
    for raw_scope in scopes:
        scope = raw_scope.rstrip("/")
        if path == scope or path.startswith(scope + "/"):
            return True
    return False


class AgentScopedToolBroker:
    """Apply immutable host-configured write scopes before broker dispatch."""

    def __init__(self, broker, scopes: dict[str, tuple[str, ...]] | None = None):
        self._broker = broker
        self._scopes = dict(DEFAULT_AGENT_WRITE_SCOPES if scopes is None else scopes)
        unknown = set(self._scopes) - set(DEFAULT_AGENT_WRITE_SCOPES)
        if unknown:
            raise ValueError("scope configuration contains unknown agent IDs")
        for agent_id, paths in self._scopes.items():
            if not isinstance(paths, tuple):
                raise TypeError(f"scope for {agent_id} must be a tuple")
            for path in paths:
                _normalize_path(path.rstrip("/"))
        self._audit: list[ToolAuditEvent] = []

    def _deny(self, profile, capability: str, message: str):
        self._audit.append(ToolAuditEvent(profile.agent_id, capability, "denied"))
        raise CapabilityDenied(message)

    def invoke(self, profile, capability: str, **arguments):
        scopes = self._scopes.get(profile.agent_id, ())
        if capability == "workspace.write":
            try:
                path = _normalize_path(arguments.get("path"))
            except (TypeError, ValueError):
                self._deny(profile, capability, "invalid scoped workspace path")
            if not _within(path, scopes):
                self._deny(
                    profile, capability,
                    f"{profile.agent_id} cannot write outside its configured workspace scope.",
                )
        result = self._broker.invoke(profile, capability, **arguments)
        if capability == "workspace.validate" and isinstance(result, dict) and result.get("available"):
            findings = list(result.get("findings", []))
            changed_paths = result.get("changed_paths", [])
            for item in changed_paths:
                path = item.get("path") if isinstance(item, dict) else None
                if not isinstance(path, str) or not _within(path, scopes):
                    findings.append(f"out-of-scope change for {profile.agent_id}: {path}")
            result = dict(result)
            result["findings"] = findings
            result["passed"] = not findings
            result["scope_checked"] = True
            result["scope_status"] = "checked"
            result["allowed_paths"] = list(scopes)
        return result

    @property
    def audit_events(self):
        return self._broker.audit_events + tuple(self._audit)

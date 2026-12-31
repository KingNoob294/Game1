"""Host-owned per-agent read and write scopes for NICK."""
from __future__ import annotations

from pathlib import PurePosixPath

from .agent_runtime import CapabilityDenied
from .tool_broker import ToolAuditEvent


# "*" means broad project visibility, excluding protected paths and symlinks.
DEFAULT_AGENT_READ_SCOPES: dict[str, tuple[str, ...]] = {
    "CORE": ("*",),
    "RESEARCH": ("*",),
    "ARCHITECT": ("docs/", "nick/", "game/", "scenes/", "tests/",
                  ".github/", "project.godot", "pyproject.toml", "README.md"),
    "DEVELOPER": ("nick/", "tests/", "docs/", ".github/",
                  "pyproject.toml", "README.md"),
    "GAME_ANDROID": ("game/", "scenes/", "tests/", "docs/", "project.godot"),
    "GAME_ART": ("scenes/", "docs/"),
    "QA": ("tests/", "game/", "scenes/", "docs/", "project.godot", "nick/"),
    "SECURITY": ("*",),
}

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

_PROTECTED_PARTS = {".git", ".nick"}
_PROTECTED_NAMES = {
    ".env", "credentials", "credentials.json", "secrets", "secrets.json",
    "id_rsa", "id_ed25519",
}


def _normalize_path(value: str, *, allow_root: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("workspace path must be non-empty text")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value:
        raise ValueError("workspace path must be relative and stay in the workspace")
    normalized = path.as_posix().rstrip("/")
    if normalized in {"", "."}:
        if allow_root:
            return "."
        raise ValueError("workspace root is not a file path")
    return normalized


def _within(path: str, scopes: tuple[str, ...]) -> bool:
    return any(scope == "*" or path == scope.rstrip("/")
               or path.startswith(scope.rstrip("/") + "/") for scope in scopes)


def _protected(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return any(
        part in _PROTECTED_PARTS
        or part.lower() in _PROTECTED_NAMES
        or part.lower().startswith(".env.")
        for part in parts
    )


def _visible(path: str, scopes: tuple[str, ...]) -> bool:
    if _protected(path):
        return False
    if path == ".":
        return bool(scopes)
    if "*" in scopes or _within(path, scopes):
        return True
    # A parent directory must be listable to reach an allowed descendant.
    return any(scope.rstrip("/") == path
               or scope.rstrip("/").startswith(path.rstrip("/") + "/")
               for scope in scopes)


class AgentScopedToolBroker:
    """Enforce role-specific paths before dispatching workspace tools."""

    def __init__(self, broker, scopes: dict[str, tuple[str, ...]] | None = None,
                 read_scopes: dict[str, tuple[str, ...]] | None = None):
        self._broker = broker
        self._scopes = dict(DEFAULT_AGENT_WRITE_SCOPES if scopes is None else scopes)
        self._read_scopes = dict(
            DEFAULT_AGENT_READ_SCOPES if read_scopes is None else read_scopes
        )
        known = set(DEFAULT_AGENT_WRITE_SCOPES)
        if set(self._scopes) - known or set(self._read_scopes) - known:
            raise ValueError("scope configuration contains unknown agent IDs")
        for mapping in (self._scopes, self._read_scopes):
            for agent_id, paths in mapping.items():
                if not isinstance(paths, tuple):
                    raise TypeError(f"scope for {agent_id} must be a tuple")
                for path in paths:
                    if path != "*":
                        _normalize_path(path.rstrip("/"))
        self._audit: list[ToolAuditEvent] = []

    def _deny(self, profile, capability: str, message: str):
        self._audit.append(ToolAuditEvent(profile.agent_id, capability, "denied"))
        raise CapabilityDenied(message)

    def invoke(self, profile, capability: str, **arguments):
        agent_id = profile.agent_id
        read_scopes = self._read_scopes.get(agent_id, ())
        write_scopes = self._scopes.get(agent_id, ())

        if capability == "workspace.write":
            try:
                path = _normalize_path(arguments.get("path"))
            except (TypeError, ValueError):
                self._deny(profile, capability, "invalid scoped workspace path")
            if _protected(path) or not _within(path, write_scopes):
                self._deny(
                    profile, capability,
                    f"{agent_id} cannot write outside its configured workspace scope.",
                )

        elif capability == "workspace.read":
            try:
                path = _normalize_path(arguments.get("path"))
            except (TypeError, ValueError):
                self._deny(profile, capability, "invalid scoped workspace path")
            if _protected(path) or not _within(path, read_scopes):
                self._deny(
                    profile, capability,
                    f"{agent_id} cannot read outside its configured workspace scope.",
                )

        elif capability == "workspace.list":
            try:
                path = _normalize_path(arguments.get("path", "."), allow_root=True)
            except (TypeError, ValueError):
                self._deny(profile, capability, "invalid scoped workspace path")
            if not _visible(path, read_scopes):
                self._deny(
                    profile, capability,
                    f"{agent_id} cannot list outside its configured workspace scope.",
                )
            result = self._broker.invoke(profile, capability, **arguments)
            return [
                item for item in result
                if isinstance(item, dict)
                and isinstance(item.get("name"), str)
                and _visible(
                    item["name"] if path == "." else path + "/" + item["name"],
                    read_scopes,
                )
            ]

        # Diff and change validation intentionally remain global because the
        # working tree is shared and those tools support cross-role review.
        return self._broker.invoke(profile, capability, **arguments)

    @property
    def audit_events(self):
        return self._broker.audit_events + tuple(self._audit)

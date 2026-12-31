"""Allowlisted Gemini function declarations and strict argument validation."""
from __future__ import annotations

from .agents import AgentProfile
from .agent_runtime import AgentExecutionContext


_TOOL_CAPABILITIES = {
    "workspace_read": "workspace.read",
    "workspace_list": "workspace.list",
    "run_python_tests": "tests.run",
}

_DECLARATIONS = {
    "workspace_read": {
        "name": "workspace_read",
        "description": "Read a UTF-8 workspace file using a bounded byte limit.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "path": {"type": "STRING", "description": "Relative file path."},
                "max_bytes": {"type": "INTEGER", "description": "Optional byte limit."},
            },
            "required": ["path"],
        },
    },
    "workspace_list": {
        "name": "workspace_list",
        "description": "List names and kinds in a workspace directory.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "path": {"type": "STRING", "description": "Relative directory path; defaults to root."},
                "max_entries": {"type": "INTEGER", "description": "Maximum entries, capped by the host."},
            },
            "required": [],
        },
    },
    "run_python_tests": {
        "name": "run_python_tests",
        "description": "Run the fixed repository Python unittest discovery command.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "timeout_seconds": {"type": "INTEGER", "description": "Requested timeout, capped by the host."},
            },
            "required": [],
        },
    },
}


def tool_declarations_for_profile(profile: AgentProfile) -> tuple[dict, ...]:
    """Return only declarations whose capabilities are granted to this profile."""
    return tuple(
        _DECLARATIONS[name]
        for name, capability in _TOOL_CAPABILITIES.items()
        if capability in profile.capabilities
    )


def execute_model_tool(
    context: AgentExecutionContext, name: str, arguments: dict
) -> object:
    """Validate model arguments, then dispatch through the host-owned broker."""
    if not isinstance(arguments, dict):
        raise ValueError("tool arguments must be an object")
    capability = _TOOL_CAPABILITIES.get(name)
    if capability is None:
        raise ValueError("unknown tool")
    context.require(capability)

    if name == "workspace_read":
        allowed = {"path", "max_bytes"}
        if set(arguments) - allowed or not isinstance(arguments.get("path"), str):
            raise ValueError("invalid workspace_read arguments")
        if "max_bytes" in arguments and type(arguments["max_bytes"]) is not int:
            raise ValueError("max_bytes must be an integer")
    elif name == "workspace_list":
        allowed = {"path", "max_entries"}
        if set(arguments) - allowed:
            raise ValueError("invalid workspace_list arguments")
        if "path" in arguments and not isinstance(arguments["path"], str):
            raise ValueError("path must be text")
        if "max_entries" in arguments and type(arguments["max_entries"]) is not int:
            raise ValueError("max_entries must be an integer")
    else:
        allowed = {"timeout_seconds"}
        if set(arguments) - allowed:
            raise ValueError("invalid run_python_tests arguments")
        if ("timeout_seconds" in arguments
                and type(arguments["timeout_seconds"]) is not int):
            raise ValueError("timeout_seconds must be an integer")

    return context.call_tool(capability, **arguments)

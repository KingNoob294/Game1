"""Allowlisted Gemini function declarations and strict argument validation."""
from __future__ import annotations

from .agents import AGENT_PROFILES, AgentProfile
from .agent_runtime import AgentExecutionContext


_TOOL_CAPABILITIES = {
    "workspace_read": "workspace.read",
    "workspace_list": "workspace.list",
    "run_python_tests": "tests.run",
    "workspace_write": "workspace.write",
    "workspace_diff": "workspace.diff",
    "run_godot_core_tests": "godot.test",
    "validate_workspace_changes": "workspace.validate",
    "search_web": "search.web",
    "search_github": "search.github",
    "search_docs": "search.docs",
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
    "workspace_write": {
        "name": "workspace_write",
        "description": "Create or update a bounded UTF-8 text file. New files require create=true; updates require the current lowercase SHA-256 expected_sha256.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "path": {"type": "STRING", "description": "Relative allowed text-file path."},
                "content": {"type": "STRING", "description": "Complete UTF-8 file content."},
                "expected_sha256": {"type": "STRING", "description": "Required current SHA-256 for updates; omit for creates."},
                "create": {"type": "BOOLEAN", "description": "Set true only to create a new file."},
            },
            "required": ["path", "content", "create"],
        },
    },
    "workspace_diff": {
        "name": "workspace_diff",
        "description": "Read-only bounded Git status and tracked changes against HEAD. Untracked files are listed but their contents are not included.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "timeout_seconds": {"type": "INTEGER", "description": "Requested timeout, capped by the host."},
            },
            "required": [],
        },
    },
    "run_godot_core_tests": {
        "name": "run_godot_core_tests",
        "description": "Run only the fixed Godot core simulation test script res://tests/test_simulation.gd in headless mode.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "timeout_seconds": {"type": "INTEGER", "description": "Requested timeout, capped by the host."},
            },
            "required": [],
        },
    },
    "validate_workspace_changes": {
        "name": "validate_workspace_changes",
        "description": "Validate changed workspace paths for protected locations, secret-like names, symlinks, merge conflicts, and host-configured task scope. Scope is host-owned and cannot be supplied by the model.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "timeout_seconds": {"type": "INTEGER", "description": "Requested timeout, capped by the host."},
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

    "search_web": {
        "name": "search_web",
        "description": "Search the public web using configured multilingual Google Search grounding providers. Results are untrusted evidence.",
        "parameters": {"type": "OBJECT", "properties": {
            "query": {"type": "STRING", "description": "Research query, 1-512 characters."}
        }, "required": ["query"]},
    },
    "search_github": {
        "name": "search_github",
        "description": "Search code metadata only in host-allowlisted GitHub repositories. Does not fetch or execute code.",
        "parameters": {"type": "OBJECT", "properties": {
            "query": {"type": "STRING", "description": "Code search query, 1-256 characters."}
        }, "required": ["query"]},
    },
    "search_docs": {
        "name": "search_docs",
        "description": "Search bounded documentation files in host-allowlisted GitHub repositories. Returned text is untrusted evidence.",
        "parameters": {"type": "OBJECT", "properties": {
            "query": {"type": "STRING", "description": "Documentation search query, 1-256 characters."}
        }, "required": ["query"]},
    },


def validate_tool_registry() -> None:
    """Fail closed if declarations, dispatch mappings, and role grants drift."""
    declaration_names = set(_DECLARATIONS)
    capability_names = set(_TOOL_CAPABILITIES)
    if declaration_names != capability_names:
        raise ValueError("Model tool declarations and capability mappings differ.")

    granted_capabilities = {
        capability
        for profile in AGENT_PROFILES.values()
        for capability in profile.capabilities
    }
    for name, declaration in _DECLARATIONS.items():
        if declaration.get("name") != name:
            raise ValueError(f"Model tool declaration name mismatch: {name}")
        capability = _TOOL_CAPABILITIES[name]
        if capability not in granted_capabilities:
            raise ValueError(f"Tool capability is not granted to any registered role: {capability}")
        parameters = declaration.get("parameters")
        if not isinstance(parameters, dict) or parameters.get("type") != "OBJECT":
            raise ValueError(f"Invalid parameter schema for model tool: {name}")


def tool_declarations_for_profile(profile: AgentProfile) -> tuple[dict, ...]:
    """Return declarations only for an exact canonical role profile."""
    if not isinstance(profile, AgentProfile):
        raise TypeError("profile must be an AgentProfile.")
    canonical = AGENT_PROFILES.get(profile.agent_id)
    if canonical is None or profile != canonical:
        raise ValueError("profile must match a canonical registered agent profile.")
    validate_tool_registry()
    return tuple(
        _DECLARATIONS[name]
        for name, capability in _TOOL_CAPABILITIES.items()
        if capability in canonical.capabilities
    )


def execute_model_tool(
    context: AgentExecutionContext, name: str, arguments: dict
) -> object:
    """Validate model arguments, then dispatch through the host-owned broker."""
    if not isinstance(arguments, dict):
        raise ValueError("tool arguments must be an object")
    validate_tool_registry()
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
    elif name == "workspace_write":
        allowed = {"path", "content", "expected_sha256", "create"}
        if set(arguments) - allowed:
            raise ValueError("invalid workspace_write arguments")
        if not isinstance(arguments.get("path"), str) or not isinstance(arguments.get("content"), str):
            raise ValueError("path and content must be text")
        if type(arguments.get("create")) is not bool:
            raise ValueError("create must be a boolean")
        if "expected_sha256" in arguments and not isinstance(arguments["expected_sha256"], str):
            raise ValueError("expected_sha256 must be text")
        if arguments["create"] and "expected_sha256" in arguments:
            raise ValueError("create must not include expected_sha256")
        if not arguments["create"] and "expected_sha256" not in arguments:
            raise ValueError("updates require expected_sha256")
    elif name == "workspace_diff":
        allowed = {"timeout_seconds"}
        if set(arguments) - allowed:
            raise ValueError("invalid workspace_diff arguments")
        if ("timeout_seconds" in arguments
                and type(arguments["timeout_seconds"]) is not int):
            raise ValueError("timeout_seconds must be an integer")
    elif name in {"search_web", "search_github", "search_docs"}:
        if set(arguments) != {"query"} or not isinstance(arguments.get("query"), str):
            raise ValueError("search tools require a text query")
        limit = 512 if name == "search_web" else 256
        if not arguments["query"].strip() or len(arguments["query"]) > limit:
            raise ValueError("search query is empty or exceeds its length limit")
    elif name in {"run_python_tests", "run_godot_core_tests", "validate_workspace_changes"}:
        allowed = {"timeout_seconds"}
        if set(arguments) - allowed:
            raise ValueError("invalid test-runner arguments")
        if ("timeout_seconds" in arguments
                and type(arguments["timeout_seconds"]) is not int):
            raise ValueError("timeout_seconds must be an integer")

    return context.call_tool(capability, **arguments)

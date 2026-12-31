# NICK Stage 3 — Bounded execution and QA

## Scope

This stage adds a fixed-command validation runner for an existing local workspace. It does not add arbitrary shell execution, model-directed command execution, automatic patch application, or automatic GitHub writes.

## Checks

1. Python bytecode compilation for `nick` and `tests`.
2. Standard-library unittest discovery.
3. TOML parsing of `pyproject.toml`.
4. Optional Godot headless editor import when both `project.godot` and a Godot executable are present.

Each check uses an argument vector with `shell=False`, a bounded timeout, a minimal environment that excludes API credentials, and capped output. Results are persisted in SQLite. Godot is explicitly marked SKIPPED when prerequisites are absent.

## Security boundary

This runner is not an OS/container sandbox. Python tests execute code from the selected workspace. The operator must use a trusted workspace or an external OS-level sandbox for untrusted content. No arbitrary command strings are accepted.

## Usage

```sh
nick verify --workspace /path/to/workspace
nick memory
```

Use `--no-godot` to omit the optional Godot check and `--timeout` to set a per-check timeout from 1 to 600 seconds.

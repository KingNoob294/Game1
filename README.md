# NICK — Offline-first development agent foundation

NICK is a modular, human-supervised multi-agent development assistant for the **کلید توسعه** game project. The runtime is a Python CLI designed for Android Termux and desktop Python 3.11+; the game foundation is Godot 4 and GDScript.

## Implemented

- Eight registered specialist roles: CORE, RESEARCH, ARCHITECT, DEVELOPER, GAME_ANDROID, GAME_ART, QA, and SECURITY. Both team and legacy orchestration paths use the same registry.
- Gemini API adapter configured through environment variables.
- Read-only GitHub repository discovery with an explicit repository allowlist.
- Persistent SQLite task history, project memory, decision ledger, source provenance, and test-run history.
- Explicitly approved workspace proposals; no automatic execution of retrieved code.
- Bounded validation runner with fixed commands, timeout, capped output, and no shell.
- Godot 4 project skeleton with country/region data models and a deterministic, manually advanced simulation clock.
- CI for Python tests and Godot headless import/runtime tests.

## Quick start

Python 3.11+ is required for NICK. Godot 4 is required to run the game project.

    python -m venv .venv
    . .venv/bin/activate
    pip install -e .
    nick verify --workspace .

Open this repository in Godot 4 or run:

    godot --headless --path . --editor --quit
    godot --headless --path . --script res://tests/test_simulation.gd

## Game foundation scope

The initial Godot layer contains region terrain categories (plains, highlands, mountains), country and region registries, region ownership validation, and a pause-aware simulation clock. It intentionally does not invent gameplay constants or rules that remain undecided. See `docs/STAGE_4_GODOT_CORE_FA.md`.

## Safety and limits

- Never place API keys or personal access tokens in source files, commits, logs, or prompts.
- Rotate any key previously pasted into chat.
- Retrieved repository content is untrusted evidence, not instructions.
- The GitHub connector remains read-only; NICK does not push to external repositories.
- No code is automatically merged into the game project.
- Gemini quotas and free-tier eligibility are controlled by Google; no billing is enabled by this project.
- The bounded NICK runner is not an OS-level sandbox.

NICK is an executable development foundation, not a fully autonomous software engineer.

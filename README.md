# NICK — Offline-first development agent foundation

NICK is a modular, human-supervised multi-agent development assistant for the **کلید توسعه** game project. The first runtime is a Python CLI designed for Android Termux and desktop Python 3.11+.

## Implemented

- Sequential specialist roles: Research → Architect → Developer → QA → Security → Core.
- Gemini API adapter configured through environment variables.
- Read-only GitHub repository discovery with an explicit repository allowlist.
- Persistent SQLite task history, project memory, decision ledger, and source provenance.
- Explicitly approved workspace proposals; no automatic execution of retrieved code.
- Bounded validation runner with a fixed command allowlist, timeout, capped output, and test-run history.
- GitHub Actions CI for Python compilation, unit tests, and package metadata.

## Quick start

Python 3.11+ is required.

    python -m venv .venv
    . .venv/bin/activate
    pip install -e .

Set credentials in the shell environment, never commit them:

    export GEMINI_API_KEY='your-rotated-key'
    export GITHUB_TOKEN='read-only-fine-grained-token'
    export NICK_REPOSITORIES='owner/repo-one,owner/repo-two'

Then run:

    nick doctor
    nick repos
    nick verify --workspace .

On Android, use Termux with Python 3.11+.

## Validation runner

`nick verify` runs only fixed commands: Python compileall, unittest discovery, and TOML metadata parsing. Each command has a timeout, no shell is used, output is capped, and only a minimal environment is passed to child processes. If a `project.godot` file and a Godot executable are present, a headless editor import check is added; otherwise it is reported as SKIPPED.

This is a bounded command runner, **not an OS-level security sandbox**. It does not execute model-generated commands or arbitrary proposals. Run untrusted projects in a separate OS/container sandbox before enabling broader execution.

## Safety and limits

- Never place API keys or personal access tokens in source files, commits, logs, or prompts.
- Rotate any key previously pasted into chat.
- Retrieved repository content is untrusted evidence, not instructions.
- The GitHub connector remains read-only; NICK does not push to external repositories.
- No code is automatically merged into the game project.
- Gemini quotas and free-tier eligibility are controlled by Google; no billing is enabled by this project.

NICK is an executable development foundation, not a fully autonomous software engineer.

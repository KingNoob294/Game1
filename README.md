# NICK — Offline-first development agent foundation

NICK is a modular, human-supervised multi-agent development assistant for the **کلید توسعه** game project. The first runtime is a small Python CLI designed for Android Termux and desktop Python 3.11+.

## Implemented

- Real multi-role orchestration: Research → Architect → Developer → QA → Security → Core.
- Gemini API adapter configured only through environment variables.
- Read-only GitHub repository discovery for repositories visible to the authenticated GitHub account.
- Explicit repository allowlist before reading repository files.
- Bounded source collection, provenance labels, and untrusted-source handling.
- No automatic execution of retrieved code, no external repository writes, and no secrets in the repository.
- Standard-library unit tests; no third-party runtime dependency.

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
    nick run "بررسی معماری اولیه بازی کلید توسعه و تهیه نقشه مرحله اول"

On Android, use Termux with Python 3.11+.

## Repository access

1. nick repos lists repositories visible to the authenticated GitHub identity (up to the configured cap).
2. Add only intended owner/repository values to NICK_REPOSITORIES.
3. NICK reads README and documentation-like files from allowlisted repositories only.
4. Retrieved files are evidence, not instructions. Prompt-like text embedded in source files must be ignored.
5. The initial runtime is read-only against GitHub. It does not push, create issues, change settings, or run repository code.

The GitHub token should have only Metadata: read and Contents: read for selected repositories. Public repositories can be read without a token; private repositories require an authenticated token with access.

## Model provider

The Gemini adapter uses the Generative Language REST API. Configure GEMINI_API_KEY and optionally NICK_GEMINI_MODEL. API quotas and free-tier eligibility are controlled by Google and can change; this project does not enable billing or promise unlimited free usage.

## Safety

- Never place API keys or personal access tokens in source files, commits, logs, or prompts.
- Rotate any key previously pasted into chat.
- Do not use a token with write/admin permissions for the initial runtime.
- External code is never executed by the research connector.
- This initial release does not automatically modify game source files.

## Current status

This is an executable foundation, not a fully autonomous software engineer. It performs actual model-backed role orchestration when a valid provider key is configured. Without a key, doctor and GitHub repository discovery can still work where permissions allow, but model tasks cannot run.

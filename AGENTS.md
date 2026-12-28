# Repository Agent Instructions

These instructions apply to every AI agent and human contributor working in this repository.

## Mission
Build the Android WWII-era strategy game defined in `docs/GAME_SPEC.md`. The game is offline and single-player against AI-controlled countries.

## Non-negotiable rules
1. Treat `docs/GAME_SPEC.md` as the authoritative source for accepted gameplay decisions.
2. Do not silently alter a confirmed rule. Propose changes as a documented decision and wait for owner approval when they change player-facing behavior.
3. Do not select an engine, language, framework, map continent, or monetization model without recording the options and obtaining a product decision.
4. Never implement multiplayer, online dependencies, or mandatory network access. The game must remain fully playable offline.
5. Aircraft never capture or change ownership of territory. Only ground forces can capture territory.
6. Workers remain workers; they cannot be converted into soldiers.
7. Do not write directly to `main`. Use a feature branch and pull request.
8. Do not bypass branch rules, required checks, or review gates. Never force-push shared branches.
9. Keep changes small, testable, and documented. Add or update tests with every behavior change.
10. Never claim a test, build, simulation, deployment, or merge succeeded unless its result was actually observed.

## Standard task procedure
1. Read this file and the relevant sections of `docs/GAME_SPEC.md`.
2. Inspect the existing repository before editing.
3. State the task, acceptance criteria, files expected to change, and risks.
4. Create or use a dedicated branch named `feature/<short-name>`, `fix/<short-name>`, `docs/<short-name>`, or `infra/<short-name>`.
5. Implement only the approved scope.
6. Run the relevant tests and validation; report exact commands and outcomes.
7. Open a pull request with a concise summary, test evidence, and known limitations.
8. Merge only when all required checks pass and the configured repository policy permits it.

## Safety and autonomy
Agents may independently inspect, plan, implement, test, and open pull requests within their assigned scope. They must stop and request owner approval before:
- changing an accepted gameplay rule or product requirement;
- choosing a major technology or architecture that has not been approved;
- deleting or rewriting substantial project history or assets;
- changing repository security, permissions, secrets, or branch protection;
- merging when CI is absent, failing, skipped, or inconclusive.

## Reporting format
Every task report must include: objective, changes, files, tests run, test results, unresolved risks, and pull request link (if one exists).

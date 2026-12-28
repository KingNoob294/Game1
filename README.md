# WWII Strategy Game

This repository contains the new, from-zero development of an Android strategy game set in the World War II era.

## Product direction
- Offline, single-player gameplay against AI-controlled countries.
- The first release uses one continent-sized map; Europe versus Asia remains an open product decision.
- The game is designed for Android. The engine and technical stack are intentionally not selected yet.

## Development principles
- Preserve the authoritative gameplay constraints in [the game specification](docs/GAME_SPEC.md).
- All implementation work happens on short-lived feature branches and is proposed through pull requests.
- Changes to `main` require a pull request and successful CI checks.
- Agents must not invent or silently change game rules. Unresolved decisions must be recorded as open questions.

## Agent system
See [AGENTS.md](AGENTS.md) and [the agent operating model](docs/AGENT_SYSTEM.md).

## Current stage
Repository foundation and agent workflow setup. No game implementation or engine has been added yet.

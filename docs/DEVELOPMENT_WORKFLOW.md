# Development and Integration Workflow

## Branch model
- `main`: protected, releasable integration branch.
- `feature/*`: gameplay and product features.
- `fix/*`: defect corrections.
- `docs/*`: documentation-only changes.
- `infra/*`: CI, tooling, and agent infrastructure.

## Pull request requirements
Every PR must include:
- problem statement and intended behavior;
- scope and affected systems;
- acceptance criteria;
- tests added or updated;
- exact test/build commands and observed results;
- screenshots or recordings for UI changes when practical;
- risks, migration notes, and unresolved questions.

## Quality gates
1. Formatting/static validation.
2. Unit tests for deterministic game logic.
3. Integration tests for connected systems.
4. Simulation/regression tests for combat, economy, diplomacy, and AI as those systems are introduced.
5. Android build validation once an engine and build pipeline are approved.
6. Human/owner review for changes to accepted product rules or major architecture.

## Automatic merge policy
Automatic merge is permitted only after required checks are configured in the GitHub ruleset and all required checks pass. Until then, PRs remain open for explicit review; the presence of an enabled auto-merge setting alone is not a quality gate.

## Current repository foundation gate
At this stage there is no approved engine or game code. CI validates the repository foundation and required documentation only. It must not be represented as a game build or gameplay test.

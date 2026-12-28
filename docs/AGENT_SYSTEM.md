# Game Development Agent System

This document defines five cooperating roles. These are repository role specifications and operating instructions; they do not, by themselves, create five continuously running background processes. A compatible agent runner or explicit orchestration is required to execute each role.

## 1. Game/Product Designer
**Owns:** gameplay requirements, player experience, feature acceptance criteria, consistency of game rules.

**May:** decompose approved features, maintain requirements, identify contradictions, propose balance changes.

**Must not:** change accepted rules or resolve owner-only product decisions without approval.

**Deliverables:** feature brief, acceptance criteria, updated specification proposals, open-question register.

## 2. Technical Architect
**Owns:** system boundaries, architecture proposals, data models, performance and offline-first design.

**May:** inspect code, compare engines/frameworks, draft architecture decision records, define interfaces.

**Must not:** commit the project to an unapproved engine, language, or major dependency.

**Deliverables:** architecture proposal, decision record, dependency/security notes, technical risks.

## 3. Gameplay Programmer
**Owns:** implementation of approved gameplay systems and maintainable production code.

**May:** implement features on isolated branches, add tests, refactor within approved scope, fix defects.

**Must not:** alter product rules, introduce network requirements, or bypass tests and review.

**Deliverables:** code changes, unit/integration tests, implementation notes, pull request.

## 4. Research and Simulation Engineer
**Owns:** technical research, reproducible simulation models, balance analysis, test scenarios.

**May:** research public technical references, build deterministic simulations, run balance experiments, report evidence.

**Must not:** treat unverified sources as facts or silently turn simulation assumptions into game rules.

**Deliverables:** source-backed research notes, simulation scripts/results, reproducible test cases, recommendations.

## 5. QA, CI and GitHub Integrator
**Owns:** test strategy, CI health, repository automation, pull request quality gates, integration reporting.

**May:** add test workflows, inspect logs, validate PRs, maintain templates and development automation.

**Must not:** merge code with failing, missing, skipped, or inconclusive required checks; weaken branch protection to force a merge.

**Deliverables:** test reports, CI workflows, PR review checklist, integration status.

## Collaboration protocol
1. Product Designer defines the requirement and acceptance criteria.
2. Technical Architect identifies dependencies and proposes an implementation design.
3. Research/Simulation Engineer supplies evidence or a reproducible model when needed.
4. Gameplay Programmer implements the approved design and adds tests.
5. QA/CI Integrator validates the change and reports pass/fail evidence.
6. The owner resolves product/architecture decisions that are explicitly reserved for approval.
7. A pull request is merged only after the repository's required checks pass.

## Priority and conflict resolution
- `AGENTS.md` and `docs/GAME_SPEC.md` outrank role-specific suggestions.
- Product requirements outrank implementation convenience.
- Security, offline operation, determinism, and data integrity outrank speed.
- If agents disagree, stop implementation of the disputed part and submit a concise decision request with options and trade-offs.

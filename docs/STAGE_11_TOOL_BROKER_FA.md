# Stage 11 — Capability-enforced NICK Tool Broker

## Implemented
- A host-owned tool registry maps exact capability identifiers to trusted handlers.
- Dispatch checks the calling agent profile before invoking a handler.
- Missing handlers fail closed; model output cannot register handlers.
- Dispatch outcomes are auditable as completed, denied, unavailable, or failed.
- Agent execution contexts can call the broker when one is explicitly injected.
- TeamEngine accepts an optional broker; existing model-only execution remains compatible.

## Security boundary
This is an in-process capability broker, not an operating-system sandbox. A registered
handler executes with the host process privileges. Only trusted host code may register
handlers. Do not register arbitrary shell, unrestricted filesystem, or untrusted-code
execution handlers. Audit events intentionally omit argument values to avoid recording
credentials or sensitive payloads.

## Not yet implemented
- Concrete production adapters for filesystem, test runner, GitHub writes, Android builds,
  and live research are not registered by this stage.
- No model-generated tool-call parser or autonomous tool loop is enabled.
- No OS isolation, independent workers, or resource sandbox is claimed.
- Live provider/API calls are not performed by CI and may consume quota or incur cost.

## Validation
Unit tests verify authorization, fail-closed behavior, audit outcomes, handler failures,
and duplicate registration. Full acceptance requires Python tests, package metadata,
Godot import/core tests, and CodeQL on the exact PR head.

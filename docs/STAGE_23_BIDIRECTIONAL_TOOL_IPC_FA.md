# Stage 23: parent-authorized bidirectional tool IPC

## Objective

Add a bounded request/response channel so a trusted worker running in a spawned
child process can request host tools without receiving the broker, agent profile,
provider credentials, GitHub token, or any other host secret.

## Security model

- The caller supplies the agent ID to the host runner. The runner resolves that
  ID through the fixed agent registry in the parent process.
- The child receives only a host-configured importable worker callable, a JSON
  payload, and a narrow `ProcessToolClient` IPC connection.
- A tool request contains only a sequential request ID, capability name, and
  JSON object arguments. The child cannot submit or override its agent ID.
- The parent invokes the existing scoped/persistent broker using the profile
  resolved before process creation. Existing role capabilities, path scopes,
  and audit behavior remain authoritative.
- Tool results and errors cross the channel as bounded JSON. Handler exception
  details, tracebacks, credentials, and raw argument values are not copied into
  error responses.
- Host-side limits cover message bytes, wall-clock time, and number of tool
  calls. Unknown or malformed protocol messages fail closed.

## Implementation

- `nick/process_tool_bridge.py`: child-side client and parent-side dispatcher.
- `tests/test_process_tool_bridge.py`: parent-only broker, registered identity,
  denied capability, tool-call cap, invalid identity, payload bound, and
  exception disclosure tests.

## Explicit limitations

This is an IPC authorization bridge, not a complete OS sandbox. The child still
runs with the current OS user's privileges and can access resources available
to that identity. No filesystem/network isolation, CPU/memory quotas, reduced
OS identity, seccomp, namespaces, AppArmor/SELinux, or Windows Job Object are
implemented here.

The bridge is a tested primitive and is not yet wired into `TeamEngine`.
Provider execution and API credentials remain outside the child process. The
next integration step must preserve that property while moving agent execution
behind the bridge; it must not pass a provider object, API key, GitHub token,
or broker into a child.

## Validation

CI must pass Python compilation/unit tests, Godot import/core tests, package
metadata validation, and CodeQL before merge. No live paid API call is needed
for these tests.

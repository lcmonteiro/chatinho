# Proposal: restrict-agent-commands

## Why

An agent built without `commands=` gets a `run_<command>` tool for every command in the session,
including any registered later, so a command that is dangerous in a model's hands reaches every
agent unless each one is configured against it, and nothing says so. Option A of the refinement
closes that default: an agent runs only the commands it is given by name.

## What Changes

- **BREAKING**: `AgentPeer(commands=None)` — and so `BasicAgentConnector` and `DeepAgentConnector`
  built without `commands=` — offers its model no `run_` tool at all. It used to offer one per
  command in the session.
- `commands=["help", ...]` still offers exactly the commands named that are registered when the
  question is asked, as today.
- No wildcard and no sentinel: giving an agent every command means naming every command.
- `examples/agent.py`'s lead keeps `run_help` by passing `commands=["help"]`.
- The terminal and MCP clients run commands exactly as before: `HookInvoke`, `HookExecute` and the
  session are untouched.
- The docs that describe the old default (`README.md`, `docs/SPEC.md`, `CLAUDE.md`, the
  docstrings of `AgentPeer` and both agent connectors) say the new one.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agents`: ADDED REQ-AGENT-016 — `AgentPeer` offers only the commands it is given by name.
- `connectors`: MODIFIED REQ-CONN-016 (the chat as the agent's tools) — `run_<command>` tools only
  for the commands listed in `commands=`; its scenarios AC-CONN-016.2, .3 and .5 change. Breaking.

## Related requirements

- REQ-CONN-016 modified
- REQ-CORE-029 left: it is about `build_chat_session(commands=…)`, the commands a session is given,
  not which of them an agent may run.

## Impact

- Code: `src/chatinho/support/kits/agent/peer.py` (`_shape()` and the `allowed_commands` default);
  docstrings in `peer.py`, `connectors/agents/basic.py` and `connectors/agents/deep.py`.
- Examples: `examples/agent.py` passes `commands=["help"]`. `examples/workspaces.py` and
  `examples/deep_agent.py` pass none, so their agents lose `run_help` and `run_ws`; they keep their
  `ws_` tools, and `/ws merge` was already the person's alone.
- Tests: `tests/connectors/test_basic_agent_connector.py` (AC-CONN-016.2/.3/.5) and
  `tests/test_examples.py` (the lead's tools) change with the scenarios.
- Docs: `README.md`, `docs/SPEC.md` ("An agent is a peer whose tools are the chat"), `CLAUDE.md`
  (`/ws` section: "an agent has `run_ws` like any command").
- API: the signature is unchanged; the meaning of `commands=None` changes. No data, no dependency.

## Out of Scope

- A command declaring itself person-only, or the session refusing an invocation by who made it
  (options B and C of the refinement).
- Any change to `peers=`: `None` still means every peer that answers.
- Any change to `HookInvoke`, `HookExecute`, the terminal or `McpFrontend`.

## Assumptions

- The refinement's open question — whether a name in `commands=` that is no registered command is
  logged — is decided here: it is not. It stays silently filtered, as a name in `peers=` is, since a
  command may be registered after the agent is made and the list is re-read on every question.
- The refinement names "`examples/team.py`'s lead"; the lead is in `examples/agent.py`
  (`tests/test_examples.py:156`), and `team.py` has no agent. The outcome is applied to
  `examples/agent.py`.
- No consumer outside this repository depends on the open default (from the refinement; not
  checked).

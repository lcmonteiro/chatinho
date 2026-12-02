# Refinement: restrict-agent-commands

## Problem

An agent connector that is given no `commands=` gets a `run_<command>` tool for every command
registered in the session, including any added later. A command that is dangerous in a model's
hands (a shell, a destructive operation) therefore reaches every agent unless each one is
configured against it, and nothing says so when it happens. The request started as "remove
`HookExecute`", which would remove commands altogether; it was reshaped into closing this default.

## Outcomes

- An agent built without `commands=` offers its model no `run_` tool at all.
- An agent given `commands=["help", ...]` offers exactly those commands, as today.
- There is no wildcard: giving an agent every command means naming every command.
- `examples/team.py`'s lead still has `run_help`, now by passing `commands=["help"]`.
- The terminal and MCP clients run commands exactly as before.

## Context

**Observed:**
- `support/kits/agent/peer.py`: `AgentPeer(commands=None)` stores `allowed_commands = None`, and
  `_shape()` keeps every name of `self.commands()` when it is `None`; `support/kits/agent/tools.py`
  `chat_tools` adds a `run_<name>` per kept command (`REQ-CONN-016`, `REQ-AGENT-001`).
- `BasicAgentConnector` and `DeepAgentConnector` (`connectors/agents/`) pass `commands=` through
  to `AgentPeer`.
- Only three classes declare `HookInvoke`: `ChatFrontend`, `McpFrontend` (both run as `LOCAL`) and
  `AgentPeer`. The session checks nothing about who invokes; `/ws` refuses `merge`/`drop` unless
  `by == LOCAL`, the only command that looks.
- `REQ-CONN-016` (connectors living spec) says the agent has "a `run_<command>` tool per command
  … limited to `peers=` and `commands=` when given".
- Relying on the default: `tests/connectors/test_basic_agent_connector.py:418-431`
  (`run_help`) and `tests/test_examples.py:156` (team lead's tools).
- No `ShellCommand` exists in the repository.

**Assumed:**
- No consumer outside this repository depends on the open default (not checked; chatinho has no
  release tags and is installed by commit).

## Constraints

- [hard] `HookExecute`, `HookInvoke` and how the terminal and `McpFrontend` run commands stay as
  they are.
- [hard] Breaking `REQ-CONN-016` is accepted and must be stated as breaking.
- [soft] No new hook, option or sentinel beyond what the default needs.

## Options

### Option A: deny by default (chosen)

`commands=None` means no command; a list names the ones allowed. No wildcard.

- **Pros:** a new command can never reach a model by accident; one-line change in meaning.
- **Cons:** breaking; every agent that wants commands lists them.
- **Effort:** S
- **Touches:** `agents`, `connectors`
- **Outcomes:** meets all.

### Option B: the command declares itself person-only

A command opts out of agents (e.g. an option on `@require(HookExecute)`); the session or
`AgentPeer` refuses it to non-`LOCAL` callers. The default stays open.

- **Pros:** the command's author decides once, for every agent; not breaking.
- **Cons:** a dangerous command that forgets to declare it is still exposed; fails the first outcome.
- **Effort:** M
- **Touches:** `framework`, `commands`, `agents`
- **Outcomes:** fails "no `run_` tool by default"; meets the rest.

### Option C: both

Deny by default, and person-only commands refused by the session even when listed.

- **Pros:** defence in depth.
- **Cons:** two mechanisms for one problem; touches the framework.
- **Effort:** M
- **Touches:** `framework`, `commands`, `agents`, `connectors`
- **Outcomes:** meets all, at more cost than A.

## Recommendation

Option A, agreed with the user: it closes the gap with the least machinery, and the explicit list
is the only way to opt in (no `ALL` sentinel, so the protection cannot be undone in one word).

## Open Questions

- Should a name in `commands=` that is not a registered command be logged? Today it is filtered
  silently. (who can answer: decided in specify)

## Candidate Capabilities

- `agents`: modified - `AgentPeer`'s `commands=` default changes from "all" to "none".
- `connectors`: modified - `REQ-CONN-016` (the chat as the agent's tools) changes; breaking.

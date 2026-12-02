# Design: restrict-agent-commands

## Context

Motivation is in `proposal.md`. Today `AgentPeer.__init__` stores
`allowed_commands = None if commands is None else frozenset(commands)`, and `AgentPeer._shape()`
keeps every name of `self.commands()` when `allowed_commands` is `None`. `chat_tools`
(`support/kits/agent/tools.py`) turns each kept name into a `run_<name>` tool, and the shape is
compared on every question, so a command registered later reaches the agent on its next question.
`BasicAgentConnector` and `DeepAgentConnector` pass `commands=` through unchanged. Constraints from
the refinement: `HookInvoke`, `HookExecute`, the terminal and `McpFrontend` stay as they are, and
no new hook, option or sentinel is added.

## Goals / Non-Goals

**Goals:**
- `commands=None` means no command; a list means exactly the listed commands that are registered
  (REQ-AGENT-016, REQ-CONN-016).
- The change lives in `AgentPeer` alone, so both connectors and any future factory get it.

**Non-Goals:**
- A wildcard or an `ALL` sentinel.
- Any change to `peers=`, whose `None` still means every peer that answers.
- Refusing an invocation in the session or in a command by who made it.

## Decisions

### `None` becomes the empty set in the constructor

`AgentPeer.__init__` stores `allowed_commands = frozenset() if commands is None else
frozenset(commands)`, typed `FrozenSet[str]` (no longer `Optional`), and `_shape()` keeps a name
only when it is in that set. Alternatives: keeping `None` and testing for it in `_shape()` — two
spellings of "nothing" for one meaning, and the `None`-means-all branch is exactly what leaks;
changing the parameter default to `()` — changes the signature the proposal says stays. Serves
REQ-AGENT-016, REQ-CONN-016.

### An unknown name stays silent

`_shape()` already intersects the allowed names with `self.commands()`, read on every question, so
a name that is no command gives no tool and no error, and becomes a tool once that command is
registered. No log line is added (proposal, Assumptions). Serves AC-AGENT-016.4.

### The examples opt in by name

`examples/agent.py` passes `commands=["help"]` to its lead so it keeps `run_help`.
`examples/workspaces.py` and `examples/deep_agent.py` pass nothing: their agents keep their `ws_`
tools and lose `run_help`/`run_ws`, which the proposal accepts. Serves REQ-CONN-016.

### Close rewords the commands capability's living design

`commands` is not a capability this change specifies, so close folds no delta into it, yet its
living design (`src/chatinho/commands/docs/design.md`, Decision "Only the user merges or drops")
still says the old default: "an agent has `run_ws` like any command, and can look but not merge".
At close, `/specworks-close` rewords that sentence to "an agent given `/ws` by name
(`commands=["ws"]`) has `run_ws`, and can look but not merge", leaving the rest of the Decision and
REQ-CMD-003 as they are. CLAUDE.md's copy of the sentence was already updated in task 3.1.
Alternative: leave it — the living design would contradict REQ-AGENT-016 and REQ-CONN-016. Serves
REQ-AGENT-016, REQ-CONN-016 (review finding R1).

## Interfaces

None. `AgentPeer(..., commands: Optional[Iterable[str]] = None)`
(`src/chatinho/support/kits/agent/peer.py`) and the connectors' constructors
(`src/chatinho/connectors/agents/basic.py`, `src/chatinho/connectors/agents/deep.py`) keep their
signatures; only the meaning of `None` changes, and the docstrings say it ("None for none").

## Diagrams

No structural change.

## Risks / Trade-offs

- [risk] A consumer relying on the open default silently loses its `run_` tools -> marked
  BREAKING in the proposal and in the docs; the model simply no longer sees the tool, and the fix
  is one argument.
- [risk] A test or example elsewhere relies on the default (`tests/test_examples.py`'s lead,
  AC-CONN-016.2/.3/.5 tests) -> updated with the scenarios in the tasks.

## Migration / Rollback

An agent that should run commands passes `commands=[...]` with their names. Rollback is reverting
the constructor line.

## Open Questions

None.

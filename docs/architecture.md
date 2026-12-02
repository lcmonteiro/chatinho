# Architecture: chatinho

## Overview

chatinho is a chat library in which everyone is a peer: a session delivers
messages between peers that declare, with hooks, what they do and what they
need. The package is four layers, each importing only what is below it, and
`tests/test_architecture.py` fails when one reaches up. The core installs
nothing: every battery sits behind an extra and is imported on first use.
`docs/SPEC.md` is the reference for the hooks; `CLAUDE.md` holds the reasons
behind each decision.

## Capabilities and how they interact

1. The framework
   - **framework** (`src/chatinho`: `session.py`, `hooks.py`, `message.py`,
     `query.py`, `logs.py`): `ChatSession`, the nineteen hooks and `@require`, the
     messages, the traces, the `Query` over the conversation and the log file
     `run()` opens. Uses nothing else. Every
     other capability declares its hooks here and is granted `say`, `ask`,
     `context` and the rest by the session.
2. The parts (`support/parts`, standard library only, none imports another)
   - **keys**: key sources read late and `Endpoint`. Uses the framework's
     `Secret`. Used by connectors, frontends and agents.
   - **workspace-model**: what a workspace is: `Tree`, `@operation`,
     `WorkspaceView` and `Workspace`. Used by workspaces (which makes them) and
     agents (which turns the operations into tools).
   - `memory.py`, `mcp.py`, `hive.py` and `attachments.py` have no capability: they are what two
     specializations share, and carry the tags of whoever they serve.
3. The kits (`support/kits`, may need an extra)
   - **agents**: `AgentPeer`, the chat around an agent, with its factories,
     tools and `WorkspaceBackend`. Uses the framework, keys, workspace-model,
     `memory.py` and `attachments.py` (reading back the files a question or a peer's answer links
     through the backend's `locate`). Used by the agent connectors.
4. The specializations (never import one another)
   - **connectors**: the peers that answer: `OpenAIConnector`, `McpConnector`,
     and the agent connectors, each `AgentPeer` with a factory. Uses agents,
     keys, `memory.py` and `mcp.py`.
   - **frontends**: who speaks for the person: `ChatFrontend` (the only
     package that imports Textual) and `McpFrontend`. Uses keys, `mcp.py` and
     `attachments.py`.
   - **backends**: `DatabaseBackend`, a peer that listens, loads, forgets, and
     keeps and links attachments; `HiveBackend`, the same kept in a hive over
     HTTP, with traces and an optional local cache. Uses the framework, keys
     and `hive.py`.
   - **hive**: the server every chat is kept and seen in: chats and keys, the
     API `HiveBackend` speaks, a live stream per chat and the viewer page with
     each message's trace graph. Uses the framework and `hive.py`; behind
     `chatinho[hive]`.
   - **commands**: `/help`, `/test` and `/ws`. Uses the framework only; `/ws`
     is handed its provider.
   - **routers**: who answers a say that names nobody: `SimpleRouter`, the
     builders' default, and `LLMRouter`, which keeps its rules and asks an
     OpenAI-compatible model when two or more peers could answer. Uses the
     framework, and the keys and memory parts; `LLMRouter` sits behind
     `chatinho[openai]`.
   - **workspaces**: `GitWorktrees`, the provider: one git worktree per peer.
     Uses workspace-model.

`builder.py` and `__init__.py` are the assembly, with no capability of their
own: the public API and the two builders, the only files that see all four
layers.

![Architecture](diagrams/architecture-blocks.svg)

## Architectural decisions

- **Four layers, enforced by a test**: the framework imports only itself; a
  part imports the framework and the standard library, and no other part; a
  kit imports the framework and the parts; a specialization imports all three
  and never another specialization. (adopt)
- **What a workspace is sits apart from who provides one**: the agents use
  `support/parts/workspace` and must not need `workspaces/git.py`. (adopt)
- **Everything declares what it does**: a peer or a command is a plain class
  with `@require`, checked at class definition; the session tells roles apart
  by what was declared. The two base classes, `WorkspaceView` and `AgentPeer`,
  exist because a subclass reuses their behaviour. (adopt)
- **A command, a router and a workspace provider are not peers**: no id, in
  nobody's roster, granted only what they declare. (adopt)
- **An agent runs only the commands it is named**: the agents kit turns a
  command into a `run_<command>` tool only when the agent's `commands=` names
  it; with none, an agent runs no command, while the person and MCP clients
  run every command as before. (restrict-agent-commands)
- **Nothing blocks**: everything is a coroutine and each delivery is its own
  task; blocking work goes to a thread. (adopt)
- **The core installs nothing**: names that need a library resolve on first
  use and a missing extra is an `ImportError` that names it. (adopt)
- **A trace is not a message**: a step of processing a message goes from the
  peer through the session to the backend that records it, never to anyone's
  `listen`, `context()` or a model's memory. `AgentPeer` traces its runs, the
  hive draws them. (add-observer-server)
- **A chat and the hive share a wire, not code**: `HiveBackend` (a backend)
  and the hive (its own specialization) both import `support/parts/hive.py`,
  so neither imports the other, and a chat needs no extra to be kept in a
  hive. (add-observer-server)
- **A chat that runs writes a log when asked to, and nothing else configures
  logging**: with `CHATINHO_LOG_PATH` naming a directory, `ChatSession.run()`
  sends every `chatinho` record from DEBUG up to `chatinho.<date>.log` in it,
  through a thread; unset, logging is off. Importing chatinho or driving
  `start()`/`close()` opens nothing. The program's own
  handlers get what they got before, and no record carries what was said or a
  key. (add-logging)
- **Tests mirror the capabilities**: `tests/<capability>/`, with what crosses
  capabilities at the root of `tests/`. (adopt)

## Glossary

- **Peer**: a participant with an id and a visible name; `LOCAL` (zero) is the
  person.
- **Hook**: one declared demand (a method the peer writes) or grant (a
  callable the session hands it); never both.
- **Say / ask / invoke**: a message for everyone, a message one peer answers,
  a command run by name.
- **Frontend**: the peer that speaks for the person (peer zero).
- **Backend**: the peer that remembers the conversation and keeps attachments.
- **Connector**: any other peer the session numbers from one.
- **Command**: something that runs when invoked and answers as `TOOL`.
- **Router**: what fills in `to` for a say that names nobody.
- **Workspace**: a peer's own git worktree; its owner gets a `Workspace`,
  anyone else a `WorkspaceView`.
- **Provider**: what makes workspaces (`GitWorktrees`).
- **Part**: shared code on the standard library alone.
- **Kit**: what a specialization is built from, possibly behind an extra.
- **Trace**: one step of processing a message, following the trace before it;
  never a message, kept by the backend that declared `HookRecord`.
- **Hive**: the server every chat is kept and seen in; a chat there is a name
  and a key.

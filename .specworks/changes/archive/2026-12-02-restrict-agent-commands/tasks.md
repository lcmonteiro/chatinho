# Tasks: restrict-agent-commands

## 1. AgentPeer offers only the commands it is given

- [x] 1.1 [test] In `tests/agents/test_agent_peer.py`, write failing tests with a recording factory, tagged `@ac AC-AGENT-016.1` (no `commands`, session with `help` and `test`: no `run_` tool given to `build`), `@ac AC-AGENT-016.2` (no `commands`, `test` added after one answer: still no `run_` tool), `@ac AC-AGENT-016.3` (`commands=["help"]` with `help` and `test`: only `run_help`) and `@ac AC-AGENT-016.4` (`commands=["nope"]` with `help`: answers, no `run_` tool) (REQ-AGENT-016); verify `pytest tests/agents/test_agent_peer.py` fails on .1 and .2 for the open default and passes .3 and .4
- [x] 1.2 [code] In `src/chatinho/support/kits/agent/peer.py`, store `allowed_commands` as `frozenset()` when `commands` is None (typed `FrozenSet[str]`) and keep in `_shape()` only the registered names in it; update the `commands` docstring and the comment above it to "None for none", tagged `@req REQ-AGENT-016` (REQ-AGENT-016); verify `ruff check src` and `mypy src/chatinho` pass

## 2. The chat as the agent's tools, commands by name

- [x] 2.1 [test] In `tests/connectors/test_basic_agent_connector.py`, update the tests tagged `@ac AC-CONN-016.2` (connector created with `commands=["help"]` runs `/help`), `@ac AC-CONN-016.3` (no `peers=`/`commands=` with `coder` and `help`: chat tools are `["ask_coder"]` only) and `@ac AC-CONN-016.5` (`peers=["coder"]`, `commands=["help"]` with `coder`, `lab`, `help`, `test`: `ask_coder` and `run_help` only) (REQ-CONN-016); verify `pytest tests/connectors/test_basic_agent_connector.py` fails on .3 against the open default
- [x] 2.2 [test] In `tests/test_examples.py`, keep the lead's tools asserted as `["ask_coder", "run_help"]` (AC-CONN-016.5); verify it passes once `examples/agent.py` names `help`
- [x] 2.3 [code] In `examples/agent.py`, give the lead `commands=["help"]`; update the docstrings of `src/chatinho/connectors/agents/basic.py` and `src/chatinho/connectors/agents/deep.py` to say `run_<command>` only for the commands listed, tagged `@req REQ-CONN-016` (REQ-CONN-016); verify `ruff check src examples` and `mypy src/chatinho examples` pass

## 3. Docs say the new default

- [x] 3.1 [code] Update `README.md` (the agent's `run_<command>` tools), `docs/SPEC.md` ("An agent is a peer whose tools are the chat") and `CLAUDE.md` (the `/ws` section's "an agent has `run_ws` like any command") to say an agent runs only the commands named in `commands=`, none by default, and that this is breaking (REQ-AGENT-016, REQ-CONN-016); verify `grep -n "every command\|None for all" README.md docs/SPEC.md CLAUDE.md src/chatinho` finds no statement of the old default

## Workflow follow-up

- `examples/workspaces.py` and `examples/deep_agent.py` are left without `commands=`: their agents lose `run_help`/`run_ws` by design (proposal, Impact).

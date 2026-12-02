# Spec Delta: connectors

## MODIFIED Requirements

### Requirement: REQ-CONN-016 The chat as the agent's tools

On a question the agent SHALL have, besides its own tools, an `ask_<peer>` tool per other peer that answers and a `run_<command>` tool only per command listed in `commands=` (none when it is not given), with `ask_user` only when asked for, the peers limited to `peers=` when given, and reflecting who is in the chat when the question is asked. Names are made safe for a model API and kept apart; a tool of the caller's with the same name wins. An `ask_` tool returns the peer's `Reply`, which the model reads as its text, or as `error: ...` for an error reply; a peer that raises gives an `error` reply naming the peer and the kind of failure, and the run goes on. A peer asked through a tool MAY ask the connector back, bounded by the session's `max_depth`.

#### Scenario: AC-CONN-016.1 Asking another peer

- **WHEN** the agent calls `ask_coder` with a question
- **THEN** `coder` is asked it and its answer is the tool's result

#### Scenario: AC-CONN-016.2 Running a command

- **GIVEN** the connector is created with `commands=["help"]`
- **WHEN** the agent calls `run_help`
- **THEN** `/help` runs and what it answered is the tool's result

#### Scenario: AC-CONN-016.3 Never itself, never the user, no command by default

- **WHEN** the agent, created without `peers=` or `commands=`, is asked in a chat with the user, itself, one other peer and the command `help`
- **THEN** its only chat tool is that peer's `ask_` tool

#### Scenario: AC-CONN-016.4 ask_user when asked for

- **WHEN** the connector is created with `ask_user=True`
- **THEN** the agent has an `ask_user` tool that asks the user and returns the answer

#### Scenario: AC-CONN-016.5 Limited to the listed

- **WHEN** the connector is created with `peers=["coder"]` and `commands=["help"]`, in a chat with the peers `coder` and `lab` and the commands `help` and `test`
- **THEN** its chat tools are `ask_coder` and `run_help` only

#### Scenario: AC-CONN-016.6 A peer joins later

- **WHEN** a peer is added after the agent answered once, and the agent is asked again
- **THEN** the agent has that peer's `ask_` tool for the second question

#### Scenario: AC-CONN-016.7 Names made safe and kept apart

- **WHEN** the chat has peers `my coder` and `my_coder`
- **THEN** the tools are `ask_my_coder` and `ask_my_coder_2`

#### Scenario: AC-CONN-016.8 The caller's tool wins

- **WHEN** the caller gave a tool named `ask_coder` in a chat with a peer `coder`
- **THEN** the agent has the caller's tool only, and a warning says it hides the chat's

#### Scenario: AC-CONN-016.9 A peer's error reply

- **WHEN** the agent asks a peer that answers `Reply("quota exceeded", status="error")`
- **THEN** the model reads `error: quota exceeded`, and the agent still answers

#### Scenario: AC-CONN-016.10 An answer read as its text

- **WHEN** the agent asks a peer that answers
- **THEN** the model reads the answer's text alone

#### Scenario: AC-CONN-016.11 A failing peer

- **WHEN** the agent asks a peer whose `answer` raises
- **THEN** the tool returns an error naming the peer and the exception's type, and the agent still answers

#### Scenario: AC-CONN-016.12 Asked back

- **WHEN** the agent asks a peer, which asks the agent before answering
- **THEN** the agent answers the peer, the peer answers the agent, and the agent answers the user

#### Scenario: AC-CONN-016.13 A loop of agents

- **WHEN** two agents ask each other without end in a session with `max_depth=4`
- **THEN** the first question is answered with the limit's error, `too many nested asks (limit 4)`

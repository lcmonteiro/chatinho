# Spec Delta: agents

## ADDED Requirements

### Requirement: REQ-AGENT-016 Only the commands it is given

An `AgentPeer` SHALL offer its agent a `run_<command>` tool only for a command named in its `commands` argument that is registered in the session when the question is asked. Created without `commands`, it MUST offer no `run_` tool at all, whatever commands the session has or gains later. There is no value meaning "every command". A name in `commands` that is no registered command MUST give no tool and no error.

#### Scenario: AC-AGENT-016.1 None by default

- **GIVEN** an `AgentPeer` created without `commands`, in a session with the commands `help` and `test`
- **WHEN** it is asked a question
- **THEN** its factory's `build` is given no tool whose name starts with `run_`

#### Scenario: AC-AGENT-016.2 A command registered later

- **GIVEN** an `AgentPeer` created without `commands` that has answered once
- **WHEN** a command `test` is added to the session and the peer is asked again
- **THEN** its agent still has no `run_` tool

#### Scenario: AC-AGENT-016.3 Only the named

- **GIVEN** an `AgentPeer` created with `commands=["help"]`, in a session with the commands `help` and `test`
- **WHEN** it is asked a question
- **THEN** its only `run_` tool is `run_help`

#### Scenario: AC-AGENT-016.4 A name that is no command

- **GIVEN** an `AgentPeer` created with `commands=["nope"]`, in a session with the command `help`
- **WHEN** it is asked a question
- **THEN** it answers, and its agent has no `run_` tool

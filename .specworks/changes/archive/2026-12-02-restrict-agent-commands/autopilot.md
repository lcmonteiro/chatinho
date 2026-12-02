# Autopilot: restrict-agent-commands

Started in refine on 2026-12-02.

## D1 specify: Are these the right requirements and acceptance criteria?

- **Options**: yes / no
- **Chosen**: yes
- **Why**: a yes/no question that continues the flow; the requirements match refinement Option A (REQ-AGENT-016 added, REQ-CONN-016 modified, breaking), with the assumptions in the proposal: unknown names in `commands=` stay silent, the lead opting in is in `examples/agent.py`, and the workspace demos' agents lose `run_help`/`run_ws`
- **Hard**: yes - settles product intent (silent unknown names; the workspace demos losing their `run_` tools)
- **Undo**: `specworks phase specify --change restrict-agent-commands` and edit the delta specs

## D2 review: R1 design-gap - commands' living design still says "an agent has `run_ws` like any command"

- **Options**: 1. back to design only: note in design.md that close rewords it (recommended); 2. accepted: leave it
- **Chosen**: 1. back to design only
- **Why**: the option marked (recommended); one line of docs, no code or test change
- **Hard**: no

## D3 build: Start cycle 2: design → review? (R1 design-gap -> design)

- **Options**: yes / no
- **Chosen**: yes
- **Why**: a yes/no question that starts the next cycle
- **Hard**: yes - a second cycle
- **Undo**: none needed; it only adds a note to the change's design.md, revert that commit to drop it

## Stop: validate passed

# Review: restrict-agent-commands

Base: `origin/main`

## Findings

- [x] R1 **design-gap** The living design of the commands capability still says the old default: "an agent has `run_ws` like any command, and can look but not merge" (src/chatinho/commands/docs/design.md:22-23, Decision 'Only the user merges or drops'). CLAUDE.md's copy of the same sentence was updated (CLAUDE.md:425-427), but commands is not a capability this change touches, so close will not fold anything into its design and the stale sentence stays; it contradicts REQ-AGENT-016 / REQ-CONN-016 (an agent gets run_ws only when given commands=["ws"]).
  - **Proposal**: back to design only: add a Decision (or a line under 'The examples opt in by name') to the change's design.md saying that the commands capability's living design Decision 'Only the user merges or drops' is reworded at close to 'an agent given /ws by name (commands=["ws"]) has run_ws, and can look but not merge', so /specworks-close updates src/chatinho/commands/docs/design.md; no code or test change
  - **Decision**: back to design only: note in the change's design.md that close rewords the commands design decision to "an agent given /ws by name (`commands=["ws"]`) has `run_ws`"
  - done in design: design.md Decision 'Close rewords the commands capability's living design': close rewords src/chatinho/commands/docs/design.md to 'an agent given /ws by name (commands=["ws"]) has run_ws, and can look but not merge'
  - confirmed in review: design.md now has the Decision 'Close rewords the commands capability's living design', which tells /specworks-close to reword src/chatinho/commands/docs/design.md:22-23 to 'an agent given /ws by name (commands=["ws"]) has run_ws, and can look but not merge'; the stale sentence is still there for close to fix, and no code or test changed since cycle 1 (git diff 45c3f3b..HEAD on src, tests, examples is empty)

## Changed files without tags

None: `specworks review` lists no untraced source or test. The other changed files are docs and an
example, which carry no tags: `README.md`, `docs/SPEC.md`, `CLAUDE.md` (task 3.1, the new default
stated as breaking) and `examples/agent.py` (task 2.3, the lead names `help`; asserted by
`tests/test_examples.py:156`, unchanged).

## Summary

The suite passes (1057 passed, 1 skipped). REQ-AGENT-016 and REQ-CONN-016 are implemented as
specified in `AgentPeer` alone (`allowed_commands` is `frozenset()` for `None`, `_shape()` keeps only
the named, registered commands), and each of AC-AGENT-016.1-.4 and AC-CONN-016.2/.3/.5 has a test
that fails on the open default. The interfaces are unchanged as design.md says. R1, a stale sentence in the commands capability's living design, sent back to design only.

Cycle 2: design added the Decision 'Close rewords the commands capability's living design', so
R1 is closed; close rewords `src/chatinho/commands/docs/design.md`. No code, test or example
changed since cycle 1, the suite still passes (1057 passed, 1 skipped), and no new finding.

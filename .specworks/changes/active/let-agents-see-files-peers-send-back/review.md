# Review: let-agents-see-files-peers-send-back

Base: `origin/main` (the change's own commits: `a019563..HEAD`)

## Findings

- [ ] R1 **code-gap** read_attachment reads a file another run's answer linked, violating REQ-AGENT-015 / AC-AGENT-015.6: its memory candidates are earlier(peer.context, peer.memory, question) unfiltered, and Query(peer=SELF) selects the answers to the agent's own tool asks (they reply to its asks), so run A finds b.txt through the answer coder gave run B; tests/agents/test_agent_attachments.py::test_a_run_reads_only_its_own_answers_files fails (src/chatinho/support/kits/agent/attachments.py:178; the filter it lacks is in peer.py:378)
  - **Proposal**: back to implement: code half - read_attachment searches memory without the agent's own tool asks and their answers, the same rule _history applies (REQ-CONN-017), by moving that filter into one helper both use (e.g. AgentPeer._remembered(msg) or a function in attachments.py), so only the run's ANSWERS_KEY list gives an answer's files; test half - add a test (tagged @ac AC-AGENT-015.6) that a later run calling read_attachment with the name an earlier run's answer linked is told there is no such file, since the proposal puts answer files across runs out of scope
  - **Decision**: back to implement: code half gives read_attachment the filter _history uses, so it never searches the agent's own tool asks or their answers (a run reads an answer's files only from its own ANSWERS_KEY list); test half adds an AC-AGENT-015.6 test that a later run cannot read a file an earlier run's answer linked
  - done in code: read_attachment searches memory through remembered() in attachments.py, which leaves out the agent's own tool asks and their answers; _history now uses the same helper
  - done in test: added test_a_later_run_cannot_read_an_earlier_runs_answer_file (@ac AC-AGENT-015.6): a later run's read_attachment of a file an earlier run's answer linked is told there is no such file; fails until the code half filters memory

## Changed files without tags

None: `specworks review` lists no untraced source or test file. The other changed files
(`CLAUDE.md`, `docs/SPEC.md`, `docs/architecture.md`, the living specs under
`src/chatinho/support/kits/agent/docs/`) are documentation, and the source files outside
this change's own commits (`frontends/mcp.py`, `graph.py`, `support/parts/attachments.py`)
come from `let-agents-see-attachments`, which is in the history but not yet on `origin/main`.

## Summary

The suite has one failure, `test_a_run_reads_only_its_own_answers_files` (AC-AGENT-015.6):
`read_attachment` searches the agent's raw memory, which still holds the answers to its own
tool asks, so a run reads a file another run's answer linked. Proposed back to implement: the
code half leaves the agent's own tool asks and their answers out of the memory `read_attachment`
searches, as `_history` does (REQ-CONN-017), and the test half adds a test that a later run
cannot read an earlier run's answer file either. Nothing else drifts: `Reply.id`, `ask`, the
`ask_` tool's result, the cut note and the run's `configurable` match the specs and design.md.

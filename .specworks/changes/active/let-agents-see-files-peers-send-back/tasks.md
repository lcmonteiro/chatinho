# Tasks: let-agents-see-files-peers-send-back

## 1. ask returns the answer's id

- [x] 1.1 Add `Reply.id` to `src/chatinho/message.py` as a stub field (REQ-CORE-010); verify `mypy src/chatinho examples`
- [ ] 1.2 [test] In `tests/framework/test_answer_details.py`, tests tagged `@ac AC-CORE-007.7`, `@ac AC-CORE-007.8`, `@ac AC-CORE-010.6`, `@ac AC-CORE-010.7` (REQ-CORE-007, REQ-CORE-010); verify they fail on the missing id
- [ ] 1.3 [code] `ask` returns the answering message's id in `src/chatinho/session.py`, tagged `@req REQ-CORE-007`, `@req REQ-CORE-010`; update `docs/SPEC.md` on what `ask` returns; verify `ruff check src tests examples` and `mypy src/chatinho examples`

## 2. An agent sees the files a peer's answer links

- [x] 2.1 Add `ANSWERS_KEY`, `CAN_READ_KEY`, `inlined(..., can_read)` and `answer_files` as stubs in `src/chatinho/support/kits/agent/attachments.py` (REQ-AGENT-015); verify `mypy src/chatinho examples`
- [ ] 2.2 [test] In `tests/agents/test_agent_attachments.py`, tests tagged `@ac AC-AGENT-015.1` to `@ac AC-AGENT-015.7` and `@ac AC-AGENT-014.8` (REQ-AGENT-015, REQ-AGENT-014); verify they fail for the missing behaviour
- [ ] 2.3 [code] `answer_files`, the `ask_` tool's result, the run's answers and `can_read` in `configurable`, `read_attachment` reading the run's answers, tagged `@req REQ-AGENT-015`, `@req REQ-AGENT-014`; update `CLAUDE.md`; verify `ruff check src tests examples` and `mypy src/chatinho examples`

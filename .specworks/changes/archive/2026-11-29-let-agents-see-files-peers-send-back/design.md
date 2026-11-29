# Design: let-agents-see-files-peers-send-back

## Context

See proposal.md. `ChatSession._ask_for` already holds the answering `ChatMessage`
when it returns, and drops its id. The agent's reading and inlining of files
(REQ-AGENT-014) lives in `support/kits/agent/attachments.py` and is keyed on a
`ChatMessage` (its `id` to `locate` under, its `text` to find the links in). The run's
`configurable` already carries the question to `read_attachment`.

## Goals / Non-Goals

**Goals:**
- `ask` hands back the id the answer's files are kept under (REQ-CORE-007, REQ-CORE-010).
- The agent shows an answer's files in the `ask_` tool result and lets
  `read_attachment` read them, per run (REQ-AGENT-015, REQ-AGENT-014).

**Non-Goals:**
- Images to the model; files of `run_<command>` answers; memory across runs.

## Decisions

### `Reply.id`, set by `ask` only

`Reply` gains a last field `id: Optional[MessageID] = None`. `ask` returns
`Reply(answered.text, status=answered.status, id=answered.id)`. `_answered` already
posts a new `ChatMessage` with a fresh id and reads only `text`, `attachments` and
`status`, so a peer's own `id` is ignored with no code. Alternatives: a second return
value (breaks every caller), or a subclass `Answer(Reply)` (a base class the library
avoids, and `isinstance` it forbids). Serves: REQ-CORE-007, REQ-CORE-010.

### The `ask_` tool reads the answer's files after the ask

`_asking` builds a `ChatMessage(id=reply.id, text=reply.text, frm=at)` and reuses
`read_attached` on it. With nothing found it returns the `Reply` as before, so the
model reads exactly what it did (REQ-CONN-016 untouched). With files it returns
`str(reply) + "\n\n" + inlined(files, ...)`, decoded in a thread, sets the peer's
`_has_files` so the next run has `read_attachment`, and appends the message to the
run's list of answers. Serves: REQ-AGENT-015, REQ-AGENT-014.

### A run's answers travel in `configurable`, like the question

`_run` puts a fresh list under `ANSWERS_KEY` and whether the run has
`read_attachment` under `CAN_READ_KEY` in `configurable`. The list is per run, so
two runs at once never share it; LangChain hands the same `configurable` dict to
every tool of the run. `read_attachment` looks in the question, then the run's
answers newest first, then memory. Alternatives: a dict on the peer keyed by
question id (state on a peer called concurrently, and needs cleaning up). Serves:
REQ-AGENT-015 (AC-AGENT-015.6).

### The cut note depends on the tool

`inlined(files, can_read=True)`: with `can_read` False the note is
`[cut after line N of M]` alone. `can_read` is the peer's `_has_files` read just
before the graph is fetched, which is what the shape it is built on holds. Serves:
AC-AGENT-015.4, AC-AGENT-015.5.

## Interfaces

Chosen in the build on the recommended option (`id` left out of `==` with `compare=False`), while the user was away; the user reviews it on the pull request.

- `src/chatinho/message.py`: `Reply.id : Optional[MessageID] = field(default=None, compare=False)`, the
  last field, in the `repr`; documented as set by `ask` alone and ignored when a peer returns it
  (REQ-CORE-010). Extended, not breaking: positional `Reply(text, attachments, status)` still works.
  Left out of `==` so `await ask(...) == Reply("which city?", status=ASKED)` (AC-CORE-007.6,
  `tests/test_mcp_results.py`) keeps holding; a test of the id reads `reply.id`.
- `src/chatinho/session.py`: the `ask` grant (`_ask_for`) returns
  `Reply(answered.text, status=answered.status, id=answered.id)`; signature unchanged (REQ-CORE-007)
- `src/chatinho/support/kits/agent/attachments.py` (REQ-AGENT-015, REQ-AGENT-014):
  - `ANSWERS_KEY : str = "chatinho_answers"`: where a run's `configurable` carries a
    `List[ChatMessage]`, the answers with files the run got (new)
  - `CAN_READ_KEY : str = "chatinho_can_read"`: where it carries whether the run has
    `read_attachment`, a `bool` (new)
  - `inlined(files: List[Attached], can_read: bool = True) -> str`: extended; `can_read=False`
    leaves `read_attachment` out of the cut note; existing callers unchanged
  - `async answer_files(peer: Any, reply: Reply, at: int, config: RunnableConfig) -> str`: the text
    the `ask_` tool adds after the answer, `""` when the answer links nothing the backend has; reads
    under `reply.id` (nothing when it is None), records the answer in the run's `ANSWERS_KEY` list
    and sets the peer's `_has_files` (new)
  - `read_attachment_tool(peer)`: signature unchanged; its tool also reads the run's answers
- `src/chatinho/support/kits/agent/tools.py`: `_asking(peer, at, name)` unchanged, its tool
  coroutine becomes `async ask(question: str, *, config: RunnableConfig) -> Union[Reply, str]`:
  the `Reply` when there is no file, else `str(reply)` and the files (REQ-AGENT-015)
- `src/chatinho/support/kits/agent/peer.py`: no public change; `_run` puts `ANSWERS_KEY` (a fresh
  list) and `CAN_READ_KEY` in `configurable` (code half)

No error types are added; a failing `ask` inside the tool still reads `<name> failed: <type>`.

## Diagrams

No structural change.

## Risks / Trade-offs

- [A large answer's file lengthens the tool result] -> cut at 20,000 characters, as the question's.
- [The first run that sees an answer's file cannot read on] -> the note says where it was cut; the next run has `read_attachment`.
- [`Reply` grows a field meaningful only on the way back] -> documented, None elsewhere, ignored when a peer sets it.

## Migration / Rollback

None: `id` defaults to None and a caller that never reads it is unaffected.

## Open Questions

None.

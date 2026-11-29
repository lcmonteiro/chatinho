# Proposal: let-agents-see-files-peers-send-back

## Why

An agent that asks a peer through `ask_<peer>` reads the answer's text and none of
the files the answer attached: `ask` returns a `Reply` with no message id, so there
is nothing to `locate` the files under. This is the gap
`let-agents-see-attachments` (REQ-AGENT-014) left out of scope; the refinement chose
Option A, `ask` returning the answer's id.

## What Changes

- `Reply` gains an optional `id`: the message it was posted as. `ask` sets it from
  the answering message, the `error` reply the session posts for a failing peer
  included; a `Reply` a peer returns from `answer` or `execute` leaves it unset, and
  the session ignores it if set, since the posted message gets an id of its own.
- A caller of `ask` finds what the answer attached with `locate(reply.id, name)`.
- An agent's `ask_<peer>` (and `ask_user`) tool reads back every file the answer's
  text links under that id and returns them after the answer's text, the way the
  question's files are shown: a UTF-8 text file in an `<attachment>` element, whole
  or cut at 20,000 characters with a note; any other file named with its type and
  size, its bytes not sent.
- `read_attachment` also reads the files of the answers the current run got. A
  run's answers are its own: two questions answered at once never see each other's.
- An answer that came with a readable file gives the agent `read_attachment` from
  its next question on, as a question with a file does. In the run where it first
  arrives, the agent has no `read_attachment` yet, so a cut file's note says where
  it was cut without naming the tool.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `framework`: REQ-CORE-007 (`ask` returns the answer's id) and REQ-CORE-010 (`Reply`
  carries an optional `id`).
- `agents`: REQ-AGENT-014 (an answer's file also gives the agent `read_attachment`),
  and adds REQ-AGENT-015, an agent sees the files a peer's answer links.

## Related requirements

- REQ-CORE-007 modified: the returned `Reply` carries the answer's id.
- REQ-CORE-010 modified: `Reply` has an optional `id`.
- REQ-CORE-011 left: an answer is still posted as a new message with its own id; the `Reply`'s `id` is ignored there, as REQ-CORE-010 now says.
- REQ-CORE-023 left: attachments still go to the keeper under the answering message's id; nothing new carries them.
- REQ-CORE-024 left: `locate` is unchanged; it is now given the id `ask` returns.
- REQ-AGENT-014 modified: `read_attachment` appears from the first question *or answer* with a readable file.
- REQ-CONN-016 left: an `ask_` tool still returns the answer read as its text, and an answer with no file reads exactly as before; the files follow the text only when the answer links one the backend has.
- REQ-CONN-017 left: memory still leaves the agent's own tool asks and their answers out.
- REQ-CONN-013, REQ-CONN-014 left: the files an agent makes are a different direction.
- REQ-BACK-007, REQ-BACK-010 left: the backends keep and link as before.

## Impact

- Code: `src/chatinho/message.py` (`Reply.id`), `src/chatinho/session.py` (`ask`),
  `src/chatinho/support/kits/agent/tools.py` (`_asking`),
  `src/chatinho/support/kits/agent/attachments.py`, `src/chatinho/support/kits/agent/peer.py`.
- Tests: `tests/framework/test_answer_details.py` or a new framework test file,
  `tests/agents/test_agent_attachments.py`.
- Docs: `docs/SPEC.md` (what `ask` returns), `CLAUDE.md`.
- No new dependency; the framework stays stdlib only.

## Out of Scope

- Showing an image to the model: it is named with its type and size, as a
  question's image is.
- Remembering an answer's files across runs: the agent's own tool asks and their
  answers are not part of its memory (REQ-CONN-017), so neither are their files.
- `invoke` and `run_<command>`: a command's answer still comes back as text alone.

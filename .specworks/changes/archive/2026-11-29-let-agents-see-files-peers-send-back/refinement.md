# Refinement: let-agents-see-files-peers-send-back

## Problem

An agent that asks another peer through `ask_<peer>` gets the answer's text and
nothing of what the answer attached. The answer's files went to the backend under
the answer's message id, and `ask` returns a `Reply` with no id, so the agent has
nothing to `locate` them under: a peer that answers "here is [the report](report.csv)"
hands the model a link to nothing. This is the gap the previous change
(`let-agents-see-attachments`, REQ-AGENT-014) left out of scope, and the last one
of that review item.

## Outcomes

- An agent that asks a peer whose answer attaches a text file can quote or work
  with that file's content in its own answer, in the same run.
- An answer's large text file is shown cut, and the agent can read on through
  `read_attachment`, as it already can for the question's files.
- An answer's file that is not text (an image, a PDF) is named to the model with
  its type and size, the same way a question's is; its bytes are not sent.
- A caller of `ask` outside the agent (a bot, a test) can find what an answer
  attached by asking `locate` with the id the returned `Reply` now carries.
- Nothing changes for an agent whose peers never attach anything: same tools,
  same tool results.

## Context

**Observed:**
- `ChatSession._ask_for` (`src/chatinho/session.py`) awaits the answering message
  and returns `Reply(answered.text, status=answered.status)`; the answer's id is
  dropped there. REQ-CORE-007 (framework) specifies what `ask` returns.
- `Reply` (`src/chatinho/message.py`, REQ-CORE-010) has `text`, `attachments`,
  `status`; it is both what `answer` returns and what `ask` returns.
- Attachments are kept under the posting message's id before it is posted
  (REQ-CORE-023), both for an answer returned from `answer` and for a late answer
  said with `reply_to`; `locate(msg_id, name)` reads them back (REQ-CORE-024).
- `support/kits/agent/tools.py::_asking` returns the `Reply` to LangChain, which
  hands the model `str(reply)`.
- `support/kits/agent/attachments.py` already has `read_attached`, `inlined` and
  `read_attachment_tool`; `read_attachment` looks in the question and in what
  `memory` remembers, found through the run's `configurable`.
- `AgentPeer._history` deliberately leaves the agent's own tool asks, and their
  answers, out of what is remembered: they were the work of a run, not the
  conversation. So an answer's file is only ever needed inside the run that asked.

**Assumed:**
- A peer that answers an agent links its files in its answer's text, as every
  peer in this repository does (the text is the only list of a message's files).

## Constraints

- [hard] The message stays text and the backend alone keeps attachments
  (REQ-CORE-023): `ask` must not carry the files back itself.
- [hard] The framework and parts stay stdlib-only; the agent code stays behind
  `chatinho[langchain]`.
- [hard] Nothing blocks the loop: reading and decoding files goes to a thread.
- [hard] A peer may be asked concurrently: what a run learns about its answers
  must belong to that run, not to the peer.
- [soft] An agent whose peers attach nothing keeps exactly the tools and results
  it has today (REQ-CONN-016).

## Options

### Option A: `ask` returns the answer's id; the agent reads the files back

`Reply` gains an optional `id`, the message it was posted as, which `ask` sets
from the answering message (a peer returning a `Reply` leaves it unset, and the
session ignores it). The agent's `ask_<peer>` tool locates every file the answer's
text links under that id, appends them to the tool result the way the question's
are inlined, and records the answer in a per-run list in `configurable`, where
`read_attachment` also looks.

- **Pros:** one small framework change that is useful to any caller of `ask`;
  keeps the backend as the one store; reuses REQ-AGENT-014's reading and
  inlining as they are.
- **Cons:** `Reply` gets a field that only means something on the way back from
  `ask`.
- **Effort:** M
- **Touches:** framework, agents
- **Outcomes:** meets all five.

### Option B: the session hands the answer's attachments back on the `Reply`

`ask` fills `Reply.attachments` with what the answer attached.

- **Pros:** the caller needs no `locate`.
- **Cons:** the session would have to hold attachments it now only passes to the
  keeper, against REQ-CORE-023; a late answer's files arrive through `say`, not
  through the `Reply`; with no keeper the files would still reach the asker,
  which today they do not.
- **Effort:** M
- **Touches:** framework, agents
- **Outcomes:** meets the first three; the fourth by another road.

### Option C: the agent finds the answer in the conversation

Without a framework change, the tool looks through `context()` for the newest
message from the asked peer that replies to one of the agent's own.

- **Pros:** no framework change.
- **Cons:** guesses: two asks of the same peer at once, or a peer that also
  speaks, pick the wrong message; depends on the recall window.
- **Effort:** S
- **Touches:** agents
- **Outcomes:** meets the first three only when nothing runs concurrently; fails
  the fourth.

## Recommendation

Option A: it is the only one that is exact under concurrent asks and keeps the
backend the one store, and the id it adds is what a non-agent caller of `ask`
needs too. Images keep the treatment the question's files have (named, not sent);
showing them to the model stays a separate change.

## Open Questions

- None blocking. Whether images should be shown to the model is asked of the
  user separately; this change keeps them named, as REQ-AGENT-014 does.

## Candidate Capabilities

- `framework`: modified - `ask` returns the answering message's id on the `Reply`
  (REQ-CORE-007, REQ-CORE-010).
- `agents`: modified - an agent sees the files a peer's answer to `ask_<peer>`
  links, inlined in the tool result and readable with `read_attachment`.

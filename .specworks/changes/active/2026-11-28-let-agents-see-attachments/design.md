# Design: let-agents-see-attachments

## Context

A message links its files by name and the backend keeps them (REQ-CORE-023);
`locate` answers where one can be opened. `McpFrontend` already reads a reply's
files back that way. `AgentPeer` builds the model's messages in `_history`,
inside the graph's synchronous `extract` node, and caches the compiled graph per
shape of the chat.

## Decisions

### Read before the run, render into the graph's input

`AgentPeer._run` reads the question's files (`read_attached`, async: `locate`
then the read in a thread) before it invokes the graph and passes them rendered
as text in the graph's input (`attached`), which `extract` appends to the
question's `HumanMessage`. `extract` stays synchronous, and the input stays a
string a checkpointer can save. Alternative: an async `_history` that locates —
rejected, it would read the files again on every link-reminder retry.

### Text inline, everything else named

UTF-8 without NUL is text; up to `ATTACHMENT_SHOWN` (20,000) characters are
inlined line by line, a longer line cut on its own, and a note names where
`read_attachment` reads on. Images are named, not sent as image blocks: a model
that takes none fails the whole run.

### `read_attachment` is part of the shape

`Shape` gains a fourth member, whether a question has come with a file; it turns
true once and the graph is rebuilt once with `read_attachment`. An agent that
never sees a file keeps exactly the tools REQ-CONN-016 lists. The tool finds the
question in `configurable[QUESTION_KEY]` of the run's configuration — set on
every run, as the lent key is — and looks in it, then in what `memory`
remembers, newest first.

### The reading moves to a part

`linked_names` and `read_link` move from `frontends/mcp.py` to
`support/parts/attachments.py`, stdlib only, so the agent kit and the frontend
share them; `read_link` also reads a plain path, which `HiveBackend.link` returns.

## Interfaces

Agreed with the user: review finding R2 decided "back to design only: add ## Interfaces to design.md
recording the API as built". The code already has these names and signatures; nothing is stubbed.

- `src/chatinho/support/parts/attachments.py`: `linked_names(text: str) -> List[str]`, the relative
  link targets of a Markdown text, in order, each once (new; moved from the MCP frontend) (REQ-AGENT-014)
- `src/chatinho/support/parts/attachments.py`: `read_link(link: Optional[str]) -> Optional[bytes]`,
  the bytes behind a `file://` link or a plain absolute path, None for anything else or a missing
  file; blocking, called in a thread (new; moved from the MCP frontend, now reads a plain path) (REQ-AGENT-014)
- `src/chatinho/frontends/mcp.py`: imports `linked_names` and `read_link` from the part; no API change
- `src/chatinho/support/kits/agent/attachments.py`: `ATTACHMENT_SHOWN: int = 20000`,
  `READ_LINES: int = 400`, `QUESTION_KEY = "chatinho_question"` (new) (REQ-AGENT-014)
- `src/chatinho/support/kits/agent/attachments.py`: `Attached(name: str, media_type: str, data: bytes)`,
  a frozen dataclass, with `Attached.text -> Optional[str]` (None when not UTF-8 or holding NUL) (new) (REQ-AGENT-014)
- `src/chatinho/support/kits/agent/attachments.py`: `async read_attached(peer: Any, msg: ChatMessage,
  only: Optional[str] = None) -> List[Attached]`, empty without a `locate` grant, a name the backend
  has nothing for left out (new) (REQ-AGENT-014)
- `src/chatinho/support/kits/agent/attachments.py`: `inlined(files: List[Attached]) -> str`, the
  `<attachment name type>` elements the question is sent with, a text file cut at `ATTACHMENT_SHOWN`
  with a note naming `read_attachment` and the line to read on from, any other file named with its
  type and `bytes` (new) (REQ-AGENT-014)
- `src/chatinho/support/kits/agent/attachments.py`: `read_attachment_tool(peer: Any) -> StructuredTool`,
  the tool `read_attachment(name: str, start: int = 1, count: int = READ_LINES) -> str`, reading the
  question from `configurable[QUESTION_KEY]`, then what `memory` remembers, newest first; a name no
  message links answers `no attached file is called '<name>'` (new) (REQ-AGENT-014)
- `src/chatinho/support/kits/agent/tools.py`: `attachment_tools(peer: Any) -> List[StructuredTool]`,
  `[read_attachment]` unless the peer's own tools have one by that name (new) (REQ-AGENT-014)
- `src/chatinho/support/kits/agent/tools.py`: `Shape` gains a fourth member, `bool`, whether a question
  has come with a file (extended; internal to the kit, no caller outside it) (REQ-AGENT-014)
- `src/chatinho/support/kits/agent/graph.py`: `AgentInput` becomes `total=False` and gains
  `attached: str`; `compile_graph(history=...)` takes `Callable[[ChatMessage, str], List[BaseMessage]]`,
  the question and what its files show (extended; `question` is still always given) (REQ-AGENT-014)
- `src/chatinho/support/kits/agent/peer.py`: `AgentPeer` declares `HookLocate` (granted `locate`);
  `AgentPeer._history(msg, attached: str = "")` appends `attached` to the question's turn; `_run`
  reads the files before the graph and puts the question in `configurable[QUESTION_KEY]` on every
  run (extended; not breaking: an agent with no file keeps its tools) (REQ-AGENT-014)

## Risks

- A remembered file is located on every `read_attachment` call, not cached.
- A file a peer returns through `ask_<peer>` stays unseen (out of scope).

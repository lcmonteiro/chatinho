# CLAUDE.md — chatinho

A TUI chat client library built on [Textual](https://textual.textualize.io/).
Extracted from the `lcmonteiro/mcking-codespace` monorepo (`python/chatinho`).

---

## Checks

The three CI runs are under **Workflow** below, and all of them pass on `main`. Most tests run
without mounting anything; only `test_chat_frontend.py` and `test_command_suggestions.py` (in `tests/frontends/`) need a
Textual app. That ratio is the point of the layout below, not an accident of it.

---

## Everyone is a peer

A chat is peers exchanging messages. Each has an integer id, and `LOCAL` — zero — is the user.
Connectors are numbered from one, past any id already taken: a peer pinned with
`@connector(name, id=1)` used to be silently replaced by the next one numbered, and kept believing
it was peer 1. Two peers pinned to one id is still an error.

**A command is not a peer.** It has no id, nothing is addressed to it, and it hears
nothing. It runs when someone runs it, and it answers whoever did. Treating commands as peers meant
giving `answer` to things that only execute; they are separate parameters because they are separate
things:

```python
build_chat_session(
    connectors = [OpenAIConnector("gpt", Endpoint.load())],     # peers: id, conversation
    commands   = [HelpCommand(), TestCommand()],               # not peers: they just run
    backend    = DatabaseBackend("sqlite:///chat.db"),         # a peer that listens
)
```

**Five roles, five parameters, and one of them is the terminal.** `ChatSession` takes a
`frontend` beside its `backend` and its `router`: the peer that speaks for the person, the peers it
talks to, the commands it runs, the thing that remembers, and the one that decides who answers a
say that names nobody. Every one of them is still a plain class the session tells apart by what it
declared, never by which parameter carried it.

A peer carries an **id** *and* a **visible name**, and they are deliberately different
things: the id routes, the name is what the chat displays and what the user types after `/`. An
older design routed on the display name, so renaming a connector broke the replies already in
flight.

A message says where it came from and who answers it:

```
to is None    → owed by nobody: everyone heard it, nobody answers   (say, an answer)
to is an id   → that peer answers it                                (ask, an addressed or routed say)
to is TOOL    → a command was run                                   (invoke)
reply_to set  → it replies to that message
```

**`to` is the one field that says who answers, and a router fills it in when the speaker did
not.** It used to be two: `to` for what the speaker chose and `asked_of` for whose `answer` the
session called, split so a say routed to the room's lone answering peer stayed a broadcast. Every
reader then had to know which of the two to look at, and the routing rule was fixed inside the
session. Now a say with no `to` is handed to the **router** — what `ChatSession(router=…)` was
given — and what it returns *is* the `to`, written before anyone hears the say. **The router is
not a peer**, as a command is not: no id, in nobody's roster, granted what it declares; and a
session given none routes nothing. **The builders give `SimpleRouter`**, which keeps the two old
rules: **a say that replies goes to whoever said what it replies to**, and **any other goes to the
lone answering peer**, each only when that is a peer that answers and is neither the speaker nor
the frontend. A router may be a model: `LLMRouter` keeps those two rules and, when two or more
peers could answer, asks an OpenAI-compatible model which one — by the names and the `description`
each `@connector` may carry — or whether the say is for everyone; any failure is a broadcast.

The default lives in the builders and not in the session for the reason the frontend does: a
`ChatSession` is the bare machinery, and a rule nobody chose has no business inside it. The cost is
that a session built by hand — a test, a bot — routes nothing until it is given a router, and
`conftest.driven` gives `SimpleRouter` for exactly that reason. The router was a peer for a while
too: whoever declared `HookRoute`, `router=` as sugar. That put a `router` in `/help`, in the MCP
`peers` tool and in every roster of every chat the builders made, for a role nothing addresses.

**An answer is addressed to nobody.** What `answer` returns, the error replies the session posts,
and a say replying to a message that was addressed to its speaker are all posted with `to` unset.
Without `asked_of` that is the only thing keeping an answer out of its asker's `answer` — and it is
what tells a follow-up from an answer: the answer it replies to was addressed to nobody, so the
follow-up is routed back to whoever gave it. The cost, stated plainly: **a listener that answers
only what is owed by nobody (`msg.to is None`) stays quiet in a room with one answering peer**,
because the router gave the user's say to that peer — which is what `BasicAgentConnector` did by hand
before. An archive from before this keeps its `asked_of` column, unread, and answers with `to` set;
nothing is migrated.

**The archive keeps `status` too.** Without it a failed reply came back from a reopened archive
as an answer, and `Query(errors=False)` — what both LLM connectors remember by default — let it
into the model's memory on every restart. It is part of the baseline schema, and nothing is
migrated. `DatabaseBackend` also refuses a keyword it does not know — `ecoh=True` used
to be swallowed into a `config` nothing read.

**The presentation is peer zero, and says so itself.** `ChatFrontend` is `@frontend("chat")` — being
the person is what it *is*, not a favour whoever attaches it does — and it declares the same hooks
a connector does. There is no privileged path: a terminal reaches the conversation through exactly
the doors a weather service does, and the session numbers everything else from one. `ChatFrontend` no
longer attaches itself, either: it takes no session in its constructor, and
`builder.build_chat_session` hands it over as the session's `frontend` the same way it would hand
over any other peer.

**What the terminal says is what the person says, so it says nothing of its own.** The welcome
is a banner at the top of the log, and an unknown `/command` or one that fails is a toast — none
of them a message. They used to be `say`s, and a say of the person's in a room with one answering
peer is asked of it: every demo opened by sending its welcome to the model, and an unknown
`/nope` was put to it too. A banner and a toast are the terminal's to show; the conversation is
not, and nothing in it is archived that the person never wrote.

**`@frontend(name)` is `@connector(name, id=LOCAL)`, and exists because writing that out is an
invitation to get it wrong.** Three presentations in this repository wrote it by hand, and a
fourth — `examples/hooks.py` — pinned the id at the call site instead, which is a second way of
saying the same thing. Peer zero is what a presentation *is*; now it declares that, and the
`frontend=` parameter is where it goes.

The two roles differ in exactly one thing, and it is worth knowing before it surprises you: a
backend has no id of its own, so `backend=` is pure sugar for the role, while a frontend *is* an
id, so `frontend=` **pins** `LOCAL` even for something that never declared `@frontend`. Without
that, passing an ordinary connector there would land it at one and leave the chat with nobody at
zero — and nothing would say so. A second frontend is refused like any id already taken.

## Three verbs

| | | |
|---|---|---|
| you call | the other side writes | |
|---|---|---|
| `say(text, reply_to=)` | `listen(msg)` | a message for everyone but the speaker |
| `ask(to, text)` | `answer(msg)` | a message for one peer — **awaits** its reply |
| `invoke(name, args)` | `execute(args, by)` | a command run by name |

Every verb is a pair: the word you call, and the word the other side writes. No verb carries an
`on_` prefix, and no name is both — a grant arrives by `setattr` and would silently clobber a
method it shares a name with.

**`ask` returns the answer's `Reply`, status and all.** It used to return the text alone, so a
caller — the agent's `ask_<peer>` tools among them — could not tell "quota exceeded" from an
answer: the status was on the message in the conversation, and nowhere the asker looked. The
status is the answer's own word on what it is, so the caller reads it there — `answered`, `asked`
back, or `error` — rather than the session turning one of them into an exception. As text a
`Reply` reads as what it says — the text alone when it answered, `error: quota exceeded` when it
did not — because that is what an agent's `ask_<peer>` tool hands its model, which used to read
the dataclass's repr. What the answer
attached is with the backend, so the returned `Reply` carries none of it — but it carries the
answer's `id`, and `locate(reply.id, name)` finds it. Only `ask` sets that `id`: a `Reply` a peer
returns has none, and one it sets is ignored, since the answer is posted under an id of its own.
It is left out of `==`, so a test comparing a returned `Reply` with a fresh one still holds.

**An ask of a peer that fails returns its `error` reply, and never raises the peer's error.** When
the asked peer's `answer` raises — or returns anything but a `Reply` or `None` — the session posts
`<peer> failed: <error type>` in that peer's name, status `error`, replying to the question and
addressed to nobody, and the waiting `ask` returns it like any answer. It used to raise the peer's
own exception in the asker and post nothing, while a say addressed to the same peer got the error
reply: the conversation kept a question with no answer, and every caller had to catch another
peer's exceptions. The text names the type and never the message, which may echo a prompt; the
failure is still logged with its traceback. **BREAKING** for a caller that caught the exception;
`ask` still raises for its own failures — `ValueError` for an id that is no peer, and the chat
closing while it waits.

A reply to a `say` is another `say`. There is no fourth verb, and that is not an omission:
`ask`/`answer` are a pair because an ask is *addressed and owed* — one party, one reply, tracked
by the message it answers. A say with no `to` is owed to nobody.

**Answering late is not a fourth thing either.** A peer that cannot answer inline — a terminal
waiting on a person, a connector waiting on a server — returns `None` from `answer` and says the
reply when it has it, with `reply_to` set. The session matches it and resolves the ask — **only
when it comes from the peer the question is addressed to** (`to`). Anyone else's reply to it is
heard like any message and leaves the ask waiting; before that rule, a listener replying to a
question it overheard answered somebody else's `ask`. `McpFrontend` holds a client's open question
to the same rule, and keeps nothing to do it: it reads who was asked — the question's `to` —
from the conversation through `HookContext`, and takes the first reply only when the question has
been forgotten while open, so no call waits forever. All three
presentations in this repository work exactly that way, which is why the grant that used to exist
for it was deleted: it was a second door onto the same room.

## Commands run; they are not spoken to

A peer that declares `HookInvoke` is granted `invoke(name, args)`, and a command declares
`HookExecute`. That is the whole of it:

```python
@tool("upper", "Upper-case the rest of the line")
@require(HookExecute)
@require(HookSay)                          # only for what differs from the answer
class UpperCommand:
    say : Say

    async def execute(self, args="", by=LOCAL, **kwargs) -> Reply:
        await self.say("working…")         # progress, said as TOOL
        return Reply(args.upper())         # the answer: posted as TOOL, its text returned
```

**The invocation and the answer are both messages.** There is one conversation and everything is
in it: a say, an ask, the answer to it, a command being run and what it answered. What `execute`
returns is posted by the session in `TOOL`'s name, **replying to the invocation** — so the log
renders it the way it renders any reply, quoting the `/command` it answers and heading it `Tool`
rather than `Other`. A command that should be *seen* just returns; `HookSay` is for what differs
from the answer: progress while it works. Saying *and* returning the same text puts it in the log
twice, which is what `/help`, `/upper` and the demo's `/code` all used to do.

A command is still **not a peer** — no id, nothing addressed to it — so the invocation is
addressed to `TOOL`, id −1, and not said to the room. That is what keeps a connector that answers
what the user says from answering somebody else's `/help`: the invocation is addressed, not routed, and
the answer comes from `TOOL` rather than from the user. Both halves matter, and the demo answered
its own `/help` before the constant existed.

One thing this costs, stated plainly: **a command can no longer answer privately.** What it
returns reaches everyone. There used to be a distinction between a command that wrote and one that
only answered its caller, and it is gone.

`execute` is told `by`, the id of the peer that ran it, so a command can answer differently
depending on who asked.

## Two ways to be told

| | | |
|---|---|---|
| `listen(msg)` | demands | **every** message that crosses, whoever said it, whoever it was for |
| `answer(msg)` | demands | someone asked *you*; return the reply, or `None` and say it later |

There is one way to hear, not two. `listen` brings the whole conversation — a say, an ask, the
answer to it, a command being run and what it answered — because there is one conversation and a
backend, an audit log and a metrics counter each want all of it.

A peer that only wants what is owed by nobody checks `msg.to is None`, and it **must**: both
echo connectors in `examples/` do, and without it they would reply to a `/help` the user typed, or
to a say the router gave a peer. That check is the price of the second hook this used to be.

The two are not exclusive: something that listens *and* answers gets both calls for the same
message, because it declared both.

One rule holds across both: **you never hear yourself.** That is what stops a peer that listens
and speaks from answering its own words forever.

## Nothing blocks

Everything is a coroutine, and **every delivery of a message to a peer is its own task**. A
subsystem that takes a second to answer holds up nobody, not even its own next question —
`test_a_peer_answers_two_questions_at_once` asks one peer that sleeps 0.3s twice, and fails if
together they take more than 0.45s. There are no queues: the conversation's order is the
store's, and nothing a peer hears depends on what order its calls finish in.

What follows, before it surprises you:

- **A peer may be called concurrently.** `answer` and `listen` can be running for several
  messages at once. Connectors keep no state of the conversation (they read it with
  `context()`; the backend alone stores it), and anything they hold between calls — a client,
  a connection — must tolerate that. A peer that truly needs order holds its own `asyncio.Lock`.
- **Asks may recurse.** A asks B, B asks A back, and A answers: nobody waits on a busy peer.
  Nesting is bounded by `ChatSession(max_depth=8)`; a question deeper than that is not
  delivered, and gets an `ERROR` reply ("too many nested asks") that travels back up.
- **Listening is not synchronous.** A listener sees a message shortly after it was said, not
  during. Tests assert after `close()`, not straight after `say()`, because the former is a
  guarantee and the latter is timing.
- **`close()` waits for every delivery in flight before cancelling anything** — and for what
  those set off. Five seconds (`CLOSE_TIMEOUT`), then a warning and a cancel, and every ask
  still waiting fails: a peer that will not finish must not hang the shutdown.
- **The frontend never waits on others.** What the user sends returns once it is posted; a
  `/command` runs in a worker; answers arrive as messages.
- **Never block the loop.** Every peer, command and the terminal share one event loop on one
  thread, and a Textual worker is a task on it, not a thread. `answer`, `listen` and `execute`
  must `await` their waiting; a blocking call (`time.sleep`, `requests`, `subprocess.run`,
  SQLAlchemy, heavy computation) freezes the whole chat until it returns. Hand it to a thread:

  ```python
  async def execute(self, args="", **kwargs) -> Reply:
      text = await asyncio.to_thread(slow_blocking_function, args)   # goes to the thread pool
      return Reply(text)
  ```

  The function on the thread must not touch the chat (`say`, `ask`, `context`, `invoke`
  belong to the loop): talk before or after the `await`. A cancelled `await` does not stop
  the thread; the function runs to the end and its result is dropped. The database backend
  and the key sources already work this way.

## Context has two tiers and one interface

A peer declares `HookContext` and calls `context(query=None)`. It never learns
which tier a message came from — the recent turns were said this session, the older ones were
loaded at `start()`.

**A `Query` is the one way to narrow it.** `context` used to take `since`, `start` and `limit` as
keywords beside the query, which gave "since" and "how many" two spellings and needed a rule for
which applied first; `start` was an index into a list that shifts whenever a message is posted or
forgotten, so it named no message at all. `context(Query(since=t).last(20))` says the same thing
once, and a keyword is a `TypeError`.

The backend is not a key-value store, and nothing pushes at it. **It is a peer that
listens**: `HookListen` to hear the whole conversation, `HookLoad`/`load(since=, limit=)`
to give it back, `HookForget`/`forget(before=)` to drop it. All coroutines, all running their SQLAlchemy in
an executor so one slow write holds up nobody.

One cost, stated in the code as well as here: **`context()` is synchronous, so the window is
whatever `ChatSession(recall=…)` pulled back.** Asking for older than that returns nothing rather
than reaching down again. Making it reach would make it a coroutine, and the terminal renders its
log from inside a *synchronous* Textual paint.

## Attachments go to the backend, and the message stays text

A peer attaches through every door it speaks through: `say` and `ask` take `attachments`, `answer`
and a command's `execute` both return a `Reply` (a string from `execute` raises `TypeError`, and one from `answer` is that peer failing: the asker gets its `error` reply); `ask` returns a `Reply` holding the answer's text and status, and `invoke` still returns text. None of it rides on `ChatMessage`:
at each door the session hands the attachments to the backend's `keep` (`HookKeep`), under the new
message's id, **before** `_post` — so the link exists when the text arrives — and posts the text
alone. No keeper, and they are dropped; a keeper that raises is logged and the text posted anyway.

Opening one is `locate(msg_id, name)` (`HookLocate`), which the session routes to the backend's
`link` (`HookLink`). The backend is the only thing that stores attachments; the terminal only
asks, then opens the answer or says "Not found". It used to be the only thing that touched the file
system at all, and is not any more: a **workspace** is a directory on purpose (below). The two do
not overlap — an attachment is something a message carries, a workspace is somewhere a peer works. `DatabaseBackend` keeps
them as rows and writes a file on the first `link`, into a temp directory it removes at `shutdown`.

**An agent reads the files its question links, and nothing else does it for it.** `AgentPeer`
declares `HookLocate`, and before a run it asks for every relative name the question's text links —
the text is the only list of a message's files there is — and reads what comes back, a `file://`
link or a plain path (`HiveBackend` answers with the second; `support/parts/attachments.py` reads
both, for `McpFrontend` too, which used to read only the first). A file that is UTF-8 text goes into
the question the model is sent, in an `<attachment>` element, up to `ATTACHMENT_SHOWN` characters
and then cut with a note naming where to read on; any other is named with its type and size and not
sent, since a model that takes no images would fail the whole run on one. **`read_attachment` is
part of the shape**: an agent gets it from the first question that came with a file it could read,
and the graph is rebuilt once for it, so an assistant that never sees a file gets no tool for files.
It finds the question through the run's `configurable`, as the lent key travels, and looks in the
question first and then in what `memory` remembers, newest first — a follow-up about "that file"
names a file an earlier message linked. **A file a peer's answer links is seen too**: the
`ask_<peer>` (and `ask_user`) tool reads it under the `id` the returned `Reply` carries and puts it
after the answer's text, the same way; an answer that links nothing the backend has reads exactly as
before. `read_attachment` reads those files as well — for the run that got the answer and no other,
since the run's answers travel in its own `configurable`, as the question does — and an answer with
a readable file gives the agent the tool from its *next* question on. In the run where it first
arrives the tool does not exist yet, so a cut file's note says where it was cut and names no tool.
One thing it does not do, stated plainly: an image is not shown to the model.

## Traces and the hive: how a message was processed, and every chat in one place

**A trace is a step, not a message.** A peer that declares `HookTrace` is granted
`trace(msg_id, state, text, prev=None)`: one step of processing a message — a node of an agent's
graph, a model call, a tool call — `running`, `done` or `error`, following the trace `prev` names.
The session makes the id, stamps who and when, and hands it to whoever declared `HookRecord`, the
way attachments go to `keep`. Nobody hears it, `context()` never returns it and no model remembers
it; with no recorder it is dropped. Following `prev` gives the graph: a chain where steps follow
each other, a branch where two follow the same one (two tool calls of one model turn). `prev` must
be a trace this session made — whoever made it — which is why a trace id is the session's to issue.

**`AgentPeer` traces every run** with `RunTracer`, a LangChain callback made per run, so two
questions at once never share a graph. A step's end follows its start; a step's start follows the
last step that ended inside the same parent, or the parent's start when it is the first — which is
also why an `agent` node's end hangs off its own start rather than its last model call. Any other
peer traces only what it chooses to.

**The hive is where every chat is kept and seen.** `chatinho-hive serve` (FastAPI, behind
`chatinho[hive]`) holds every chat's conversation, attachments and traces, and serves a page that
lists the chats, streams the chosen one live over server-sent events, and draws a message's trace
graph. A chat is a **name and a key** — `chatinho-hive chat add <name>` prints the key once and
the hive keeps only its hash — and a chat key reads and writes its own chat and never learns
another exists; `chatinho-hive admin add` makes the key the page asks for. Django was considered
and set aside: synchronous at heart, and live updates would have needed Channels and Redis.

**`HiveBackend(url, key)` is a chat's backend in a hive**, and needs nothing installed: HTTP is
`urllib` on a thread. Everything it is given goes to an **outbox** first and one sender task takes
it there in order, in batches, retrying a hive that is down with a wait that doubles to 30 seconds
— so nothing about the hive can hold up the chat, and a full outbox drops its oldest with a
warning. A refused key is not retried: one error, naming the URL and never the key. With
`cache="team.db"` the outbox and a copy of the chat live in a SQLite file: the chat starts with its
history when the hive is down, and what was queued is sent on the next run instead of being lost at
`shutdown`. Three things to know before they surprise you: **a trace can reach the hive before its
message** — `record` is awaited inside `trace`, while `listen` is a delivery task that runs shortly
after the say — and the hive keeps it either way; **the hive shows names, not ids** — each record
carries `frm_name` from `peers()` when it was sent, since ids are per session; and the stream takes
the admin key as `?key=` too, because a browser's `EventSource` cannot set a header.

## A chat that runs writes a log, when asked to

**Logging is off unless `CHATINHO_LOG_PATH` names a directory.** Unset or empty, nothing is
written and nothing about logging changes. Set, `ChatSession.run()` opens `chatinho.<date>.log` in
that directory — made with any missing parents if need be, each owner-only (0700), the file
owner-only (0600) when it creates it, an existing one keeping its mode, and a symbolic link at its
path refused — dated by the day it was
first opened and appended to, and every `chatinho` record from DEBUG up goes there, one line each:
`time LEVEL [pid] logger: message`. The process id is what tells two chats sharing a day's file
apart. Owner-only and the refused link hold on Linux, macOS and Termux; on Windows `os.open` keeps
only a mode's read-only bit and there is no `O_NOFOLLOW`, so the file gets its folder's access
rules. A failed open is not remembered: the next `run()` tries again. The variable is the only switch: no parameter, no level variable, by decision. It was
always-on in its first round, and that was reopened as the wrong default. `open_log()` reads the
variable itself, so nothing but the variable turns it on. Nothing else
opens it: `import chatinho` configures no logging, and neither does driving `start()`/`close()`
by hand, which is why the test suite writes no file. `logs.py` is a framework module for that
reason — `session.py` calls it, and the framework imports only itself.

The terminal is why it exists: Textual captures stderr while it runs, so before this a warning
from a peer went nowhere anyone could read, and DEBUG and INFO were dropped everywhere.

**The program's own logging gets what it got before, and only that.** For the file to see DEBUG
the `chatinho` logger has to be at DEBUG, and left propagating it would hand every DEBUG record
to the root handlers, which usually carry no level of their own (`basicConfig` sets it on the
logger) — a bot's console flooded by the chat's insides. So `open_log()` turns `propagate` off and
adds a handler that passes a record on to the root logger only at the level that would have let
it through: the one the program gave `chatinho`, or else the root's, read at each record. A file
that cannot be opened costs the file, not the chat: one line on stderr, before the terminal takes
it over.

**The records carry ids, counts, states and durations, never what was said.** The session logs
each peer attached, start (`loaded <n>`), close, every message `posted` (id, from, to, reply-to,
status, length, attachments), each ask `answered` with its status, each command `ran` and by
whom, each routing decision and each forget; the archives what they load, forget, keep, link and
send; the connectors and `AgentPeer` each request or run with how long it `took`; `GitWorktrees`
each merge and drop. A file in a shared directory holds nothing private. A traceback is
logged as the exception wrote it — an exception's own message is the exception's, which is why
error replies name the type alone.

## Workspaces: somewhere to work, and everyone can look

A peer that declares `HookWorkspace` is granted `workspace(name=None)`: with no name, its own git
worktree, which it reads and writes; with another peer's name, that peer's, which it only reads.
**The provider is a sixth role**, what `ChatSession(workspaces=…)` is given, and like the router it
is not a peer — no id, in nobody's roster, hearing nothing, granted what it declares
(`HookProvision`, which demands `provision`). One arriving as a connector or a command is refused,
so a session has at most one. `GitWorktrees(repo)` is the one shipped: a worktree per peer at
`<repo>/.chatinho/worktrees/<name>` on branch `peer/<name>`, made from the base the repository had
checked out when the provider started, and `.chatinho/` goes into `.git/info/exclude` rather than a
tracked `.gitignore`, so `git status` stays clean without the provider editing your files.

**One writer per workspace, and the split is structural.** The owner gets a `Workspace`; anyone
else a `WorkspaceView`, which has no `write`, `edit`, `delete` or `commit` to call — mypy refuses
the call, and so does Python. Merging into the base is not an operation of either: only `/ws merge`
does it, and `WorkspaceCommand` refuses unless `by == LOCAL`. That last refusal *is* a check, in a
command, and it is written down so it is not taken for an oversight: an agent given `/ws` by name
(`commands=["ws"]`) has `run_ws`, and can look but not merge. An agent runs only the commands named
in its `commands=`, none by default — **breaking**: it used to get every command in the session. `/ws` is passed like any command — `WorkspaceCommand(provider)` in `commands` — and
the builders add none of their own: one that did, given `workspaces=`, was removed in review, for
the reason the session holds no default router.

**The owner is a name, not an id.** Ids are numbered per session; the work has to outlive one. A
peer in the chat has a workspace from the first time anyone asks for it, and a name that is no peer
must be a workspace that already exists, or it is a `KeyError`. `workspace(name, create=False)`
makes nothing at all — a workspace that does not exist yet is a `KeyError` — which is how a peer asks
who has one without handing everyone a branch. A command owns none and must name the one it reads. With no provider, `workspace()` raises `NoWorkspaceProvider` instead of answering
None the way `locate` does: a missing workspace is a misconfigured chat, not a missing file.
`close()` removes nothing — a worktree holds work, not cache — and `/ws drop` is the only way one
goes.

**An operation is a declared method, and extending is subclassing.** `@operation(description,
writes=False)` on an `async def` of a `WorkspaceView` or `Workspace` subclass; `operations_of(cls)`
is what every consumer reads, so `BasicAgentConnector` gets `ws_symbols` for an operation a project
added without a line of its own. A writing operation runs under the workspace's `asyncio.Lock`,
taken by the decorator, so none has to remember to. `GitWorktrees(view=…, workspace=…)` refuses at
construction a workspace class that does not subclass the view class (an operation added to the
view would be invisible to its owner) and a view class with a writing operation. **This is one of
the library's two base classes, deliberately** — `AgentPeer`, below, is the other: elsewhere a base
class would be a label, and here it is the behaviour being extended. The default set — `ls`, `read` with a line window, `glob`, `grep`,
`diff`, `log`; `write`, `edit`, `delete`, `commit` — is deep agents' vocabulary on purpose: it is
what models are trained to reach for, and it keeps the adapter below a translation.

**`grep` is Python's `re`, not `git grep`.** `git grep` cannot match across a newline even with
`-P`, and `rg` is a binary nothing guarantees, Termux included. The files are what
`git ls-files --cached --others --exclude-standard` lists, so ignored files are out and new ones
in; the search runs in a thread, stops at `limit` and says when it did, cuts a long match and says
so, and skips what is not UTF-8. `diff` is the working tree against the merge base, uncommitted and
new files included, read through an index of its own in a temporary file — `git add -N` would have
been simpler, and would have written to the owner's staging area from a *reader's* call.

**A `Tree` is the one door to a path.** Every operation reaches files and git through it, and
`Tree.resolve` refuses an absolute path, `..`, a symbolic link out of the worktree and git's own
`.git`. That is a door by convention: an operation that calls `open()` itself can still leave, the
same honest limit `_say` has.

**`BasicAgentConnector(workspace=True)` turns the operations into tools**: `ws_<op>` on its own,
`ws_<op>_of` (with a `workspace` argument) for each operation that reads, a `diff` attached to the
answer. It is opt-in because hooks are declared by the class, so a per-instance choice cannot be a
declaration — and an assistant that never touches a file should not get ten tools and a worktree on
its first question.

**`WorkspaceBackend` (`chatinho[deepagents]`) hands a workspace to a LangChain deep agent.**
deep agents' `BackendProtocol` is an `abc.ABC` it checks with `isinstance`, so the adapter has to
subclass it and cannot live in the core; it is `support/kits/agent/workspace_backend.py`, beside the one
thing that uses it, so the stdlib-only fitness test for the workspaces exempts nothing. Three things to know before they surprise you: it is **async
only** (the sync methods raise, rather than reach into the chat's loop from a thread); a view
**answers writes with an error result**, because deep agents registers `write_file` whatever the
backend; and it is **not a sandbox**, so `execute` gets deep agents' own "no shell". Its `grep` is
literal, as the protocol says — `re.escape` over ours.

**Both agent connectors are `AgentPeer` with a factory, and the factory is what differs.**
`AgentPeer(name, model, factory, ...)` in `support/kits/agent/` is the whole chat around an agent: the
hooks, a run per question, the `ask_`/`run_`/`ws_` tools, memory, attachments and the link check. It
**receives** an `AgentFactory` — anything with a `name`, the `options` it accepts, the workspace
operations its own tools already `cover`, and `async build(model, tools, options, peer)` — and builds
nothing until the first question, then again whenever the chat's shape changes.
`BasicAgentConnector` is `AgentPeer` with `BasicAgent()` (`create_agent`); `DeepAgentConnector` is
`AgentPeer` with `DeepAgent(agent_memory)` (`create_deep_agent`). Each is a constructor and nothing
else. A third kind of agent is a factory passed to `AgentPeer`, not a subclass of a connector. The
seam used to be class attributes (`FACTORY`, `OPTIONS`, `COVERED`) and an overridden
`_factory_options()` on the basic connector, so the deep one subclassed a concrete connector and
spread what makes it deep across four overrides; now all of it is in `support/kits/agent/deep.py`.

**`AgentPeer` is the library's second base class, deliberately, for `WorkspaceView`'s reason**: what
a subclass reuses is the behaviour itself, and a connector only picks a factory and its defaults. Two
methods are there for factories, documented as such: `own_workspace()` (None without one, the
missing provider logged once) and `others_workspaces()` (asked with `create=False`).

**`DeepAgent` makes its backend from the peer's workspace**: a `CompositeBackend` whose `/` is its
own workspace and whose `/peers/<name>/` is each other peer's, read-only, asked with `create=False`
so routing makes nobody a worktree. Those peers are part of the shape the graph is rebuilt on, so a
workspace that appears later is reachable from the next question. Its `covered` set leaves out the
`ws_` tools deep agents' own file tools already reach — a model offered `read_file` and `ws_read`
would have to guess — so it gets `ws_diff`, `ws_log`, `ws_commit`, their `_of` forms and whatever a
project adds. Two option names are the chat's: `memory` stays the `Query`, so deep agents' own is
`agent_memory`, and `backend` is refused by `DeepAgentConnector`, since taking one would let a peer
step outside the one-writer rule unnoticed. `workspace=True` is its default. With no provider it
runs on deep agents' in-memory default and says so once, and the paragraph telling it where
`/peers/` is is left out of its prompt.

**A run that stops for a decision ends as an `ERROR` reply.** `interrupt_on` pauses deep agents
(and `create_agent`) for a human to approve a tool call, and nothing in the chat resumes a run: the
graph comes back with `__interrupt__` and no answer. `AgentPeer._run` turns that into
`Interrupted`, answered as "the run was interrupted", rather than the `KeyError` it used to be.

## The nineteen hooks

The reference is [`docs/SPEC.md`](docs/SPEC.md) — every hook with an example, what it costs, and
the rules that hold across all of them. `examples/hooks.py` is that document executable: one peer
per conversation hook, in a chat with no terminal. This section is the summary.

| hook | demands | grants |
|---|---|---|
| `HookSay` | — | `say` |
| `HookListen` | `listen` | — |
| `HookAsk` | — | `ask` |
| `HookAnswer` | `answer` | — |
| `HookInvoke` | — | `invoke` |
| `HookExecute` | `execute` | — |
| `HookContext` | — | `context` |
| `HookPeers` | — | `peers` |
| `HookCommands` | — | `commands` |
| `HookRoute` | `route` | — |
| `HookLoad` | `load` | — |
| `HookForget` | `forget` | — |
| `HookKeep` | `keep` | — |
| `HookLink` | `link` | — |
| `HookLocate` | — | `locate` |
| `HookWorkspace` | — | `workspace` |
| `HookProvision` | `provision` | — |
| `HookTrace` | — | `trace` |
| `HookRecord` | `record` | — |

A credential is not a hook: it rides on the message (`msg.credentials`), for whoever answers that
message, so a peer can work with a different key for each one. `McpFrontend` puts a client's lent
keys there and clears them once the message is answered. An agent whose model is an `Endpoint` answers with the lent key too (`credential=`, default `llm`). **Every component that calls a model calls it through `EndpointModel`** (`support/kits/model/`):
`OpenAIConnector`, `LLMRouter` and `AgentPeer` each build one and hand it `lent_key(msg, credential)`,
because the key to a model can always come with a message, and three copies of "a lent key wins,
else our own, read late, one client per key" had drifted apart. It is the only module that builds an
OpenAI client, and a test parses `src/chatinho` to keep it so. An agent's `Endpoint` becomes
`EndpointModel(endpoint).chat_model()`, an `EndpointChatModel`, a chat model called as any other with one keyword more, `api_key`; inside an agent LangChain calls it with no room for a keyword, so a call without one takes `configurable["api_key"]` from the run's config, where `AgentPeer._run` puts the lent `Secret` — on *every* run, none as well, so a peer asked from inside the run starts without it. A call with a key builds a client for that call and keeps nothing. A module-level context variable did this first and was rejected as a hidden global. Any other model ignores a lent key and says so once. MCP sampling was tried and dropped: it is
deprecated in the modern protocol, and lending a key covers the same need.

`HookInvoke` and `HookExecute` are two hooks where a single one used to serve, badly — that is
the honest cost of a command not being a peer.

Every hook is one or the other — a demand or a grant, never both. `HookAnswer` was the single
exception until `answer` became the method a peer writes; the grant it also carried turned out to
be a second way of doing what `say(text, reply_to=)` already did, and nothing in the library ever
called it.

## Everything declares what it does

A peer or a command is a **plain class**. No base class, no `isinstance` anywhere in the library —
but for two, each for what a subclass reuses: `WorkspaceView` and `AgentPeer`, under Workspaces.

```python
@connector("weather")
@require(HookAnswer)
@require(HookSay)
class WeatherConnector:
    say : Say                       # annotate a grant, or a type checker cannot see it

    async def answer(self, msg) -> Reply:
        return Reply("sunny")
```

One hook per `require`, stacked. Each declaration owns its line, so it has somewhere to carry
options that belong to that hook alone — `@require(HookAsk, timeout=30)` — read back with
`options_of(obj, HookAsk)`. Passing two hooks to one `require` is an error that says to stack
instead.

`require` validates presence and callability **at class-definition time**, so a method left out or
misspelled is an import error rather than a hook that silently never fires.

`@connector(name)`, `@tool(name, description)` and `@backend(name)` only name the class; an
instance may override with `self.name`. The session assigns the id at `attach`.
`@frontend(name)` is the exception that proves it: it names the class *and* pins `LOCAL`, because
that is not a choice a presentation gets to make. The name defaults to `chat`, so `@frontend()`
is enough; `@frontend` without the parentheses is refused, the class having arrived where the name
belongs.

`ChatSession.add_connector(obj)` registers a peer: an id, its grants. `ChatSession.add_command(cmd)`
registers a command: a name, its grants — no id, because there is nothing to address
or deliver. Neither calls `initialize()`; `start()` does, for both, once each has a loop to use.

Lifecycle is deliberately **not** a hook: `initialize()`, `serve()` and `shutdown()` are called
when present. A peer holding nothing needs none of them, and making it declare that it holds
nothing is ceremony.

| | when | |
|---|---|---|
| `initialize()` | at `start()` | may be `async def` — `start()` awaits it when it is, and just calls it when it isn't |
| `async serve()` | during `run()` | **runs until it is finished.** A terminal, a stdin reader, a server |
| `shutdown()` | at `close` | may be `async def` too — `close()` awaits those together, within `CLOSE_TIMEOUT`; a connector holding a thread or a client must not outlive the chat |

**`ChatSession.run()` owns the loop**: `asyncio.run(...)` inside, `start()`, then every `serve()`
as its own task, and `close()` on the way out. The **first** `serve()` to return ends the chat —
quitting the terminal is the end of it even when a server is still listening — and the rest are
cancelled. A session with nothing serving runs until it is interrupted, which is what a bot wants.
Cancellation is not swallowed; `run()` turns the Ctrl-C case into a quiet exit itself.

That is the inversion: the session drives, and the terminal is a peer it serves. `ChatFrontend.serve()` is
`await self.run_async()` — `run()` would try to start a second loop inside the session's own.

Two costs, stated plainly:

- **Python has no `protected`.** `_say`, `_ask`, `_context` are convention, and the grants still
  reach back — `say.__self__` *is* the session. This buys one documented door and the intent
  behind it, not enforcement.
- **With no base class, peers are typed `Any`**, so mypy no longer checks their shape.
  `require` moved that check from type-check time to import time; it did not disappear, but it is
  not the same guarantee.

---

## Layout

```
src/chatinho/
  __init__.py      public API
  builder.py       build_chat_session, build_mcp_session — a ChatSession with its frontend;
                   imports both frontends, so it needs chatinho[tui,mcp]

  -- 1. the framework: the session and the definition of the hooks
  session.py       ChatSession: run, peers, commands, delivery, routing, context
  hooks.py         Hook, the nineteen constants, @require, the grant protocols
  logs.py          the log file run() opens when CHATINHO_LOG_PATH names a directory:
                   chatinho.<date>.log in it
  query.py         Query (peer/thread/errors/since/limit) and SELF: which part of the conversation
                   context() returns; plain data, so a backend could answer it one day
  message.py       ChatMessage (frm/to/reply_to) + MessageStore, LOCAL, TOOL,
                   Attachment, Reply (what peers attach; the backend keeps it),
                   ChatTrace, TraceID, TraceState (a step of processing a message; never a message)

  -- 2. the parts: what more than one specialization uses, a package per domain — stdlib only
  support/parts/
    keys/          sources.py (key sources: Env, DotEnv, File, Keyring, Command, Literal, Chain,
                   key("env:…"); every key or token argument takes one (to_source), read late, always
                   a Secret), endpoint.py (Endpoint: base_url + model + key source; named profiles in
                   a TOML file) — stdlib only
    workspace/     what a workspace is, whoever provides it — stdlib only:
      tree.py        Tree: one worktree's files and git, and resolve(), the one door to a path
      operations.py  @operation, operations_of: an operation is a declared method
      views.py       WorkspaceView (reads) and Workspace (writes too); Lines, Match, Matches
    mcp.py         what McpFrontend and McpConnector share: credentials key, names, attachments
    attachments.py which names a message's text links, and the bytes behind a link — for
                   McpFrontend and AgentPeer
    memory.py      what a model remembers, for OpenAIConnector and AgentPeer — stdlib only
    hive.py        what HiveBackend and the hive exchange: the JSON of a message and a trace, the
                   key header — stdlib only

  -- 3. the kits: what a specialization is built from, on the parts and behind an extra
  support/kits/
    model/         the one model every component calls, behind chatinho[openai] — the only place in
                   chatinho that builds a client for a model:
      endpoint.py  EndpointModel: an Endpoint called with a key per call (a lent one, else its own,
                   read late; one shared client per own key); lent_key(msg, credential)
      chat.py      EndpointChatModel: its LangChain face, chat_model(); takes api_key per call or from
                   configurable — behind chatinho[langchain] too, imported on first use
    agent/         what the agent connectors are built from, behind chatinho[langchain]
                   (connectors/agents/ holds the connectors, support/kits/agent/ the chat around an agent):
      peer.py      AgentPeer: the hooks, answer/listen, graph(), memory; built lazily, rebuilt on shape
      factory.py   AgentFactory: name, options, covered, async build(model, tools, options, peer)
      basic.py     BasicAgent: create_agent
      deep.py      DeepAgent: create_deep_agent, CompositeBackend, WHERE — behind chatinho[deepagents],
                   imported lazily so AgentPeer never pulls deepagents in
      workspace_backend.py  WorkspaceBackend: a workspace as a deep agents backend, behind
                   chatinho[deepagents]
      graph.py     extract -> agent -> verify -> load around the agent
      tools.py     ask_<peer>, run_<command>, ask_user, ws_<op>/ws_<op>_of
      results.py   the answer's text and files, an operation's result as text, a diff as attachment
      attachments.py the question's files inlined in it, and read_attachment
      tracing.py   RunTracer: a callback per run that traces its nodes, model calls and tool calls

  -- 4. the specializations: what implements the hooks
  commands/        help.py, test.py, workspace.py (/ws) — commands: they run, they are not peers
  workspaces/      git.py (GitWorktrees: the provider — one worktree per peer on peer/<name>; merge,
                   drop) — stdlib only
  routers/         simple.py (SimpleRouter: the default router, stdlib-only — a reply to its author,
                   anything else to the lone peer that answers; simple_route, the rules both use),
                   llm.py (LLMRouter: those rules first, then an OpenAI-compatible model picks a
                   peer by name and description, or everyone; any failure is a broadcast)
  backends/        database.py (SQLAlchemy) — a peer that listens and loads, and keeps and links
                   attachments; hive.py (HiveBackend: the same over HTTP to a hive, plus traces —
                   stdlib only, an outbox and a sender task), hive_cache.py (its optional SQLite cache)
  hive/            the hive, behind chatinho[hive]: app.py (FastAPI: the API, the stream, the page),
                   store.py (SQLAlchemy), keys.py, live.py (SSE fan-out), cli.py (chatinho-hive),
                   page.html (the viewer: chats, messages live, a message's trace graph)
  connectors/      openai.py (OpenAIConnector: an EndpointModel, any compatible base_url; its `memory` is a
                   Query it hands to context(), HookPeers for who said what; a lent `llm` key wins),
                   mcp.py (McpConnector: asking a remote session over MCP),
                   — plain classes, no base; each imported on first use, behind its own extra
    agents/        the agent connectors, each AgentPeer with a factory and nothing else:
      basic.py     BasicAgentConnector: BasicAgent (create_agent)
      deep.py      DeepAgentConnector: DeepAgent (create_deep_agent, its workspace as its backend)
  frontends/       mcp.py (McpFrontend: the session served over MCP, speaking for every client)
    chat/          the terminal — the only package that imports Textual:
      __init__.py  ChatFrontend — Textual presentation only, no session of its own
      messages.py  ChatLog widget: renders through the granted context reader
      composer.py  CommandInput (a multi-line TextArea) + CommandSuggestions
      clipboard.py OSC 52's second route: a clipboard helper, if the system has one
      style.py     ChatStyle — dataclass CSS builder; use dataclasses.replace to tweak
docs/              SPEC.md — the nineteen hooks, with an example and a cost for each;
                   architecture.md — the eleven capabilities and how they fit
.specworks/        config.yml (capabilities, commands, context), changes/ (active/, then archive/);
                   each capability's living spec is in its own <path>/docs/
examples/          assistant.py, team.py, files.py (LLM demos: parts() + main()), lab_server.py / lab_client.py /
                   lab_fastmcp_client.py (a model over MCP, lent keys), inbox.py (HTTP, inbound), hooks.py (one peer per hook),
                   workspaces.py (two agents in git worktrees: dev commits, reviewer reads its diff)
                   deep_agent.py (a DeepAgentConnector in its worktree, a BasicAgentConnector reviewing it)
tests/             one folder per layer part, like the package; real git repos, no terminal but for
                   frontends/test_chat_frontend.py and frontends/test_command_suggestions.py (mounted)
  tests/framework/        test_chat_session.py, test_message_delivery.py, test_message_store.py,
                          test_require.py, test_context_query.py, test_answer_details.py,
                          test_attachments.py, test_lending.py, test_workspaces_in_session.py,
                          test_traces.py, test_log_file.py, test_session_logging.py
  tests/keys/             test_keys.py, test_endpoint.py
  tests/workspace-model/  test_workspace_operations.py
  tests/agents/           test_agent_peer.py, test_workspace_backend.py, test_agent_tracing.py,
                          test_agent_logging.py, test_agent_attachments.py
  tests/connectors/       test_openai_connector.py, test_mcp_connector.py,
                          test_basic_agent_connector.py, test_deep_agent_connector.py,
                          test_connector_logging.py
  tests/frontends/        test_chat_frontend.py, test_command_suggestions.py, test_clipboard.py,
                          test_mcp_frontend.py, test_mcp_http.py
  tests/backends/         test_database_backend.py, test_hive_backend.py, test_hive_offline.py,
                          test_hive_cache.py, test_backend_logging.py
  tests/hive/             test_hive_keys.py, test_hive_api.py, test_hive_live.py, test_hive_page.py,
                          test_hive_install.py
  tests/commands/         test_workspace_command.py
  tests/models/           test_endpoint_model.py, test_endpoint_chat_model.py
  tests/routers/          test_message_routing.py, test_llm_router.py, test_llm_router_imports.py
  tests/workspaces/       test_git_worktrees.py, test_worktree_logging.py
  tests/                  what crosses them stays at the root: test_architecture.py,
                          test_package_layout.py, test_examples.py, test_mcp_end_to_end.py,
                          test_mcp_results.py; conftest.py is here too, so every folder imports it.
                          The folders hold no __init__.py, so no two test files share a name
  tests/fakes/     test doubles, never the real thing — but hive.py, a real hive served on a free
                   port for HiveBackend to talk to: llm.py (a stubbed AsyncOpenAI),
                   agent.py (a scripted LangChain chat model), mcp.py (a remote session
                   served over MCP, a client onto it, and peers to ask)
```

The split follows one rule: **anything that does not need Textual moves out**, because that is
what makes it testable without a terminal.

**Four layers, and each imports only what is below it.** The framework is the session and the
definition of the hooks, and imports nothing of chatinho but itself. The parts import the
framework and the standard library, and **not another domain of their own**: `keys`, `workspace`,
`memory` and `mcp` stand alone, so taking one never brings a second. A kit is what a
specialization is built from: it imports the framework and the parts, and may sit behind an
extra, which is the whole reason `agent/` is not a part. A specialization imports all three,
and **never another specialization** — which is why what a workspace *is* (`support/parts/workspace/`)
sits apart from the provider that makes one (`workspaces/git.py`): the agents use the first and
must not need the second. Only `builder.py` and `__init__.py` see all four. The parts and the kits sit together under
`support/`, apart from the specializations they support.

## The chat is drawn as outlines

A bubble is a **border and nothing else** — the chat background shows through it. The one filled
thing in the log is the message you have selected to reply to, which is what the two `*_bubble_bg`
fields in `ChatStyle` now mean, and the fill is the *whole* of the selection: there is no second
outline on top of it. **Which side you are on is `ChatStyle.local_align`**, and the default is
`"right"`: everyone else is always on the left, so your own messages on the other side make the
conversation read as two columns, which is what a chat looks like. `"left"` puts everyone in one.
The cost is real and was the reason it defaulted the other way — a right-hand column says what the
header and the border colour already said, and it costs half the width to say it — but a chat that
does not sort by side does not read as a chat, and the width is there on a terminal. On a phone it
is not, which is what `"left"` is for. A value that is neither side is refused at construction,
because Textual would take the broken rule and report it nowhere the caller would look.

**The chat is centred, and `chat_max_width` caps it.** A line the width of a desk is a line nobody
reads across, so a wide terminal gives margins instead. It is a *maximum* and not a width: on a
phone the body takes all sixty columns and wastes none. `#input-area` is `dock: bottom`, which is
relative to its parent — now the narrower body rather than the screen — and a test says the input
moved in with it, after first asserting the body really is narrower, or it would pass just as well
with no centring at all.

**A peer is one colour, and the header wears it above the bubble.** `ChatStyle.peer_headers` is a
palette indexed by the peer's id — slot zero is the user — and it wraps round when there are more
peers than colours. `to_css()` renders two rules per entry, plus `.peer-tool` because a command has
no id of its own: the header's `color` and the bubble's `border`. The header is a *sibling* of the
bubble rather than a child, so the bubble holds only what was said — but it still sets the bubble's
**minimum** width — the header's own indent plus one space, so the two do not end flush — because a
bubble narrower than the header sitting on it reads as two things rather than one.

**A header sized by its own text hugs the wrong edge, and `align` will not fix it.** Textual moves
the header and the bubble as one *block*; it does not align within that block, so a header left to
size itself stays against the bubble's left edge whichever side the block landed on. On the right,
under a wide bubble, that strands it up to fifty cells from the message it names — which looked
like the header not having moved at all. `ChatLog` gives the header the bubble's own measured span
less `_HEADER_SLACK` (the border cell at each end), and `.message-container.sent .message-header`
takes `text-align: $local_align`, so the text lands on the side the bubble took. A header too long
for that span keeps its own width, exactly as it did before.

**And a span in cells is not a width either — the header needed `max-width: 100%` too.** The
bubble learned that lesson; the header was handed the same measured span and nothing to clamp it
with, so below about 64 columns its box ran past the log and the right-aligned text inside it
landed off-screen: truncated at 60 (`14:25 @chat · ms`), **invisible** at 50 and 40. That is
phone width, which is the terminal this is for. The one test of the header ran at 96 columns,
where the bubble is narrower than the screen and nothing overflows, so the suite never saw it;
there is one at 40, 50 and 60 now. The clamp costs the `_HEADER_SLACK` inset at those widths —
the header ends flush with the bubble instead of a cell inside it — which is a trade against not
being there at all.

The test reads the *rendered* header line and finds where the ink is, not where the box is: now
that the box spans the bubble on both sides, a box measurement passes with the text stranded at
either end of it. Both halves were broken separately to watch it fail — the width alone leaves the
text at the far end, and the `text-align` alone has nothing to align inside. The hues
are spread apart deliberately: the common chat is the user and one connector, so slots 0 and 1 have
to be told apart at a glance, and the two greens they started as could not be.

**The input is ruled off rather than boxed in.** `input_frame` is `"lines"`: a rule above and a
rule below, and nothing at the sides. A box is a widget sitting in the chat; two lines are
somewhere to write — and the sides were costing the text two columns, which on a phone is the
difference. `"box"` puts the rounded border back, and anything else is refused at construction
for `local_align`'s reason.

The declarations are computed in `_input_frame_rules` rather than written into the template,
because the two shapes do not differ by a *value*: a box sets one `border`, and two rules have to
clear it and set `border-top`/`border-bottom` instead. A `border: round` left in the block would
win anyway, the declaration coming later — which is exactly how the first attempt at this rendered
a box while looking like it had set two rules. The colour is written twice, once per state, so the
test that matters is the one that **blurs** the input and looks again: wiring both to the accent is
the easy slip and nothing else in the suite ever looks away from the input.

**The rules carry no hue, and that changed with the shape.** The accent used to mark the focused
input, which was fine while it outlined a box the size of a widget; as two rules across the whole
width it was two orange bars over a chat that has no others. Focus really does leave the input —
Tab moves it to the log — so the two states still have to differ, and they do by *brightness*:
`#3d3b37` at rest, `#8a8984` focused, both off the same neutral ramp. A test asserts neither is a
hue at all, so putting the accent back fails it; the accent stays on the quote border and the
popup's highlighted row, where it marks one thing instead of framing the screen.

The test that checks the two states differ now asserts they are *meant* to differ first. Without
that line it passes on a palette that made them the same colour — the exact thing it exists to
catch — because both halves would then compare equal to the same value.

The suggestion popup keeps its rounded box, deliberately: it is a floating list that appears over
the chat, not a place to type, and the two shapes saying two different things is the point.

**The default palette is Claude Code's**, which the chat was a WhatsApp green before. Every colour
in `ChatStyle` comes from that terminal: a warm neutral ramp — `#1f1e1d` background, `#262624` and
`#2f2e2b` surfaces, `#3d3b37` borders and the selected bubble, `#8a8984` for what is muted, and
`#f0eee6` cream to write on — with Claude's `#d97757` as the accent, on the quote border and on
the popup's highlighted row. Slot 0 is that cream and slot 1 the orange, because "you in plain text, them in
orange" is the pairing the terminal itself reads by; the periwinkle, green, amber and pink behind
them are the rest of its colours. `tool_header` is the muted grey rather than a hue of its own:
a command is not a peer, and Claude Code dims a tool line rather than giving it a voice.

**Three places kept Textual's blue, and only a render showed it.** Swapping the hexes left the
chat warm and the chrome blue, because none of the three is styled the way a bubble is:

- **The scrollbar was never ours at all.** The four `scrollbar_*` fields were rendered into a
  `.scrollbar` rule — a valid selector matching nothing, so the stylesheet parsed, the fields
  looked set, and the default theme's blue ran down the side of the chat. Textual styles a
  scrollbar with `scrollbar-background`/`scrollbar-color` *properties on the scrollable widget*,
  which is what `#chat-log` carries now, and a test asserts the bar wears the palette — it fails
  on the old rule. **Its width is a field too, and one cell rather than Textual's two**:
  `scrollbar_size` renders `scrollbar-size-vertical`, and the cell it gives back goes to the
  bubbles. The test reads `scrollbar_size_vertical` — what the widget actually reserves — so it
  fails on the default rather than merely on a field being set, which is the mistake the
  `.scrollbar` rule made. Textual refuses a width below one as well, but at *mount*, in a panel
  naming a line of the stylesheet this generated; `__post_init__` refuses it where the caller
  wrote it, for `local_align`'s reason.

  **One cell is the floor, so the rest of the thinning is what the cell is painted with.** A
  terminal cannot reserve less than a cell, Textual refuses a width below one outright, and there
  is no overlay scrollbar to ask for either — `scrollbar-gutter` chooses only `auto` or `stable`,
  and both reserve the column. What was left was the *track*: a colour of its own made it a strip
  down the full height of the chat whether or not anyone was scrolling. It is `transparent` now,
  so at rest the bar is the thumb alone and the column behind it is chat. The hover and active
  colours are untouched, so the track comes back the moment the pointer reaches for it — measured,
  not assumed: `#3d3b37` under the pointer, the chat background at rest.

  **The input has a bar of its own, and nothing had ever named it.** `CommandInput` is a
  `TextArea`, so it scrolls once the text passes `input_max_height` — and it wore Textual's
  default there: `Color(0, 48, 84)`, two cells wide, beside a one-cell grey one. The same silence
  the dead `.scrollbar` rule kept, in a second place. Both selectors share **one** rule now
  (`#chat-log, #input-line`), so the two cannot drift; the test asserts each against `ChatStyle`
  rather than against the other, or two identically wrong bars would pass it.

  **A scrollbar is inset by its widget's right padding**, which is what the two had different
  amounts of — the log `2`, the input `1` — so they sat in different columns. Zeroing the right
  padding on both is what aligns them *and* what puts them against the edge, in one change:
  measured, column 43 of a 44-column window for both. The left padding stays, so the text does not
  touch the frame. What keeps a bubble off the bar is now `bubble_margin_right` alone — the log's
  own padding used to do it too, which is exactly why CLAUDE.md already said that margin "needs
  its own assertion".

  **`transparent`, not `chat_bg`'s hex a second time.** Textual composites a translucent scrollbar
  background onto the parent's, so the track follows the chat wherever it is recoloured. The hex
  written twice passes the at-rest test and fails the one that recolours the chat and looks again —
  which is why that second test exists, and it was proved by writing the hex.
- **The command popup never takes focus**, the input keeps it, so Textual drew the highlighted row
  with its *blurred* block cursor. Both states are set to the accent, or the palette holds
  everywhere except the one row the eye is on.
- **The copy confirmation is Textual's own `Toast`**, floated above the chat and themed by it.
  Only `-information` is overridden; warning and error keep their colours, which mean something.

What stays Textual's is the syntax highlighting inside a fence: that is a code theme, not a chat
palette, and Claude Code's own blocks are no different.

**A newline typed in the input is a newline in the bubble, and Markdown disagreed.** A lone
newline is a *soft* break, which Textual renders as `" "` — `_token_to_content` says so in one
line — so a message written over three lines arrived as one. Nobody pressing Enter in a chat box
means "put a space here". `chat_markdown()` pushes one core rule onto the `gfm-like` parser that
rewrites every `softbreak` token as a `hardbreak`, which Textual renders as `"\n"`.

**markdown-it's `breaks` option is not this, and reads exactly as though it were.** It belongs to
the *renderer*: it emits `<br>` when rendering **HTML** and leaves the token stream untouched.
Textual never renders HTML — it walks tokens — so the option is invisible to it. That wrong fix
was written, checked with `render()`, seen to produce `<br />`, shipped into the widget and only
then caught by looking at the bubble: the tokens still said `softbreak`. The test is written
against the token stream for that reason, and it fails on `breaks` as surely as on no fix at all.

Both ways of getting this wrong were false results from a real measurement, one in each direction.
The first attempt to *reproduce* the bug came back green, because the words were long enough that
the bubble wrapped them onto three rows anyway and joined text looks exactly like broken text. The
test uses `um`/`dois`/`tres` so the two cannot be confused.

The rule touches prose and nothing else, and **a fence is safe because it has no children at all**
— across headings, links, images, quotes, tables, fences and nested lists, `inline` is the only
token markdown-it ever gives children to. A `token.type == "inline"` guard was written and then
deleted: breaking it changed no test. `markdown-it-py` is named in the `tui` extra now, since
`frontends/chat/messages.py` imports it directly rather than leaning on textual to have brought it.

**The header names the peer**: `21:15 @meteo · 3f9a1c2`. The id after the dot is short, as git
shortens a commit hash: a message id is a `MessageID`, not a string — `str()` gives `msg-` and 16
random hex characters, unique across sessions — and the terminal shows only its `short`, the first
seven. Everything the library stores, passes or replies to is the whole `MessageID`. `ChatLog` reads the roster through the
`peers` grant, the same way it reads the conversation through `context`, and calls it fresh rather
than holding it — a peer may be registered after the widget was built. `TOOL` is named outright
because a command is in no roster, and a peer that has since gone falls back to its number: history
outlives connectors, since a backend reloads what a peer once said. `You`/`Other` told you nothing
once two connectors were in the room.

The terminal's own name is `chat`, which is a poor thing to call yourself, so `build_chat_session(name=…)`
overrides it — the demo is `@me`. **That assignment works only because `@connector` wrote `name`
onto the class**: `DOMNode.name` is a read-only property, and the same line on a plain `App` raises
`AttributeError`. The shadowing the fitness tests hunt for is load-bearing here, which is why
there is a test that says so; mypy sees only the property underneath, so the assignment carries a
narrow `type: ignore` explaining itself.

**One tap selects a message to reply to; two copy it.** It was a two-second hold before, and a
phone terminal takes a long press for its own menu before the application sees any of it — two taps
are a gesture nothing else is competing for.

**`event.chain` is deliberately not what decides.** Textual counts a double click only when both
land on the *exact same cell* and within half a second, which is right for a mouse and wrong for a
thumb — reaching for it would repeat the class of failure that made the long press useless here.
`_A_DOUBLE` allows 0.7s and `_A_WOBBLE` a cell of travel, and a test says so, because using the
chain count later would look like a simplification and would quietly stop working on the device
this exists for.

Selecting is a toggle, so the second tap of a pair calls it again and puts the reply target back
where it was: a double tap only copies, which is what the hold it replaced did. The press position
is still recorded in `on_mouse_down`, because a release more than `_A_DRAG` cells from the landing
was a drag and selects nothing; neither handler stops its event, or the pan underneath would have
nothing left to read.

**Two things say a press was not a tap, and a travel threshold is the weaker of them.** Textual
synthesises a `Click` from any release on the *widget* the press landed on, so dragging across a
line to select a few words — which never leaves the row it started on — arrived as a tap and
silently moved the reply target; two of them inside `_A_DOUBLE` copied the whole message.
`_A_DRAG` was widened to both axes for that, and it is not enough on its own: it has to allow a
cell or two of wobble for a thumb, so a drag selecting one or two characters slips through it —
measured, `'um'` selected and the reply retargeted anyway.

What catches that is **the selection the screen is still holding**. Textual clears it when the
press and the release share a cell, so text left selected at click time means the pointer dragged
across it, however short the drag:

| travel | selected | is it a tap? |
|---|---|---|
| 0 cells | nothing | yes — the selection was cleared, so nothing is held |
| 1 cell | `um` | no |
| 6 cells | `uma men` | no |

So the selection check is first and `_A_DRAG` is second, and they cover different gestures: a pan
selects nothing, so only the travel catches it; a short selection never travels, so only the
selection catches that. A test at travel 0 guards the guard, or a check that always fired would
take the tap with it.

**A drag is a text selection, unless it started where there is nothing to select.** From Textual 3
a mouse drag *is* a selection — the screen starts one in `_forward_event`, before the event reaches
any widget, so `event.stop()` never held it off — and `TouchScrollableContainer` was panning the log
on the same drag. Two controllers on one gesture: the selection reached for the pointer while the
pan moved the text out from under it, and the log shook. Selecting across a bubble with a mouse was
the report; the cause was older than the report.

**It cannot be split by device, and that is not a limitation of Textual.** A terminal speaks the
XTerm SGR mouse protocol and Termux turns a swipe into exactly the bytes a trackpad sends; no
protocol any terminal speaks carries the device, which is why `MouseEvent` has no field for it.
What the gesture is split by instead is *where it landed*:
`Screen.get_widget_and_offset_at` reports no content offset for a coordinate holding nothing
selectable, so a press on the margin beside a bubble pans and a press on text is Textual's to
select with. The pan then calls `clear_selection()` once, which drops the selection the screen
anchored on that same press — and, because the auto-scroll lives behind the same `_select_state`,
stops Textual reaching for the offset the pan is about to drive.

The cost is real and worth stating: **the pannable area is the background only.** On a wide
terminal that is most of the log, since the chat is centred and a bubble takes one side; on a
phone, a message long enough to fill the width leaves little to grab, and scrolling there is the
scrollbar, the wheel, or dragging to the edge — Textual's own select-auto-scroll carries the view
while a selection is open, which is now the only thing that moves the log during one.

**The pan was measured in the wrong frame from the day it was written, and nothing said so.**
`_drag_start_y` took `event.y`, which on a bubbled mouse event is relative to whatever descendant
the press first landed on — and the next report comes from a *different* descendant, because the
pan just moved one under the pointer. Traced: a press at `screen_y=8` recorded `2`, and five cells
of travel moved the log two, in a 0/1/0/1 limp. It reads `screen_y` now, which no scroll can
move. No test had ever asserted that dragging scrolls at all, which is how a feature stayed broken
through two rewrites; there is one now, and it fails on the old frame.

**The drag test was empty for a while.** It drove `pilot.mouse_down`/`mouse_up`, which do not
synthesise a `Click` — the app does that, from a release on the widget the press landed on — so
nothing reached the handler and the assertion held for the wrong reason. It builds the events by
hand now, and fails when the guard goes. Found by removing the guard and watching it pass.

The copy is confirmed by a **popup**, and it shows the text back rather than only saying a copy
happened: on a phone the clipboard cannot be checked without leaving the chat, so seeing the words
is the confirmation. `run_test` disables notifications by default, so every test that asserts on
`notify` proves only that it was *called* — there is now one that turns them on and looks for the
`Toast` on screen, because "it was called" is not "the user saw it".

**The gesture is not always reachable, so there is a key as well.** A phone terminal may take a
long press for its own selection menu before the application sees any of it, which is what Termux
does — pressing on the rendered text works in a mounted test, so what fails there is the gesture
arriving, not the handling. `copy_key` (default `ctrl+y`, validated like `quit_key`) copies the
message selected as the reply target: tap, then press.

**Copying takes two routes, because neither is enough alone.** Textual's own `copy_to_clipboard` is
OSC 52, an escape sequence a terminal is free to drop — Termux drops it — so `frontends/chat/clipboard.py` also
runs a **helper**: `termux-clipboard-set`, `wl-copy`, `xclip`, `xsel` or `pbcopy`, whichever the
system has. Both run every time: over SSH a helper writes the *server's* clipboard, which nobody
is looking at, and OSC 52 is what reaches the person at the keyboard. The helper is a subprocess,
so it runs in a worker rather than stopping the chat, and a failure is logged rather than raised —
the other route has already been taken, and a clipboard is never worth interrupting a conversation
for. The notification **names the routes that ran** (`Copied 3f9a1c2`, `Sent by OSC 52 + termux-clipboard-set.`)
rather than claiming the text arrived; whether it did is the terminal's business, and saying which
route was taken is what makes a silent failure diagnosable. The clipboard module imports nothing but
the standard library, so it is tested without mounting anything.

**Two of those tests run the helper for real**, with a working one put on `PATH`, because every
other test in the file replaces `clipboard.put` with a double. Those prove the callers do the
right thing and prove nothing about the thing itself — and the wiring from `copy_message` through a
worker, an executor and `subprocess.run` is exactly where a copy can be connected wrongly and still
pass a suite full of doubles. That gap was found while chasing a report of copying not working on a
phone: the environment turned out to be healthy and the whole path sound, which nothing in the
suite had ever actually shown.

Two things were built while chasing this and then removed, because neither was a feature: a
`/copy` command that answered in the conversation, and a `diagnose.sh` that asked the machine what
the terminal could do. Both were somewhere to *read a result* when a gesture, a key and a
notification can each fail silently — worth having during the hunt, not worth carrying afterwards.
What stays is the **end-to-end test** the command hosted, moved onto `ChatLog.copy_message`: that
path runs a worker, an executor and a subprocess, and every other test of it replaces the last
step.

Three things this cost, all found by measuring rather than by reading:

- **`width: auto` collapses a bubble to four cells.** `Markdown` reports no content width of its
  own, so a container that sizes to its children sizes to nothing. The width is measured in
  `ChatLog._bubble_width` instead — the widest of the header, the body's lines and the quote, plus
  the six cells the padding and border take, capped at `bubble_max_width`. A bubble is genuinely
  dynamic now (25, 38, 54, 72 in the demo), which `width: 90%` never was.
- **A cap in cells is not a width.** `max-width: 72` let a bubble reach x=74 in a 60-column window —
  past the scrollbar and past the window itself. What keeps a bubble inside is `max-width: 100%`;
  the 72 is applied in Python, where the text is measured. `bubble_margin_right` is the separate
  gap between the bubble and the scrollbar, and it needs its own assertion: without it a bubble
  still clears the scrollbar by the log's own padding, so an edge test passes either way and guards
  nothing. That was found by breaking it.
- **`Markdown` pads and margins inside what the bubble already measured.** It carries
  `padding: 0 2 0 2` of its own, four cells the bubble's width never counted, so a line measured to
  fit wrapped anyway; and every `MarkdownParagraph` carries `margin: 0 0 1 0`, which put a second
  blank row under the text on top of the bubble's own padding. The stylesheet zeroes the padding —
  fixing the cause rather than adding four to `_BUBBLE_CHROME` — and drops the trailing margin with
  `.message-body > *:last-child`, which Textual supports, so paragraphs are still separated from
  *each other*. A bubble holding one word is five rows now, not seven.
- **The input had to stop being an `Input`.** It is single-line by construction, so there was
  nowhere to put a second line. `CommandInput` is a `TextArea`: **Enter sends; Ctrl+J, or a space
  typed before Enter, opens a line** — as do Ctrl+Enter, Shift+Enter and Alt+Enter, where the
  terminal can report them — and the
  box grows with the text up to `input_max_height`. Enter is
  claimed in `_on_key` rather than by a `Binding`, because `TextArea` inserts its newline from
  inside its own key handler and a binding is never reached. Up and Down move the suggestion
  highlight while the popup is open and the cursor between lines when it is not — a multi-line
  input needs them for both, so they delegate rather than relying on a binding falling through.

**Only `ctrl+j` is guaranteed to arrive, and the other three are the same key as Enter
underneath.** `ctrl+enter`, `shift+enter` and `alt+enter` reach Textual only through the enhanced
keyboard protocol, as `CSI 13;n u` — 13 is Return and `n-1` the modifier bitmask. Textual asks
every terminal for that protocol at startup and a terminal is free not to answer; **Termux does
not**. Then the fallbacks fail in both directions at once:

| pressed | bytes a legacy terminal sends | what Textual reports |
|---|---|---|
| Enter | `CR` `0x0D` | `enter` — sends |
| **Ctrl+J** | **`LF` `0x0A`** | **`ctrl+j` — opens a line** |
| Ctrl+Enter, Shift+Enter | `CR` `0x0D` | `enter` — **sends**, loudly wrong |
| Alt+Enter | `ESC CR` | nothing at all — silently wrong |

`ctrl+j` needs no protocol because it is not a modified Return: Line Feed has been its own byte
since teletypes, and Enter's Carriage Return is a different one. That is the whole reason it works
where the rest do not, and it is why `NEWLINE_KEYS` must never be only protocol-dependent keys —
there is a test that fails if it is, and it fails on the exact shape that shipped `ctrl+enter`
alone to a phone. Pasting multi-line text works regardless of any of this.

These are deliberately *not* in `_validate_key`'s swallowed list: that list is for keys that can
never work, and three of these four do, on a terminal that answers. One test carries both tables
above and names each degradation, because each is reported as a different bug — "it sends" and
"nothing happens" — and `pilot.press` synthesises the key name directly, so without it the suite
proves the handling and nothing at all about the wire.

**And a way in that needs no key at all: a character before Enter.** The escape is a *character*,
and Enter is the key everyone has, so nothing about it can be swallowed by a terminal.
`CommandInput._open_line_at_the_escape` consumes it and opens the line instead of sending. Claude
Code ships this too, alongside the same `ctrl+j` — independent confirmation of both, arrived at
from the bytes here and found in its docs afterwards; it ships no `ctrl+enter` at all.

**The default is a space, not the backslash Claude Code uses.** Ending a line with a space and
carrying on is what continuing already *feels* like: the gesture is the intention rather than a
code for it, which is the whole difference between a shortcut you remember and one you don't.
`build_chat_session(newline_escape=…)` takes any single character, or `None` to turn it off —
`validate_escape` refuses anything else, and refuses `"\n"` outright because the escape is looked
for on the cursor's own line, which never holds a newline, so it could only ever be a silent
nothing.

The check is anchored to the **cursor**, not to the end of the text, and that is not incidental: it
is the only way left to send a message that really does end in the escape — move off the end, and
Enter sends. A test says so, and the `text.endswith()` version passes the first escape test and
fails that one. With a space the cost is invisible anyway, since `submit()` strips what it sends.

`None` has no branch of its own, deliberately: no character equals it, so the comparison already
never fires. An early return for it was written, and then deleted — nothing could be broken to
make a test notice it, which is this repository's definition of code that is not earning its
place.

**Four `ctrl` combos are not keys at all**, and `_validate_key` now refuses them. A terminal sends
one byte for `ctrl+h` and for Backspace alike, so Textual reports `backspace` and a `ctrl+h`
binding never fires — which is exactly the silent nothing that validator exists to prevent, and it
was shipped as the demo's own quit key until Termux proved it. The same holds for `ctrl+i`/Tab,
`ctrl+m`/Enter and `ctrl+[`/Escape. The list is *derived* from Textual's `ANSI_SEQUENCES_KEYS`
rather than written out here, so it cannot drift from what Textual actually does; the demo quits
with `ctrl+g` now.

## The boundaries something checks

`tests/test_architecture.py` is not documentation, it is enforcement — a boundary nothing checks
is a boundary that rots. It parses the core modules and fails if:

- `textual` appears in their imports, or `openai`, `sqlalchemy`, `httpx`, `mcp`, `fastmcp`;
- anything but the presentation layer imports Textual;
- the session imports the app;
- **a layer imports one above it** — the framework anything but the framework, a part a
  kit, a specialization or another part's domain, a kit a specialization, a
  specialization another one — or a part imports a library, or a file or folder at the
  root of the package belongs to no layer;
- **any Textual subclass of ours takes a name that is a method on its Textual parent** — whether
  it assigns it, or is *granted* it;
- **a lazily resolved name loses its type** — every entry in `_BEHIND_AN_EXTRA` needs a matching
  import under `if TYPE_CHECKING`, or PEP 562 hands a consumer's mypy `Any` and the `py.typed` this
  package ships means nothing for it;
- **`import chatinho` needs one of the batteries** — a subprocess imports it with `textual`,
  `openai`, `sqlalchemy`, `mcp` and `fastmcp` all blocked, and each of the lazy names has to
  report its own extra;
- **`docs/SPEC.md` disagrees with the hook constants** — its summary table has to name the same
  nineteen, with the same demanded method and the same grants, and each one has to have its own
  section. A spec nothing checks is a spec that rots, so adding a hook without documenting it
  fails the suite. Both halves were proved by breaking them.

That last one has bitten twice. `id` is a validated property on `DOMNode` and at least raised.
`_context` is `MessagePump`'s own context manager: shadowing it stopped the widget's message loop
with no error at all, and the only symptom was the suite going from six seconds to a timeout.
Setting `self.title` or `self.value` is ordinary use, so properties are not flagged — only the
silent case.

The grants half was added after a third near-miss: `ChatFrontend` was granted `run`, which is Textual's
own `App.run()` — the documented way to start the app. mypy caught it because the class annotates
its grants; one that did not would have shipped it. The grant is called `invoke` now.

## Packaging: the core installs nothing

`dependencies = []`. `ChatSession`, the nineteen hooks, `HelpCommand`, `TestCommand`, `SimpleRouter`,
`HiveBackend` and the workspaces import nothing but the standard library — which the fitness tests already
enforced, so the packaging now says it too. Workspaces need `git` when a provider starts, never at
import. Twelve names live behind an extra and are resolved on first use with PEP 562 `__getattr__`:

| name | extra | brings |
|---|---|---|
| `ChatFrontend`, `ChatStyle` | `chatinho[tui]` | `textual` |
| `McpFrontend`, `McpConnector` | `chatinho[mcp]` | `fastmcp` (4.0+, on the official `mcp` SDK) |
| `build_chat_session`, `build_mcp_session` | `chatinho[tui,mcp]` | both |
| `OpenAIConnector`, `LLMRouter` | `chatinho[openai]` | `openai` |
| `BasicAgentConnector` | `chatinho[langchain]` | `langchain`, `langchain-openai` (langgraph with them) |
| `DatabaseBackend` | `chatinho[sql]` | `sqlalchemy` |
| `WorkspaceBackend`, `DeepAgentConnector` | `chatinho[deepagents]` | `deepagents` and `langchain-openai`; deepagents needs `langchain` 1.4.9+ and always brings `langchain-anthropic` and `langchain-google-genai` |

**The hive is the one battery that is not a name.** `chatinho[hive]` (FastAPI, uvicorn,
SQLAlchemy) is the server, `chatinho.hive` and the `chatinho-hive` command; nothing in `chatinho`
resolves to it, and importing `chatinho.hive` without it is an `ImportError` naming the extra. A
chat talks to a hive with `HiveBackend`, which needs nothing, so the extra goes where the server
runs and nowhere else.

`chatinho[mcp]` brings pydantic, starlette and uvicorn with it, so it is the heavy one — on Termux
especially, and `chatinho[langchain]` brings langgraph. `chatinho[deepagents]` is heavier than
`langchain` and kept apart from it for that reason; `setup.sh` does not sync it on Termux. `chatinho[all]` is all of them; `chatinho[dev]` is those plus pytest, ruff and mypy, which is what CI
installs and what `setup.sh` syncs. A missing extra raises an `ImportError` that names it, rather
than surfacing as somebody else's `ModuleNotFoundError`.

`setup.sh` runs `uv sync --extra dev` explicitly: with no runtime dependencies left, whether a bare
`uv sync` puts the test tools in `.venv` depends on which uv you have.

**Not on PyPI** (checked: 404), and **there are no release tags**. Consumers install from git —
`pip install "chatinho @ git+https://github.com/lcmonteiro/chatinho.git"` — pinning a commit sha,
which is what the README documents because a `@v0.1.0` would not resolve. The wheel ships
`py.typed`, verified by building it and reading the archive.

## Public API

`__init__.py` exports 92 names: `build_chat_session`, `build_mcp_session`, `ChatSession`, `ChatMessage`,
`MessageID`, `Attachment`, `Reply`, `ReplyStatus`, `Secret`, `LOCAL`, `TOOL`, `SELF`, `Query`; the traces (`ChatTrace`,
`TraceID`, `TraceState`, `TRACE_TEXT_LIMIT`); the declaring machinery
(`connector`, `tool`, `frontend`, `backend`, `require`, `hooks_of`, `options_of`, `declares`,
`declared_id`, `name_of`, `Hook`); the nineteen `Hook*` constants and `NoWorkspaceProvider`; the grant
protocols (`Say`, `Ask`, `Invoke`, `Context`, `Peers`, `Commands`, `Locate`, `WorkspaceGrant`, `Trace`); the
workspaces (`Workspace`, `WorkspaceView`, `operation`, `operations_of`, `Lines`, `Match`, `Matches`,
`GitWorktrees`, `WorkspaceBackend`); and the batteries
(`OpenAIConnector`, `BasicAgentConnector`, `DeepAgentConnector`, `DatabaseBackend`, `HiveBackend`,
`HiveUnavailable`, `ChatFrontend`, `ChatStyle`, `McpFrontend`,
`McpConnector`, `HelpCommand`, `TestCommand`, `WorkspaceCommand`, `SimpleRouter`, `LLMRouter`), with the keys and endpoints (`Endpoint`, `KeySource`,
`KeyUnavailable`, `Env`, `DotEnv`, `File`, `Keyring`, `Command`, `Literal`, `Chain`, `key`).

**Both frontends are public, and both have a builder.** `ChatFrontend` (in `chatinho.frontends.chat`)
and `McpFrontend` (in `chatinho.frontends.mcp`) take no session: either can be passed to
`ChatSession(frontend=...)` by hand, and `build_chat_session` / `build_mcp_session` in `builder.py`
do exactly that, more conveniently. `builder.py` imports both frontends at the top, so the builders
need both extras — `chatinho[tui,mcp]` — while each frontend needs only its own. The lazy table
lists every `(extra, library)` pair a name needs, and a missing one names them all.

`build_chat_session` returns a `ChatSession`, so a consumer's mypy sees the whole surface `ChatSession`
promises — which is also why the `TYPE_CHECKING` block in `__init__.py` matters: without it the
lazy `__getattr__` hands them `Any` instead.

For a chat without a terminal, build a `ChatSession` and attach your own presentation —
`examples/hooks.py` does exactly that, and `tests/test_examples.py` drives every demo's `parts()`
the same way, with a stubbed model.

`ChatSession`'s own public surface is seven members: `run`, `add_connector`, `add_command`, `start`,
`close`, `id_of`, `forget`. `run()` is the entry point for a program whose job *is* the chat;
`start`/`close` are for driving it from inside a loop you already own.
Everything about the conversation is reached by declaring a hook — which is what
[`docs/SPEC.md`](docs/SPEC.md) specifies, hook by hook.

---

## Workflow

```bash
./setup.sh    # idempotent; auto-installs uv (handles Termux via pkg), creates .venv, uv sync
./run.sh      # runs examples/assistant.py (calls setup.sh first if .venv is missing; needs OPENAI_API_KEY)
```

Both scripts resolve paths relative to their own location, so they work from any cwd.

**On Termux, `setup.sh` syncs `--extra tui` rather than `--extra dev`, and that is not a
preference.** PyPI ships no aarch64-Android wheel for `ruff`, nor for `openai`'s `pydantic-core`
— both are Rust — so `--extra dev` on a phone is not an install at all: it is uv handing them to
maturin and cargo to compile there. That is slow when it works, and when the cargo registry holds
a half-extracted crate it fails outright with `failed to open …/.cargo-ok: File exists`, which
reads like a chatinho problem and is not one. `tui` is textual and its pure-Python wheels, which
is the whole of what `run.sh` needs. `CHATINHO_EXTRA=dev bash setup.sh` overrides it for a phone
with a working cargo, and `CHATINHO_EXTRA` works the other way round too on a desktop.

`UV` may be pre-set to point the script at a particular uv, which is also how the Termux branch is
exercised off a phone: a stub on `PREFIX` and a stub uv show which extra each platform picks.

**Requires Python >= 3.12.** Many sandboxes default `python3` to 3.11, where the install fails
with `Package 'chatinho' requires a different Python`. Use `python3.12` explicitly if so.

The three checks CI runs (`.github/workflows/tests.yml`), all from the repo root. CI installs
with `uv sync --locked --extra dev` from the committed `uv.lock`, so a `pyproject.toml` change
needs `uv lock` beside it or CI fails:

```bash
ruff check src tests examples
mypy src/chatinho examples
pytest -q
```

The examples are type-checked because `examples/hooks.py` is `docs/SPEC.md` made executable, and
an example that passes the wrong type teaches it to everyone who copies it.

**New behavior is planned with specworks first.** The library is eleven capabilities, registered
in `.specworks/config.yml`, each with a living spec next to its code (`<path>/docs/spec.md`,
`requirements.md`, `design.md`); `docs/architecture.md` draws them. A change goes through
`/specworks-refine` → `/specworks-specify` → `/specworks-build` → `/specworks-done`, one at a time,
in `.specworks/changes/active/`, and its close folds its delta specs into the living ones. Never
edit a living spec by hand: close writes it. Tests carry `# @ac AC-…` and code `# @req REQ-…`;
tags are scanned in `tests/**/*.py` and `src/**/*.py` only. A change with no behaviour change
(docs, tooling) is marked `specworks skip-specs`. The review gate runs only the touched
capabilities' tests (`tests/<capability>/`), and validate the whole suite. Artifacts are written
in English. `docs/SPEC.md` stays the reference for the hooks, checked against the code.

`pyproject.toml` sets `asyncio_mode = "auto"`: every peer is a coroutine, so every test that
drives one is too, and marking each of them would be noise.

---

## Conventions

Inherited from the monorepo's `python/CONTEXT.md`:

- **`uv` for everything** — `uv venv`, `uv sync`, `uv add`. Never bare `pip install` or stdlib `venv`.
- `from typing import List, Optional, Dict` — **not** PEP 585/604 builtins (`list[str]`, `str | None`).
- No `from __future__ import annotations`.
- `%`-style logging args, never f-strings: `logger.warning("Skipping %r: %s", record, exc)`.
- Align `:` and `=` in blocks of related assignments, dataclass fields, and kwargs.
- Google-style docstrings (`Args`, `Returns`, `Raises`). One that spans more than one line opens
  with `"""` alone on its line and starts the text on the next; a one-line docstring stays on one.
- Catch specific exceptions, never bare `except:`.

Chatinho's deliberate divergences, set in `pyproject.toml` — **don't "fix" these**:

- `line-length = 110` (the monorepo standard is 100).
- `select = ["E", "F"]`, `ignore = ["E203", "E221"]` — specifically so `ruff format` won't fight
  the column-aligned style the codebase uses. The comment in `pyproject.toml` says so.

The connectors still log with f-strings, inherited from the monorepo — the conventions are the
target, not a description of every line.

---

## Provenance

Extracted from `lcmonteiro/mcking-codespace` at `python/chatinho`. **The monorepo copy still
exists** and the two have diverged substantially; the monorepo also still has its own
`.github/workflows/chatinho-tests.yml`.

The UI half of the old `ChatFrontend` had been deleted in the monorepo by `dbcd6bc` and never re-added;
it was recovered from `7c61e3b`, the last fully green commit, and has since been rewritten twice —
once to split Textual out of the use cases, and once to replace the vocabulary with the three verbs
above. Little of the recovered code survives, but nothing was lost to get here.

Adaptations for the standalone layout, in `48fa4c6`: `pyproject.toml` URLs, a root-level CI
workflow replacing the monorepo's `working-directory` and path filters, and a path reference in
`examples/README.md`. `run.sh` and `setup.sh` needed no changes.

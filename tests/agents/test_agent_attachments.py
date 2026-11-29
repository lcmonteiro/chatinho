"""
An agent sees the files its question came with, and the files a peer's answer links.

The files go to a real backend (``DatabaseBackend``, which links them as
``file://``) or to one of the test's own that answers with a plain path, as
``HiveBackend`` does; the model is scripted (``fakes.agent``).
"""

import asyncio
from typing import Dict, List, Optional, Tuple

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from chatinho import Attachment, BasicAgentConnector, DatabaseBackend, HookAnswer, HookKeep, HookLink
from chatinho import MessageID, Reply, backend, connector, require
from chatinho.routers import SimpleRouter
from chatinho.session import ChatSession
from chatinho.support.kits.agent.attachments import ATTACHMENT_SHOWN
from chatinho.support.parts.attachments import linked_names, read_link

from conftest import Driver, driven
from fakes.agent import calls, fake, question, says, this_run


@backend("files")
@require(HookKeep)
@require(HookLink)
class PathBackend:
    """Keeps attachments in memory and links each as a plain local path, as HiveBackend does."""

    def __init__(self, folder) -> None:
        self.folder = folder
        self.kept   : Dict[Tuple[str, str], bytes] = {}

    async def keep(self, msg_id: MessageID, attachments) -> None:
        for item in attachments:
            self.kept[(str(msg_id), item.name)] = item.data

    async def link(self, msg_id: MessageID, name: str) -> Optional[str]:
        data = self.kept.get((str(msg_id), name))
        if data is None:
            return None
        path = self.folder / ("%s-%s" % (msg_id.hex, name))
        path.write_bytes(data)
        return str(path)


def _sent(model) -> List[BaseMessage]:
    return model.sent[-1]


# @ac AC-AGENT-014.1
async def test_a_text_file_is_in_the_question():
    model = fake(says("It has two rows."))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent], backend=DatabaseBackend("sqlite:///:memory:"))
    csv   = Attachment("data.csv", "text/csv", b"a,b\n1,2\n3,4\n")
    reply = await view.ask(agent.peer_id, "How many rows has [the data](data.csv)?", attachments=[csv])
    await session.close()
    assert reply.text == "It has two rows."
    shown = question(_sent(model))
    assert shown.startswith("How many rows has [the data](data.csv)?")
    assert '<attachment name="data.csv" type="text/csv">\na,b\n1,2\n3,4\n</attachment>' in shown


# @ac AC-AGENT-014.2
async def test_a_plain_path_is_read_too(tmp_path):
    model = fake(says("ok"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent], backend=PathBackend(tmp_path))
    await view.ask(agent.peer_id, "Read [notes](notes.md).",
                   attachments=[Attachment("notes.md", "text/markdown", b"# Plan\n")])
    await session.close()
    assert "# Plan" in question(_sent(model))


# @ac AC-AGENT-014.3
async def test_a_file_that_is_not_text_is_named():
    model = fake(says("A picture."))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent], backend=DatabaseBackend("sqlite:///:memory:"))
    png   = b"\x89PNG\r\n\x1a\n\x00\x00\xff\xfe"
    await view.ask(agent.peer_id, "What is [this](chart.png)?",
                   attachments=[Attachment("chart.png", "image/png", png)])
    await session.close()
    shown = question(_sent(model))
    assert '<attachment name="chart.png" type="image/png" bytes="%d">not text' % len(png) in shown
    assert "PNG" not in shown


# @ac AC-AGENT-014.4
async def test_no_file_no_tool_and_the_question_as_it_was():
    model = fake(says("ok"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent], backend=DatabaseBackend("sqlite:///:memory:"))
    await view.ask(agent.peer_id, "See [missing](gone.txt) and [the docs](https://example.org/a.txt).")
    await session.close()
    assert question(_sent(model)) == "See [missing](gone.txt) and [the docs](https://example.org/a.txt)."
    assert not any("read_attachment" in bound for bound in model.tools)


def _reads(**args):
    """A script that calls read_attachment with *args* once a run, then answers with what it read."""
    def script(messages: List[BaseMessage]) -> AIMessage:
        results = [m for m in this_run(messages) if isinstance(m, ToolMessage)]
        if not results:
            return AIMessage(content="", tool_calls=[{"name": "read_attachment", "args": args, "id": "r1"}])
        return AIMessage(content=str(results[-1].content))
    return script


# @ac AC-AGENT-014.5
async def test_a_long_file_is_cut_and_read_on():
    lines = ["line %05d %s\n" % (n, "x" * 80) for n in range(1, 1001)]
    big   = "".join(lines).encode()
    kept  = ATTACHMENT_SHOWN // len(lines[0])
    model = fake(_reads(name="log.txt", start=kept + 1, count=2))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent], backend=DatabaseBackend("sqlite:///:memory:"))
    reply = await view.ask(agent.peer_id, "Summarise [the log](log.txt).",
                           attachments=[Attachment("log.txt", "text/plain", big)])
    await session.close()
    shown = question(model.sent[0])
    assert len(shown) < ATTACHMENT_SHOWN + 500
    assert "[cut after line %d of 1000; read on with read_attachment(name='log.txt', start=%d)]" \
        % (kept, kept + 1) in shown
    assert "read_attachment" in model.tools[-1]
    assert reply.text == "[log.txt, lines %d-%d of 1000, more follow]\n%s" % (
        kept + 1, kept + 2, "".join(lines[kept:kept + 2]))


# @ac AC-AGENT-014.6
async def test_a_remembered_file_can_be_read_again():
    model = fake(says("noted"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent], backend=DatabaseBackend("sqlite:///:memory:"))
    await view.ask(agent.peer_id, "Keep [the plan](plan.md).",
                   attachments=[Attachment("plan.md", "text/markdown", b"step one\nstep two\n")])
    model.script = _reads(name="plan.md", start=2)
    reply = await view.ask(agent.peer_id, "What is the plan's second line?")
    model.script = _reads(name="other.md")
    missing = await view.ask(agent.peer_id, "And other.md?")
    await session.close()
    assert reply.text == "[plan.md, lines 2-2 of 2]\nstep two\n"
    assert missing.text == "no attached file is called 'other.md'"


# @ac AC-AGENT-014.7
def test_reading_links(tmp_path):
    path = tmp_path / "a.txt"
    path.write_bytes(b"hi")
    assert read_link(path.as_uri()) == b"hi"
    assert read_link(str(path)) == b"hi"
    assert read_link("https://example.org/a.txt") is None
    assert read_link("a.txt") is None
    assert read_link(str(tmp_path / "missing")) is None
    assert read_link(None) is None
    assert linked_names("[a](a.txt) [b](<my%20b.md>) [c](https://x.org/c) [a](a.txt) [d](#d)") == \
        ["a.txt", "my b.md"]


# === The files a peer's answer links ================================================


@connector("coder")
@require(HookAnswer)
class Coder:
    """Answers every question with *reply*, or with ``replies[question]`` when the question is a key."""

    def __init__(self, reply: Optional[Reply] = None, replies: Optional[Dict[str, Reply]] = None,
                 wait: float = 0.0) -> None:
        self.reply   = reply
        self.replies = replies or {}
        self.wait    = wait

    async def answer(self, msg) -> Optional[Reply]:
        if self.wait:
            await asyncio.sleep(self.wait)
        return self.replies.get(msg.text, self.reply)


def _tool_results(model) -> List[str]:
    """What the tools returned in the last run the model was called for, in order."""
    return [str(m.content) for m in this_run(model.sent[-1]) if isinstance(m, ToolMessage)]


def _asks(tool: str, question_text: str):
    """A script that calls *tool* once a run, then answers ``done``."""
    return calls(tool, then=lambda result: "done", question=question_text)


async def _with_files(agent, view) -> None:
    """Asks *agent* once with a file, so it has ``read_attachment`` from its next run."""
    await view.ask(agent.peer_id, "Keep [a note](note.md).",
                   attachments=[Attachment("note.md", "text/markdown", b"a note\n")])


# @ac AC-AGENT-015.1
async def test_an_answers_text_file_is_in_the_tool_result():
    csv   = Attachment("report.csv", "text/csv", b"a,b\n1,2\n")
    coder = Coder(Reply("here is [the report](report.csv)", (csv,)))
    model = fake(_asks("ask_coder", "the report?"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent, coder], backend=DatabaseBackend("sqlite:///:memory:"))
    await view.ask(agent.peer_id, "Get the report from coder.")
    await session.close()
    assert _tool_results(model) == [
        'here is [the report](report.csv)\n\n'
        '<attachment name="report.csv" type="text/csv">\na,b\n1,2\n</attachment>']


# @ac AC-AGENT-015.2
async def test_an_answers_file_that_is_not_text_is_named():
    png   = b"\x89PNG\r\n\x1a\n\x00\x00\xff\xfe"
    coder = Coder(Reply("drawn: [chart](chart.png)", (Attachment("chart.png", "image/png", png),)))
    model = fake(_asks("ask_coder", "a chart?"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent, coder], backend=DatabaseBackend("sqlite:///:memory:"))
    await view.ask(agent.peer_id, "Get a chart from coder.")
    await session.close()
    [result] = _tool_results(model)
    assert result.startswith("drawn: [chart](chart.png)")
    assert '<attachment name="chart.png" type="image/png" bytes="%d">not text' % len(png) in result
    assert "PNG" not in result


# @ac AC-AGENT-015.3
async def test_an_answer_with_no_file_reads_as_before():
    coder = Coder(replies={
        "missing?" : Reply("see [missing](gone.txt)"),
        "plain?"   : Reply("just text"),
        "broken?"  : Reply("quota exceeded", status="error"),
    })
    model = fake(_asks("ask_coder", "missing?"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent, coder], backend=DatabaseBackend("sqlite:///:memory:"))
    found : List[List[str]] = []
    for asked in ("missing?", "plain?", "broken?"):
        model.script = _asks("ask_coder", asked)
        await view.ask(agent.peer_id, "Ask coder %s" % asked)
        found.append(_tool_results(model))
    await session.close()
    assert found == [["see [missing](gone.txt)"], ["just text"], ["error: quota exceeded"]]
    assert not any("read_attachment" in bound for bound in model.tools)


def _big_log() -> Tuple[List[str], bytes, int]:
    lines = ["line %05d %s\n" % (n, "x" * 80) for n in range(1, 1001)]
    return lines, "".join(lines).encode(), ATTACHMENT_SHOWN // len(lines[0])


# @ac AC-AGENT-015.4
async def test_an_answers_long_file_is_cut_and_read_on():
    lines, big, kept = _big_log()
    coder = Coder(Reply("the [log](log.txt)", (Attachment("log.txt", "text/plain", big),)))

    def script(messages: List[BaseMessage]) -> AIMessage:
        results = [m for m in this_run(messages) if isinstance(m, ToolMessage)]
        if not results:
            return AIMessage(content="", tool_calls=[
                {"name": "ask_coder", "args": {"question": "the log?"}, "id": "a1"}])
        if len(results) == 1:
            return AIMessage(content="", tool_calls=[
                {"name": "read_attachment", "args": {"name": "log.txt", "start": kept + 1, "count": 2},
                 "id": "r1"}])
        return AIMessage(content=str(results[-1].content))

    model = fake(says("noted"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent, coder], backend=DatabaseBackend("sqlite:///:memory:"))
    await _with_files(agent, view)
    model.script = script
    reply = await view.ask(agent.peer_id, "Summarise coder's log.")
    await session.close()
    shown = _tool_results(model)[0]
    assert shown.startswith("the [log](log.txt)")
    assert len(shown) < ATTACHMENT_SHOWN + 500
    assert "[cut after line %d of 1000; read on with read_attachment(name='log.txt', start=%d)]" \
        % (kept, kept + 1) in shown
    assert reply.text == "[log.txt, lines %d-%d of 1000, more follow]\n%s" % (
        kept + 1, kept + 2, "".join(lines[kept:kept + 2]))


# @ac AC-AGENT-015.5
async def test_an_answers_long_file_cut_before_the_tool_exists():
    _, big, kept = _big_log()
    coder = Coder(Reply("the [log](log.txt)", (Attachment("log.txt", "text/plain", big),)))
    model = fake(_asks("ask_coder", "the log?"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent, coder], backend=DatabaseBackend("sqlite:///:memory:"))
    await view.ask(agent.peer_id, "Get coder's log.")
    await session.close()
    [shown] = _tool_results(model)
    assert shown.startswith("the [log](log.txt)")
    assert "[cut after line %d of 1000]" % kept in shown
    assert "read_attachment" not in shown


# @ac AC-AGENT-015.6
async def test_a_run_reads_only_its_own_answers_files():
    coder = Coder(replies={
        "A": Reply("here [a](a.txt)", (Attachment("a.txt", "text/plain", b"alpha\n"),)),
        "B": Reply("here [b](b.txt)", (Attachment("b.txt", "text/plain", b"beta\n"),)),
    }, wait=0.1)

    def script(messages: List[BaseMessage]) -> AIMessage:
        run     = this_run(messages)
        mine    = "A" if "run A" in str(run[0].content) else "B"
        own     = mine.lower() + ".txt"
        other   = ("b" if mine == "A" else "a") + ".txt"
        results = [str(m.content) for m in run if isinstance(m, ToolMessage)]
        steps   = [("ask_coder", {"question": mine}),
                   ("read_attachment", {"name": other}),
                   ("read_attachment", {"name": own})]
        if len(results) < len(steps):
            name, args = steps[len(results)]
            return AIMessage(content="", tool_calls=[
                {"name": name, "args": args, "id": "%s%d" % (mine, len(results))}])
        return AIMessage(content=" || ".join(results[1:]))

    model = fake(says("noted"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent, coder], backend=DatabaseBackend("sqlite:///:memory:"))
    await _with_files(agent, view)
    model.script = script
    a, b = await asyncio.gather(view.ask(agent.peer_id, "This is run A."),
                                view.ask(agent.peer_id, "This is run B."))
    await session.close()
    assert a.text == "no attached file is called 'b.txt' || [a.txt, lines 1-1 of 1]\nalpha\n"
    assert b.text == "no attached file is called 'a.txt' || [b.txt, lines 1-1 of 1]\nbeta\n"


# @ac AC-AGENT-015.6
async def test_a_later_run_cannot_read_an_earlier_runs_answer_file():
    coder = Coder(Reply("here [b](b.txt)", (Attachment("b.txt", "text/plain", b"beta\n"),)))
    model = fake(_asks("ask_coder", "B"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent, coder], backend=DatabaseBackend("sqlite:///:memory:"))
    await view.ask(agent.peer_id, "Get b from coder.")
    model.script = _reads(name="b.txt")
    later = await view.ask(agent.peer_id, "Read b.txt again.")
    await session.close()
    assert "read_attachment" in model.tools[-1]
    assert later.text == "no attached file is called 'b.txt'"


class AnsweringDriver(Driver):
    """The driver, answering every question put to the user with *reply*."""

    def __init__(self, reply: Reply) -> None:
        super().__init__()
        self.reply = reply

    async def answer(self, msg) -> Optional[Reply]:
        self.asked.append(msg)
        return self.reply


# @ac AC-AGENT-015.7
async def test_the_users_answer_shows_its_file_too():
    notes   = Attachment("notes.md", "text/markdown", b"# Notes\nbuy milk\n")
    view    = AnsweringDriver(Reply("here: [notes](notes.md)", (notes,)))
    asking  = _asks("ask_user", "your notes?")

    def script(messages: List[BaseMessage]) -> AIMessage:
        # The user's answer is a say the agent also hears: only the question asks the user.
        if question(messages) == "Ask me for my notes.":
            return asking(messages)
        return AIMessage(content="ok")

    model   = fake(script)
    agent   = BasicAgentConnector("analyst", model, ask_user=True)
    session = ChatSession(frontend=view, connectors=[agent], backend=DatabaseBackend("sqlite:///:memory:"),
                          router=SimpleRouter())
    await session.start()
    await view.ask(agent.peer_id, "Ask me for my notes.")
    await session.close()
    [shown] = [str(m.content) for m in this_run(next(
        s for s in reversed(model.sent) if question(s) == "Ask me for my notes."))
        if isinstance(m, ToolMessage)]
    assert shown.startswith("here: [notes](notes.md)")
    assert '<attachment name="notes.md" type="text/markdown">\n# Notes\nbuy milk\n</attachment>' in shown


# @ac AC-AGENT-014.8
async def test_an_answers_file_gives_the_tool_from_the_next_run():
    coder = Coder(Reply("see [it](it.txt)", (Attachment("it.txt", "text/plain", b"it\n"),)))
    model = fake(_asks("ask_coder", "it?"))
    agent = BasicAgentConnector("analyst", model)
    session, view = await driven(connectors=[agent, coder], backend=DatabaseBackend("sqlite:///:memory:"))
    await view.ask(agent.peer_id, "Get it from coder.")
    first = list(model.tools)
    model.script = says("ok")
    await view.ask(agent.peer_id, "And now?")
    await session.close()
    assert first and not any("read_attachment" in bound for bound in first)
    assert "read_attachment" in model.tools[-1]

"""
The files a question came with, or a peer's answer, as the agent reads them: inlined, and ``read_attachment``.

A message never carries its files: its text links each by name and ``locate``
says where the backend keeps it. Before a run, the peer reads back every file
the question links; one that is text is put in the question the model is sent,
whole or up to :data:`ATTACHMENT_SHOWN` characters, and one that is not is
named with its type and size. The files a peer's answer links are read the
same way, under the id ``ask`` returned, and shown after the answer's text.
``read_attachment`` reads any line window of a file the question, an answer the
run got, or a message the agent remembers, links.
"""

import asyncio
import mimetypes
from dataclasses import dataclass
from typing import Any, List, Optional

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool

from ....message import ChatMessage, Reply
from ...parts.attachments import linked_names, read_link
from ...parts.memory import earlier

#: How many characters of a text file the question shows the model; ``read_attachment`` reads the rest.
ATTACHMENT_SHOWN : int = 20000

#: How many lines ``read_attachment`` reads when it is not told.
READ_LINES : int = 400

#: Where a run's configuration carries the question, for ``read_attachment``.
QUESTION_KEY = "chatinho_question"

#: Where a run's configuration carries the answers with files the run got, a ``List[ChatMessage]``.
ANSWERS_KEY : str = "chatinho_answers"

#: Where a run's configuration carries whether the run has ``read_attachment``, a ``bool``.
CAN_READ_KEY : str = "chatinho_can_read"


@dataclass(frozen=True)
class Attached:
    """
    One file a message links, read back.

    Attributes:
        name: The name the message links it by.
        media_type: What it most likely holds, from its name.
        data: Its bytes.
    """

    name       : str
    media_type : str
    data       : bytes

    @property
    def text(self) -> Optional[str]:
        """Its content as text, or None when it is not UTF-8 text."""
        try:
            decoded = self.data.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return None if "\x00" in decoded else decoded


# @req REQ-AGENT-014
async def read_attached(peer: Any, msg: ChatMessage, only: Optional[str] = None) -> List[Attached]:
    """
    The files *msg* links that the backend gives back, in the order linked; only *only* when given.

    Nothing without a ``locate`` grant; a name the backend has nothing for is
    left out. The reads go to a thread.
    """
    locate = getattr(peer, "locate", None)
    if locate is None:
        return []
    found : List[Attached] = []
    for name in linked_names(msg.text):
        if only is not None and name != only:
            continue
        data = await asyncio.to_thread(read_link, await locate(msg.id, name))
        if data is not None:
            found.append(Attached(name, mimetypes.guess_type(name)[0] or "application/octet-stream", data))
    return found


# @req REQ-AGENT-014
# @req REQ-AGENT-015
def inlined(files: List[Attached], can_read: bool = True) -> str:
    """
    What the question adds for *files*: each text file's content, and what any other one is.

    Args:
        files: The files read back.
        can_read: Whether the run has ``read_attachment``; when it has not, a
            cut file's note says where it was cut without naming the tool
            (REQ-AGENT-015).

    Returns:
        str: The ``<attachment>`` elements, joined by a blank line.
    """
    parts : List[str] = []
    for f in files:
        text = f.text
        if text is None:
            parts.append('<attachment name="%s" type="%s" bytes="%d">not text; it cannot be shown'
                         '</attachment>' % (f.name, f.media_type, len(f.data)))
            continue
        lines = _lines(text)
        kept, size = 0, 0
        while kept < len(lines) and size + len(lines[kept]) <= ATTACHMENT_SHOWN:
            size += len(lines[kept])
            kept += 1
        body = "".join(lines[:kept])
        if kept < len(lines) and can_read:
            body += ("[cut after line %d of %d; read on with read_attachment(name=%r, start=%d)]\n"
                     % (kept, len(lines), f.name, kept + 1))
        elif kept < len(lines):
            # REQ-AGENT-015: the run has no read_attachment yet, so the note names no tool.
            body += "[cut after line %d of %d]\n" % (kept, len(lines))
        parts.append('<attachment name="%s" type="%s">\n%s</attachment>'
                     % (f.name, f.media_type, body if body.endswith("\n") else body + "\n"))
    return "\n\n".join(parts)


# @req REQ-AGENT-015
# @req REQ-AGENT-014
async def answer_files(peer: Any, reply: Reply, at: int, config: RunnableConfig) -> str:
    """
    What an ``ask_`` tool adds after the answer: the files the answer's text links.

    Reads them under ``reply.id`` (nothing when it is None), records the answer
    in the run's :data:`ANSWERS_KEY` list and gives the peer ``read_attachment``
    from its next run. Implements REQ-AGENT-015 and REQ-AGENT-014.

    Args:
        peer: The agent that asked.
        reply: What ``ask`` returned.
        at: The id of the peer that answered.
        config: The run's configuration.

    Returns:
        str: The files as :func:`inlined` shows them; ``""`` when the answer
        links nothing the backend has.
    """
    if reply.id is None:
        return ""
    answer = ChatMessage(id=reply.id, text=reply.text, frm=at)
    files  = await read_attached(peer, answer)
    if not files:
        return ""
    # From the next run on, the agent has read_attachment, as after a question with a file.
    peer._has_files = True
    configurable = config.get("configurable") or {}
    answers      = configurable.get(ANSWERS_KEY)
    if isinstance(answers, list):
        answers.append(answer)
    can_read = bool(configurable.get(CAN_READ_KEY, False))
    # Decoding and splitting a large file is not for the loop: it goes to a thread.
    return await asyncio.to_thread(inlined, files, can_read)


# @req REQ-CONN-017
# @req REQ-AGENT-015
def remembered(peer: Any, question: ChatMessage) -> List[ChatMessage]:
    """
    What the agent's ``memory`` selects, without its own tool asks and the answers to them.

    What it asked through its tools, and the answers to that, are not the
    conversation: they were the work of answering it. ``_history`` leaves them
    out of what the model is given, and ``read_attachment`` out of where it
    looks, so an answer's files are read only by the run that asked.

    Args:
        peer: The agent remembering.
        question: The message being answered.

    Returns:
        List[ChatMessage]: Oldest first.
    """
    found = earlier(peer.context, peer.memory, question)
    me    = getattr(peer, "peer_id", None)
    asked = {m.id for m in found if m.frm == me and m.to is not None and m.reply_to is None}
    return [m for m in found if m.id not in asked and m.reply_to not in asked]


# @req REQ-AGENT-014
# @req REQ-AGENT-015
def read_attachment_tool(peer: Any) -> StructuredTool:
    """``read_attachment``: a line window of a file the question, an answer, or a memory links."""

    async def read_attachment(name: str, start: int = 1, count: int = READ_LINES,
                              *, config: RunnableConfig) -> str:
        configurable = config.get("configurable") or {}
        question     = configurable.get(QUESTION_KEY)
        if not isinstance(question, ChatMessage):
            return "no question is being answered"
        # The question, then this run's own answers newest first, then memory without the
        # agent's own tool asks and their answers: another run's answers are in its own
        # configuration, never in this one.
        answers    = [m for m in configurable.get(ANSWERS_KEY) or () if isinstance(m, ChatMessage)]
        candidates = ([question] + list(reversed(answers))
                      + list(reversed(remembered(peer, question))))
        for m in candidates:
            if name not in linked_names(m.text):
                continue
            found = await read_attached(peer, m, only=name)
            if found:
                # Decoding and splitting the file is not for the loop: it goes to a thread.
                return await asyncio.to_thread(_window, found[0], start, count)
        return "no attached file is called %r" % name

    return StructuredTool.from_function(
        coroutine   = read_attachment,
        name        = "read_attachment",
        description = ("Read lines of a file attached to the question, to an answer you were given, or "
                       "to an earlier message, by the name it is linked by; start is the first line, "
                       "from 1."))


def _window(f: Attached, start: int, count: int) -> str:
    text = f.text
    if text is None:
        return "%s is %s, %d bytes, and not text" % (f.name, f.media_type, len(f.data))
    lines = _lines(text)
    first = max(start, 1) - 1
    taken : List[str] = []
    size  = 0
    for line in lines[first:first + max(count, 1)]:
        if taken and size + len(line) > ATTACHMENT_SHOWN:
            break
        taken.append(line)
        size += len(line)
    if not taken:
        return "[%s has %d lines]" % (f.name, len(lines))
    last = first + len(taken)
    more = ", more follow" if last < len(lines) else ""
    return "[%s, lines %d-%d of %d%s]\n%s" % (f.name, first + 1, last, len(lines), more, "".join(taken))


def _lines(text: str) -> List[str]:
    """*text* as lines, each cut to what the model is shown at most, so one long line never hides the rest."""
    cut = ATTACHMENT_SHOWN - 20
    return [line if len(line) <= ATTACHMENT_SHOWN else line[:cut] + " [line cut]\n"
            for line in text.splitlines(keepends=True)]

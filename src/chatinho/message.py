"""
Message model and history for chatinho.

Every peer in a chat has an integer id, and :data:`LOCAL` — zero — is
the chat itself: the user. A connector links the chat to one agent or
subsystem and carries both an ``id``, which is how messages are addressed, and
a ``name``, which is what the chat displays. Keeping them apart is what lets a
connector be renamed without breaking the replies already in flight.

A message says where it came from and who answers it:

    to is None   → owed by nobody: heard by all, answered by none
    to is an id  → that peer answers it: addressed by its speaker, or by the
                   router for a say that named nobody
    to is TOOL   → a command was run
    reply_to set → it replies to that message; an answer has ``to`` unset

Neither class touches Textual, so both can be exercised without mounting an
application.
"""

import re
import secrets
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from typing import Dict, List, Optional, Tuple, overload

#: The chat itself — the user's own id. Every connector is numbered from one.
LOCAL : int = 0

#: What a command speaks as. Commands are not peers and have no id of their
#: own, but what they write must not look like the user typing it: a connector
#: that answers what the user says would otherwise answer /help's output too.
TOOL : int = -1

_PREFIX : str = "msg-"
_FULL   : int = 16
_HEX    = re.compile(r"[0-9a-f]+")


# @req REQ-CORE-023
@dataclass(frozen=True)
class Attachment:
    """
    Something a peer attaches to what it says: a page, an image, a file.

    It never rides on the message. The session hands it to the backend that
    declared ``HookKeep``, under the message's id, and the message's Markdown
    text links to it by name — ``[chart](revenue.html)``. Opening one is asking
    ``locate`` where it is.

    Attributes:
        name: What the text links to, e.g. ``revenue.html``.
        media_type: What the content is, e.g. ``text/html``.
        data: The content itself.
    """

    name       : str
    media_type : str
    data       : bytes


class ReplyStatus(str, Enum):
    """
    What an answer says about itself.

    A ``str`` enum, so it compares equal to its value: ``ReplyStatus.ASKED ==
    "asked"``.
    """

    #: The default, and it covers "I don't know" too, said in the text.
    ANSWERED = "answered"
    #: A question back to the asker, for example when more is needed.
    ASKED    = "asked"
    #: The peer could not answer.
    ERROR    = "error"


# @req REQ-CORE-010
@dataclass(frozen=True)
class Reply:
    """
    What ``answer`` or a command's ``execute`` returns when it says more than text.

    Every ``answer`` and ``execute`` returns one, or None; a plain string
    raises ``TypeError``. Its attachments go to the backend, and its status
    says whether it answered, asked back, or failed.

    Attributes:
        text: The answer, as Markdown.
        attachments: What the reply attaches; they go to the backend.
        status: What the answer says about itself; ``ANSWERED`` when left out.
            Its value as a string is accepted too.
        id: The message the answer was posted as, under which ``locate`` finds
            what it attached. Set by ``ask`` alone; None on any other Reply, and
            ignored when a peer returns one, the answer being posted under an id
            of its own. Left out of ``==``. Implements REQ-CORE-010.
    """

    text        : str
    attachments : Tuple[Attachment, ...] = ()
    status      : ReplyStatus = ReplyStatus.ANSWERED
    id          : Optional["MessageID"] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        # ReplyStatus("maybe") raises ValueError, which is the refusal we want.
        object.__setattr__(self, "status", ReplyStatus(self.status))

    def __str__(self) -> str:
        """
        The text, led by the status when it did not answer: ``error: quota exceeded``.

        Whatever reads a Reply as text reads this, an agent's model given a
        tool's result included, so it is what the reply says rather than how
        it is built; ``repr`` is still the dataclass's.
        """
        if self.status is ReplyStatus.ANSWERED:
            return self.text
        return "%s: %s" % (self.status.value, self.text)


# @req REQ-CORE-025
class Secret:
    """
    A value that must never be shown: a credential lent for one question.

    ``repr`` and ``str`` are redacted, so a Secret in a log line, an error or a
    traceback's locals says nothing. :meth:`reveal` is the one way to the value.
    """

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        """Returns the value itself."""
        return self._value

    def __repr__(self) -> str:
        return "Secret('***')"

    __str__ = __repr__


# @req REQ-CORE-021
@dataclass(frozen=True)
class MessageID:
    """
    A message's id: random, unique across sessions, and not a string.

    ``str()`` gives the form that is stored and logged — ``msg-`` and 16 hex
    characters — and :meth:`parse` reads it back. :attr:`short` is what a person
    sees, the first 7 hex characters, as git shortens a commit hash.

    Attributes:
        hex: The hex digits after ``msg-``: 16 for a new id, any number for one
            read from an archive older than this form.
    """

    hex : str

    def __post_init__(self) -> None:
        if not isinstance(self.hex, str) or not _HEX.fullmatch(self.hex):
            raise ValueError("A message id is lowercase hex digits, got %r" % (self.hex,))

    @classmethod
    def new(cls) -> "MessageID":
        """
        Returns a fresh id: 16 random hex characters.

        Random, not counted, so a chat that reopens on an archive never hands
        out an id already in it — a counter would start at one again. 64 bits
        make a collision negligible, and there is no state to guard, so it is
        safe to call from any thread.
        """
        return cls(secrets.token_hex(8))

    @overload
    @classmethod
    def parse(cls, text: str) -> "MessageID": ...

    @overload
    @classmethod
    def parse(cls, text: None) -> None: ...

    @classmethod
    def parse(cls, text: Optional[str]) -> Optional["MessageID"]:
        """
        Reads back what ``str()`` wrote, and None as None.

        None reads back as itself so a field that may hold no id — a
        ``reply_to`` — is read the same way as one that always holds one.

        Args:
            text: ``msg-`` and hex digits, e.g. ``msg-3f9a1c2e7b04d5a6``, or None.

        Returns:
            Optional[MessageID]: The id *text* names; None for None.

        Raises:
            ValueError: If *text* is neither None nor ``msg-`` and hex digits.
        """
        if text is None:
            return None
        if not isinstance(text, str) or not text.startswith(_PREFIX):
            raise ValueError("A message id starts with %r, got %r" % (_PREFIX, text))
        return cls(text[len(_PREFIX):])

    @property
    def short(self) -> str:
        """
        What to show a person: ``3f9a1c2`` for ``msg-3f9a1c2e7b04d5a6``.

        Only for display. An id not 16 hex characters long — from an older
        archive — is shown whole, as ``str()`` writes it.
        """
        return self.hex[:7] if len(self.hex) == _FULL else str(self)

    def __str__(self) -> str:
        return _PREFIX + self.hex


#: The longest a trace's text is kept; a longer one is cut to it, ending ``…``.
TRACE_TEXT_LIMIT : int = 2000

_TRACE_PREFIX : str = "trc-"


# @req REQ-CORE-030
class TraceState(str, Enum):
    """Where a step of processing a message stands: started, finished, or failed."""

    RUNNING = "running"
    DONE    = "done"
    ERROR   = "error"


# @req REQ-CORE-030
@dataclass(frozen=True)
class TraceID:
    """
    A trace's id: random, unique across sessions, ``trc-`` and 16 hex characters as text.

    Attributes:
        hex: The hex digits after ``trc-``.
    """

    hex : str

    def __post_init__(self) -> None:
        if not isinstance(self.hex, str) or not _HEX.fullmatch(self.hex):
            raise ValueError("A trace id is lowercase hex digits, got %r" % (self.hex,))

    @classmethod
    def new(cls) -> "TraceID":
        """Returns a fresh id: 16 random hex characters, as a message id is made."""
        return cls(secrets.token_hex(8))

    @classmethod
    def parse(cls, text: str) -> "TraceID":
        """
        Reads back what ``str()`` wrote.

        Args:
            text: ``trc-`` and hex digits.

        Returns:
            TraceID: The id *text* names.

        Raises:
            ValueError: If *text* is not ``trc-`` and hex digits.
        """
        if not isinstance(text, str) or not text.startswith(_TRACE_PREFIX):
            raise ValueError("A trace id starts with %r, got %r" % (_TRACE_PREFIX, text))
        return cls(text[len(_TRACE_PREFIX):])

    def __str__(self) -> str:
        return _TRACE_PREFIX + self.hex


# @req REQ-CORE-030
@dataclass(frozen=True)
class ChatTrace:
    """
    One step of processing a message, as a peer traced it. Not a message: nobody hears it.

    Attributes:
        id: The trace's own id, made by the session.
        msg_id: The message whose processing this step is part of.
        state: Whether the step is running, done or failed.
        text: What the step is, cut to :data:`TRACE_TEXT_LIMIT`.
        frm: Who traced it; :data:`TOOL` for a command.
        prev: The trace this one follows, or None for a first step.
        timestamp: When it was traced.
    """

    id        : TraceID
    msg_id    : MessageID
    state     : TraceState
    text      : str
    frm       : int
    prev      : Optional[TraceID] = None
    timestamp : datetime = field(default_factory=datetime.now)


# @req REQ-CORE-025
@dataclass
class ChatMessage:
    """
    One message, addressed.

    Attributes:
        id: Unique across every chat that shares an archive, assigned by the
            store. The terminal shows its :attr:`MessageID.short`.
        text: What was said, as Markdown.
        frm: The id of whoever said it; :data:`LOCAL` for the user.
        to: The id of the peer whose ``answer`` the session calls for it, or
            None for nobody: what the speaker addressed it to, or what the
            router chose for a say that named nobody. An answer, an error reply
            and a command's result are addressed to nobody.
        reply_to: The id of the message this answers, when it answers one.
        timestamp: When it entered the history.
        status: What an answer said about itself, from the ``Reply`` that
            made it; :attr:`ReplyStatus.ANSWERED` for everything else. Kept by the
            archive, so an error is still one when the chat reopens.
        credentials: Keys lent with this message, by name — for answering it
            and nothing else, so a peer can work with a different key for each
            message. Never in the text, never shown, never kept by the archive;
            whoever lent them clears them once the message is answered.
    """

    id        : MessageID
    text      : str
    frm       : int = LOCAL
    to        : Optional[int] = None
    reply_to  : Optional[MessageID] = None
    timestamp : datetime = field(default_factory=datetime.now)
    status    : ReplyStatus = ReplyStatus.ANSWERED
    credentials : Dict[str, "Secret"] = field(default_factory=dict, repr=False, compare=False)

    @property
    def is_local(self) -> bool:
        """Whether the user said it."""
        return self.frm == LOCAL


# @req REQ-CORE-022
class MessageStore:
    """
    The chat's message history: ids, lookup and reply threading.

    The full history is kept here; how much of it a widget paints is the
    widget's business.
    """

    def __init__(self) -> None:
        self._messages     : List[ChatMessage] = []
        self._index        : Dict[MessageID, ChatMessage] = {}
        self._replies      : Dict[MessageID, List[MessageID]] = {}

    @property
    def messages(self) -> List[ChatMessage]:
        """
        The full history, oldest first.

        A copy: the list is the store's own state, and handing callers a
        reference to it lets them append or clear the history by accident.
        The messages themselves are shared — only the list is copied.
        """
        return list(self._messages)

    def new_id(self) -> MessageID:
        """Returns a fresh message id; see :meth:`MessageID.new`."""
        return MessageID.new()

    def add(self, msg: ChatMessage) -> ChatMessage:
        """
        Appends *msg*, indexes it and records it against what it answers.

        Args:
            msg: The message to keep.

        Returns:
            ChatMessage: The same message, for chaining.
        """
        self._messages.append(msg)
        self._index[msg.id] = msg
        if msg.reply_to is not None:
            self._replies.setdefault(msg.reply_to, []).append(msg.id)
        return msg

    def forget(self, before: Optional[datetime] = None) -> int:
        """
        Drops the messages stamped before *before*, or all of them.

        The index and the reply map are rebuilt from what is kept, so nothing
        forgotten can still be found. A kept reply keeps its ``reply_to``,
        as it does in the archive, even when what it answered is gone.

        Args:
            before: Keep everything from this moment on; None forgets the lot.

        Returns:
            int: How many messages were dropped.
        """
        kept = [] if before is None else [m for m in self._messages if m.timestamp >= before]
        dropped = len(self._messages) - len(kept)
        self._messages = []
        self._index    = {}
        self._replies  = {}
        for msg in kept:
            self.add(msg)
        return dropped

    def find(self, msg_id: MessageID) -> Optional[ChatMessage]:
        """Returns the message with *msg_id*, or None."""
        return self._index.get(msg_id)

    def replies(self, msg_id: MessageID) -> List[MessageID]:
        """Returns the ids of the messages that answer *msg_id*."""
        return list(self._replies.get(msg_id, []))

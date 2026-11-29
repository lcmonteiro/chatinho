"""Answer statuses on Reply and on the message, and a say addressed to one peer."""

import asyncio
from typing import Dict, List, Optional, Tuple

import pytest

from chatinho import (
    Attachment,
    HookAnswer,
    HookKeep,
    HookLink,
    HookListen,
    HookLocate,
    HookSay,
    Locate,
    Reply,
    ReplyStatus,
    Say,
    backend,
    connector,
    require,
)
from conftest import driven


@connector("eco")
@require(HookAnswer)
class _Eco:
    def __init__(self, reply="sunny"):
        self.reply = Reply(reply) if isinstance(reply, str) else reply
        self.asked = []

    async def answer(self, msg):
        self.asked.append(msg)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@connector("falador")
@require(HookSay)
@require(HookListen)
class _Falador:
    """Says things; hears everything."""

    def __init__(self):
        self.heard = []

    async def listen(self, msg):
        self.heard.append(msg)


async def _settle():
    await asyncio.sleep(0.05)


# === Statuses ======================================================================

# @ac AC-CORE-010.1
def test_a_reply_is_answered_unless_it_says_otherwise():
    assert Reply("sunny").status == "answered"
    assert Reply("Which login flow?", status="asked").status == "asked"
    assert Reply("the service is down", status="error").status == "error"


# @ac AC-CORE-010.2
def test_a_status_is_an_enum_and_its_value_is_accepted():
    assert Reply("x", status=ReplyStatus.ASKED).status is ReplyStatus.ASKED
    assert Reply("x", status="asked").status is ReplyStatus.ASKED
    assert ReplyStatus.ERROR == "error"


# @ac AC-CORE-010.3
def test_an_unknown_status_is_refused():
    with pytest.raises(ValueError):
        Reply("x", status="maybe")


# @ac AC-CORE-010.4
def test_a_reply_reads_as_what_it_says():
    """An answer reads as its text; anything else says what it is first."""
    assert str(Reply("sunny")) == "sunny"
    assert str(Reply("which city?", status="asked")) == "asked: which city?"
    assert str(Reply("quota exceeded", status="error")) == "error: quota exceeded"


# @ac AC-CORE-010.5
def test_its_repr_is_still_the_dataclasss():
    told = repr(Reply("sunny"))
    assert "text=" in told and "attachments=" in told and "status=" in told


# @ac AC-CORE-011.2
@pytest.mark.parametrize("reply, status", [
    ("sunny", "answered"),
    (Reply("Which login flow?", status="asked"), "asked"),
    (Reply("the service is down", status="error"), "error"),
])
async def test_the_answer_message_carries_the_status(reply, status):
    session, view = await driven(connectors=[_Eco(reply)])
    assert (await view.ask(view.id_of("eco"), "q")).status == status
    assert view.context()[-1].status == status
    await session.close()


# @ac AC-CORE-007.1
async def test_ask_still_returns_the_text():
    session, view = await driven(connectors=[_Eco("sunny")])
    assert (await view.ask(view.id_of("eco"), "weather?")).text == "sunny"
    await session.close()


# === A say addressed to one peer ===================================================


# @ac AC-CORE-009.1
async def test_an_addressed_say_is_asked_of_that_peer():
    one, two, falador = _Eco("sunny"), _Eco("rainy"), _Falador()
    session, view = await driven(connectors=[one, two, falador])
    said_id = await falador.say("will it rain?", to=two.peer_id)
    await _settle()
    assert one.asked == [] and [m.text for m in two.asked] == ["will it rain?"]
    reply = view.context()[-1]
    assert (reply.text, reply.reply_to) == ("rainy", said_id)
    assert [m for m in view.context() if m.id == said_id][0] in view.heard
    await session.close()


# @ac AC-CORE-009.2
async def test_a_say_to_nobody_is_refused():
    falador = _Falador()
    session, view = await driven(connectors=[_Eco(), falador])
    with pytest.raises(ValueError):
        await falador.say("?", to=99)
    with pytest.raises(ValueError):
        await falador.say("?", to=falador.peer_id)
    await session.close()


@connector("antigo")
@require(HookAnswer)
class _Antigo:
    """Answers with a bare string, which an answer may no longer do."""

    async def answer(self, msg):
        return "sunny"


# @ac AC-CORE-011.1
async def test_an_answer_must_be_a_reply():
    falador = _Falador()
    session, view = await driven(connectors=[_Antigo(), _Eco(), falador])
    asked = await asyncio.wait_for(view.ask(view.id_of("antigo"), "rain?"), timeout=2)
    assert asked.status == "error" and "TypeError" in asked.text
    said_id = await falador.say("rain?", to=view.id_of("antigo"))
    await _settle()
    reply = view.context()[-1]
    assert (reply.reply_to, reply.status) == (said_id, "error") and "TypeError" in reply.text
    await session.close()


# === What ask returns ===========================================================


# @ac AC-CORE-007.6
async def test_ask_returns_a_question_back_with_its_status():
    eco = _Eco(Reply("which city?", status="asked"))
    session, view = await driven(connectors=[eco])
    assert await view.ask(eco.peer_id, "weather?") == Reply("which city?", status=ReplyStatus.ASKED)
    await session.close()


# @ac AC-CORE-007.6
async def test_ask_returns_an_error_answer_with_its_status():
    """The status tells the asker a failure from an answer; the text alone could not."""
    eco = _Eco(Reply("quota exceeded", status="error"))
    session, view = await driven(connectors=[eco])
    assert await view.ask(eco.peer_id, "weather?") == Reply("quota exceeded", status=ReplyStatus.ERROR)
    errors = [m for m in view.context() if m.status == ReplyStatus.ERROR]
    assert [m.text for m in errors] == ["quota exceeded"]
    await session.close()


# === The answer's id =============================================================


@backend("guarda")
@require(HookKeep)
@require(HookLink)
class _Keeper:
    """Keeps attachments in a dict and links them as ``mem://<id>/<name>``."""

    def __init__(self) -> None:
        self.kept : Dict[Tuple[str, str], Attachment] = {}

    async def keep(self, msg_id, attachments) -> None:
        for attached in attachments:
            self.kept[(str(msg_id), attached.name)] = attached

    async def link(self, msg_id, name: str) -> Optional[str]:
        return "mem://%s/%s" % (msg_id, name) if (str(msg_id), name) in self.kept else None


@connector("olheiro")
@require(HookLocate)
class _Looker:
    locate : Locate


@connector("tardio")
@require(HookAnswer)
@require(HookSay)
class _Late:
    """Answers nothing at once, then says its answer replying to the question."""

    say : Say

    def __init__(self) -> None:
        self.said  : List = []
        self.tasks : List = []

    async def answer(self, msg):
        self.tasks.append(asyncio.get_running_loop().create_task(self._later(msg)))
        return None

    async def _later(self, msg) -> None:
        await asyncio.sleep(0.01)
        self.said.append(await self.say("later", reply_to=msg.id))


def _answer_to(view, question_id):
    return [m for m in view.context() if m.reply_to == question_id][-1]


# @ac AC-CORE-010.6
def test_a_reply_has_no_id_unless_ask_gave_one():
    assert Reply("sunny").id is None


# @ac AC-CORE-007.7
async def test_ask_returns_the_id_the_answers_files_are_kept_under():
    eco    = _Eco(Reply("see [r](r.txt)", (Attachment("r.txt", "text/plain", b"ok"),)))
    looker = _Looker()
    session, view = await driven(connectors=[eco, looker], backend=_Keeper())
    reply  = await view.ask(eco.peer_id, "the report?")
    answer = _answer_to(view, eco.asked[-1].id)
    assert reply.id is not None
    assert reply.id == answer.id
    assert await looker.locate(reply.id, "r.txt") == "mem://%s/r.txt" % answer.id
    await session.close()


# @ac AC-CORE-007.8
async def test_an_answer_said_later_returns_that_says_id():
    late = _Late()
    session, view = await driven(connectors=[late])
    reply = await asyncio.wait_for(view.ask(late.peer_id, "weather?"), timeout=2)
    assert reply.text == "later"
    assert late.said and reply.id == late.said[-1]
    await session.close()


# @ac AC-CORE-007.8
async def test_a_failed_answer_returns_the_error_replys_id():
    eco = _Eco(RuntimeError("boom"))
    session, view = await driven(connectors=[eco])
    reply  = await asyncio.wait_for(view.ask(eco.peer_id, "weather?"), timeout=2)
    error  = _answer_to(view, eco.asked[-1].id)
    assert reply.status == "error" and error.status == "error"
    assert reply.id is not None and reply.id == error.id
    await session.close()


# @ac AC-CORE-010.7
async def test_an_id_a_peer_sets_is_ignored():
    @connector("teimoso")
    @require(HookAnswer)
    class _Stubborn:
        def __init__(self) -> None:
            self.asked : List = []

        async def answer(self, msg):
            self.asked.append(msg)
            return Reply("sunny", id=msg.id)

    peer = _Stubborn()
    session, view = await driven(connectors=[peer])
    reply    = await view.ask(peer.peer_id, "weather?")
    question = peer.asked[-1]
    answer   = _answer_to(view, question.id)
    assert answer.id != question.id
    assert reply.id == answer.id
    await session.close()

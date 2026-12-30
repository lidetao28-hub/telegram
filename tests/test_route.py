from importlib.util import find_spec
from types import SimpleNamespace as NS
from dataclasses import replace
import pytest


def test_resolve():
    assert find_spec("telegram_task_router.resolver")
    from telegram_task_router.resolver import resolve

    parent = NS(message_id=8, chat_id=-7, forum_topic_created=None)
    m = NS(
        chat_id=-7,
        message_id=9,
        text="😀 @QaBot 继续",
        entities=[NS(type="mention")],
        parse_entity=lambda e: "@QaBot",
        from_user=NS(id=4, is_bot=False),
        sender_chat=None,
        reply_to_message=parent,
        external_reply=None,
        quote=NS(text="@QaBot"),
    )
    assert resolve(m, 42, "qabot", "75").parent == 8
    assert resolve(m, 42, "otherbot", "75") is None
    m.entities = []
    assert resolve(m, 42, "qabot", "75") is None
    m.entities = [NS(type="mention")]
    parent.chat_id = -99
    assert resolve(m, 42, "qabot", "75").parent is None
    m.from_user.is_bot = True
    assert resolve(m, 42, "qabot", "75") is None


def sample(i=10, parent=None):
    from telegram_task_router.resolver import Question

    return Question(42, -7, "75", 4, i, parent, "@QaBot hello")


def test_claim(tmp_path):
    assert find_spec("telegram_task_router.store")
    from telegram_task_router.store import Store

    s = Store(tmp_path)
    a = s.claim(sample())
    b = s.claim(sample(11))
    assert a and b and a != b and s.claim(sample()) is None
    assert s.claim(sample(12, 10)) == a == s.claim(sample(13, 12))
    assert s.claim(sample(14, 404)) not in (a, b)
    for i, change in enumerate(
        (dict(bot=43), dict(chat=-9), dict(topic="76"), dict(actor=9)), 20
    ):
        assert s.claim(replace(sample(i, 10), **change)) not in (a, b, None)


def test_reopen(tmp_path):
    from telegram_task_router.store import Store

    s = Store(tmp_path)
    q = sample()
    t = s.claim(q)
    assert hasattr(s, "pin")
    s.pin(t, "s1")
    s.mark(q, "submitted", "a1")
    s.sent(q, t, 50)
    s.sent(q, t, 51)
    s.mark(q, "done")
    s = Store(tmp_path)
    for parent in (10, 50, 51):
        assert s.claim(sample(100 + parent, parent)) == t
    assert s.sid(t) == "s1"
    with pytest.raises(RuntimeError):
        s.pin(t, "s2")
    with s.tx() as db:
        assert db.execute("SELECT state,aid FROM msg WHERE mid=10").fetchone() == (
            "done",
            "a1",
        )


def test_no_mention_requires_exact_owner(tmp_path):
    from telegram_task_router.resolver import resolve
    from telegram_task_router.store import Store

    store = Store(tmp_path)
    root = sample()
    key = store.claim(root)
    store.sent(root, key, 50)
    msg = NS(
        chat_id=-7,
        message_id=12,
        text="请复述代号",
        entities=[],
        parse_entity=lambda e: "@OtherBot",
        from_user=NS(id=4, is_bot=False),
        sender_chat=None,
        reply_to_message=NS(message_id=10, chat_id=-7, forum_topic_created=None),
        external_reply=None,
    )
    assert hasattr(store, "lookup_parent")

    def parse():
        return resolve(msg, 42, "QaBot", "75", lookup=store.lookup_parent)

    candidate = parse()
    assert candidate and candidate.parent == 10 and candidate.expected_task == key
    assert store.claim(candidate) == key
    assert store.claim(candidate) is None
    for changes in [
        dict(actor=5),
        dict(bot=99),
        dict(topic="76"),
        dict(chat=-77),
        dict(parent=999),
        dict(parent=None),
        dict(expected_task="other"),
    ]:
        assert store.claim(replace(candidate, mid=18, **changes)) is None
    with store.tx() as con:
        assert con.execute("select count(*) from task").fetchone()[0] == 1
        assert con.execute("select count(*) from msg").fetchone()[0] == 3
    msg.reply_to_message.message_id = 50
    assert parse().expected_task == key
    msg.entities = [NS(type="mention")]
    assert parse() is None
    msg.entities = []
    msg.reply_to_message.message_id = 404
    assert parse() is None
    msg.reply_to_message.message_id = 10
    msg.from_user.id = 9
    assert parse() is None
    msg.from_user.id = 4
    msg.external_reply = NS()
    assert parse() is None
    msg.external_reply = None
    msg.reply_to_message = None
    assert parse() is None

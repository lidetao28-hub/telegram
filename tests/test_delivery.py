from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
import asyncio
import pytest
from telegram_task_router.resolver import Question
from telegram_task_router.store import Store
from telegram_task_router.router import Router
from telegram_task_router.delivery import Receipts


def q(mid=10, parent=None):
    return Question(42, -7, "", 4, mid, parent, "hello")


def test_record_real_chunk_ids(tmp_path):
    s = Store(tmp_path)
    a = s.claim(q())
    callback = Mock()
    receipt = NS(
        success=True,
        message_id="100",
        raw_response={
            "message_ids": ["100", "101"],
            "continuation_message_ids": ["101", "102"],
        },
    )
    adapter = NS()
    sink = Receipts(adapter, s, q(), a, lambda: True)
    sink.record(callback)(receipt)
    callback.assert_called_once_with(receipt)
    assert all(s.lookup_parent(q(30, mid)) == a for mid in (100, 101, 102))
    with s.tx() as db:
        assert db.execute(
            "select distinct anchor from msg where direction='out'"
        ).fetchall() == [(10,)]


async def test_revoked_native_send(tmp_path):
    s = Store(tmp_path)
    t = s.claim(q())
    a = NS(_send_final_text=AsyncMock(), _deliver_attachments=AsyncMock())
    sink = Receipts(a, s, q(), t, lambda: False)
    with pytest.raises(PermissionError):
        await sink._send_final_text(None, "key", "x", {}, False, 0, Mock())
    with pytest.raises(PermissionError):
        await sink._deliver_attachments(
            None, None, {}, anything_sent=False, record_delivery=Mock()
        )
    a._send_final_text.assert_not_called()
    a._deliver_attachments.assert_not_called()


def offer(r, question, allowed=True):
    return r.accept(
        NS(id=42),
        question,
        NS(),
        NS(raw_message=NS(reply_text=AsyncMock())),
        lambda: allowed,
    )


async def test_duplicate_and_fifo(tmp_path):
    log = []
    entered = asyncio.Event()
    release = asyncio.Event()

    async def run(store, t, item, *args):
        log.append(item.mid)
        store.pin(t, "sid" + t)
        if item.mid == 10:
            entered.set()
            await release.wait()
        return "done"

    r = Router(Store(tmp_path), 3, run)
    t = offer(r, q())
    assert offer(r, q()) is None
    assert offer(r, q(11, 10)) == t
    assert offer(r, q(12)) != t
    await asyncio.wait_for(entered.wait(), 1)
    assert log == [10, 12]
    release.set()
    await r.lanes.join()
    assert log == [10, 12, 11]
    r.lanes.close()
    assert offer(r, q(13)) is None


async def test_cancel_fences_task_only(tmp_path):
    started = asyncio.Event()

    async def run(*args):
        started.set()
        await asyncio.Event().wait()

    r = Router(Store(tmp_path), 3, run)
    offer(r, q())
    await started.wait()
    r.lanes.close()
    await r.lanes.join()
    await check_reopen(tmp_path)


async def check_reopen(tmp_path):
    run = AsyncMock(return_value="done")
    other = Router(Store(tmp_path), 3, run)
    offer(other, q(11, 10))
    offer(other, q(12))
    await other.lanes.join()
    assert run.await_count == 1
    with other.store.tx() as db:
        assert db.execute("select mid,state from msg order by mid").fetchall() == [
            (10, "uncertain"),
            (11, "blocked"),
            (12, "done"),
        ]


async def test_failed_turn_fenced(tmp_path):
    r = Router(Store(tmp_path), 3, AsyncMock(side_effect=TimeoutError()))
    offer(r, q())
    await r.lanes.join()
    await check_reopen(tmp_path)


@pytest.mark.parametrize("sending", [False, True])
async def test_diagnostic_before_send_but_no_duplicate_after_delivery_started(
    tmp_path, sending
):
    import sqlite3

    async def execute(store, task, item, *args):
        if sending:
            store.mark(item, "sending")
        raise sqlite3.IntegrityError("internal_db_value")

    run = AsyncMock(side_effect=execute)
    r = Router(Store(tmp_path), 3, run)
    event = NS(raw_message=NS(reply_text=AsyncMock()))
    r.accept(NS(id=42), q(), NS(), event, lambda: True)
    await r.lanes.join()
    assert event.raw_message.reply_text.await_count == (0 if sending else 1)
    assert "internal_db_value" not in str(event.raw_message.reply_text.await_args)
    assert run.await_count == 1
    with r.store.tx() as db:
        assert db.execute("SELECT state FROM msg").fetchone() == (
            "delivery_unknown" if sending else "uncertain",
        )


async def test_overload_and_revocation(tmp_path):
    run = AsyncMock()
    r = Router(Store(tmp_path), 3, run)
    r.capacity = 1
    offer(r, q(), False)
    with pytest.raises(OverflowError):
        offer(r, q(11))
    await r.lanes.join()
    run.assert_not_called()
    with r.store.tx() as db:
        assert db.execute("select mid,state from msg").fetchall() == [(10, "denied")]

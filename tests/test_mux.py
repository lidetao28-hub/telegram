"""Seed a genuine 0.1.x local row, then prove native handoff and reuse after restart."""

import asyncio
import json
from pathlib import Path
from telegram_task_router.resolver import Question
from telegram_task_router.store import Store


async def seed_legacy(home, chat):
    from hermes_cli.gateway_runtime_attach import attach_gateway
    from hermes_cli.gateway_client import GatewayClient, gateway_ws_target
    from websockets.asyncio.client import connect

    store = Store(home / "plugin-data" / "telegram-task-router")
    q = Question(42, chat, "", 4, 2, None, "LEGACY_HISTORY")
    task = store.claim(q)
    attached = await asyncio.to_thread(
        attach_gateway, home, start=False, recover=False, timeout=5
    )
    ep = attached.receipt.endpoint
    assert (
        Path(ep.profile_id).resolve() == home.resolve()
        and Path(ep.control_home).resolve() == home.parents[1]
    )
    url, protocols = gateway_ws_target(ep, attached.ticket)
    async with (
        connect(url, subprotocols=protocols, proxy=None) as ws,
        GatewayClient(ws) as client,
    ):
        row = await client.rpc(
            "session.create",
            source="tool",
            request_id=task,
            ignore_rules=True,
            toolsets=[],
            cwd=str(home),
            title="Telegram · " + task,
        )
        sid = row["stored_session_id"]
        store.pin(task, sid)
        receipt = await client.rpc(
            "prompt.submit",
            session_id=sid,
            input_id=f"ttr-{task}-2",
            text=q.text,
            finite=True,
        )
        aid = receipt["admission_id"]
        async with asyncio.timeout(30):
            while True:
                row = await client.rpc(
                    "prompt.receipt", session_id=sid, admission_id=aid
                )
                if row["status"] == "terminal":
                    break
                await asyncio.sleep(0.05)
        assert row["outcome"] == "completed"
        store.mark(q, "done", aid)
        store.sent(q, task, 3)
    return sid


def assert_upgrade(home, sid, request):
    import sqlite3
    from contextlib import closing

    with closing(
        sqlite3.connect((home / "state.db").as_uri() + "?mode=ro", uri=True)
    ) as db:
        row = db.execute(
            "select source,created_source from sessions where id=?", (sid,)
        ).fetchone()
        assert row == ("telegram", "tool")
    system = json.dumps([m for m in request["messages"] if m["role"] == "system"])
    assert "ROUTER_PROFILE_IDENTITY" in system and "You are Hermes Agent" not in system
    assert "LEGACY_HISTORY" in json.dumps(request["messages"])
    assert "PROBE_A" not in json.dumps(request["messages"])


def test_legacy_anchor(tmp_path):
    store = Store(tmp_path)
    q = Question(42, -7, "", 4, 2, None, "test")
    task = store.claim(q)
    import pytest

    with pytest.raises(RuntimeError):
        store.legacy_proof(task)
    store.mark(q, "done", "a")
    assert store.legacy_proof(task) == (2, "a")

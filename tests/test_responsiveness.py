"""The plugin must not create model sessions or make execution policy decisions."""

from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, AsyncMock
import pytest
from telegram_task_router import compat_v110 as v
from telegram_task_router.store import Store
from telegram_task_router.resolver import Question


def test_packaged_policy_boundary():
    source = "\n".join(p.read_text() for p in Path("telegram_task_router").glob("*.py"))
    for term in (
        "session.create",
        "prompt.submit",
        "ignore_rules",
        "toolsets",
        "unattended",
        "register_middleware",
        "SOUL.md",
        "load_config",
        "config.yaml",
        "skill_manage",
        "set_config",
        "set_hermes_home",
        "os.environ",
        "subprocess",
        "write_text",
        "write_bytes",
        "llm_request",
        "gateway_client",
    ):
        assert term not in source


async def test_fresh_native_session_bound_before_ingress(tmp_path):
    store = Store(tmp_path)
    task = store.claim(Question(42, -7, "", 4, 10, None, "test"))
    src = NS()
    entry = NS(session_id="fresh", session_key="task-key")
    sessions = NS(
        lookup_by_session_key=AsyncMock(return_value=None),
        get_or_create_session=AsyncMock(return_value=entry),
    )
    adapter = NS(gateway_runner=NS(async_session_store=sessions))
    record = NS(
        session_key="task-key", source="telegram", ended_at=None, message_count=0
    )
    auth = NS(
        logical_owner=lambda sid: sid,
        persistence=NS(sessions=NS(get=Mock(return_value=record))),
    )
    event = NS(source=src)
    await v.mount_previous(adapter, store, task, event, "task-key", auth)
    sessions.get_or_create_session.assert_awaited_once_with(src, force_new=True)
    assert store.sid(task) == "fresh"
    sessions.lookup_by_session_key.return_value = entry
    record.message_count = 1
    sessions.list_sessions = AsyncMock(return_value=[entry])
    await v.mount_previous(adapter, store, task, event, "task-key", auth)
    assert sessions.get_or_create_session.await_count == 1
    sessions.list_sessions.return_value = [
        entry,
        NS(session_id="fresh", session_key="group"),
    ]
    with pytest.raises(RuntimeError):
        await v.mount_previous(adapter, store, task, event, "task-key", auth)
    sessions.list_sessions.return_value = [entry]
    record.session_key = "another-task"
    with pytest.raises(RuntimeError):
        await v.mount_previous(adapter, store, task, event, "task-key", auth)
    assert store.sid(task) == "fresh"


async def test_reject_nonempty_session_returned_as_fresh(tmp_path):
    store = Store(tmp_path)
    task = store.claim(Question(42, -7, "", 4, 10, None, "test"))
    sessions = NS(
        lookup_by_session_key=AsyncMock(return_value=None),
        get_or_create_session=AsyncMock(
            return_value=NS(session_id="old", session_key="key")
        ),
    )
    adapter = NS(gateway_runner=NS(async_session_store=sessions))
    old = NS(session_key="key", source="telegram", ended_at=None, message_count=42)
    auth = NS(
        logical_owner=lambda sid: sid,
        persistence=NS(sessions=NS(get=Mock(return_value=old))),
    )
    with pytest.raises(RuntimeError):
        await v.mount_previous(adapter, store, task, NS(source=NS()), "key", auth)
    assert store.sid(task) is None


async def test_foreign_sid_refused(tmp_path):
    store = Store(tmp_path)
    item = Question(42, -7, "", 4, 10, None, "question")
    task = store.claim(item)
    store.pin(task, "local-old")
    store.mark(item, "done", "prior")
    runner = NS(
        async_session_store=NS(lookup_by_session_key=AsyncMock(return_value=None)),
        _handoff_repoint=AsyncMock(),
    )
    record = NS(
        request_id="ttr-" + task + "-10",
        target_session_id="foreign",
        status="terminal",
        outcome="completed",
    )
    auth = NS(persistence=NS(admissions=NS(get=Mock(return_value=record))))
    with pytest.raises(RuntimeError):
        await v.mount_previous(
            NS(gateway_runner=runner), store, task, NS(), "key", auth
        )
    runner._handoff_repoint.assert_not_awaited()


@pytest.mark.parametrize("changed", ["new_head", "extra_admission", "foreign_profile"])
async def test_no_legacy_repoint_after_unrelated_input(tmp_path, changed):
    store = Store(tmp_path)
    q = Question(42, -7, "", 4, 10, None, "test")
    task = store.claim(q)
    store.pin(task, "local-old")
    store.mark(q, "done", "first")
    row = NS(
        request_id=f"ttr-{task}-10",
        admission_id="first",
        target_session_id="local-old",
        status="terminal",
        outcome="completed",
    )
    rows = [row]
    if changed == "extra_admission":
        rows.append(NS(**{**vars(row), "admission_id": "second", "request_id": "cli"}))
    target = "local-new" if changed == "new_head" else "local-old"
    runner = NS(
        async_session_store=NS(lookup_by_session_key=AsyncMock(return_value=None)),
        _handoff_repoint=AsyncMock(return_value=NS(session_id=target)),
    )
    auth = NS(
        logical_owner=lambda sid: sid,
        persistence=NS(
            admissions=NS(get=Mock(return_value=row), list=Mock(return_value=rows)),
            sessions=NS(
                get=Mock(
                    return_value=NS(
                        source="tool",
                        created_source="tool",
                        session_key="agent:qa-dev:local:old"
                        if changed == "foreign_profile"
                        else "agent:qa-uat:local:old",
                    )
                )
            ),
            aio=NS(
                bindings=NS(handoff_head=AsyncMock(return_value=("local-old", target)))
            ),
        ),
    )
    with pytest.raises(RuntimeError):
        await v.mount_previous(
            NS(gateway_runner=runner, _owner_profile="qa-uat"),
            store,
            task,
            NS(source=NS()),
            "key",
            auth,
        )
    runner._handoff_repoint.assert_not_awaited()
    assert auth.persistence.aio.bindings.handoff_head.await_count == int(
        changed != "foreign_profile"
    )


@pytest.mark.parametrize("profile", ["qa-dev", "qa-test", "qa-uat", "qa-prod"])
def test_scope_and_revocation(tmp_path, profile):
    tmp_path = tmp_path / "profiles" / profile
    identity = NS(
        transport_profile=profile,
        runtime_profile=profile,
        multiplexed=True,
        runtime_home=tmp_path,
        authorization_home=tmp_path,
    )
    runner = NS(
        _is_user_authorized_for_source=Mock(return_value=True),
        _mute_drops=Mock(return_value=False),
    )
    a = NS(
        _owner_profile=profile,
        gateway_runner=runner,
        _canonicalize=Mock(return_value=identity),
        _should_process_message=Mock(return_value=True),
        _should_drop_delayed_delivery=Mock(return_value=False),
    )
    e = NS(source=NS(), raw_message=NS())
    assert v.live(a, e, tmp_path)
    runner._mute_drops.return_value = True
    assert not v.live(a, e, tmp_path)
    runner._mute_drops.return_value = False
    runner._is_user_authorized_for_source.return_value = None
    assert not v.live(a, e, tmp_path)
    runner._is_user_authorized_for_source.return_value = True
    other = "qa-test" if profile == "qa-dev" else "qa-dev"
    identity.transport_profile = other
    assert not v.live(a, e, tmp_path)
    identity.transport_profile = profile
    identity.runtime_profile = other
    assert not v.live(a, e, tmp_path)
    identity.runtime_profile = identity.transport_profile = a._owner_profile = other
    assert not v.live(a, e, tmp_path)


def test_route_disabled_for_shared_group_policy():
    a = NS(
        _owner_profile="qa-uat",
        _telegram_observe_unmentioned_group_messages=lambda: False,
        _telegram_require_mention=lambda: True,
        _telegram_free_response_chats=lambda: set(),
    )
    assert v.supports_group(a, -7)
    a._telegram_observe_unmentioned_group_messages = lambda: True
    assert not v.supports_group(a, -7)
    a._telegram_observe_unmentioned_group_messages = lambda: False
    a._telegram_free_response_chats = lambda: {"-7"}
    assert not v.supports_group(a, -7)
    a._telegram_free_response_chats = lambda: set()
    a._telegram_require_mention = lambda: False
    assert not v.supports_group(a, -7)


@pytest.mark.parametrize("profile", ["qa-dev", "qa-test", "qa-uat", "qa-prod"])
def test_exact_reply_to_native_clarify_only(profile):
    task = "b" * 32
    key = f"agent:{profile}:telegram:thread:-7:ttr-" + task
    prompt = NS(chat_id="-7", message_id="21", session_key=key)
    adapter = NS(_owner_profile=profile, _clarify_state={"c": prompt})
    msg = NS(chat_id=-7, from_user=NS(id=4), reply_to_message=NS(message_id=21))
    running = {task: (42, -7, "", 4)}
    assert v.prompt_target(adapter, msg, 42, running) == (task, key)
    adapter._owner_profile = "qa-test" if profile == "qa-dev" else "qa-dev"
    assert v.prompt_target(adapter, msg, 42, running) is None
    adapter._owner_profile = profile
    msg.from_user.id = 5
    assert v.prompt_target(adapter, msg, 42, running) is None
    msg.from_user.id = 4
    msg.reply_to_message.message_id = 30
    assert v.prompt_target(adapter, msg, 42, running) is None
    msg.reply_to_message = None
    assert v.prompt_target(adapter, msg, 42, running) is None


def test_mode_preserved_for_streaming():
    from gateway.config import StreamingConfig

    adapter = NS(
        _owner_profile="qa-prod",
        gateway_runner=NS(
            config=NS(
                streaming=StreamingConfig(enabled=False), multiplex_profiles=True
            ),
            _profile_configs={"qa-prod": NS(streaming=StreamingConfig(enabled=True))},
        ),
        _telegram_require_mention=lambda: True,
        _telegram_observe_unmentioned_group_messages=lambda: False,
        _telegram_free_response_chats=lambda: set(),
    )
    assert not v.supports_group(adapter, -7)

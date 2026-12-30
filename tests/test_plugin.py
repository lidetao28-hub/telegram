import json
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest
from telegram import Update
from telegram.ext import MessageHandler, filters
from telegram_task_router import register, compat_v110 as v


@pytest.fixture
def site(tmp_path, request):
    from hermes_constants import set_hermes_home_override, reset_hermes_home_override

    home = tmp_path / "profiles" / getattr(request, "param", "qa-dev")
    data = home / "plugin-data" / "telegram-task-router"
    data.mkdir(parents=True)
    cfg = dict(bot_id=42, chat_ids=[-7], max_parallel=3)
    (data / "router.json").write_text(json.dumps(cfg))
    token = set_hermes_home_override(home)
    try:
        ctx = NS(
            state=NS(sdk_data_dir=data),
            register_platform_handler=Mock(),
            on_unload=Mock(),
        )
        yield ctx, data
    finally:
        reset_hermes_home_override(token)


@pytest.mark.parametrize("permitted", [False, True])
async def test_authority_decides_group_sender(site, monkeypatch, permitted):
    from plugins.platforms.telegram import telegram_live_gates

    _, data = site
    home = data.parents[1]
    monkeypatch.setattr(
        telegram_live_gates, "authorization_ready", AsyncMock(return_value=True)
    )
    m = NS(
        from_user=NS(id=87, is_bot=False),
        sender_chat=None,
        chat_id=-7,
        message_id=21,
        text="profile wake word",
        entities=[],
        parse_entity=Mock(),
        reply_to_message=None,
        external_reply=None,
    )
    event = NS(
        auto_skill=None,
        source=NS(thread_id=None, shared_session=False),
        get_command=lambda: None,
        text=m.text,
        raw_message=m,
    )
    identity = NS(
        multiplexed=True,
        transport_profile=home.name,
        runtime_profile=home.name,
        runtime_home=home,
        authorization_home=home,
    )
    runner = NS(
        _is_user_authorized_for_source=Mock(return_value=permitted),
        _mute_drops=lambda e: False,
    )
    adapter = NS(
        _owner_profile=home.name,
        gateway_runner=runner,
        _canonicalize=lambda src: identity,
        _should_drop_delayed_delivery=lambda: False,
        _is_user_authorized_from_message=Mock(return_value=True),
        consume_vault_code_reply=AsyncMock(return_value=False),
        _current_bot_username=lambda: "QaBot",
        _effective_message_thread_id=lambda m: None,
        _should_process_message=Mock(return_value=True),
        _build_triggered_event=AsyncMock(return_value=event),
    )
    router = NS(
        store=NS(lookup_parent=Mock(return_value=None)), running={}, accept=Mock()
    )
    await v.intake(adapter, NS(message=m), NS(id=42), home, router)
    assert router.accept.call_count == int(permitted)
    if permitted:
        assert router.accept.call_args.args[1].actor == 87
        runner._is_user_authorized_for_source.return_value = False
        assert not router.accept.call_args.args[-1]()
    adapter._is_user_authorized_from_message.return_value = False
    adapter._build_triggered_event.reset_mock()
    await v.intake(adapter, NS(message=m), NS(id=42), home, router)
    adapter._build_triggered_event.assert_not_awaited()


def test_config(site):
    ctx, data = site
    home = data.parents[1]
    skill = home / "skills" / "fixture" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    paths = [home / "config.yaml", skill, home / "SOUL.md", data / "router.json"]
    for f in paths[:-1]:
        f.write_text("test")

    def snapshot():
        return [(x.read_bytes(), x.stat().st_mtime_ns, x.stat().st_mode) for x in paths]

    before = snapshot()
    register(ctx)
    ctx.register_platform_handler.assert_called_once()
    ctx.on_unload.call_args.args[0]()
    assert snapshot() == before
    assert {p.name for p in data.iterdir()} == {"router.json", "router.sqlite3"}


@pytest.mark.parametrize(
    "edit",
    [
        {"bot_id": True},
        {"user_ids": [4]},
        {"chat_ids": [0]},
        {"max_parallel": 1},
        {"unlisted_users": "allow"},
        {"toolsets": []},
        {"skills": ["x"]},
        {"model": "custom"},
    ],
)
def test_bad_config(site, edit):
    ctx, data = site
    file = data / "router.json"
    cfg = json.loads(file.read_text())
    cfg.update(edit)
    file.write_text(json.dumps(cfg))
    with pytest.raises(ValueError):
        register(ctx)
    assert (
        not ctx.register_platform_handler.called
        and not (data / "router.sqlite3").exists()
    )


def test_no_config_or_symlink(site, tmp_path):
    ctx, data = site
    path = data / "router.json"
    path.unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        register(ctx)
    path.symlink_to(tmp_path / "external")
    with pytest.raises(ValueError):
        register(ctx)
    path.unlink()
    path.write_text(json.dumps(dict(bot_id=42, chat_ids=[-7])))
    (data / "router.sqlite3").symlink_to(tmp_path / "external")
    with pytest.raises(ValueError):
        register(ctx)
    assert not (tmp_path / "external").exists()


def test_other_profile(site, tmp_path):
    from hermes_constants import set_hermes_home_override, reset_hermes_home_override

    ctx, _ = site
    token = set_hermes_home_override(tmp_path / "profiles" / "other")
    try:
        register(ctx)
        ctx.register_platform_handler.assert_not_called()
    finally:
        reset_hermes_home_override(token)


@pytest.mark.parametrize(
    "site", ["qa-dev", "qa-test", "qa-uat", "qa-prod"], indirect=True
)
def test_filter(site, monkeypatch):
    from plugins.platforms.telegram.adapter import TelegramAdapter

    ctx, data = site
    profile = data.parents[1].name
    register(ctx)
    method, factory = ctx.register_platform_handler.call_args.args
    assert method == "telegram"
    app = NS(bot=NS(id=42), add_handler=Mock())
    a = object.__new__(TelegramAdapter)
    a._owner_profile = "other"
    a.config = NS(
        extra={
            "require_mention": True,
            "group_topics": [
                {"chat_id": -7, "topics": [{"thread_id": 75, "skill": "native"}]}
            ],
        }
    )
    factory(app, a)
    app.add_handler.assert_not_called()
    a._owner_profile = "qa-test" if profile == "qa-dev" else "qa-dev"
    factory(app, a)
    app.add_handler.assert_not_called()
    a._owner_profile = profile
    monkeypatch.setattr(v, "native_control", lambda a, m: m.text == "yes")
    factory(app, a)
    assert app.add_handler.call_args.kwargs["group"] == 0
    handler = app.add_handler.call_args.args[0]
    core = MessageHandler(filters.ALL, AsyncMock())

    def first(
        text="@QaBot test", kind="mention", chat=-7, user=4, topic=None, edited=False
    ):
        raw = {
            "chat": {"type": "supergroup", "id": chat, "is_forum": topic is not None},
            "date": 1,
            "text": text,
            "message_id": 10,
            "from": {"id": user, "first_name": "Caller", "is_bot": False},
            "entities": [{"type": kind, "offset": 0, "length": len(text.split()[0])}],
        }
        if topic:
            raw.update(message_thread_id=topic, is_topic_message=True)
        u = Update.de_json(
            {"update_id": 100, "edited_message" if edited else "message": raw}, None
        )
        return next(h for h in [handler, core] if h.check_update(u))

    assert first() is handler
    assert first("yes", "bold") is core
    assert first("/help", "bot_command") is core
    assert first(topic=75) is core
    assert first(topic=76) is core
    assert first(user=5) is handler
    assert first(chat=-9) is core
    assert first(edited=True) is core
    app.bot.id = 101
    assert first() is core
    ctx.on_unload.call_args.args[0]()
    app.bot.id = 42
    assert first() is core

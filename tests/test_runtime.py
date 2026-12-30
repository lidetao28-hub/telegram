from types import SimpleNamespace as NS
from unittest.mock import Mock
import pytest
from telegram_task_router import compat_v110 as v


@pytest.mark.parametrize("profile", ["qa-dev", "qa-test", "qa-uat", "qa-prod"])
def test_native_key_retains_address(profile):
    from gateway.session import SessionSource, build_session_key
    from gateway.config import Platform
    import dataclasses

    src = SessionSource(
        platform=Platform.TELEGRAM,
        chat_id="-7",
        chat_type="group",
        user_id="4",
        message_id="12",
        profile=profile,
    )
    event = NS(
        source=src,
        text="native text",
        channel_prompt="gateway",
        message_id="12",
        metadata={},
    )
    control = dataclasses.asdict(src)

    def key(s):
        return build_session_key(s, profile=profile)

    adapter = NS(
        _owner_profile=profile,
        gateway_runner=NS(_session_key_for_source=key),
        _event_session_key=lambda e: key(e.source),
    )
    assert hasattr(v, "partition")
    route = v.partition(adapter, event, "a" * 32)
    assert route != key(src) and route == key(
        SessionSource.from_dict(event.source.to_dict())
    )
    assert dataclasses.asdict(src) == control
    for k in (
        "chat_id",
        "thread_id",
        "user_id",
        "user_id_alt",
        "chat_type",
        "platform",
        "profile",
    ):
        assert getattr(event.source, k) == getattr(src, k)
    assert (
        event.text == "native text"
        and event.channel_prompt == "gateway"
        and event.metadata == {}
    )
    assert event.reply_anchor_override == "12"
    with pytest.raises(ValueError):
        v.partition(adapter, NS(source=src, message_id="12"), "bad:route")
    adapter._owner_profile = "qa-test" if profile == "qa-dev" else "qa-dev"
    with pytest.raises(RuntimeError):
        v.partition(adapter, NS(source=src, message_id="12"), "a" * 32)


async def test_no_agent_overrides():
    from gateway.session import SessionSource
    from gateway.config import Platform
    from gateway.platforms.event import MessageEvent, MessageType
    from gateway.session_policy import policy_for_source
    from gateway.run import GatewayRunner
    from plugins.platforms.telegram.adapter import TelegramAdapter
    from hermes_cli.plugins import PluginContext

    for cls, attrs in [
        (GatewayRunner, "_session_key_for_source _handoff_repoint"),
        (
            TelegramAdapter,
            "_build_triggered_event _effective_message_thread_id _event_session_key _send_final_text _deliver_attachments",
        ),
        (PluginContext, "register_platform_handler on_unload"),
    ]:
        assert all(callable(getattr(cls, attr, None)) for attr in attrs.split())
    event = MessageEvent(
        source=SessionSource(
            platform=Platform.TELEGRAM, chat_id="-7", chat_type="group", user_id="4"
        ),
        text="probe",
        message_type=MessageType.TEXT,
    )
    assert policy_for_source(None, event.source) is None
    assert not any(
        hasattr(v, k)
        for k in (
            "bind",
            "connect",
            "profile_identity",
            "answer",
            "validate_tools",
            "selected_tools",
        )
    )


def test_native_control_pending():
    runner = NS(
        _session_key_for_source=Mock(return_value="original"),
        _peek_session_state=Mock(
            return_value=NS(persistent=NS(update_prompt_pending=True))
        ),
    )
    adapter = NS(
        gateway_runner=runner,
        _source_from_message_for_auth=Mock(),
        _canonicalize=Mock(),
    )
    assert v.native_control(adapter, NS(text="ok"))

"""Hermes 1.1.0 native messaging boundary. No local session or inference policy."""

import asyncio
import re
from pathlib import Path
from types import SimpleNamespace

from .delivery import Receipts
from .resolver import resolve

PROFILES = frozenset({"qa-dev", "qa-test", "qa-uat", "qa-prod"})


def _profile(adapter):
    profile = getattr(adapter, "_owner_profile", None)
    if profile not in PROFILES:
        raise RuntimeError("unsupported Telegram adapter owner")
    return profile


def partition(adapter, event, task):
    """Use a group-only key discriminator; never substitute a wire topic or sender."""
    from gateway.session_identity import replace_source

    source = event.source
    if (
        not re.fullmatch("[0-9a-f]{32}", task)
        or source.chat_type != "group"
        or source.thread_id
        or source.prospective_thread_id
        or source.shared_session
    ):
        raise ValueError("unsupported native route")
    lane = "ttr-" + task
    event.source = replace_source(source, prospective_thread_id=lane)
    event.reply_anchor_override = str(event.message_id)
    key = adapter._event_session_key(event)
    runner = adapter.gateway_runner
    if (
        not key.startswith(
            f"agent:{_profile(adapter)}:telegram:thread:{source.chat_id}:{lane}"
        )
        or key != runner._session_key_for_source(event.source)
        or key == runner._session_key_for_source(source)
    ):
        raise RuntimeError("Hermes did not isolate this session")
    return key


async def reserve_empty(sessions, source, key, authority):
    # On a key miss, 1.1.0 normally recovers the latest session for the
    # physical peer. The peer tuple does not include prospective_thread_id.
    entry = await sessions.get_or_create_session(source, force_new=True)
    row = await asyncio.to_thread(authority.persistence.sessions.get, entry.session_id)
    if (
        not row
        or entry.session_key != key
        or row.session_key != key
        or row.source != "telegram"
        or row.ended_at is not None
        or row.message_count != 0
        or await asyncio.to_thread(authority.logical_owner, entry.session_id)
        != entry.session_id
    ):
        raise RuntimeError("cannot reserve an empty Telegram session")
    return entry.session_id


async def mount_previous(adapter, store, task, event, key, authority):
    """Prove the route and pin its owner before the native handler runs."""
    previous = store.sid(task)
    runner = adapter.gateway_runner
    sessions = runner.async_session_store
    entry = await sessions.lookup_by_session_key(key)
    if previous is None:
        if entry is not None:
            raise RuntimeError("unbound task already has a route")
        sid = await reserve_empty(sessions, event.source, key, authority)
        store.pin(task, sid)
        return
    if entry is not None:
        # v0.2.0 could leave several route entries pointing at one peer row.
        # A matching in-memory key alone is not an ownership proof.
        current = await asyncio.to_thread(
            authority.persistence.sessions.get, entry.session_id
        )
        if (
            not current
            or current.session_key != key
            or current.source != "telegram"
            or current.ended_at is not None
            or any(
                other.session_key != key and other.session_id == entry.session_id
                for other in await sessions.list_sessions()
            )
            or await asyncio.to_thread(authority.logical_owner, entry.session_id)
            != previous
        ):
            raise RuntimeError("native route changed")
        return
    if not previous.startswith("local-"):
        raise RuntimeError("missing native session")
    root, aid = store.legacy_proof(task)
    row = await asyncio.to_thread(
        authority.persistence.admissions.get, admission_id=aid
    )
    if (
        not row
        or row.request_id != f"ttr-{task}-{root}"
        or row.target_session_id != previous
        or row.status != "terminal"
        or row.outcome != "completed"
    ):
        raise RuntimeError("unverified legacy session")
    origin = await asyncio.to_thread(authority.persistence.sessions.get, previous)
    if (
        not origin
        or origin.source != "tool"
        or origin.created_source != "tool"
        or not (origin.session_key or "").startswith(
            f"agent:{_profile(adapter)}:local:"
        )
    ):
        raise RuntimeError("legacy conversation already moved")
    # Hermes hands off a conversation's current head, not necessarily the
    # requested id. Never mount a later /new segment or an unrelated CLI turn.
    owner, head = await authority.persistence.aio.bindings.handoff_head(previous)
    if owner != previous or head != previous:
        raise RuntimeError("legacy session head changed")
    history = await asyncio.to_thread(
        authority.persistence.admissions.list, session_id=previous, pending_only=False
    )
    if (
        not history
        or any(
            r.target_session_id != previous
            or r.status != "terminal"
            or r.outcome != "completed"
            for r in history
        )
        or {(r.admission_id, r.request_id) for r in history} != store.legacy_turns(task)
    ):
        raise RuntimeError("legacy history does not belong exclusively to this task")
    # The handoff helper calls get_or_create_session before switching. Never
    # let it adopt (and subsequently close) an unrelated group conversation.
    await reserve_empty(sessions, event.source, key, authority)
    moved = await runner._handoff_repoint(
        SimpleNamespace(source=event.source), key, previous
    )
    if await asyncio.to_thread(authority.logical_owner, moved.session_id) != previous:
        raise RuntimeError("legacy handoff mismatch")


async def execute(store, task, q, adapter, event, allowed):
    # Mirror gateway.session_ingress.dispatch_shared_busy's native observer.
    # The actual Telegram handler owns auth, pre-dispatch, FIFO admission,
    # activity/typing, agent construction, prompts, tools and approvals.
    from gateway.session_authorities import require_active_authority
    from gateway.session_ingress import deliver_response, _run_own_post_delivery
    from gateway.session_producer_lifecycle import close_observed_turn
    from gateway.run import _async_profile_runtime_scope

    home = store.data.parents[1]
    async with _async_profile_runtime_scope(home):
        runner = adapter.gateway_runner
        authority = require_active_authority(runner)
        if (
            Path(authority.profile_id).resolve() != home
            or not owned(adapter, home)
            or runner._adapter_for_source(event.source) is not adapter
        ):
            raise RuntimeError("inactive Telegram adapter")
        key = partition(adapter, event, task)
        await mount_previous(adapter, store, task, event, key, authority)
        if not allowed():
            return "denied"
        event._producer_delivery = True
        event._busy_observed = True
        event._turn_marker_handoff = True
        delivered = False
        try:
            response = await adapter._message_handler(event)
            observed = getattr(event, "_observed_turn", None)
            if observed:
                owner, aid = observed
                if owner is not authority:
                    raise RuntimeError("authority mismatch")
                row = await asyncio.to_thread(
                    authority.persistence.admissions.get, admission_id=aid
                )
                if not row or row.request_id != str(q.mid) or row.status != "terminal":
                    raise RuntimeError("unsettled native turn")
                store.pin(task, row.target_session_id)
                store.mark(q, "submitted", aid)
            elif not response:
                return "denied"
            if not allowed():
                return "withheld"
            store.mark(q, "sending")
            sink = Receipts(adapter, store, q, task, allowed)
            delivered = await deliver_response(sink, event, key, response)
            if not delivered:
                return "delivery_unknown"
            return "done" if observed else "denied"
        finally:
            try:
                await close_observed_turn(event, delivered)
            finally:
                await adapter._release_turn_marker(event)
                await _run_own_post_delivery(adapter, key, event)


def supports_group(adapter, chat):
    # Streaming bypasses the final receipt callback. Preserve native streaming
    # instead of disabling it or guessing which messages belong to which turn.
    from gateway.run_config_loaders import streaming_config_for_source

    if streaming_config_for_source(
        getattr(adapter, "gateway_runner", None),
        SimpleNamespace(profile=_profile(adapter)),
    ).globally_enabled:
        return False
    # Do not reinterpret a free-response group or a shared observation session.
    return (
        adapter._telegram_require_mention()
        and not adapter._telegram_observe_unmentioned_group_messages()
        and str(chat) not in adapter._telegram_free_response_chats()
    )


def owned(adapter, home):
    return (
        home.name in PROFILES and getattr(adapter, "_owner_profile", None) == home.name
    )


def live(adapter, event, home, *, mapped_reply=False):
    from agent.estop import paused_reply

    r = adapter.gateway_runner
    i = adapter._canonicalize(event.source)
    return bool(
        owned(adapter, home)
        and i
        and i.multiplexed
        and i.transport_profile == i.runtime_profile == home.name
        and i.runtime_home.resolve() == i.authorization_home.resolve() == home.resolve()
        and not getattr(r, "_draining", False)
        and not getattr(r, "_startup_restore_in_progress", False)
        and not adapter._should_drop_delayed_delivery()
        and paused_reply() is None
        # In 1.1.0 spoken_mention supplies only the final trigger bit, after
        # the chat, topic, foreign-bot and sender gates. No synthetic Telegram
        # mention is inserted into the text or the event.
        and adapter._should_process_message(
            event.raw_message, spoken_mention=mapped_reply
        )
        and r._is_user_authorized_for_source(event.source) is True
        and not r._mute_drops(event)
    )


def prompt_target(adapter, m, bot, running):
    """Only an exact prompt reply by the owner may bypass its blocked lane."""
    parent = m.reply_to_message
    if not parent:
        return None
    for prompt in getattr(adapter, "_clarify_state", {}).values():
        if prompt.chat_id != str(m.chat_id) or prompt.message_id != str(
            parent.message_id
        ):
            continue
        for task, scope in running.items():
            if scope != (bot, m.chat_id, "", m.from_user.id):
                continue
            prefix = f"agent:{_profile(adapter)}:telegram:thread:{m.chat_id}:ttr-{task}"
            if prompt.session_key in (prefix, prefix + ":" + str(m.from_user.id)):
                return task, prompt.session_key
    return None


async def intake(adapter, update, bot, home, router):
    from gateway.platforms.event import MessageType
    from gateway.run import _async_profile_runtime_scope
    from plugins.platforms.telegram.telegram_live_gates import authorization_ready

    m = update.message
    if not m or not m.from_user or m.from_user.is_bot or m.sender_chat:
        return
    async with _async_profile_runtime_scope(home):
        if not await authorization_ready(
            adapter
        ) or not adapter._is_user_authorized_from_message(m):
            return
        if await adapter.consume_vault_code_reply(m):
            return
        prompt = prompt_target(adapter, m, bot.id, router.running)
        if prompt is not None:
            task, key = prompt
            if adapter._should_process_message(m):
                event = await adapter._build_triggered_event(
                    m, update, MessageType.TEXT
                )
                if (
                    live(adapter, event, home)
                    and partition(adapter, event, task) == key
                ):
                    # A clarification is a native control, never a new user turn.
                    await adapter.gateway_runner._hm_clarify_reply(
                        event, event.source, key
                    )
            return
        # A native trigger (including a wake word or reply to this Bot) is
        # sufficient. Only a verified own-task follow-up can omit the trigger.
        triggered = adapter._should_process_message(m)
        q = resolve(
            m,
            bot.id,
            adapter._current_bot_username(),
            adapter._effective_message_thread_id(m),
            lookup=router.store.lookup_parent,
            native_triggered=triggered,
        )
        if q is None or q.topic:
            return
        mapped = q.expected_task is not None
        if not triggered and not (
            mapped and adapter._should_process_message(m, spoken_mention=True)
        ):
            return
        event = await adapter._build_triggered_event(m, update, MessageType.TEXT)
        if (
            event.auto_skill
            or event.source.thread_id
            or event.source.shared_session
            or event.get_command()
        ):
            # A changed host binding or an @Bot /command after trigger cleanup.
            await adapter.handle_message(event)
            return
        if not event.text:
            return

        def allowed():
            return bot.id == q.bot and live(adapter, event, home, mapped_reply=mapped)

        if allowed():
            router.accept(bot, q, adapter, event, allowed)


def native_control(adapter, message):
    """Leave text belonging to a real Telegram prompt in PTB's original handler."""
    if not message.text:
        return False
    from approval import clarify_gateway, slash_confirm
    from approval.gate import has_blocking_approval

    runner = adapter.gateway_runner
    source = adapter._source_from_message_for_auth(message)
    adapter._canonicalize(source)
    key = runner._session_key_for_source(source)
    state = runner._peek_session_state(key)
    return bool(
        (state and state.persistent.update_prompt_pending)
        or clarify_gateway.get_pending_for_session(key, include_choice_prompts=True)
        or slash_confirm.get_pending(key)
        or has_blocking_approval(key)
    )

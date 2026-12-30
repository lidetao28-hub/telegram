"""Only select eligible Telegram updates. Hermes owns the entire agent turn."""

import json
import logging

from . import compat_v110 as v
from .router import Router
from .store import Store


def settings(data):
    path = data / "router.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError(
            "expected a regular router.json in plugin-data/telegram-task-router"
        )
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.keys() - {
        "bot_id",
        "chat_ids",
        "max_parallel",
    }:
        raise ValueError("only routing fields are supported")
    bid = config.get("bot_id")
    chats = config.get("chat_ids")
    n = config.get("max_parallel", 3)
    if not (
        type(bid) is int
        and bid > 0
        and type(n) is int
        and 3 <= n <= 16
        and isinstance(chats, list)
        and chats
        and all(type(x) is int and x < 0 for x in chats)
    ):
        raise ValueError("expected a bot, explicit Telegram groups and 3..16 lanes")
    return bid, frozenset(chats), n


def register(ctx):
    from hermes_constants import get_hermes_home

    home = get_hermes_home().resolve()
    if home.name not in v.PROFILES or home.parent.name != "profiles":
        return
    data = ctx.state.sdk_data_dir.resolve()
    if data != home / "plugin-data" / "telegram-task-router":
        raise ValueError("unexpected data directory")
    bid, chats, n = settings(data)
    router = Router(Store(data), n, v.execute)

    def wire(app, adapter):
        if not v.owned(adapter, home):
            return
        from telegram.ext import MessageHandler, filters

        class Target(filters.MessageFilter):
            def filter(self, m):
                # Group zero is first-match. Decline *before* taking over a
                # native command, prompt, DM or forum topic. Native passthrough
                # must decline here; returning from receive consumes the update.
                return bool(
                    app.bot.id == bid
                    and m.chat_id in chats
                    and not router.lanes.closed
                    and m.chat.type in ("group", "supergroup")
                    and m.from_user
                    and not m.from_user.is_bot
                    and not m.sender_chat
                    and not adapter._effective_message_thread_id(m)
                    and v.supports_group(adapter, m.chat_id)
                    and not v.native_control(adapter, m)
                )

        async def receive(update, context):
            try:
                await v.intake(adapter, update, context.bot, home, router)
            except OverflowError:
                await update.message.reply_text(
                    "任务队列已满，请稍后重新 @。", do_quote=True
                )
            except Exception as exc:
                logging.getLogger(__name__).error(
                    "router intake: %s", type(exc).__name__
                )

        app.add_handler(
            MessageHandler(
                filters.UpdateType.MESSAGE & filters.TEXT & ~filters.COMMAND & Target(),
                receive,
                block=True,
            ),
            group=0,
        )

    ctx.register_platform_handler("telegram", wire)
    ctx.on_unload(router.lanes.close)

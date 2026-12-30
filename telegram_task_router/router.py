import asyncio
import logging
from .lanes import Lanes


class Router:
    capacity = 128

    def __init__(self, store, limit, execute):
        self.store, self.execute, self.lanes = store, execute, Lanes(limit)
        self.running = {}

    def accept(self, bot, q, adapter, event, allowed):
        if self.lanes.closed or bot.id != q.bot:
            return None
        if len(self.lanes.tasks) >= self.capacity:
            raise OverflowError("queue capacity")
        task = self.store.claim(q)
        if task:
            self.lanes.put(task, lambda: self.run(task, q, adapter, event, allowed))
        return task

    async def run(self, task, q, adapter, event, allowed):
        try:
            if not allowed():
                self.store.mark(q, "denied")
                return
            if self.store.unsettled(task, q):
                self.store.mark(q, "blocked")
                await event.raw_message.reply_text(
                    "前一轮状态未确认，请联系管理员核对或不引用另开任务。",
                    do_quote=True,
                )
                return
            self.store.mark(q, "starting")
            self.running[task] = q.scope
            state = await self.execute(self.store, task, q, adapter, event, allowed)
            self.store.mark(q, state)
        except asyncio.CancelledError:
            self.store.fail(q)
            raise
        except Exception as exc:
            logging.getLogger(__name__).error(
                "routing task=%s cause=%s",
                task,
                getattr(exc, "sqlite_errorname", type(exc).__name__),
            )
            if self.store.fail(q) and allowed():
                await event.raw_message.reply_text(
                    "本轮会话或执行状态无法确认，已暂停该任务，不会自动重试。请核实后另发新问题。",
                    do_quote=True,
                )
        finally:
            self.running.pop(task, None)

import asyncio
import logging
from collections import Counter


class Lanes:
    def __init__(self, limit):
        self.gate = asyncio.Semaphore(limit)
        self.tasks = set()
        self.locks = {}
        self.count = Counter()
        self.closed = False

    def put(self, key, work):
        if self.closed:
            raise RuntimeError("closed")
        lock = self.locks.setdefault(key, asyncio.Lock())
        self.count[key] += 1

        async def run():
            async with lock, self.gate:
                await work()

        def finish(job):
            self.tasks.discard(job)
            self.count[key] -= 1
            if not self.count[key]:
                del self.count[key], self.locks[key]
            if not job.cancelled() and (exc := job.exception()):
                logging.getLogger(__name__).error(
                    "router worker: %s", type(exc).__name__
                )

        job = asyncio.create_task(run())
        self.tasks.add(job)
        job.add_done_callback(finish)

    async def join(self):
        if self.tasks:
            await asyncio.gather(*tuple(self.tasks), return_exceptions=True)

    def close(self):
        self.closed = True
        for job in tuple(self.tasks):
            loop = job.get_loop()
            if not loop.is_closed():
                loop.call_soon_threadsafe(job.cancel)

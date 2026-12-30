import asyncio
from importlib.util import find_spec


async def test_fifo():
    assert find_spec("telegram_task_router.lanes")
    from telegram_task_router.lanes import Lanes

    lanes = Lanes(3)
    start = []
    full = asyncio.Event()
    release = asyncio.Event()

    async def work(k):
        start.append(k)
        if len(start) == 3:
            full.set()
        await release.wait()

    for key in ("A1", "A2", "A3", "B1", "C1", "D1"):
        lanes.put(key[0], lambda k=key: work(k))
    await asyncio.wait_for(full.wait(), 2)
    assert set(start) == {"A1", "B1", "C1"}
    release.set()
    await asyncio.wait_for(lanes.join(), 2)
    assert start.index("A1") < start.index("A2") < start.index("A3")
    assert "D1" in start and not lanes.tasks and not lanes.locks


async def test_close():
    from telegram_task_router.lanes import Lanes

    lanes = Lanes(3)
    started = asyncio.Event()
    assert hasattr(lanes, "close")

    async def block():
        started.set()
        await asyncio.Event().wait()

    lanes.put("A", block)
    lanes.put("A", block)
    await started.wait()
    lanes.close()
    await asyncio.wait_for(lanes.join(), 2)
    assert lanes.closed and not lanes.tasks and not lanes.locks

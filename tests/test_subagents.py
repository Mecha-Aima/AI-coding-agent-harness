import asyncio
import threading
import time

import pytest
from helpers import text_reply, tool_reply

from klauso.harness import tool_dispatch_sync
from klauso.harness.interrupts import stream_abort_event
from klauso.subagents import runner

ALLOW_ALL = {"always_deny": [], "always_allow": [], "ask_user": []}


class FakeMessages:
    def __init__(self, replies=None, delay=0.0, on_call=None):
        self.replies = list(replies or [])
        self.delay = delay
        self.on_call = on_call
        self.calls = 0
        self.active = 0
        self.peak = 0
        self.lock = threading.Lock()

    def create(self, **kwargs):
        with self.lock:
            self.calls += 1
            self.active += 1
            self.peak = max(self.peak, self.active)
        time.sleep(self.delay)
        with self.lock:
            self.active -= 1
        if self.on_call:
            self.on_call()
        return self.replies.pop(0) if self.replies else text_reply("done")


@pytest.fixture
def fake(monkeypatch):
    stream_abort_event.clear()
    monkeypatch.setattr(tool_dispatch_sync, "load_rules", lambda: ALLOW_ALL)

    def install(**kwargs):
        msgs = FakeMessages(**kwargs)
        monkeypatch.setattr(runner, "client", type("C", (), {"messages": msgs})())
        return msgs

    yield install
    stream_abort_event.clear()


def test_fan_out_is_capped(fake):
    msgs = fake(delay=0.2)

    async def run():
        slots = asyncio.Semaphore(2)
        return await asyncio.gather(*[runner.spawn_bounded(slots, f"job {i}") for i in range(5)])

    assert asyncio.run(run()) == ["done"] * 5
    assert msgs.calls == 5 and msgs.peak == 2


def test_cancel_stops_after_current_turn(fake):
    msgs = fake(replies=[tool_reply("glob", {"pattern": "*.nothing"})], on_call=stream_abort_event.set)
    out = runner.run_subagent("look around")
    assert "cancelled" in out and msgs.calls == 1


def test_queued_subagent_skips_after_cancel(fake):
    msgs = fake()
    stream_abort_event.set()
    out = asyncio.run(runner.spawn_bounded(asyncio.Semaphore(1), "never runs"))
    assert "before it started" in out and msgs.calls == 0


def test_timeout_and_turn_cap(fake, monkeypatch):
    msgs = fake(replies=[tool_reply("glob", {"pattern": "*.nothing"})] * 5)
    monkeypatch.setattr(runner, "SUBAGENT_MAX_TURNS", 2)
    assert "2-turn limit" in runner.run_subagent("loop forever")
    assert msgs.calls == 2

    monkeypatch.setattr(runner, "SUBAGENT_TIMEOUT_S", 0)
    assert "timed out" in runner.run_subagent("too slow")

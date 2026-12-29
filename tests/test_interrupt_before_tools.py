import asyncio

from helpers import text_reply, tool_reply

from klauso.harness import interrupts, loop
from klauso.harness.cache import CacheStats


class FakeStream:
    def __init__(self, reply, on_enter=None):
        self.reply = reply
        self.on_enter = on_enter

    def __enter__(self):
        if self.on_enter:
            self.on_enter()
        return self

    def __exit__(self, *exc):
        return False

    @property
    def text_stream(self):
        return iter(())

    def get_final_message(self):
        return self.reply


def test_interrupt_answers_pending_tool_calls(monkeypatch):
    async def run():
        q = asyncio.Queue()
        interrupts.set_interrupt_queue(q)
        aloop = asyncio.get_running_loop()
        streams = [
            FakeStream(tool_reply("bash", {"command": "echo hi"}, "tu9"),
                       on_enter=lambda: aloop.call_soon_threadsafe(q.put_nowait, "stop please")),
            FakeStream(text_reply("ok, stopped")),
        ]
        fake = type("C", (), {"messages": type("M", (), {"stream": staticmethod(lambda **kw: streams.pop(0))})()})()
        monkeypatch.setattr(loop, "client", fake)
        monkeypatch.setattr(loop, "CACHE_MODE", "off")
        messages = [{"role": "user", "content": "run echo"}]
        await loop.run_until_idle(messages, [], set(), CacheStats())
        interrupts.set_interrupt_queue(None)
        return messages

    messages = asyncio.run(run())
    follow_up = messages[2]["content"]
    assert follow_up[0] == {"type": "tool_result", "tool_use_id": "tu9", "content": "Skipped: the user interrupted.", "is_error": True}
    assert follow_up[1] == {"type": "text", "text": "stop please"}
    assert messages[3]["content"][0].text == "ok, stopped"

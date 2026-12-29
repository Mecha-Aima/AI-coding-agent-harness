import asyncio
import os
import time
from typing import Any, Dict, List

from klauso.core.client import client
from klauso.core.settings import MODEL, SUBAGENT_MAX_TURNS, SUBAGENT_TIMEOUT_S
from klauso.harness.interrupts import stream_abort_event
from klauso.harness.tool_dispatch_sync import dispatch_tools_sync, extended_dispatch_map
from klauso.tools.schemas import EXTENDED_TOOLS


def _last_text(messages: List[Dict[str, Any]]) -> str:
    for msg in reversed(messages):
        if msg["role"] == "assistant":
            text = "".join(b.text for b in msg["content"] if getattr(b, "type", None) == "text")
            if text:
                return text
    return ""


def run_subagent(prompt: str) -> str:
    """Run one subagent until it answers, is cancelled with Ctrl+C, times out or hits its turn cap."""
    print(f"\033[35m  [subagent] spawned for: {prompt[:60]}...\033[0m")
    sub_system = (
        f"You are a subagent working on a specific subtask at {os.getcwd()}. "
        "Complete your task thoroughly. Summarize your result clearly at the end."
    )
    sub_messages: List[Dict[str, Any]] = [{"role": "user", "content": prompt}]
    dispatch = extended_dispatch_map()
    deadline = time.monotonic() + SUBAGENT_TIMEOUT_S
    stopped = f"hit the {SUBAGENT_MAX_TURNS}-turn limit"
    for _ in range(SUBAGENT_MAX_TURNS):
        if stream_abort_event.is_set():
            stopped = "was cancelled by the user"
            break
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            stopped = f"timed out after {SUBAGENT_TIMEOUT_S:.0f}s"
            break
        response = client.messages.create(
            model=MODEL,
            system=sub_system,
            messages=sub_messages,
            tools=EXTENDED_TOOLS,
            max_tokens=16000,
            timeout=remaining,
        )
        sub_messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            result = _last_text(sub_messages)
            print(f"\033[35m  [subagent] done: {result[:100]}...\033[0m")
            return result
        sub_messages.append({"role": "user", "content": dispatch_tools_sync(response.content, dispatch)})
    print(f"\033[35m  [subagent] {stopped}\033[0m")
    return f"[Subagent {stopped} before finishing. Last progress:]\n{_last_text(sub_messages) or '(none)'}"


async def spawn_bounded(slots: asyncio.Semaphore, prompt: str) -> str:
    """Run a subagent in a worker thread once one of the parallel slots is free."""
    async with slots:
        if stream_abort_event.is_set():
            return "[Subagent was cancelled by the user before it started.]"
        return await asyncio.to_thread(run_subagent, prompt)


SUBAGENT_TOOL_SCHEMA = {
    "name": "spawn_subagent",
    "description": (
        "Spawn a fresh subagent to handle a subtask in an isolated context. "
        "Use for exploration, risky operations, or tasks that should not pollute the main history. "
        "Several spawn_subagent calls in one turn run in parallel (a few at a time); give each a "
        "self-contained prompt and merge their summaries yourself."
    ),
    "input_schema": {
        "type": "object",
        "properties": {"prompt": {"type": "string", "description": "Detailed instructions for the subagent."}},
        "required": ["prompt"],
    },
}

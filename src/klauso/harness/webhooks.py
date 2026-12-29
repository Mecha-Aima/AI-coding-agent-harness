"""Outbound webhooks: post task and background-job events to configured URLs."""
import hashlib
import hmac
import json
import os
import queue
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from klauso.core.settings import CONFIG_DIR
from klauso.harness.events import bus

EVENTS = ("task_created", "task_claimed", "task_completed", "task_failed", "background_done")
RETRY_DELAY_S = 1.0
_queue: queue.Queue = queue.Queue()
_sender: Optional[threading.Thread] = None


def sign(secret: str, body: bytes) -> str:
    """Return the X-Klauso-Signature header value for a request body."""
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def load_hooks(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Read the webhook list from webhooks.yaml, or [] when there is none."""
    path = path or CONFIG_DIR / "webhooks.yaml"
    if not path.exists():
        return []
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("webhooks") or []


def deliver(hook: Dict[str, Any], event: str, data: Dict[str, Any]) -> bool:
    """POST one event to one hook with up to 3 tries; True if it was accepted."""
    body = json.dumps(
        {"event": event, "at": datetime.now(timezone.utc).isoformat(), "data": data}, default=str
    ).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "klauso", "X-Klauso-Event": event}
    secret = os.environ.get(hook.get("secret_env", "KLAUSO_WEBHOOK_SECRET"), "")
    if secret:
        headers["X-Klauso-Signature"] = sign(secret, body)
    error = ""
    for attempt in range(3):
        try:
            req = urllib.request.Request(hook["url"], data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status < 300:
                    return True
                error = f"HTTP {resp.status}"
        except Exception as e:
            error = str(e)
        time.sleep(RETRY_DELAY_S * 2**attempt)
    with open(".agent_events.log", "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] [webhook] EVENT={event} URL={hook['url']} FAILED={error}\n")
    return False


def _send_forever() -> None:
    while True:
        hook, event, data = _queue.get()
        try:
            deliver(hook, event, data)
        finally:
            _queue.task_done()


def _enqueuer(targets: List[Dict[str, Any]]):
    def handler(event: str, **data: Any) -> None:
        for hook in targets:
            _queue.put((hook, event, data))

    return handler


def start_webhooks(hooks: Optional[List[Dict[str, Any]]] = None) -> int:
    """Subscribe configured hooks to bus events; returns how many hooks are active."""
    global _sender
    hooks = load_hooks() if hooks is None else hooks
    for event in EVENTS:
        targets = [h for h in hooks if event in (h.get("events") or EVENTS)]
        if targets:
            bus.on(event, _enqueuer(targets))
    if hooks and _sender is None:
        _sender = threading.Thread(target=_send_forever, daemon=True, name="klauso-webhooks")
        _sender.start()
    return len(hooks)

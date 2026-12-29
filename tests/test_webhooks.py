import hashlib
import hmac

from helpers import start_receiver

import klauso.harness.webhooks as webhooks
from klauso.harness.events import bus


def test_event_is_posted_with_valid_signature(monkeypatch):
    monkeypatch.setenv("KLAUSO_WEBHOOK_SECRET", "s3cret")
    server, seen = start_receiver()
    url = f"http://127.0.0.1:{server.server_port}/hook"
    assert webhooks.start_webhooks([{"url": url, "events": ["task_completed"]}]) == 1

    bus.emit("task_created", task={"id": "skip"})
    bus.emit("task_completed", task={"id": "abc", "result": "ok"})
    webhooks._queue.join()
    server.shutdown()

    assert len(seen) == 1
    hit = seen[0]
    assert hit["json"]["event"] == "task_completed"
    assert hit["json"]["data"]["task"]["id"] == "abc"
    assert hit["headers"]["X-Klauso-Event"] == "task_completed"
    expected = "sha256=" + hmac.new(b"s3cret", hit["raw"], hashlib.sha256).hexdigest()
    assert hit["headers"]["X-Klauso-Signature"] == expected


def test_unreachable_hook_is_logged_not_raised(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(webhooks, "RETRY_DELAY_S", 0)
    server, _ = start_receiver()
    port = server.server_port
    server.shutdown()
    server.server_close()

    assert webhooks.deliver({"url": f"http://127.0.0.1:{port}/x"}, "task_failed", {}) is False
    assert "FAILED" in (tmp_path / ".agent_events.log").read_text()


def test_no_hooks_configured(tmp_path):
    assert webhooks.load_hooks(tmp_path / "missing.yaml") == []
    assert webhooks.start_webhooks([]) == 0

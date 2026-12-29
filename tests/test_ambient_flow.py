import json
import threading
import time
import urllib.request

from helpers import start_receiver, text_reply

from klauso.harness import tasks_todos, webhooks, workers
from klauso.harness.server import make_server


def test_task_posted_is_run_and_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(tasks_todos, "TASKS_FILE", tmp_path / ".agent_tasks.json")
    monkeypatch.setenv("KLAUSO_WEBHOOK_SECRET", "s3cret")
    fake = type("C", (), {"messages": type("M", (), {"create": staticmethod(lambda **kw: text_reply("changelog written"))})()})()
    monkeypatch.setattr(workers, "client", fake)

    receiver, seen = start_receiver()
    webhooks.start_webhooks([{"url": f"http://127.0.0.1:{receiver.server_port}/", "events": ["task_completed"]}])
    server = make_server("127.0.0.1", 0, "s3cret")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    workers.start_autonomous_workers(1, force=True)
    try:
        body = json.dumps({"description": "write the changelog"}).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/tasks", data=body, method="POST")
        req.add_header("X-Klauso-Signature", webhooks.sign("s3cret", body))
        task_id = json.loads(urllib.request.urlopen(req, timeout=5).read())["id"]

        deadline = time.monotonic() + 10
        while not seen and time.monotonic() < deadline:
            time.sleep(0.1)
    finally:
        workers.stop_autonomous_workers()
        server.shutdown()
        receiver.shutdown()

    assert seen, "no webhook arrived"
    task = seen[0]["json"]["data"]["task"]
    assert task["id"] == task_id and task["status"] == "done" and task["result"] == "changelog written"

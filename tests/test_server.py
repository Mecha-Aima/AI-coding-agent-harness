import json
import threading
import urllib.error
import urllib.request

import pytest

from klauso.harness import tasks_todos
from klauso.harness.server import make_server
from klauso.harness.webhooks import sign

SECRET = "s3cret"


@pytest.fixture
def base_url(tmp_path, monkeypatch):
    monkeypatch.setattr(tasks_todos, "TASKS_FILE", tmp_path / ".agent_tasks.json")
    server = make_server("127.0.0.1", 0, SECRET)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def call(url: str, body: bytes | None = None, signature: str | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=body, method="POST" if body is not None else "GET")
    if signature:
        req.add_header("X-Klauso-Signature", signature)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_signed_task_lands_on_board(base_url):
    body = json.dumps({"description": "write the changelog", "priority": "high"}).encode()
    code, data = call(f"{base_url}/tasks", body, sign(SECRET, body))
    assert code == 201
    tasks = json.loads(tasks_todos.TASKS_FILE.read_text())
    assert tasks[0]["id"] == data["id"]
    assert tasks[0]["priority"] == "high"

    code, listing = call(f"{base_url}/tasks", signature=sign(SECRET, b""))
    assert code == 200 and listing["tasks"][0]["description"] == "write the changelog"


def test_rejects_bad_requests(base_url):
    body = json.dumps({"description": "x"}).encode()
    assert call(f"{base_url}/tasks", body, sign("wrong", body))[0] == 401
    assert call(f"{base_url}/tasks", body)[0] == 401
    assert call(f"{base_url}/tasks")[0] == 401
    bad = json.dumps({"description": "x", "priority": "urgent"}).encode()
    assert call(f"{base_url}/tasks", bad, sign(SECRET, bad))[0] == 400
    assert call(f"{base_url}/tasks", b"not json", sign(SECRET, b"not json"))[0] == 400
    assert call(f"{base_url}/health")[0] == 200
    assert not tasks_todos.TASKS_FILE.exists()


def test_refuses_to_start_without_secret():
    with pytest.raises(ValueError):
        make_server("127.0.0.1", 0, "")

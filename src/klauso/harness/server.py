"""Signed local HTTP endpoint that feeds the task board in ambient mode."""
import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from klauso.harness.tasks_todos import _load_tasks, create_task
from klauso.harness.webhooks import sign

MAX_BODY = 64_000


class _Handler(BaseHTTPRequestHandler):
    secret = ""

    def _send(self, code: int, payload: Any) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _signed(self, body: bytes) -> bool:
        return hmac.compare_digest(self.headers.get("X-Klauso-Signature", ""), sign(self.secret, body))

    def do_GET(self) -> None:
        if self.path == "/health":
            return self._send(200, {"ok": True})
        if self.path != "/tasks":
            return self._send(404, {"error": "not found"})
        if not self._signed(b""):
            return self._send(401, {"error": "bad signature"})
        self._send(200, {"tasks": _load_tasks()})

    def do_POST(self) -> None:
        if self.path != "/tasks":
            return self._send(404, {"error": "not found"})
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BODY:
            return self._send(413, {"error": "body too large"})
        body = self.rfile.read(size)
        if not self._signed(body):
            return self._send(401, {"error": "bad signature"})
        try:
            data = json.loads(body)
            description = str(data["description"]).strip()
            priority = data.get("priority", "medium")
            depends_on = [str(d) for d in data.get("depends_on") or []]
        except (ValueError, KeyError, TypeError):
            return self._send(400, {"error": "expected JSON with a description"})
        if not description or priority not in ("high", "medium", "low"):
            return self._send(400, {"error": "description is empty or priority is not high, medium or low"})
        task = create_task(description, depends_on, priority)
        self._send(201, {"id": task["id"], "status": task["status"]})

    def log_message(self, format: str, *args: Any) -> None:
        pass


def make_server(host: str, port: int, secret: str) -> ThreadingHTTPServer:
    """Build the task endpoint; requests must be signed with secret."""
    if not secret:
        raise ValueError("A shared secret is required (set KLAUSO_WEBHOOK_SECRET).")
    handler = type("Handler", (_Handler,), {"secret": secret})
    return ThreadingHTTPServer((host, port), handler)

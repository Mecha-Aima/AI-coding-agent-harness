"""Shared test helpers: a local webhook receiver and fake model responses."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from typing import Any, Dict, List, Tuple


def start_receiver() -> Tuple[ThreadingHTTPServer, List[Dict[str, Any]]]:
    """Run a local HTTP server that records every POST it gets."""
    seen: List[Dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            seen.append({"headers": dict(self.headers), "raw": body, "json": json.loads(body)})
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, seen


def text_reply(text: str) -> SimpleNamespace:
    """A model response that ends the turn with text."""
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn")


def tool_reply(name: str, tool_input: Dict[str, Any], tool_id: str = "tu1") -> SimpleNamespace:
    """A model response that asks for one tool call."""
    block = SimpleNamespace(type="tool_use", id=tool_id, name=name, input=tool_input)
    return SimpleNamespace(content=[block], stop_reason="tool_use")

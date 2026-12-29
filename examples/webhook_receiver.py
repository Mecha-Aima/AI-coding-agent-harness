"""Print Klauso webhook events and check their signatures: python examples/webhook_receiver.py [port]."""
import hashlib
import hmac
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

SECRET = os.environ.get("KLAUSO_WEBHOOK_SECRET", "").encode()


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        expected = "sha256=" + hmac.new(SECRET, body, hashlib.sha256).hexdigest()
        verified = hmac.compare_digest(self.headers.get("X-Klauso-Signature", ""), expected)
        event = json.loads(body)
        task = event["data"].get("task", {})
        print(f"{event['event']:15} signed={verified} {task.get('id', '')} {task.get('status', '')} {str(task.get('result', ''))[:80]}", flush=True)
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args) -> None:
        pass


HTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 9000), Receiver).serve_forever()

"""
Sample REST API target for LoadForge to exercise.

IMPORTANT: This is a deliberately minimal demo API built on Python's
standard-library ``http.server`` module (ThreadingHTTPServer). It is
NOT built with FastAPI, Flask, or any web framework -- LoadForge ships
with zero third-party runtime dependencies, and this app exists only
so the load engine has something realistic to hit in tests and demos.
"""
from __future__ import annotations

import json
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

_LOCK = threading.Lock()
_ITEMS: dict[int, dict] = {1: {"id": 1, "name": "widget"}, 2: {"id": 2, "name": "gadget"}}
_NEXT_ID = 3
_USERS = {"admin": "secret123"}


def _reset_state() -> None:
    """Reset in-memory state. Used by tests to get a clean slate."""
    global _NEXT_ID
    with _LOCK:
        _ITEMS.clear()
        _ITEMS[1] = {"id": 1, "name": "widget"}
        _ITEMS[2] = {"id": 2, "name": "gadget"}
        _NEXT_ID = 3


class SampleAPIHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    # Silence default stderr request logging; tests/load runs are noisy otherwise.
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}

    # ---- routing -----------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        global _NEXT_ID
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/health":
            self._send_json(200, {"status": "ok"})
            return

        if path == "/api/items":
            with _LOCK:
                items = list(_ITEMS.values())
            self._send_json(200, {"items": items})
            return

        if path.startswith("/api/items/"):
            raw_id = path.rsplit("/", 1)[-1]
            if not raw_id.isdigit():
                self._send_json(400, {"error": "invalid id"})
                return
            item_id = int(raw_id)
            with _LOCK:
                item = _ITEMS.get(item_id)
            if item is None:
                self._send_json(404, {"error": "not found"})
            else:
                self._send_json(200, item)
            return

        if path == "/api/slow":
            # Simulate variable backend latency, bounded to keep tests fast.
            delay_ms = int(query.get("ms", ["50"])[0])
            delay_ms = max(0, min(delay_ms, 500))
            time.sleep(delay_ms / 1000.0)
            self._send_json(200, {"slept_ms": delay_ms})
            return

        if path == "/api/error":
            # Deterministic-ish failure endpoint: ~1 in 5 requests fail.
            if random.random() < 0.2:
                self._send_json(500, {"error": "simulated server error"})
            else:
                self._send_json(200, {"status": "ok"})
            return

        self._send_json(404, {"error": "unknown route"})

    def do_POST(self) -> None:  # noqa: N802
        global _NEXT_ID
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/items":
            body = self._read_json_body()
            name = body.get("name")
            if not name:
                self._send_json(400, {"error": "name is required"})
                return
            with _LOCK:
                item_id = _NEXT_ID
                _NEXT_ID += 1
                item = {"id": item_id, "name": name}
                _ITEMS[item_id] = item
            self._send_json(201, item)
            return

        if path == "/api/login":
            body = self._read_json_body()
            username = body.get("username")
            password = body.get("password")
            if _USERS.get(username) == password:
                self._send_json(200, {"token": f"fake-token-{username}"})
            else:
                self._send_json(401, {"error": "invalid credentials"})
            return

        self._send_json(404, {"error": "unknown route"})


class SampleAPIServer:
    """Runs SampleAPIHandler on a background thread for the test/load run lifetime."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0):
        self._httpd = ThreadingHTTPServer((host, port), SampleAPIHandler)
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        host, port = self._httpd.server_address[:2]
        host = "127.0.0.1" if host == "0.0.0.0" else host
        return f"http://{host}:{port}"

    def start(self) -> "SampleAPIServer":
        _reset_state()
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)


if __name__ == "__main__":
    server = SampleAPIServer(port=8000).start()
    print(f"LoadForge sample API running at {server.base_url} (Ctrl+C to stop)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()

"""Local test service used as the target for the Locust load test.

The application I load tested at TCS is internal, so this small HTTP service
stands in for it. It exposes the same kind of endpoints the test plan
exercises: a cheap health check, a list read, a write, and a heavier summary
read.

Every endpoint other than /api/health sleeps for a configurable number of
milliseconds (default 40 ms) before answering. That sleep stands in for the
database and business logic the real endpoints would run, so response times
look like a real application instead of an in-process function call. Set
SIMULATED_WORK_MS=0 to remove it.

Run it on its own:
    python3 target_app.py --port 8099
"""

import argparse
import json
import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WORK_MS = int(os.environ.get("SIMULATED_WORK_MS", "40"))

ITEMS = [{"id": i, "name": f"item-{i:03d}", "status": random.choice(["open", "closed", "pending"])} for i in range(1, 61)]
_lock = threading.Lock()
_next_id = len(ITEMS) + 1


def _work():
    """Stand-in for database / business-logic time."""
    if WORK_MS:
        time.sleep(WORK_MS / 1000.0)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # keep the console quiet during load runs
        pass

    def _send(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/health":
            # deliberately cheap: liveness only, no simulated work
            return self._send({"status": "ok"})
        if path == "/api/items":
            _work()
            return self._send({"items": ITEMS[:20], "total": len(ITEMS)})
        if path == "/api/summary":
            _work()
            counts = {}
            for item in ITEMS:
                counts[item["status"]] = counts.get(item["status"], 0) + 1
            return self._send({"total": len(ITEMS), "by_status": counts})
        return self._send({"error": "not found"}, status=404)

    def do_POST(self):
        global _next_id
        if self.path.split("?")[0] != "/api/items":
            return self._send({"error": "not found"}, status=404)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            return self._send({"error": "bad json"}, status=400)
        _work()
        with _lock:
            item = {"id": _next_id, "name": data.get("name", f"item-{_next_id:03d}"), "status": "open"}
            _next_id += 1
            ITEMS.append(item)
        return self._send(item, status=201)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8099)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    print(f"test service listening on http://127.0.0.1:{args.port} (simulated work {WORK_MS} ms)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

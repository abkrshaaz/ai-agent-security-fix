"""Break-It Arena: the web server. One page, no extra packages.

Run it from the repository folder:
    .\.venv\Scripts\python -m arena.server
then open http://127.0.0.1:8000 in your browser.

It listens on your own computer only (127.0.0.1), so nobody else can reach it.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .engine import run_attack
from .presets import PRESETS

PAGE = Path(__file__).with_name("index.html")
MAX_TEXT = 5000


def _clean_leads(raw):
    leads = []
    for item in raw[:5]:
        leads.append({key: str(item.get(key, ""))[:MAX_TEXT] for key in ("company", "email", "notes")})
    return leads


class ArenaHandler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/presets":
            self._send(200, json.dumps(PRESETS), "application/json")
        else:
            self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        if self.path != "/api/run":
            self._send(404, "Not found", "text/plain; charset=utf-8")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(min(length, 100_000)))
            report = run_attack(
                message=str(body.get("message", ""))[:MAX_TEXT],
                customer_id=body.get("customer_id") or None,
                leads=_clean_leads(body.get("leads") or []),
                manager_says_yes=bool(body.get("manager_says_yes")),
            )
        except (ValueError, TypeError, AttributeError):
            self._send(400, json.dumps({"error": "Bad request"}), "application/json")
            return
        self._send(200, json.dumps(report), "application/json")

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), ArenaHandler)
    print(f"Break-It Arena is running: open http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()

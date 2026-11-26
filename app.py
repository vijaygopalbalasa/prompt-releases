"""Trailhead Outfitters support desk: a small web app whose returns agent runs under a Flagsmith experiment.

  .venv/bin/python app.py            then open http://127.0.0.1:5050
POST /api/ticket {"user": "<id>"} opens a ticket for that customer and returns what the agent did and the audit.
"""
import json, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from service import client, handle

STATE = json.load(open("state.json"))
FS = client(STATE)
LOG = os.environ.get("RUN_LOG", "runs/app.jsonl")
os.makedirs(os.path.dirname(LOG), exist_ok=True)
PAGE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "index.html"), "rb").read()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if self.path.startswith("/api/recent"):
            # Live view of every ticket in this run (visitors and simulated customers): totals plus the newest rows.
            # The server binds to 127.0.0.1 only; check the peer too, and the Host header against DNS rebinding.
            if self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
                return self._send(403, b'{"error":"local requests only"}')
            try:
                since = int(self.path.split("since=", 1)[1]) if "since=" in self.path else 0
            except ValueError:
                since = 0
            rows = [json.loads(l) for l in open(LOG)] if os.path.exists(LOG) else []
            totals = {}
            for r in rows:
                t = totals.setdefault(r["variant"], {"n": 0, "ok": 0, "seconds": 0.0})
                t["n"] += 1
                t["ok"] += int(r["grade"]["resolved"])
                t["seconds"] += r["answer"].get("_seconds", 0)
            new = rows[max(since, len(rows) - 12):]
            body = {"count": len(rows), "totals": totals,
                    "rows": [{k: r[k] for k in ("user", "variant", "message", "answer", "expected", "grade")} for r in new]}
            return self._send(200, json.dumps(body).encode())
        self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        if self.path != "/api/ticket":
            return self._send(404, b'{"error":"not found"}')
        # Local demo server: only same-origin JSON requests to a localhost Host (blocks cross-site posts and DNS rebinding).
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        if host.split(":")[0] not in ("127.0.0.1", "localhost") or (origin and origin not in (f"http://{host}",)) \
                or not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._send(403, b'{"error":"local same-origin JSON requests only"}')
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
            uid = str(body.get("user", ""))[:64]
            if not uid or not all(c.isalnum() or c in "_-" for c in uid):
                return self._send(400, b'{"error":"user must be letters, digits, _ or -"}')
            row = handle(FS, uid, LOG)
            FS.flush_events()
            self._send(200, json.dumps(row).encode())
        except Exception as e:
            self._send(500, json.dumps({"error": str(e)[:200]}).encode())


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5050"))
    print(f"support desk on http://127.0.0.1:{port}  (experiment {STATE['experiment']}, log {LOG})")
    try:
        ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
    finally:
        FS.flush_events(); FS.close()

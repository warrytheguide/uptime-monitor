"""Demo helper: a breakable website and a webhook receiver (stdlib only).

GET  /health          200, or 500 while "site" is broken
POST /toggle/site     break / repair the website
POST /webhook         receives notifications (503 while "webhook" is broken)
POST /toggle/webhook  break / repair the webhook receiver
GET  /webhooks        list received notifications
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

broken = {"site": False, "webhook": False}
received = []


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self.reply(500 if broken["site"] else 200, {"broken": broken["site"]})
        elif self.path == "/webhooks":
            self.reply(200, received)
        else:
            self.reply(404, {})

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path in ("/toggle/site", "/toggle/webhook"):
            name = self.path.rsplit("/", 1)[1]
            broken[name] = not broken[name]
            self.reply(200, broken)
        elif self.path == "/webhook" and not broken["webhook"]:
            received.append(json.loads(body))
            self.reply(200, {})
        else:
            self.reply(503 if self.path == "/webhook" else 404, {})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()

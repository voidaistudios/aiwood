"""Local preview: serves the static site and forwards /api/* to the tools API, like Caddy does on the server.

  python devserver.py /path/to/site 8899 8810
"""
import http.client
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

SITE, PORT, API = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])


class P(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=SITE, **k)

    def log_message(self, *a):
        pass

    def proxy(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else None
        c = http.client.HTTPConnection("127.0.0.1", API, timeout=30)
        hdrs = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection")}
        hdrs["X-Forwarded-For"] = self.client_address[0]
        c.request(self.command, self.path, body=body, headers=hdrs)
        r = c.getresponse()
        data = r.read()
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in ("transfer-encoding", "connection", "server", "date"):
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        return self.proxy() if self.path.startswith("/api/") else super().do_GET()

    def do_POST(self):
        return self.proxy() if self.path.startswith("/api/") else self.send_error(405)


ThreadingHTTPServer(("127.0.0.1", PORT), P).serve_forever()

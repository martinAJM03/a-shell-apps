"""The page's local HTTP server.

Like BariStore's web.py: bind 127.0.0.1 on a random port, put every route
under a random key, check the Host header, and serve the page as plain files.
No framework and no build step.
"""

import json
import pkgutil
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/hello": ("hello.html", "text/html; charset=utf-8"),
    "/draw": ("draw.html", "text/html; charset=utf-8"),
    "/draw.css": ("draw.css", "text/css; charset=utf-8"),
    "/draw.js": ("draw.js", "text/javascript; charset=utf-8"),
}
ACTION_BODY = 64 << 10


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        # Polling requests can be cut when iOS suspends a-Shell. Do not print a
        # traceback for those.
        pass


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, kind="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def _route(self):
        web = self.server.web
        host = self.headers.get("Host") or ""
        if host not in ("127.0.0.1:%d" % web.port, "localhost:%d" % web.port):
            self._send(403, "Forbidden", "text/plain; charset=utf-8")
            return None
        parts = urllib.parse.urlsplit(self.path)
        prefix = "/" + web.key + "/"
        if not parts.path.startswith(prefix):
            self._send(403, "Forbidden", "text/plain; charset=utf-8")
            return None
        route = "/" + parts.path[len(prefix):]
        return route, urllib.parse.parse_qs(parts.query)

    def _body(self, most):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._send(400, "Bad request", "text/plain; charset=utf-8")
            return None
        if n < 0 or n > most:
            self._send(413, "Too large", "text/plain; charset=utf-8")
            return None
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        r = self._route()
        if r is None:
            return
        route, _query = r
        store = self.server.web.store
        if route in FILES:
            name, kind = FILES[route]
            data = pkgutil.get_data(__package__, "page/" + name)
            if data is None:
                return self._send(404, "Not found", "text/plain; charset=utf-8")
            return self._send(200, data, kind)
        if route == "/api/state":
            return self._json(store.snapshot())
        self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        r = self._route()
        if r is None:
            return
        route, _query = r
        if route != "/api/action":
            return self._send(404, "Not found", "text/plain; charset=utf-8")
        raw = self._body(ACTION_BODY)
        if raw is None:
            return
        try:
            request = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return self._json({"ok": False, "message": "The request is not JSON."}, 400)
        if not isinstance(request, dict):
            return self._json({"ok": False, "message": "The request must be a JSON object."}, 400)
        store = self.server.web.store
        action = request.get("action")
        if action == "refresh":
            ok, message = store.start_refresh()
        elif action == "install":
            ok, message = store.start_install(request.get("key"))
        else:
            return self._json({"ok": False, "message": "Unknown action."}, 400)
        if not ok:
            return self._json({"ok": False, "message": message}, 409 if "already running" in message else 400)
        return self._json({"ok": True})

    def do_HEAD(self):
        self.send_response(405)
        self.send_header("Content-Length", "0")
        self.end_headers()


class Web:
    """The page's server at 127.0.0.1:`port` (0 picks a free port), under `key`."""

    def __init__(self, store, key, port=0):
        self.store = store
        self.key = key
        self.port = port
        self.server = None
        self.thread = None

    def start(self):
        self.server = Server(("127.0.0.1", self.port), Handler)
        self.server.web = self
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.2},
            daemon=True,
            name="web",
        )
        self.thread.start()

    def url(self):
        return "http://127.0.0.1:%d/%s/" % (self.port, self.key)

    def stop(self):
        server, self.server = self.server, None
        if server is not None:
            server.shutdown()
            server.server_close()

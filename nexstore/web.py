"""The NexStore page's local HTTP server.

Like BariStore's web.py: bind 127.0.0.1 on a random port, put every route
under a random key, check the Host header, and serve plain files. No
framework and no build step.
"""

import json
import os
import pkgutil
import re
import threading
import time
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import bridge as bridge_mod

FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/assets/repositories.png": ("assets/repositories.png", "image/png"),
    "/assets/unknown.png": ("assets/unknown.png", "image/png"),
    "/assets/icon.png": ("assets/icon.png", "image/png"),
    "/assets/cert.png": ("assets/cert.png", "image/png"),
}
ICON_PATH = re.compile(r"^/api/icon/([A-Za-z0-9-]{1,64})$")
ACTION_BODY = 256 << 10
MAX_UPLOAD = 2 << 30
UPLOAD_CHUNK = 64 << 10


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        # Polling requests can be cut when iOS suspends a-Shell. Do not print
        # a traceback for those.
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

    def _upload(self, query):
        store = self.server.web.store
        with store.lock:
            if store.task is not None:
                return self._json({"ok": False, "message": "A task is already running."}, 409)
        kind = (query.get("kind") or ["ipa"])[0]
        name = (query.get("name") or [""])[0].lower()
        if kind == "cert":
            if name.endswith(".p12"):
                ext = ".p12"
            elif name.endswith(".mobileprovision"):
                ext = ".mobileprovision"
            else:
                return self._json({"ok": False, "message": "Choose a .p12 or .mobileprovision file."}, 400)
        elif kind == "ipa":
            ext = ".ipa"
        else:
            return self._json({"ok": False, "message": "Unknown upload kind."}, 400)
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._json({"ok": False, "message": "Bad upload length."}, 400)
        if length <= 0:
            return self._json({"ok": False, "message": "The file is empty."}, 400)
        if length > MAX_UPLOAD:
            return self._json({"ok": False, "message": "The file is larger than 2 GB."}, 413)
        token = uuid.uuid4().hex + ext
        folder = store._path("tmp", "uploads")
        path = os.path.join(folder, token)
        remaining = length
        try:
            os.makedirs(folder, exist_ok=True)
            with open(path, "wb") as handle:
                while remaining > 0:
                    chunk = self.rfile.read(min(UPLOAD_CHUNK, remaining))
                    if not chunk:
                        raise OSError("upload ended early")
                    handle.write(chunk)
                    remaining -= len(chunk)
        except OSError:
            try:
                os.remove(path)
            except OSError:
                pass
            return self._json({"ok": False, "message": "The file could not be saved."}, 500)
        return self._json({"ok": True, "token": token})

    def _body(self, most):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._send(400, "Bad request", "text/plain; charset=utf-8")
            return None
        if length < 0 or length > most:
            self._send(413, "Too large", "text/plain; charset=utf-8")
            return None
        return self.rfile.read(length) if length else b""

    def do_GET(self):
        routed = self._route()
        if routed is None:
            return
        route, _query = routed
        store = self.server.web.store
        if route in FILES:
            name, kind = FILES[route]
            data = pkgutil.get_data(__package__, "page/" + name)
            if data is None:
                return self._send(404, "Not found", "text/plain; charset=utf-8")
            if route == "/":
                self.server.web.bridge.start(self.server.web.url())
            return self._send(200, data, kind)
        if route == "/api/state":
            snap = store.snapshot()
            bridge = self.server.web.bridge
            snap["bridge"] = bridge.state()
            bridge_lines = bridge_mod.recent()
            if bridge_lines:
                snap["logs"] = (snap.get("logs") or []) + bridge_lines[-50:]
            return self._json(snap)
        match = ICON_PATH.match(route)
        if match:
            data = store.icon_bytes(match.group(1))
            if data is None:
                return self._send(404, "Not found", "text/plain; charset=utf-8")
            return self._send(200, data, "image/png")
        self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        routed = self._route()
        if routed is None:
            return
        route, query = routed
        if route == "/api/upload":
            return self._upload(query)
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
        web = self.server.web
        action = request.get("action")
        if action in ("fit", "bridge_bar", "history", "bridge_theme", "bridge_reload", "quit"):
            return self._bridge_action(action, request)
        ok, message = store.start_action(action, request)
        if not ok:
            code = 409 if "already running" in (message or "") else 400
            return self._json({"ok": False, "message": message}, code)
        return self._json({"ok": True})

    def _bridge_action(self, action, request):
        web = self.server.web
        bridge = web.bridge
        if action == "fit":
            fitted = bridge.fit(request.get("typing") is True)
            return self._json({"ok": True, "fitted": "fitted" if fitted else ""})
        if action == "bridge_bar":
            hidden = bridge.hide_nav()
            return self._json({"ok": True, "hidden": "hidden" if hidden else ""})
        if action == "history":
            bridge.start(web.url())
            cleared = bridge.clear_history()
            return self._json({"ok": True, "bridge": bridge.state(), "cleared": cleared})
        if action == "bridge_theme":
            bridge.look(request.get("theme") if isinstance(request.get("theme"), str) else "system")
            return self._json({"ok": True})
        if action == "bridge_reload":
            return self._json({"ok": True, "reloaded": bridge.reload()})
        if action == "quit":
            quit_cb = web.on_quit
            if callable(quit_cb):
                timer = threading.Timer(0.2, quit_cb)
                timer.daemon = True
                timer.start()
            return self._json({"ok": True})

    def do_HEAD(self):
        self.send_response(405)
        self.send_header("Content-Length", "0")
        self.end_headers()


class Web:
    """The page's server at 127.0.0.1:`port` (0 picks a free port), under `key`."""

    def __init__(self, store, key, port=0, bridge=None, on_quit=None):
        self.store = store
        self.key = key
        self.port = port
        self.bridge = bridge if bridge is not None else bridge_mod.Bridge(None)
        self.on_quit = on_quit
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

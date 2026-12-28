"""State behind the App Library page: one task at a time and a catalog cache.

This is the same split BariStore uses: the page polls `snapshot()` and sends
actions; Python does the slow work on its own thread and updates `task` and
`result` for the next poll. An app counts as installed when its command file
is in ~/Documents/bin. Installing runs the app's curl install command.
"""

import json
import os
import threading
import time
import traceback
import urllib.parse

from . import VERSION, installer, source


def _live_label(url):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host == "github.com" or host.endswith("githubusercontent.com"):
        return "GitHub"
    return "source"


class Store:
    def __init__(self, source_url, data_dir, bin_dir=None):
        self.source_url = source_url
        self.data_dir = data_dir
        self.bin_dir = (
            bin_dir
            or os.environ.get("ASHELL_TEST_BIN")
            or os.path.join(os.path.expanduser("~"), "Documents", "bin")
        )
        self.lock = threading.RLock()
        self.task = None
        self.result = None
        self.catalog_rev = 0
        self._task_seq = 0
        self._logs = []
        self.i = {
            "source": {"url": source_url, "name": "", "identifier": "", "via": "", "fetched_at": 0, "note": ""},
            "apps": [],
        }
        try:
            os.makedirs(self.data_dir, exist_ok=True)
        except OSError:
            pass
        self._load_cache()
        self.log("library: source is %s" % source_url)

    # ------------------------------------------------------------- logs and cache
    def log(self, text):
        line = time.strftime("%H:%M:%S ") + text
        with self.lock:
            self._logs.append(line)
            del self._logs[:-200]

    def print_logs(self):
        with self.lock:
            lines = list(self._logs)
        print("\n".join(lines) if lines else "No log yet.")

    def _load_cache(self):
        path = os.path.join(self.data_dir, "catalog.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                cached = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(cached, dict) or not isinstance(cached.get("apps"), list):
            return
        source_info = cached.get("source")
        if not isinstance(source_info, dict) or source_info.get("url") != self.source_url:
            return
        with self.lock:
            self.i = {
                "source": {
                    "url": self.source_url,
                    "name": source_info.get("name", "") if isinstance(source_info.get("name"), str) else "",
                    "identifier": source_info.get("identifier", "") if isinstance(source_info.get("identifier"), str) else "",
                    "via": "cache",
                    "fetched_at": source_info.get("fetched_at", 0) if isinstance(source_info.get("fetched_at"), (int, float)) else 0,
                    "note": "",
                },
                "apps": cached["apps"],
            }
        self.log("cache: loaded %d app(s)" % len(cached["apps"]))

    def _save_cache_locked(self):
        path = os.path.join(self.data_dir, "catalog.json")
        tmp = path + ".tmp"
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.i, f, indent=1)
            os.replace(tmp, path)
        except OSError as e:
            try:
                os.remove(tmp)
            except OSError:
                pass
            self.log("cache: could not save: %s" % e)

    # ------------------------------------------------------------- state for the page
    def _app_view(self, app):
        item = dict(app)
        versions = app.get("versions") or []
        url = versions[0].get("url", "") if versions else ""
        command = app.get("command") or ""
        item["install_command"] = installer.install_command(url)
        item["can_install"] = bool(item["install_command"] and command)
        item["installed"] = bool(command and os.path.isfile(os.path.join(self.bin_dir, command)))
        return item

    def snapshot(self):
        with self.lock:
            apps = [self._app_view(app) for app in self.i["apps"]]
            return json.loads(json.dumps({
                "version": VERSION,
                "source": self.i["source"],
                "apps": apps,
                "catalog_rev": self.catalog_rev,
                "task": self.task,
                "result": self.result,
            }))

    def step(self, seq, text):
        with self.lock:
            if self.task is not None and self.task["id"] == seq:
                self.task["step"] = text

    # ------------------------------------------------------------- tasks
    def _start(self, title, job):
        with self.lock:
            if self.task is not None:
                return False, "A task is already running."
            self._task_seq += 1
            seq = self._task_seq
            self.result = None
            self.task = {"id": seq, "title": title, "step": "Starting", "started": int(time.time())}

        def run():
            try:
                result = job(seq)
            except source.SourceError as e:
                self.log("task: %s" % e)
                result = {"ok": False, "warning": False, "title": title, "message": str(e)}
            except Exception as e:  # noqa: BLE001 - show a failure, keep the page alive
                self.log("task: %r" % e)
                self.log(traceback.format_exc().rstrip())
                result = {"ok": False, "warning": False, "title": title, "message": "The task failed. Check the log."}
            finally:
                with self.lock:
                    if self.task is not None and self.task["id"] == seq:
                        self.task = None
            with self.lock:
                if self.task is None or self.task["id"] != seq:
                    self.result = result

        threading.Thread(target=run, daemon=True, name="task").start()
        return True, ""

    def start_refresh(self):
        return self._start("Refreshing source", self._refresh_job)

    def start_install(self, key):
        if not isinstance(key, str) or not key:
            return False, "No app was named."
        with self.lock:
            app = next((a for a in self.i["apps"] if a.get("key") == key), None)
        if app is None:
            return False, "That app is not in the current source."
        versions = app.get("versions") or []
        command = app.get("command") or ""
        if not versions or not command or not installer.install_command(versions[0].get("url", "")):
            return False, "That app has no install command in the source."
        return self._start("Installing %s" % app["name"], lambda seq: self._install_job(seq, key))

    def refresh_now(self):
        """Pull the source without the page, for `ashell-test refresh`."""
        with self.lock:
            self.task = None
            self.result = None
        return self._refresh_job(0)

    # ------------------------------------------------------------- jobs
    def _refresh_job(self, seq):
        url = self.source_url
        label = _live_label(url)
        self.log("refresh: %s" % url)
        self.step(seq, "Pulling the source")
        warning = False
        note = ""
        via = label
        try:
            parsed = source.fetch_source(url)
        except source.SourceError as e:
            primary = str(e)
            self.log("refresh: %s pull failed: %s" % (label, primary))
            self.step(seq, "Trying the bundled copy")
            try:
                parsed = source.read_bundled_source()
            except source.SourceError as e2:
                raise source.SourceError(
                    "The source could not be pulled (%s). The bundled copy also failed: %s" % (primary, e2)
                ) from e2
            via = "bundled copy"
            warning = True
            note = "%s pull failed: %s" % (label, primary)
        apps = parsed["apps"]
        with self.lock:
            self.i = {
                "source": {
                    "url": url,
                    "name": parsed["name"],
                    "identifier": parsed["identifier"],
                    "via": via,
                    "fetched_at": int(time.time()),
                    "note": note,
                },
                "apps": apps,
            }
            self.catalog_rev += 1
            self._save_cache_locked()
        self.log("refresh: %d app(s) from %s" % (len(apps), via))
        if warning:
            message = "%s Loaded the bundled copy." % note
            if not note.endswith("."):
                message = note + ". Loaded the bundled copy."
        else:
            message = "Pulled %d app(s) from %s." % (len(apps), label)
        return {"ok": True, "warning": warning, "title": "Source refreshed", "message": message}

    def _install_job(self, seq, key):
        with self.lock:
            app = next((a for a in self.i["apps"] if a.get("key") == key), None)
        if app is None:
            raise source.SourceError("That app is not in the current source.")
        versions = app.get("versions") or []
        if not versions:
            raise source.SourceError("That app has no version to install.")
        v = versions[0]
        command = app.get("command") or ""
        url = v["url"]
        self.log("install: %s %s from %s" % (app["name"], v["version"], url))
        ok, output, note = installer.install_app(url, step=lambda text: self.step(seq, text))
        path = os.path.join(self.bin_dir, command)
        if ok and not os.path.isfile(path):
            ok = False
            note = "The install command finished, but %s was not found in Documents/bin." % command
        self.log("install: %s %s" % (app["name"], "ok" if ok else "failed"))
        if output:
            for line in output.splitlines()[-20:]:
                self.log("install: " + line)
        if ok:
            return {
                "ok": True,
                "warning": False,
                "title": "%s installed" % app["name"],
                "message": "%s %s is installed. Tap Open to use it here." % (app["name"], v["version"]),
                "output": output,
            }
        return {
            "ok": False,
            "warning": False,
            "title": "Install failed",
            "message": note or "The install command failed.",
            "output": output,
        }

"""State behind the test page: one task at a time and a small catalog cache.

This is the same split BariStore uses: the page polls `snapshot()` and sends
actions; Python does the slow work on its own thread and updates `task` and
`result` for the next poll.
"""

import json
import os
import threading
import time
import traceback
import urllib.parse

from . import VERSION, source


def _live_label(url):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host == "github.com" or host.endswith("githubusercontent.com"):
        return "GitHub"
    return "source"


class Store:
    def __init__(self, source_url, data_dir):
        self.source_url = source_url
        self.data_dir = data_dir
        self.cache_dir = os.path.join(data_dir, "cache")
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
            os.makedirs(self.cache_dir, exist_ok=True)
        except OSError:
            pass
        self._load_cache()
        self.log("store: source is %s" % source_url)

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
    def snapshot(self):
        with self.lock:
            return json.loads(json.dumps({
                "version": VERSION,
                "source": self.i["source"],
                "apps": self.i["apps"],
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

    def start_download(self, key):
        if not isinstance(key, str) or not key:
            return False, "No app was named."
        with self.lock:
            known = any(app.get("key") == key for app in self.i["apps"])
        if not known:
            return False, "That app is not in the current source."
        return self._start("Downloading build", lambda seq: self._download_job(seq, key))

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

    def _download_job(self, seq, key):
        with self.lock:
            app = next((a for a in self.i["apps"] if a.get("key") == key), None)
        if app is None:
            raise source.SourceError("That app is not in the current source.")
        versions = app.get("versions") or []
        if not versions:
            raise source.SourceError("That app has no version to download.")
        v = versions[0]
        url = v["url"]
        label = _live_label(url)
        self.log("download: %s %s from %s" % (app["name"], v["version"], url))
        self.step(seq, "Downloading from %s" % label)
        warning = False
        note = ""
        try:
            info = source.download_version(v, self.cache_dir)
        except source.SourceError as e:
            primary = str(e)
            self.log("download: %s pull failed: %s" % (label, primary))
            self.step(seq, "Trying the bundled copy")
            local = source.local_file_for(url)
            if local is None:
                raise source.SourceError(
                    "The build could not be downloaded (%s). No bundled copy is installed for it." % primary
                ) from e
            info = source.read_local_build(local, v, self.cache_dir)
            warning = True
            note = "%s download failed: %s" % (label, primary)
            via = "bundled copy"
        else:
            via = info["via"]
            if via == "download":
                via = label
        self.log("download: %s %s: %d bytes, via %s" % (app["name"], v["version"], info["bytes"], via))
        if warning:
            message = note + ("" if note.endswith(".") else ".") + " Loaded the bundled copy."
        elif via == "cache":
            message = "%s %s reused the checked copy in the cache." % (app["name"], v["version"])
        else:
            message = "%s %s downloaded from %s." % (app["name"], v["version"], label)
            if info.get("size_mismatch"):
                message += " The source says %d bytes." % v["size"]
        return {
            "ok": True,
            "warning": warning,
            "title": "%s downloaded" % app["name"],
            "message": message,
            "preview": info["preview"],
            "bytes": info["bytes"],
            "sha256": info["sha256"],
            "via": via,
            "verified": info["verified"],
        }

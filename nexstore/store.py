"""State and jobs behind the NexStore page for a-Shell.

The same split as BariStore and NexStore: the page polls `snapshot()` and
posts actions; Python does slow work on one task thread at a time and keeps
sources, NexCerts certificates, signing options and the signed/imported app
library in `~/Documents/.nexstore/state.json`.
"""

import json
import os
import re
import shutil
import subprocess
import threading
import time
import traceback
import urllib.parse
import uuid as uuidlib
from concurrent.futures import ThreadPoolExecutor

from . import DEFAULT_SOURCE_URL, RECOMMENDED_SOURCES, VERSION
from . import certs, ipa, net, options, sources


def _live_label(url):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host == "github.com" or host.endswith("githubusercontent.com"):
        return "GitHub"
    return "source"


class Store:
    def __init__(self, data_dir, bin_dir=None):
        self.data_dir = os.path.abspath(data_dir)
        self.lock = threading.RLock()
        self.task = None
        self.result = None
        self._task_seq = 0
        self._logs = []
        self._log_seq = 0
        self._last_step = (0, "")
        self.state = self._load_state()
        self.log("nexstore: data in %s" % self.data_dir)

    # ------------------------------------------------------------- files and logs
    def _path(self, *parts):
        return os.path.join(self.data_dir, *parts)

    @property
    def export_dir(self):
        override = os.environ.get("NEXSTORE_EXPORT_DIR")
        if override:
            return os.path.abspath(override)
        return os.path.join(os.path.dirname(self.data_dir), "NexStore")

    def log(self, text):
        line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(text)
        with self.lock:
            self._logs.append(line)
            del self._logs[:-500]
            self._log_seq += 1
            path = self._path("nexstore.log")
            try:
                os.makedirs(self.data_dir, exist_ok=True)
                with open(path, "a", encoding="utf-8") as handle:
                    handle.write(line + "\n")
                if os.path.getsize(path) > (512 << 10):
                    with open(path, "rb") as handle:
                        handle.seek(-(128 << 10), os.SEEK_END)
                        tail = handle.read()
                    start = tail.find(b"\n") + 1
                    with open(path, "wb") as handle:
                        handle.write(tail[start:])
            except OSError:
                pass

    def log_lines(self):
        with self.lock:
            return list(self._logs)

    def print_logs(self):
        lines = self.log_lines()
        try:
            with open(self._path("nexstore.log"), "r", encoding="utf-8", errors="replace") as handle:
                disk = handle.read().splitlines()
            if disk:
                lines = disk[-300:]
        except OSError:
            pass
        print("\n".join(lines) if lines else "No log yet.")

    def _default_state(self):
        now = int(time.time())
        return {
            "version": 1,
            "sources": [{
                "url": DEFAULT_SOURCE_URL,
                "name": "NexStore Repository",
                "identifier": "",
                "icon_url": "",
                "date": now,
                "fetched_at": 0,
                "error": "",
                "via": "",
                "repo": None,
            }],
            "featured": [],
            "featured_at": 0,
            "cert_catalog": {"items": [], "fetched_at": 0, "via": "", "note": ""},
            "certificates": [],
            "selected_cert": "",
            "signed": [],
            "imported": [],
            "options": options.defaults(),
            "news_seen": [],
            "rev": 1,
        }

    def _load_state(self):
        default = self._default_state()
        path = self._path("state.json")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
        except (OSError, ValueError):
            return default
        if not isinstance(loaded, dict):
            return default
        for key, value in default.items():
            if key not in loaded:
                loaded[key] = value
        if not isinstance(loaded.get("sources"), list):
            loaded["sources"] = default["sources"]
        for key in ("certificates", "signed", "imported", "featured"):
            if not isinstance(loaded.get(key), list):
                loaded[key] = []
        if not isinstance(loaded.get("cert_catalog"), dict):
            loaded["cert_catalog"] = default["cert_catalog"]
        if not isinstance(loaded.get("featured_at"), (int, float)):
            loaded["featured_at"] = 0
        if not isinstance(loaded.get("news_seen"), list):
            loaded["news_seen"] = []
        if not isinstance(loaded.get("selected_cert"), str):
            loaded["selected_cert"] = ""
        if not isinstance(loaded.get("rev"), int):
            loaded["rev"] = 1
        loaded["options"] = options.normalize(
            loaded.get("options") if isinstance(loaded.get("options"), dict) else {}
        )
        return loaded

    def _save_locked(self):
        with self.lock:
            self.state["rev"] = int(self.state.get("rev", 0)) + 1
            path = self._path("state.json")
            tmp = path + ".tmp"
            try:
                os.makedirs(self.data_dir, exist_ok=True)
                with open(tmp, "w", encoding="utf-8") as handle:
                    json.dump(self.state, handle, indent=1)
                os.replace(tmp, path)
            except OSError as e:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                self.log("state: could not save: %s" % e)

    # ------------------------------------------------------------- lookups
    def _find_source(self, url):
        for source in self.state["sources"]:
            if isinstance(source, dict) and source.get("url") == url:
                return source
        return None

    def _cert_record(self, cert_uuid):
        for record in self.state["certificates"]:
            if isinstance(record, dict) and record.get("uuid") == cert_uuid:
                return record
        return None

    def icon_bytes(self, app_uuid):
        if not isinstance(app_uuid, str) or not re.match(r"^[A-Za-z0-9-]{1,64}$", app_uuid):
            return None
        path = self._path("icons", app_uuid + ".png")
        try:
            if os.path.getsize(path) > (4 << 20):
                return None
            with open(path, "rb") as handle:
                return handle.read()
        except OSError:
            return None

    # ------------------------------------------------------------- views
    def _source_view(self, source, downloaded_ids):
        repo = source.get("repo") if isinstance(source.get("repo"), dict) else {}
        apps = []
        for raw in repo.get("apps") or []:
            if not isinstance(raw, dict):
                continue
            app = dict(raw)
            app["downloaded"] = bool(raw.get("bundle_id") in downloaded_ids)
            versions = raw.get("versions") or []
            latest = versions[0] if versions and isinstance(versions[0], dict) else {}
            app["latest_version"] = latest.get("version", "")
            app["size"] = latest.get("size") or raw.get("size") or 0
            apps.append(app)
        return {
            "url": source.get("url", ""),
            "name": repo.get("name") or source.get("name") or "Unnamed source",
            "identifier": repo.get("identifier") or source.get("identifier") or "",
            "subtitle": repo.get("subtitle", ""),
            "description": repo.get("description", ""),
            "website": repo.get("website", ""),
            "icon_url": repo.get("icon_url") or source.get("icon_url") or "",
            "header_url": repo.get("header_url", ""),
            "tint": repo.get("tint", ""),
            "featured_apps": repo.get("featured_apps") or [],
            "news": repo.get("news") or [],
            "apps": apps,
            "app_count": len(apps),
            "fetched_at": source.get("fetched_at", 0),
            "error": source.get("error", ""),
            "note": source.get("note", ""),
            "via": source.get("via", ""),
            "date": source.get("date", 0),
        }

    def _cert_view(self, record, now=None):
        now = time.time() if now is None else now
        info = record.get("info") if isinstance(record.get("info"), dict) else {}
        expiration = record.get("expiration") or info.get("expiration_ts") or 0
        days, expiration_text = certs.expiration_info(expiration, now)
        status = certs.cert_effective_status(record, now)
        apple = record.get("apple_status") if isinstance(record.get("apple_status"), dict) else {}
        nickname = record.get("nickname") or ""
        name = info.get("Name") or nickname or record.get("origin") or "Unknown"
        display = nickname or name
        if info.get("get_task_allow"):
            display = "\U0001F41E " + display
        signed_count = sum(
            1 for item in self.state.get("signed") or []
            if isinstance(item, dict) and item.get("certificate") == record.get("uuid")
        )
        return {
            "uuid": record.get("uuid", ""),
            "display_name": display,
            "nickname": nickname,
            "name": name,
            "app_id_name": info.get("AppIDName", ""),
            "team_name": info.get("TeamName", ""),
            "subtitle": info.get("AppIDName") or record.get("origin") or "",
            "origin": record.get("origin", ""),
            "date": record.get("date", 0),
            "expiration": expiration,
            "expiration_text": expiration_text,
            "days_left": days,
            "ppq_check": bool(record.get("ppq_check") or info.get("PPQCheck")),
            "revoked": bool(record.get("revoked")),
            "is_default": bool(record.get("is_default")) or self.state.get("selected_cert") == record.get("uuid"),
            "source": record.get("source", ""),
            "nexcerts_id": record.get("nexcerts_id"),
            "status": status,
            "status_title": certs.status_title(status),
            "apple_status": {
                "status": apple.get("status", "unknown"),
                "raw": apple.get("raw", ""),
                "checked_at": apple.get("checked_at", 0),
            },
            "info": info,
            "p12_info": record.get("p12_info") if isinstance(record.get("p12_info"), dict) else {},
            "files": record.get("files") or {},
            "signed_count": signed_count,
            "has_password": bool(record.get("password")),
        }

    def _export_filename(self, app):
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(app.get("name") or "app")).strip("._") or "app"
        version = re.sub(r"[^A-Za-z0-9._-]+", "_", str(app.get("version") or "")).strip("._")
        filename = "%s-%s-signed.ipa" % (name, version) if version else "%s-signed.ipa" % name
        return filename[:110]

    def _export_path_for(self, app):
        if app.get("export_path"):
            return app["export_path"]
        return os.path.join(self.export_dir, self._export_filename(app))

    def _signed_view(self, app, certs_by_uuid):
        item = dict(app)
        cert = certs_by_uuid.get(app.get("certificate")) if app.get("certificate") else None
        if cert is not None:
            item["certificate_name"] = cert.get("nickname") or (cert.get("info") or {}).get("Name") or ""
        else:
            item["certificate_name"] = app.get("certificate_name", "")
        item["has_icon"] = bool(app.get("has_icon"))
        item["export_path"] = self._export_path_for(app) if app.get("installed") else ""
        return item

    def snapshot(self):
        with self.lock:
            downloaded = set()
            for app in (self.state.get("imported") or []) + (self.state.get("signed") or []):
                if isinstance(app, dict) and app.get("identifier"):
                    downloaded.add(app["identifier"])
            sources_view = [
                self._source_view(source, downloaded)
                for source in self.state.get("sources") or [] if isinstance(source, dict)
            ]
            certs_by_uuid = {
                record.get("uuid"): record
                for record in self.state.get("certificates") or [] if isinstance(record, dict)
            }
            certificates = [
                self._cert_view(record)
                for record in self.state.get("certificates") or [] if isinstance(record, dict)
            ]
            certificates.sort(key=lambda item: item.get("date") or 0, reverse=True)
            signed = [
                self._signed_view(app, certs_by_uuid)
                for app in sorted(
                    (a for a in self.state.get("signed") or [] if isinstance(a, dict)),
                    key=lambda item: item.get("date") or 0,
                    reverse=True,
                )
            ]
            imported = [
                dict(app)
                for app in sorted(
                    (a for a in self.state.get("imported") or [] if isinstance(a, dict)),
                    key=lambda item: item.get("date") or 0,
                    reverse=True,
                )
            ]
            imported_ids = []
            for record in self.state.get("certificates") or []:
                if isinstance(record, dict) and record.get("nexcerts_id") is not None:
                    imported_ids.append(record["nexcerts_id"])
            catalog = certs.build_catalog_view(self.state.get("cert_catalog") or {}, imported_ids)
            data = {
                "version": VERSION,
                "rev": self.state.get("rev", 0),
                "sources": sources_view,
                "featured": self.state.get("featured") or [],
                "featured_at": self.state.get("featured_at", 0),
                "certificates": certificates,
                "cert_catalog": catalog,
                "selected_cert": self.state.get("selected_cert", ""),
                "signed": signed,
                "imported": imported,
                "options": self.state.get("options"),
                "export_dir": self.export_dir,
                "task": self.task,
                "result": self.result,
                "logs": list(self._logs[-300:]),
                "log_rev": self._log_seq,
            }
            return json.loads(json.dumps(data))

    # ------------------------------------------------------------- tasks
    def step(self, seq, text, progress=None):
        with self.lock:
            if self.task is not None and self.task["id"] == seq:
                self.task["step"] = text
                self.task["progress"] = progress
                if self._last_step != (seq, text):
                    self._last_step = (seq, text)
                    self.log("%s: %s" % (self.task.get("title") or "task", text))

    def _start(self, title, job):
        with self.lock:
            if self.task is not None:
                return False, "A task is already running."
            self._task_seq += 1
            seq = self._task_seq
            self.result = None
            self.task = {
                "id": seq,
                "title": title,
                "step": "Starting",
                "progress": None,
                "started": int(time.time()),
            }

        self.log("task start: %s" % title)

        def run():
            try:
                result = job(seq)
            except (net.NetError, sources.RepoError, certs.CertError, ipa.IPAError) as e:
                self.log("task failed: %s: %s" % (title, e))
                result = {"ok": False, "warning": False, "title": title, "message": str(e)}
            except Exception as e:  # noqa: BLE001 - show a failure, keep the page alive
                self.log("task failed: %s: %r" % (title, e))
                self.log(traceback.format_exc().rstrip())
                result = {"ok": False, "warning": False, "title": title, "message": "The task failed. Check the log."}
            finally:
                with self.lock:
                    if self.task is not None and self.task["id"] == seq:
                        self.task = None
            if isinstance(result, dict):
                self.log("task end: %s: %s" % (result.get("title") or title, result.get("message") or ""))
            with self.lock:
                if self.task is None or self.task["id"] != seq:
                    self.result = result

        threading.Thread(target=run, daemon=True, name="task").start()
        return True, ""

    # ------------------------------------------------------------- actions
    def start_action(self, action, payload):
        if not isinstance(action, str):
            return False, "Unknown action."
        payload = payload if isinstance(payload, dict) else {}

        if action == "dismiss_result":
            with self.lock:
                self.result = None
            return True, ""

        if action in (
            "cert_select", "cert_delete", "delete_app", "remove_source",
            "save_options", "reset_options", "mark_news_seen",
        ):
            with self.lock:
                self.result = None

        if action == "refresh":
            url = payload.get("url") if isinstance(payload.get("url"), str) else ""
            return self._start("Refreshing sources", lambda seq: self._refresh_job(seq, url or None))

        if action == "add_source":
            url = payload.get("url") if isinstance(payload.get("url"), str) else ""
            url = url.strip()
            if not url:
                return False, "Enter a source URL."
            return self._start("Adding source", lambda seq: self._add_source_job(seq, url))

        if action == "import_sources":
            code = payload.get("code") if isinstance(payload.get("code"), str) else ""
            return self._start("Importing sources", lambda seq: self._import_sources_job(seq, code))

        if action == "remove_source":
            url = payload.get("url")
            with self.lock:
                before = len(self.state["sources"])
                self.state["sources"] = [s for s in self.state["sources"] if s.get("url") != url]
                if len(self.state["sources"]) == before:
                    return False, "That source is not in the list."
                self._save_locked()
            return True, ""

        if action == "featured":
            return self._start("Fetching featured sources", self._featured_job)

        if action == "source_download":
            source_url = payload.get("source") if isinstance(payload.get("source"), str) else ""
            key = payload.get("key") if isinstance(payload.get("key"), str) else ""
            return self._start("Downloading app", lambda seq: self._source_download_job(seq, source_url, key))

        if action == "cert_catalog":
            return self._start("Refreshing NexCerts", self._cert_catalog_job)

        if action == "cert_import":
            cert_id = payload.get("id")
            return self._start("Importing certificate", lambda seq: self._cert_import_job(seq, cert_id))

        if action == "cert_add_files":
            return self._start("Adding certificate", lambda seq: self._cert_add_files_job(seq, payload))

        if action == "cert_add_urls":
            return self._start("Adding certificate", lambda seq: self._cert_add_urls_job(seq, payload))

        if action == "cert_add_uploads":
            return self._start("Adding certificate", lambda seq: self._cert_add_uploads_job(seq, payload))

        if action == "cert_status":
            cert_uuid = payload.get("uuid") if isinstance(payload.get("uuid"), str) else ""
            return self._start("Checking certificate status", lambda seq: self._cert_status_job(seq, cert_uuid))

        if action == "cert_select":
            cert_uuid = payload.get("uuid") if isinstance(payload.get("uuid"), str) else ""
            return self._select_cert(cert_uuid)

        if action == "cert_delete":
            cert_uuid = payload.get("uuid") if isinstance(payload.get("uuid"), str) else ""
            return self._delete_cert(cert_uuid)

        if action == "import_path":
            path = payload.get("path") if isinstance(payload.get("path"), str) else ""
            return self._start("Importing IPA", lambda seq: self._import_path_job(seq, path))

        if action == "import_upload":
            token = payload.get("token") if isinstance(payload.get("token"), str) else ""
            return self._start("Importing IPA", lambda seq: self._import_upload_job(seq, token))

        if action == "import_url":
            url = payload.get("url") if isinstance(payload.get("url"), str) else ""
            return self._start("Downloading IPA", lambda seq: self._import_url_job(seq, url))

        if action == "sign":
            app_uuid = payload.get("uuid") if isinstance(payload.get("uuid"), str) else ""
            overrides = payload.get("options") if isinstance(payload.get("options"), dict) else {}
            return self._start("Signing app", lambda seq: self._sign_job(seq, app_uuid, overrides))

        if action == "install":
            app_uuid = payload.get("uuid") if isinstance(payload.get("uuid"), str) else ""
            return self._start("Installing app", lambda seq: self._install_job(seq, app_uuid))

        if action == "delete_app":
            return self._delete_app(payload.get("uuid"), payload.get("kind"))

        if action == "save_options":
            with self.lock:
                raw = payload.get("options") if isinstance(payload.get("options"), dict) else {}
                self.state["options"] = options.normalize(raw, self.state.get("options"))
                self._save_locked()
            return True, ""

        if action == "reset_options":
            with self.lock:
                self.state["options"] = options.defaults()
                self._save_locked()
            return True, ""

        if action == "mark_news_seen":
            identifier = payload.get("identifier") if isinstance(payload.get("identifier"), str) else ""
            if identifier:
                with self.lock:
                    seen = list(self.state.get("news_seen") or [])
                    if identifier not in seen:
                        seen.append(identifier)
                        self.state["news_seen"] = seen[-200:]
                        self._save_locked()
            return True, ""

        return False, "Unknown action."

    # ------------------------------------------------------------- source jobs
    def _refresh_job(self, seq, only_url=None):
        with self.lock:
            targets = [s for s in self.state["sources"] if isinstance(s, dict)]
        if only_url:
            targets = [s for s in targets if s.get("url") == only_url]
            if not targets:
                raise sources.RepoError("That source is not in the list.")
        if not targets:
            return {"ok": True, "warning": False, "title": "Sources refreshed", "message": "No sources yet. Add a source first."}
        ok_count = 0
        failures = []
        warning = False
        notes = []
        total = len(targets)
        for index, source in enumerate(targets):
            url = source.get("url", "")
            if not url:
                continue
            label = _live_label(url)
            self.log("refresh: %s" % url)
            self.step(seq, "Pulling %s" % (source.get("name") or url), int(index * 100 / max(total, 1)))
            via = label
            note = ""
            try:
                repo = sources.fetch_repo(url)
            except (net.NetError, sources.RepoError) as e:
                if url == DEFAULT_SOURCE_URL and not source.get("repo"):
                    try:
                        repo = sources.read_bundled_default()
                    except (net.NetError, sources.RepoError) as e2:
                        failures.append("%s: %s" % (url, e))
                        with self.lock:
                            current = self._find_source(url)
                            if current is not None:
                                current["error"] = str(e)
                                self._save_locked()
                        self.log("refresh: bundled fallback failed: %s" % e2)
                        continue
                    via = "bundled copy"
                    warning = True
                    note = "%s pull failed: %s" % (label, e)
                    notes.append("Loaded the bundled copy of %s." % (repo.get("name") or "the default source"))
                else:
                    failures.append("%s: %s" % (url, e))
                    with self.lock:
                        current = self._find_source(url)
                        if current is not None:
                            current["error"] = str(e)
                            self._save_locked()
                    continue
            with self.lock:
                current = self._find_source(url)
                if current is not None:
                    current.update({
                        "name": repo.get("name") or current.get("name") or "Unnamed source",
                        "identifier": repo.get("identifier") or current.get("identifier") or "",
                        "icon_url": repo.get("icon_url") or current.get("icon_url") or "",
                        "fetched_at": int(time.time()),
                        "error": "",
                        "via": via,
                        "repo": repo,
                    })
                    if note:
                        current["note"] = note
                    else:
                        current.pop("note", None)
                    self._save_locked()
            ok_count += 1
        self.step(seq, "Done", 100)
        if failures and ok_count == 0:
            raise sources.RepoError("Could not refresh the sources. " + " ".join(failures[:3]))
        if failures:
            return {
                "ok": True,
                "warning": True,
                "title": "Sources refreshed",
                "message": "Pulled %d of %d sources. %s" % (ok_count, total, " ".join(failures[:3])),
            }
        message = "Pulled %d source%s." % (ok_count, "" if ok_count == 1 else "s")
        if notes:
            message += " " + " ".join(notes)
        return {"ok": True, "warning": warning, "title": "Sources refreshed", "message": message}

    def _add_source_job(self, seq, url):
        if not url.startswith(("https://", "http://")):
            raise sources.RepoError("The source address must start with http:// or https://.")
        self.step(seq, "Fetching the source", 10)
        repo = sources.fetch_repo(url)
        with self.lock:
            for source in self.state["sources"]:
                if source.get("url") == url or (
                    repo.get("identifier") and source.get("identifier") == repo.get("identifier")
                ):
                    raise sources.RepoError("Repository already added.")
            self.state["sources"].append({
                "url": url,
                "name": repo.get("name") or "Unnamed source",
                "identifier": repo.get("identifier") or url,
                "icon_url": repo.get("icon_url") or "",
                "date": int(time.time()),
                "fetched_at": int(time.time()),
                "error": "",
                "via": _live_label(url),
                "repo": repo,
            })
            self._save_locked()
        return {
            "ok": True,
            "warning": False,
            "title": "Source added",
            "message": "%s was added with %d app%s." % (
                repo.get("name") or "The source",
                len(repo.get("apps") or []),
                "" if len(repo.get("apps") or []) == 1 else "s",
            ),
        }

    def _import_sources_job(self, seq, code):
        urls = sources.decode_source_code(code)
        if not urls:
            raise sources.RepoError("No source URLs were found in the imported text.")
        added = 0
        failures = []
        total = len(urls[:30])
        for index, url in enumerate(urls[:30]):
            self.step(seq, "Fetching source %d of %d" % (index + 1, total), int(index * 100 / max(total, 1)))
            try:
                repo = sources.fetch_repo(url)
            except (net.NetError, sources.RepoError) as e:
                failures.append("%s: %s" % (url, e))
                continue
            with self.lock:
                exists = any(
                    source.get("url") == url
                    or (repo.get("identifier") and source.get("identifier") == repo.get("identifier"))
                    for source in self.state["sources"]
                )
                if not exists:
                    self.state["sources"].append({
                        "url": url,
                        "name": repo.get("name") or "Unnamed source",
                        "identifier": repo.get("identifier") or url,
                        "icon_url": repo.get("icon_url") or "",
                        "date": int(time.time()),
                        "fetched_at": int(time.time()),
                        "error": "",
                        "via": _live_label(url),
                        "repo": repo,
                    })
                    added += 1
                    self._save_locked()
        if added == 0 and failures:
            raise sources.RepoError("No sources were added. " + " ".join(failures[:3]))
        if added == 0:
            return {"ok": True, "warning": False, "title": "Sources imported", "message": "Those sources are already added."}
        message = "Added %d source%s." % (added, "" if added == 1 else "s")
        if failures:
            message += " %d failed." % len(failures)
        return {"ok": True, "warning": bool(failures), "title": "Sources imported", "message": message}

    def _featured_job(self, seq):
        urls = list(RECOMMENDED_SOURCES)
        self.step(seq, "Fetching featured sources", 5)

        def one(url):
            try:
                repo = sources.fetch_repo(url, timeout=12)
                return {
                    "url": url,
                    "ok": True,
                    "name": repo.get("name") or url,
                    "subtitle": repo.get("subtitle") or "",
                    "icon_url": repo.get("icon_url") or "",
                    "identifier": repo.get("identifier") or "",
                    "app_count": repo.get("app_count") or 0,
                    "error": "",
                }
            except Exception as e:  # noqa: BLE001 - one bad source does not stop the rest
                host = urllib.parse.urlsplit(url).hostname or url
                return {
                    "url": url,
                    "ok": False,
                    "name": host,
                    "subtitle": "",
                    "icon_url": "",
                    "identifier": "",
                    "app_count": 0,
                    "error": str(e),
                }

        results = []
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(one, url) for url in urls]
            for index, future in enumerate(futures):
                results.append(future.result())
                self.step(seq, "Fetching featured sources", int((index + 1) * 100 / max(len(urls), 1)))
        with self.lock:
            self.state["featured"] = results
            self.state["featured_at"] = int(time.time())
            self._save_locked()
        ok = sum(1 for item in results if item.get("ok"))
        return {
            "ok": True,
            "warning": ok == 0,
            "title": "Featured sources",
            "message": "Found %d source%s." % (ok, "" if ok == 1 else "s"),
        }

    def _find_source_app(self, source_url, key):
        with self.lock:
            source = self._find_source(source_url)
            repo = source.get("repo") if source else None
        if not source or not isinstance(repo, dict):
            raise sources.RepoError("That source is not in the list.")
        for app in repo.get("apps") or []:
            if isinstance(app, dict) and (app.get("key") == key or app.get("bundle_id") == key):
                return source, repo, app
        raise sources.RepoError("That app is not in the source.")

    def _source_download_job(self, seq, source_url, key):
        _source, _repo, app = self._find_source_app(source_url, key)
        versions = app.get("versions") or []
        if not versions:
            raise sources.RepoError("That app has no version to download.")
        version = versions[0]
        url = version.get("url") or ""
        if not url:
            raise sources.RepoError("That app has no download address.")
        tmp_dir = self._path("tmp")
        os.makedirs(tmp_dir, exist_ok=True)
        tmp_ipa = os.path.join(tmp_dir, "download-%s.ipa" % uuidlib.uuid4().hex)
        expected = version.get("size") or app.get("size") or 0
        app_name = app.get("name") or "app"

        def on_progress(done, total):
            size = total or expected or 0
            if size:
                percent = min(100, int(done * 100 / size))
                self.step(
                    seq,
                    "Downloading %s - %.1f MB (%d%%)" % (app_name, done / 1048576.0, percent),
                    percent,
                )
            else:
                self.step(seq, "Downloading %s - %.1f MB" % (app_name, done / 1048576.0), None)

        self.log("download: %s %s from %s" % (app_name, version.get("version"), url))
        try:
            self.step(seq, "Downloading %s" % app_name, 0)
            ipa.download_to_file(url, tmp_ipa, progress=on_progress)
            self.step(seq, "Reading the IPA", 95)
            record = self._add_imported_from_file(tmp_ipa, source_url)
        finally:
            try:
                os.remove(tmp_ipa)
            except OSError:
                pass
        return {
            "ok": True,
            "warning": False,
            "title": "%s downloaded" % record["name"],
            "message": "%s %s is in the Library. Tap Sign to sign it." % (record["name"], record["version"]),
        }

    # ------------------------------------------------------------- certificates
    def _install_certificate(self, seq, p12_bytes, provision_bytes, password, nickname, origin, source, nexcerts_id=None):
        self.step(seq, "Checking the certificate", 60)
        ok, message, p12_info = certs.check_p12(p12_bytes, password)
        if not ok:
            raise certs.CertError(message or "The certificate password is wrong.")
        info = certs.decode_provision(provision_bytes)
        if not info:
            raise certs.CertError("The provisioning profile could not be read.")
        cert_uuid = str(uuidlib.uuid4())
        cert_dir = self._path("certificates", cert_uuid)
        try:
            os.makedirs(cert_dir, exist_ok=True)
            with open(os.path.join(cert_dir, "cert.p12"), "wb") as handle:
                handle.write(p12_bytes)
            with open(os.path.join(cert_dir, "cert.mobileprovision"), "wb") as handle:
                handle.write(provision_bytes)
            with open(os.path.join(cert_dir, "password.txt"), "w", encoding="utf-8") as handle:
                handle.write(password or "")
            metadata = {
                "uuid": cert_uuid,
                "nickname": nickname or "",
                "origin": origin or nickname or "",
                "source": source,
                "nexcerts_id": nexcerts_id,
                "date": int(time.time()),
                "expiration": info.get("expiration_ts") or 0,
                "info": info,
                "p12_info": p12_info,
            }
            with open(os.path.join(cert_dir, "meta.json"), "w", encoding="utf-8") as handle:
                json.dump(metadata, handle, indent=1)
        except OSError as e:
            shutil.rmtree(cert_dir, ignore_errors=True)
            raise certs.CertError("The certificate could not be saved: %s" % e) from e
        record = {
            "uuid": cert_uuid,
            "nickname": nickname or "",
            "password": password or "",
            "date": int(time.time()),
            "expiration": info.get("expiration_ts") or 0,
            "ppq_check": bool(info.get("PPQCheck")),
            "revoked": False,
            "is_default": False,
            "origin": origin or nickname or "",
            "source": source,
            "nexcerts_id": nexcerts_id,
            "info": info,
            "p12_info": p12_info,
            "files": {
                "p12": "certificates/%s/cert.p12" % cert_uuid,
                "provision": "certificates/%s/cert.mobileprovision" % cert_uuid,
                "password": "certificates/%s/password.txt" % cert_uuid,
            },
            "apple_status": {"status": "unknown", "raw": "", "checked_at": 0},
        }
        with self.lock:
            self.state["certificates"].append(record)
            if not self.state.get("selected_cert") or self._cert_record(self.state["selected_cert"]) is None:
                self.state["selected_cert"] = cert_uuid
            for current in self.state["certificates"]:
                current["is_default"] = current.get("uuid") == self.state["selected_cert"]
            self._save_locked()
        self.log("cert: added %s [%s]" % (nickname or (info or {}).get("Name") or "certificate", cert_uuid))
        try:
            self.step(seq, "Checking the Apple certificate status", 85)
            snapshot = certs.check_apple_status(p12_bytes, password, timeout=15)
            with self.lock:
                record["apple_status"] = snapshot
                self._save_locked()
        except (net.NetError, certs.CertError) as e:
            self.log("cert: Apple status not checked: %s" % e)
        return record

    def _cert_catalog_job(self, seq):
        self.step(seq, "Pulling the NexCerts catalog", 10)
        try:
            catalog = certs.fetch_catalog()
            warning = False
            note = ""
        except (net.NetError, certs.CertError) as e:
            self.log("certs: pull failed: %s" % e)
            self.step(seq, "Trying the bundled snapshot", 50)
            try:
                catalog = certs.read_bundled_catalog()
            except (net.NetError, certs.CertError) as e2:
                raise certs.CertError(
                    "The NexCerts catalog could not be pulled (%s). The bundled snapshot also failed: %s" % (e, e2)
                ) from e2
            warning = True
            note = "NexCerts API pull failed: %s Loaded the bundled snapshot." % e
            catalog["note"] = note
        with self.lock:
            self.state["cert_catalog"] = catalog
            self._save_locked()
        count = len(catalog.get("items") or [])
        message = "Pulled %d certificate%s from NexCerts." % (count, "" if count == 1 else "s")
        if warning:
            message = note
        return {"ok": True, "warning": warning, "title": "NexCerts refreshed", "message": message}

    def _cert_import_job(self, seq, cert_id):
        with self.lock:
            catalog = self.state.get("cert_catalog") or {}
            items = catalog.get("items") if isinstance(catalog.get("items"), list) else []
        item = None
        for entry in items:
            if isinstance(entry, dict) and str(entry.get("id")) == str(cert_id):
                item = entry
                break
        if item is None:
            raise certs.CertError("That certificate is not in the NexCerts catalog. Refresh the catalog and try again.")
        with self.lock:
            for existing in self.state["certificates"]:
                if existing.get("nexcerts_id") is not None and str(existing.get("nexcerts_id")) == str(cert_id):
                    raise certs.CertError("That certificate is already installed.")
        self.step(seq, "Downloading %s" % (item.get("name") or "the certificate"), 20)
        p12_bytes, provision_bytes, password = certs.download_certificate(item)
        record = self._install_certificate(
            seq, p12_bytes, provision_bytes, password,
            nickname=item.get("name") or "",
            origin=item.get("name") or "",
            source="NexCerts",
            nexcerts_id=item.get("id"),
        )
        display = record.get("nickname") or (record.get("info") or {}).get("Name") or "The certificate"
        return {
            "ok": True,
            "warning": False,
            "title": "Certificate imported",
            "message": "%s is installed. Select it below to sign apps." % display,
        }

    def _resolve_user_path(self, value):
        text = value.strip() if isinstance(value, str) else ""
        if not text:
            return ""
        text = os.path.expanduser(text)
        if os.path.isabs(text):
            return os.path.abspath(text)
        if os.path.exists(text):
            return os.path.abspath(text)
        return os.path.abspath(os.path.join(os.path.dirname(self.data_dir), text))

    def _cert_add_files_job(self, seq, payload):
        p12_path = self._resolve_user_path(payload.get("p12_path") if isinstance(payload.get("p12_path"), str) else "")
        provision_path = self._resolve_user_path(
            payload.get("provision_path") if isinstance(payload.get("provision_path"), str) else ""
        )
        password = payload.get("password") if isinstance(payload.get("password"), str) else ""
        nickname = payload.get("nickname") if isinstance(payload.get("nickname"), str) else ""
        if not p12_path:
            raise certs.CertError("Enter the path to the .p12 certificate file.")
        if not provision_path:
            raise certs.CertError("Enter the path to the .mobileprovision file.")
        if not os.path.isfile(p12_path):
            raise certs.CertError("The .p12 file was not found: %s" % p12_path)
        if not os.path.isfile(provision_path):
            raise certs.CertError("The .mobileprovision file was not found: %s" % provision_path)
        try:
            if os.path.getsize(p12_path) > certs.MAX_CERT_FILE:
                raise certs.CertError("The .p12 file is too large.")
            if os.path.getsize(provision_path) > certs.MAX_CERT_FILE:
                raise certs.CertError("The provisioning profile is too large.")
            with open(p12_path, "rb") as handle:
                p12_bytes = handle.read()
            with open(provision_path, "rb") as handle:
                provision_bytes = handle.read()
        except OSError as e:
            raise certs.CertError("The certificate files could not be read (%s)." % e) from e
        self.step(seq, "Reading the certificate", 30)
        record = self._install_certificate(
            seq, p12_bytes, provision_bytes, password, nickname.strip(),
            origin=nickname.strip() or os.path.basename(p12_path), source="files",
        )
        display = nickname.strip() or (record.get("info") or {}).get("Name") or "The certificate"
        return {"ok": True, "warning": False, "title": "Certificate added", "message": "%s is installed." % display}

    def _cert_add_uploads_job(self, seq, payload):
        p12_token = payload.get("p12_token") if isinstance(payload.get("p12_token"), str) else ""
        prov_token = payload.get("provision_token") if isinstance(payload.get("provision_token"), str) else ""
        if not re.match(r"^[a-f0-9]{32}\.p12$", p12_token) or not re.match(r"^[a-f0-9]{32}\.mobileprovision$", prov_token):
            raise certs.CertError("Choose both certificate files.")
        p12_path = self._path("tmp", "uploads", p12_token)
        provision_path = self._path("tmp", "uploads", prov_token)
        try:
            if not os.path.isfile(p12_path):
                raise certs.CertError("The .p12 upload is missing. Choose the file again.")
            if not os.path.isfile(provision_path):
                raise certs.CertError("The .mobileprovision upload is missing. Choose the file again.")
            return self._cert_add_files_job(seq, {
                "p12_path": p12_path,
                "provision_path": provision_path,
                "password": payload.get("password") if isinstance(payload.get("password"), str) else "",
                "nickname": payload.get("nickname") if isinstance(payload.get("nickname"), str) else "",
            })
        finally:
            for path in (p12_path, provision_path):
                try:
                    os.remove(path)
                except OSError:
                    pass

    def _cert_add_urls_job(self, seq, payload):
        p12_url = payload.get("p12_url") if isinstance(payload.get("p12_url"), str) else ""
        provision_url = payload.get("provision_url") if isinstance(payload.get("provision_url"), str) else ""
        password = payload.get("password") if isinstance(payload.get("password"), str) else ""
        nickname = payload.get("nickname") if isinstance(payload.get("nickname"), str) else ""
        p12_url = p12_url.strip()
        provision_url = provision_url.strip()
        if not p12_url.startswith(("https://", "http://")):
            raise certs.CertError("The .p12 address must start with http:// or https://.")
        if not provision_url.startswith(("https://", "http://")):
            raise certs.CertError("The .mobileprovision address must start with http:// or https://.")
        self.step(seq, "Downloading the certificate", 20)
        p12_bytes = net.fetch_bytes(p12_url, certs.MAX_CERT_FILE, timeout=30, accept="*/*")
        provision_bytes = net.fetch_bytes(provision_url, certs.MAX_CERT_FILE, timeout=30, accept="*/*")
        record = self._install_certificate(
            seq, p12_bytes, provision_bytes, password, nickname.strip(),
            origin=nickname.strip() or "Certificate files", source="files",
        )
        display = nickname.strip() or (record.get("info") or {}).get("Name") or "The certificate"
        return {"ok": True, "warning": False, "title": "Certificate added", "message": "%s is installed." % display}

    def _cert_status_job(self, seq, cert_uuid):
        with self.lock:
            record = self._cert_record(cert_uuid)
            if record is None:
                raise certs.CertError("That certificate is not installed.")
            password = record.get("password") or ""
        p12_path = self._path("certificates", cert_uuid, "cert.p12")
        if not os.path.isfile(p12_path):
            raise certs.CertError("The certificate's .p12 file is missing.")
        try:
            with open(p12_path, "rb") as handle:
                p12_bytes = handle.read()
        except OSError as e:
            raise certs.CertError("The .p12 file could not be read (%s)." % e) from e
        self.step(seq, "Checking the Apple certificate status", 30)
        snapshot = certs.check_apple_status(p12_bytes, password)
        with self.lock:
            record = self._cert_record(cert_uuid)
            if record is not None:
                record["apple_status"] = snapshot
                self._save_locked()
        title = certs.status_title(snapshot.get("status"))
        raw = snapshot.get("raw") or ""
        suffix = " (%s)" % raw if raw and raw != title else ""
        return {
            "ok": True,
            "warning": snapshot.get("status") == "unknown",
            "title": "Certificate status",
            "message": "Apple status: %s%s" % (title, suffix),
        }

    def _select_cert(self, cert_uuid):
        with self.lock:
            record = self._cert_record(cert_uuid)
            if record is None:
                return False, "That certificate is not installed."
            self.state["selected_cert"] = cert_uuid
            for current in self.state["certificates"]:
                current["is_default"] = current.get("uuid") == cert_uuid
            self._save_locked()
        return True, ""

    def _delete_cert(self, cert_uuid):
        with self.lock:
            record = self._cert_record(cert_uuid)
            if record is None:
                return False, "That certificate is not installed."
            for app in self.state["signed"]:
                if app.get("certificate") == cert_uuid:
                    app["certificate_name"] = (
                        app.get("certificate_name")
                        or record.get("nickname")
                        or (record.get("info") or {}).get("Name")
                        or ""
                    )
                    app["certificate"] = None
            self.state["certificates"] = [
                current for current in self.state["certificates"] if current.get("uuid") != cert_uuid
            ]
            if self.state.get("selected_cert") == cert_uuid:
                remaining = self.state["certificates"]
                self.state["selected_cert"] = remaining[0]["uuid"] if remaining else ""
            for current in self.state["certificates"]:
                current["is_default"] = current.get("uuid") == self.state["selected_cert"]
            self._save_locked()
        shutil.rmtree(self._path("certificates", cert_uuid), ignore_errors=True)
        return True, ""

    # ------------------------------------------------------------- library
    def _add_imported_from_file(self, src_path, source_label):
        app_uuid = str(uuidlib.uuid4())
        app_dir = self._path("unsigned", app_uuid)
        os.makedirs(app_dir, exist_ok=True)
        dest = os.path.join(app_dir, "app.ipa")
        try:
            if os.path.abspath(src_path) != os.path.abspath(dest):
                shutil.copyfile(src_path, dest)
            meta, icon = ipa.inspect_ipa(dest)
        except Exception:
            shutil.rmtree(app_dir, ignore_errors=True)
            raise
        has_icon = bool(icon)
        if icon:
            try:
                os.makedirs(self._path("icons"), exist_ok=True)
                with open(self._path("icons", app_uuid + ".png"), "wb") as handle:
                    handle.write(icon)
            except OSError:
                has_icon = False
        record = {
            "uuid": app_uuid,
            "name": meta.get("name") or "Unknown app",
            "version": meta.get("version") or "",
            "identifier": meta.get("identifier") or "",
            "date": int(time.time()),
            "source": source_label or "",
            "path": "unsigned/%s/app.ipa" % app_uuid,
            "has_icon": has_icon,
            "size": meta.get("size") or 0,
            "min_os": meta.get("min_os") or "",
            "frameworks": meta.get("frameworks") or [],
            "plugins": meta.get("plugins") or [],
            "dylibs": meta.get("dylibs") or [],
        }
        with self.lock:
            self.state["imported"].append(record)
            self._save_locked()
        self.log("import: %s %s [%s]" % (record["name"], record["version"], record["identifier"]))
        return record

    def _import_path_job(self, seq, path):
        resolved = self._resolve_user_path(path)
        if not resolved:
            raise ipa.IPAError("Enter the path to an .ipa file.")
        if not os.path.isfile(resolved):
            raise ipa.IPAError("The file was not found: %s" % resolved)
        self.step(seq, "Reading the IPA", 20)
        record = self._add_imported_from_file(resolved, "Imported from Files")
        return {
            "ok": True,
            "warning": False,
            "title": "%s imported" % record["name"],
            "message": "%s %s is in the Library. Tap Sign to sign it." % (record["name"], record["version"]),
        }

    def _import_upload_job(self, seq, token):
        if not re.match(r"^[a-f0-9]{32}\.ipa$", token):
            raise ipa.IPAError("The uploaded file is not available.")
        path = self._path("tmp", "uploads", token)
        if not os.path.isfile(path):
            raise ipa.IPAError("The uploaded file is not available. Choose the file again.")
        self.step(seq, "Reading the IPA", 40)
        try:
            record = self._add_imported_from_file(path, "Imported from Files")
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        return {
            "ok": True,
            "warning": False,
            "title": "%s imported" % record["name"],
            "message": "%s %s is in the Library. Tap Sign to sign it." % (record["name"], record["version"]),
        }

    def _import_url_job(self, seq, url):
        url = url.strip() if isinstance(url, str) else ""
        if not url.startswith(("https://", "http://")):
            raise ipa.IPAError("The IPA address must start with http:// or https://.")
        tmp_dir = self._path("tmp")
        os.makedirs(tmp_dir, exist_ok=True)
        tmp_ipa = os.path.join(tmp_dir, "import-%s.ipa" % uuidlib.uuid4().hex)

        def on_progress(done, total):
            if total:
                percent = min(100, int(done * 100 / total))
                self.step(seq, "Downloading the IPA - %.1f MB (%d%%)" % (done / 1048576.0, percent), percent)
            else:
                self.step(seq, "Downloading the IPA - %.1f MB" % (done / 1048576.0), None)

        try:
            self.step(seq, "Downloading the IPA", 0)
            ipa.download_to_file(url, tmp_ipa, progress=on_progress)
            self.step(seq, "Reading the IPA", 95)
            record = self._add_imported_from_file(tmp_ipa, "Imported from URL")
        finally:
            try:
                os.remove(tmp_ipa)
            except OSError:
                pass
        return {
            "ok": True,
            "warning": False,
            "title": "%s imported" % record["name"],
            "message": "%s %s is in the Library. Tap Sign to sign it." % (record["name"], record["version"]),
        }

    def _sign_job(self, seq, app_uuid, overrides):
        with self.lock:
            imported = next((a for a in self.state["imported"] if a.get("uuid") == app_uuid), None)
            signed_old = next((a for a in self.state["signed"] if a.get("uuid") == app_uuid), None)
            app = imported or signed_old
            if app is None:
                raise ipa.IPAError("That app is not in the Library.")
            app = dict(app)
            global_options = dict(self.state.get("options") or options.defaults())
            cert_uuid = overrides.get("certificate") if isinstance(overrides.get("certificate"), str) else ""
            if not cert_uuid:
                cert_uuid = self.state.get("selected_cert") or ""
        signing_options = options.normalize(overrides, global_options)
        cert_record = None
        if signing_options.get("signing_option") == "default":
            cert_record = self._cert_record(cert_uuid)
            if cert_record is None:
                raise ipa.IPAError("No certificate was specified.")
        cert_info = None
        if cert_record:
            p12_path = self._path("certificates", cert_record["uuid"], "cert.p12")
            prov_path = self._path("certificates", cert_record["uuid"], "cert.mobileprovision")
            if not os.path.isfile(p12_path):
                raise ipa.IPAError("The selected certificate's .p12 file is missing.")
            if not os.path.isfile(prov_path):
                raise ipa.IPAError("The selected certificate's provisioning profile is missing.")
            cert_info = {
                "uuid": cert_record["uuid"],
                "p12_path": p12_path,
                "provision_path": prov_path,
                "password": cert_record.get("password") or "",
                "ppq_check": bool(cert_record.get("ppq_check")),
            }
        source_ipa = self._path(*str(app.get("path") or "").split("/"))
        if not os.path.isfile(source_ipa):
            raise ipa.IPAError("The app's IPA file is missing. Import it again.")
        self.log("sign: %s %s with %s (%s)" % (
            app.get("name") or "app", app.get("version") or "",
            (cert_record.get("nickname") or (cert_record.get("info") or {}).get("Name") or "certificate")
            if cert_record else "no certificate",
            signing_options.get("signing_option") or "default",
        ))
        new_uuid = app_uuid if signed_old else str(uuidlib.uuid4())
        tmp_dir = self._path("tmp")
        os.makedirs(tmp_dir, exist_ok=True)
        tmp_out = os.path.join(tmp_dir, "signed-%s.ipa" % uuidlib.uuid4().hex)
        try:
            meta, icon = ipa.sign_package(
                source_ipa, tmp_out, cert_info, signing_options,
                step=lambda text: self.step(seq, text), tmp_parent=tmp_dir,
            )
            signed_dir = self._path("signed", new_uuid)
            os.makedirs(signed_dir, exist_ok=True)
            final_path = os.path.join(signed_dir, "app.ipa")
            shutil.move(tmp_out, final_path)
        except Exception:
            try:
                os.remove(tmp_out)
            except OSError:
                pass
            raise
        has_icon = bool(icon)
        if icon:
            try:
                os.makedirs(self._path("icons"), exist_ok=True)
                with open(self._path("icons", new_uuid + ".png"), "wb") as handle:
                    handle.write(icon)
            except OSError:
                has_icon = False
        now = int(time.time())
        notes = list(meta.get("notes") or [])
        if meta.get("signer") == "signed":
            notes.insert(0, "Signed with the selected certificate (code signature, entitlements and provisioning profile).")
        elif meta.get("signer") == "prepared":
            notes.insert(0, "Certificate profile attached; the app was not code signed.")
        elif meta.get("signer") == "zsign":
            notes.insert(0, "Signed with zsign.")
        elif meta.get("signer") == "modify":
            notes.insert(0, "Modified only (no signing).")
        cert_name = ""
        if cert_record:
            cert_name = cert_record.get("nickname") or (cert_record.get("info") or {}).get("Name") or ""
        record = {
            "uuid": new_uuid,
            "name": meta.get("name") or app.get("name") or "",
            "version": meta.get("version") or app.get("version") or "",
            "identifier": meta.get("identifier") or "",
            "date": now,
            "signed_at": now,
            "source": app.get("source") or "",
            "certificate": cert_record["uuid"] if cert_record else None,
            "certificate_name": cert_name,
            "installed": False,
            "installed_at": None,
            "signer": meta.get("signer") or "modify",
            "signing_option": signing_options.get("signing_option") or "default",
            "path": "signed/%s/app.ipa" % new_uuid,
            "has_icon": has_icon,
            "size": meta.get("size") or 0,
            "note": " ".join(notes),
            "options_used": signing_options,
            "injected": meta.get("injected") or [],
        }
        with self.lock:
            if signed_old:
                self.state["signed"] = [a for a in self.state["signed"] if a.get("uuid") != app_uuid]
            self.state["signed"].append(record)
            if imported and signing_options.get("post_delete_app_after_signed"):
                self.state["imported"] = [a for a in self.state["imported"] if a.get("uuid") != app_uuid]
            self._save_locked()
        if imported and signing_options.get("post_delete_app_after_signed"):
            shutil.rmtree(self._path("unsigned", app_uuid), ignore_errors=True)
        self.log("sign: %s %s -> %s (%s)" % (record["name"], record["version"], new_uuid, record["signer"]))
        install_note = ""
        if signing_options.get("post_install_app_after_signed"):
            try:
                outcome = self._install_signed(seq, new_uuid)
                install_note = " " + outcome.get("message", "")
            except Exception as e:  # noqa: BLE001
                install_note = " Install after signing failed: %s" % e
        signer_notes = {
            "signed": "signed with the selected certificate",
            "zsign": "signed with zsign",
            "prepared": "prepared with the certificate profile attached",
            "modify": "modified only",
        }
        verb = signer_notes.get(record["signer"], record["signer"])
        return {
            "ok": True,
            "warning": False,
            "title": "%s signed" % record["name"],
            "message": "%s %s was %s. Tap Install in the Library to export it.%s" % (
                record["name"], record["version"], verb, install_note,
            ),
        }

    def _is_ashell(self):
        return os.environ.get("TERM_PROGRAM") == "a-Shell"

    def _open_share_sheet(self, seq, path):
        if not self._is_ashell():
            return False
        self.step(seq, "Opening the share sheet", 90)
        try:
            proc = subprocess.run(
                ["open", path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
            return proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def _install_signed(self, seq, app_uuid):
        with self.lock:
            record = next((a for a in self.state["signed"] if a.get("uuid") == app_uuid), None)
            if record is None:
                raise ipa.IPAError("That signed app is not in the Library.")
            rec = dict(record)
        source = self._path(*str(rec.get("path") or "").split("/"))
        if not os.path.isfile(source):
            raise ipa.IPAError("The signed IPA file is missing.")
        export_dir = self.export_dir
        try:
            os.makedirs(export_dir, exist_ok=True)
        except OSError as e:
            raise ipa.IPAError("The export folder could not be created (%s)." % e) from e
        dest = os.path.join(export_dir, self._export_filename(rec))
        self.step(seq, "Copying the signed IPA to %s" % export_dir, 40)
        try:
            tmp = dest + ".part"
            shutil.copyfile(source, tmp)
            os.replace(tmp, dest)
        except OSError as e:
            raise ipa.IPAError("The signed IPA could not be copied (%s)." % e) from e
        now = int(time.time())
        with self.lock:
            record = next((a for a in self.state["signed"] if a.get("uuid") == app_uuid), None)
            if record is not None:
                record["installed"] = True
                record["installed_at"] = now
                record["export_path"] = dest
                self._save_locked()
        opened = self._open_share_sheet(seq, dest)
        message = "Saved to %s." % dest
        if opened:
            message += " The share sheet is open: choose an installer to finish installing."
        elif self._is_ashell():
            message += " The share sheet could not be opened; open the file in Files."
        self.log("install: %s -> %s" % (rec.get("name"), dest))
        return {
            "ok": True,
            "warning": False,
            "title": "%s installed" % (rec.get("name") or "App"),
            "message": message,
        }

    def _install_job(self, seq, app_uuid):
        return self._install_signed(seq, app_uuid)

    def _delete_app(self, app_uuid, kind):
        if not isinstance(app_uuid, str) or not app_uuid:
            return False, "No app was named."
        with self.lock:
            if kind == "signed":
                record = next((a for a in self.state["signed"] if a.get("uuid") == app_uuid), None)
                if record is None:
                    return False, "That signed app is not in the Library."
                self.state["signed"] = [a for a in self.state["signed"] if a.get("uuid") != app_uuid]
                folder = self._path("signed", app_uuid)
            elif kind == "imported":
                record = next((a for a in self.state["imported"] if a.get("uuid") == app_uuid), None)
                if record is None:
                    return False, "That imported app is not in the Library."
                self.state["imported"] = [a for a in self.state["imported"] if a.get("uuid") != app_uuid]
                folder = self._path("unsigned", app_uuid)
            else:
                return False, "Unknown app kind."
            self._save_locked()
        shutil.rmtree(folder, ignore_errors=True)
        try:
            os.remove(self._path("icons", app_uuid + ".png"))
        except OSError:
            pass
        return True, ""

    # ------------------------------------------------------------- command line
    def refresh_now(self, only_url=None):
        with self.lock:
            self.task = None
            self.result = None
        return self._refresh_job(0, only_url)

    def cert_catalog_now(self):
        with self.lock:
            self.task = None
            self.result = None
        return self._cert_catalog_job(0)

    def import_now(self, target):
        with self.lock:
            self.task = None
            self.result = None
        if isinstance(target, str) and target.strip().startswith(("https://", "http://")):
            return self._import_url_job(0, target)
        return self._import_path_job(0, target)

    def add_source_now(self, url):
        with self.lock:
            self.task = None
            self.result = None
        return self._add_source_job(0, url)

"""Fetch and parse an AltSource-format JSON source.

The library follows BariStore's store.py in small: the source is read over
HTTPS and parsed into apps and versions. An app version's `downloadURL` is
its install script; installer.py runs the curl install command for it. The
bundled copy of source.json is used when GitHub cannot be reached.
"""

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from . import RAW_BASE, VERSION

MAX_SOURCE = 2 << 20       # 2 MiB for a source JSON

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(PACKAGE_DIR)
TINT = re.compile(r"^#[0-9a-fA-F]{6}$")
ID = re.compile(r"^[A-Za-z0-9._-]+$")


class SourceError(Exception):
    """A source could not be read, with a sentence for the page."""


def _request(url, accept="application/json", timeout=20):
    return urllib.request.Request(url, headers={
        "Accept": accept,
        "User-Agent": "aShellTest/" + VERSION,
        "Cache-Control": "no-cache",
    })


def fetch_bytes(url, limit, timeout=20, accept="application/json"):
    """GET a URL with a size limit; raises SourceError with a short reason."""
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        raise SourceError("The address must start with http:// or https://.")
    try:
        with urllib.request.urlopen(_request(url, accept, timeout), timeout=timeout) as r:
            status = getattr(r, "status", 200)
            if status != 200:
                raise SourceError("It answered HTTP %d." % status)
            stated = r.headers.get("Content-Length")
            if stated and stated.isdigit() and int(stated) > limit:
                raise SourceError("The file is too large.")
            data = r.read(limit + 1)
            if len(data) > limit:
                raise SourceError("The file is too large.")
            return data
    except urllib.error.HTTPError as e:
        raise SourceError("It answered HTTP %d." % e.code) from e
    except urllib.error.URLError as e:
        raise SourceError("It could not be reached (%s)." % e.reason) from e
    except SourceError:
        raise
    except (TimeoutError, OSError, ValueError) as e:
        raise SourceError("It could not be reached (%s)." % e) from e


def parse_document(data, url):
    """Decode a source JSON and parse it; returns the catalog dictionary."""
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise SourceError("It is not valid JSON.") from e
    return parse_source(doc, url)


def fetch_source(url):
    """Pull and parse the source at `url`."""
    return parse_document(fetch_bytes(url, MAX_SOURCE), url)


def read_bundled_source():
    """Read the copy of source.json installed with the app."""
    path = os.path.join(PACKAGE_DIR, "source.json")
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_SOURCE + 1)
    except OSError as e:
        raise SourceError("The bundled source is missing.") from e
    if len(data) > MAX_SOURCE:
        raise SourceError("The bundled source is too large.")
    return parse_document(data, RAW_BASE + "ashelltest/source.json")


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _size(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def parse_source(doc, url):
    """Parse an AltSource document (versions[], or legacy flat fields).

    Returns {"name", "identifier", "apps", "url"}. Each app has one entry per
    bundle identifier. Each version's `downloadURL` is its install script;
    `command` is the command it installs and `page` is the library page that
    Open shows. Both are optional extra fields on the app.
    """
    if not isinstance(doc, dict) or not isinstance(doc.get("apps"), list):
        raise SourceError("It is not an AltSource.")
    apps = []
    seen = set()
    for raw in doc["apps"][:200]:
        if not isinstance(raw, dict):
            continue
        bundle_id = _text(raw.get("bundleIdentifier"))
        if not bundle_id or bundle_id in seen:
            continue
        versions = []
        listed = raw.get("versions")
        if isinstance(listed, list):
            rows = listed[:20]
        elif _text(raw.get("downloadURL")):
            rows = [{
                "version": raw.get("version"),
                "date": raw.get("versionDate"),
                "downloadURL": raw.get("downloadURL"),
                "size": raw.get("size"),
                "minOSVersion": raw.get("minOSVersion"),
                "localizedDescription": raw.get("versionDescription"),
            }]
        else:
            rows = []
        for v in rows:
            if not isinstance(v, dict):
                continue
            download = _text(v.get("downloadURL"))
            if not download.startswith(("https://", "http://")):
                continue
            versions.append({
                "version": _text(v.get("version")),
                "date": _text(v.get("date")),
                "url": download,
                "size": _size(v.get("size")),
                "sha256": _text(v.get("sha256")).lower(),
                "min_os": _text(v.get("minOSVersion")),
                "notes": _text(v.get("localizedDescription")),
            })
        if not versions:
            continue
        seen.add(bundle_id)
        tint = _text(raw.get("tintColor"))
        command = _text(raw.get("command"))
        if not ID.match(command):
            command = ""
        page = _text(raw.get("page"))
        if not ID.match(page):
            page = ""
        apps.append({
            "key": bundle_id,
            "bundle_id": bundle_id,
            "name": _text(raw.get("name")) or bundle_id,
            "developer": _text(raw.get("developerName")),
            "subtitle": _text(raw.get("subtitle")),
            "description": _text(raw.get("localizedDescription")),
            "tint": tint if TINT.match(tint) else "",
            "category": _text(raw.get("category")).lower(),
            "command": command,
            "page": page,
            "versions": versions,
        })
    return {
        "name": _text(doc.get("name")) or "Unnamed source",
        "identifier": _text(doc.get("identifier")),
        "apps": apps,
        "url": url,
    }

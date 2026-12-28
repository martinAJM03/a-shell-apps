"""Fetch, parse, and download from an AltSource-format JSON source.

The test app follows BariStore's store.py in small: the source is read over
HTTPS, parsed into apps and versions, and a version's download is streamed to
a file and checked against the length the server gave and the SHA-256 the
source published. A checked copy in the cache is reused.
"""

import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from . import RAW_BASE, VERSION

MAX_SOURCE = 2 << 20       # 2 MiB for a source JSON
MAX_BUILD = 16 << 20       # 16 MiB for a test build
CHUNK = 64 << 10
PREVIEW_BYTES = 4000

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(PACKAGE_DIR)
TINT = re.compile(r"^#[0-9a-fA-F]{6}$")


class SourceError(Exception):
    """A source or build could not be read, with a sentence for the page."""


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
    bundle identifier. Each version has the URL, size, and SHA-256 BariStore
    would use.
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
        apps.append({
            "key": bundle_id,
            "bundle_id": bundle_id,
            "name": _text(raw.get("name")) or bundle_id,
            "developer": _text(raw.get("developerName")),
            "subtitle": _text(raw.get("subtitle")),
            "description": _text(raw.get("localizedDescription")),
            "tint": tint if TINT.match(tint) else "",
            "category": _text(raw.get("category")).lower(),
            "versions": versions,
        })
    return {
        "name": _text(doc.get("name")) or "Unnamed source",
        "identifier": _text(doc.get("identifier")),
        "apps": apps,
        "url": url,
    }


def local_file_for(url):
    """A file installed with the app that `url` names, or None.

    Only URLs under this repository's raw address that map inside the installed
    app folder are accepted. This is the fallback when GitHub is unreachable.
    """
    if not isinstance(url, str) or not url.startswith(RAW_BASE):
        return None
    rel = urllib.parse.unquote(url[len(RAW_BASE):].split("?", 1)[0].split("#", 1)[0])
    if not rel or rel.startswith("/"):
        return None
    root = os.path.realpath(APP_DIR)
    candidate = os.path.realpath(os.path.join(root, rel))
    try:
        inside = os.path.commonpath([root, candidate]) == root
    except ValueError:
        return None
    if not inside or not os.path.isfile(candidate):
        return None
    return candidate


def _cache_path(v, cache_dir):
    identity = json.dumps([v.get("url", ""), v.get("version", ""), v.get("sha256", "")])
    name = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24] + ".bin"
    return os.path.join(cache_dir, name)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for piece in iter(lambda: f.read(CHUNK), b""):
            h.update(piece)
    return h.hexdigest()


def _preview(path):
    try:
        with open(path, "rb") as f:
            data = f.read(PREVIEW_BYTES)
    except OSError:
        return ""
    if b"\x00" in data:
        return "(binary build; no text preview)"
    text = data.decode("utf-8", "replace")
    if len(text) > 2000:
        text = text[:2000].rstrip() + "\n…"
    return text


def _result(path, v, via, verified, size_checked):
    size = os.path.getsize(path)
    return {
        "path": path,
        "bytes": size,
        "sha256": _sha256_file(path),
        "verified": bool(verified),
        "size_checked": bool(size_checked),
        "size_mismatch": bool(v.get("size") and size != v["size"]),
        "preview": _preview(path),
        "via": via,
    }


def _verified_cache(v, cache_dir):
    path = _cache_path(v, cache_dir)
    if not os.path.isfile(path):
        return None
    try:
        if v.get("sha256"):
            if _sha256_file(path).lower() != v["sha256"].lower():
                return None
            return _result(path, v, "cache", True, False)
        if v.get("size") and os.path.getsize(path) != v["size"]:
            return None
        return _result(path, v, "cache", False, bool(v.get("size")))
    except OSError:
        return None


def _store_bytes(data, v, cache_dir, via):
    """Check bytes against the source and save them in the cache."""
    digest = hashlib.sha256(data).hexdigest()
    expected = v.get("sha256", "").lower()
    if expected and digest != expected:
        raise SourceError("The build does not match its published SHA-256.")
    path = _cache_path(v, cache_dir)
    tmp = path + ".part"
    try:
        os.makedirs(cache_dir, exist_ok=True)
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise SourceError("The build could not be saved (%s)." % e) from e
    return _result(path, v, via, bool(expected), False)


def read_local_build(path, v, cache_dir):
    """Read and check a bundled build (fallback when GitHub is unreachable)."""
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_BUILD + 1)
    except OSError as e:
        raise SourceError("The bundled build is missing.") from e
    if len(data) > MAX_BUILD:
        raise SourceError("The build is too large.")
    return _store_bytes(data, v, cache_dir, "bundled copy")


def download_version(v, cache_dir):
    """Download a version into the cache, or reuse its checked copy.

    The network path streams the build to a `.part` file and verifies the
    HTTP Content-Length (the file is not cut short) and the source's SHA-256.
    The source's `size` is informational, as in BariStore.
    """
    cached = _verified_cache(v, cache_dir)
    if cached is not None:
        return cached
    url = v.get("url", "")
    if not url.startswith(("https://", "http://")):
        raise SourceError("The build has no http(s) download address.")
    path = _cache_path(v, cache_dir)
    partial = path + ".part"
    digest = hashlib.sha256()
    done = 0
    try:
        os.makedirs(cache_dir, exist_ok=True)
        with urllib.request.urlopen(_request(url, "*/*", 30), timeout=30) as r:
            status = getattr(r, "status", 200)
            if status != 200:
                raise SourceError("It answered HTTP %d." % status)
            stated = r.headers.get("Content-Length")
            expected_length = int(stated) if stated and stated.isdigit() else None
            if expected_length is not None and expected_length > MAX_BUILD:
                raise SourceError("The build is too large.")
            with open(partial, "wb") as f:
                while True:
                    piece = r.read(CHUNK)
                    if not piece:
                        break
                    done += len(piece)
                    if done > MAX_BUILD:
                        raise SourceError("The build is too large.")
                    digest.update(piece)
                    f.write(piece)
        if expected_length is not None and done != expected_length:
            raise SourceError("The download broke off (%d of %d bytes)." % (done, expected_length))
        expected = v.get("sha256", "").lower()
        if expected and digest.hexdigest() != expected:
            raise SourceError("The download does not match its published SHA-256.")
        os.replace(partial, path)
    except urllib.error.HTTPError as e:
        _remove(partial)
        raise SourceError("It answered HTTP %d." % e.code) from e
    except urllib.error.URLError as e:
        _remove(partial)
        raise SourceError("It could not be reached (%s)." % e.reason) from e
    except SourceError:
        _remove(partial)
        raise
    except (TimeoutError, OSError, ValueError) as e:
        _remove(partial)
        raise SourceError("The download failed (%s)." % e) from e
    return _result(path, v, "download", bool(v.get("sha256")), expected_length is not None)


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass

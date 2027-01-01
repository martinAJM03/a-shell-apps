"""AltSource repositories: fetch, parse and import codes, like NexStore's AltSourceKit.

Parses the standard AltStore JSON format and the variants NexStore accepts
(flat version fields, screenshots in several shapes, eSign/KravaSign/MapleSign
import codes).  An app version's `downloadURL` is its IPA.
"""

import base64
import json
import os
import re

from . import DEFAULT_SOURCE_URL, MAX_SOURCE
from . import net
from .esign_key import ESIGN_KEY

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
TINT = re.compile(r"^#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")
URL_RE = re.compile(r"^https?://", re.I)


class RepoError(Exception):
    """A source could not be read, with a sentence for the page."""


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _url(value):
    text = _text(value)
    return text if text.startswith(("https://", "http://")) else ""


def _tint(value):
    match = TINT.match(_text(value))
    if not match:
        return ""
    return "#" + match.group(1).lower()


def _size(value):
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value if value >= 0 else 0
    if isinstance(value, float):
        return int(value) if value >= 0 else 0
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return 0


def _date(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return ""


def _screens(raw):
    urls = []

    def add(value):
        if isinstance(value, str):
            url = _url(value)
            if url:
                urls.append(url)
        elif isinstance(value, dict):
            url = _url(value.get("url") or value.get("URL"))
            if url:
                urls.append(url)

    for key in ("screenshotURLs", "screenshots"):
        value = raw.get(key)
        if isinstance(value, list):
            for item in value:
                add(item)
        elif isinstance(value, dict):
            for item in value.values():
                if isinstance(item, list):
                    for sub in item:
                        add(sub)
                else:
                    add(item)
    out = []
    for url in urls:
        if url not in out:
            out.append(url)
    return out[:12]


def _permissions(raw):
    entitlements = []
    privacy = []
    app_permissions = raw.get("appPermissions")
    if isinstance(app_permissions, dict):
        items = app_permissions.get("entitlements")
        if isinstance(items, list):
            for item in items:
                if isinstance(item, str) and item.strip():
                    entitlements.append(item.strip())
                elif isinstance(item, dict) and _text(item.get("name")):
                    entitlements.append(_text(item.get("name")))
        items = app_permissions.get("privacy")
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    name = _text(item.get("name"))
                    desc = _text(item.get("usageDescription") or item.get("description"))
                    if name:
                        privacy.append({"name": name, "description": desc})
        elif isinstance(items, dict):
            for name, desc in items.items():
                if _text(name):
                    privacy.append({"name": _text(name), "description": _text(desc)})
    legacy = raw.get("permissions")
    if isinstance(legacy, list):
        for item in legacy:
            if isinstance(item, dict):
                name = _text(item.get("type") or item.get("name"))
                desc = _text(item.get("usageDescription") or item.get("description"))
                if name:
                    privacy.append({"name": name, "description": desc})
    return {"entitlements": entitlements[:50], "privacy": privacy[:50]}


def _versions(raw):
    rows = []
    listed = raw.get("versions")
    if isinstance(listed, list) and listed:
        for item in listed[:40]:
            if isinstance(item, dict):
                rows.append(item)
    elif _url(raw.get("downloadURL")):
        rows.append({
            "version": raw.get("version"),
            "date": raw.get("versionDate") or raw.get("date"),
            "downloadURL": raw.get("downloadURL"),
            "size": raw.get("size"),
            "minOSVersion": raw.get("minOSVersion"),
            "sha256": raw.get("sha256"),
            "buildVersion": raw.get("buildVersion"),
            "localizedDescription": raw.get("versionDescription") or raw.get("localizedDescription"),
        })
    out = []
    for item in rows:
        url = _url(item.get("downloadURL"))
        if not url:
            continue
        out.append({
            "version": _text(item.get("version")),
            "date": _date(item.get("date") or item.get("versionDate")),
            "url": url,
            "size": _size(item.get("size")),
            "sha256": _text(item.get("sha256")).lower(),
            "min_os": _text(item.get("minOSVersion")),
            "notes": _text(item.get("localizedDescription") or item.get("versionDescription")),
            "build": _text(item.get("buildVersion")),
        })
    return out


def _news(doc):
    news = []
    listed = doc.get("news")
    if not isinstance(listed, list):
        return news
    for raw in listed[:40]:
        if not isinstance(raw, dict):
            continue
        identifier = _text(raw.get("identifier") or raw.get("id"))
        title = _text(raw.get("title"))
        if not identifier and not title:
            continue
        news.append({
            "identifier": identifier or title,
            "title": title or identifier,
            "caption": _text(raw.get("caption")),
            "tint": _tint(raw.get("tintColor")),
            "image_url": _url(raw.get("imageURL")),
            "url": _url(raw.get("url")),
            "app_id": _text(raw.get("appID")),
            "date": _date(raw.get("date")),
            "notify": bool(raw.get("notify")) if isinstance(raw.get("notify"), bool) else False,
        })
    return news


def parse_repo(doc, url):
    """Parse an AltSource document into the repository dictionary."""
    if not isinstance(doc, dict):
        raise RepoError("It is not an AltSource.")
    apps = []
    seen = set()
    listed = doc.get("apps")
    if isinstance(listed, list):
        for raw in listed[:300]:
            if not isinstance(raw, dict):
                continue
            if _text(raw.get("marketplaceID")):
                raise RepoError("AltStore PAL repositories aren't supported.")
            bundle_id = _text(raw.get("bundleIdentifier") or raw.get("id") or raw.get("bundleID"))
            if not bundle_id or bundle_id in seen:
                continue
            versions = _versions(raw)
            if not versions:
                continue
            seen.add(bundle_id)
            apps.append({
                "key": bundle_id,
                "bundle_id": bundle_id,
                "id": bundle_id,
                "name": _text(raw.get("name")) or bundle_id,
                "developer": _text(raw.get("developerName") or raw.get("developer")),
                "subtitle": _text(raw.get("subtitle")),
                "description": _text(raw.get("localizedDescription") or raw.get("description")),
                "icon_url": _url(raw.get("iconURL") or raw.get("iconUrl") or raw.get("icon")),
                "tint": _tint(raw.get("tintColor")),
                "category": _text(raw.get("category")).lower(),
                "beta": bool(raw.get("beta")) if isinstance(raw.get("beta"), bool) else False,
                "size": _size(raw.get("size")) or versions[0].get("size", 0),
                "screenshots": _screens(raw),
                "permissions": _permissions(raw),
                "versions": versions,
                "source_url": url,
            })
    if not apps:
        raise RepoError("This source does not contain any apps.")
    icon = _url(doc.get("iconURL"))
    if not icon:
        icon = apps[0].get("icon_url", "")
    featured = doc.get("featuredApps")
    featured_apps = [str(item) for item in featured if isinstance(item, str)][:20] if isinstance(featured, list) else []
    return {
        "url": url,
        "identifier": _text(doc.get("identifier") or doc.get("id")) or url,
        "name": _text(doc.get("name")) or "Unnamed source",
        "subtitle": _text(doc.get("subtitle")),
        "description": _text(doc.get("description")),
        "website": _url(doc.get("website")),
        "icon_url": icon,
        "header_url": _url(doc.get("headerURL")),
        "tint": _tint(doc.get("tintColor")),
        "featured_apps": featured_apps,
        "news": _news(doc),
        "apps": apps,
        "app_count": len(apps),
    }


def parse_repo_document(data, url):
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise RepoError("It is not valid JSON.") from e
    return parse_repo(doc, url)


def fetch_repo(url, timeout=20):
    data = net.fetch_bytes(url, MAX_SOURCE, timeout=timeout, accept="application/json, */*")
    return parse_repo_document(data, url)


def read_bundled_default():
    """Read the copy of NexStore's app-repo.json installed with the app."""
    path = os.path.join(PACKAGE_DIR, "default_source.json")
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_SOURCE + 1)
    except OSError as e:
        raise RepoError("The bundled source is missing.") from e
    if len(data) > MAX_SOURCE:
        raise RepoError("The bundled source is too large.")
    return parse_repo_document(data, DEFAULT_SOURCE_URL)


def _urls_from_lines(lines):
    urls = []
    for chunk in lines:
        for line in str(chunk).splitlines():
            url = _text(line)
            if URL_RE.match(url) and url not in urls:
                urls.append(url)
    return urls


def _decrypt_esign(text):
    match = re.search(r"source\[(.*?)\]", text, re.S)
    if not match:
        return []
    try:
        data = base64.b64decode(match.group(1))
    except Exception:  # noqa: BLE001 - bad import codes are reported as no URLs
        return []
    key = ESIGN_KEY
    out = bytearray()
    for index, byte in enumerate(data):
        out.append(byte ^ key[index % len(key)])
    try:
        decoded = out.decode("utf-8")
    except UnicodeDecodeError:
        return []
    return [line.strip() for line in decoded.split("\n") if line.strip()]


def _decode_base64_code(text):
    compact = re.sub(r"\s+", "", text)
    try:
        raw = base64.b64decode(compact, validate=True)
        decoded = raw.decode("utf-8")
    except Exception:  # noqa: BLE001
        return []
    for delimiter in ("[K$]", "[M$]"):
        if delimiter in decoded:
            return [part.strip() for part in decoded.split(delimiter) if part.strip()]
    decoded = decoded.strip()
    return [decoded] if decoded else []


def decode_source_code(code):
    """Decode eSign/KravaSign/MapleSign text (or a plain list) to source URLs."""
    text = _text(code)
    if not text:
        return []
    if text.startswith("source["):
        return _urls_from_lines(_decrypt_esign(text))
    decoded = _decode_base64_code(text)
    if decoded:
        urls = _urls_from_lines(decoded)
        if urls:
            return urls
    return _urls_from_lines([text])

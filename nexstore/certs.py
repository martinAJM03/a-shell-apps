"""NexCerts certificates: catalog, downloads, files, status and parsing.

Follows NexStore's NexCerts.swift and CertificateStatusManager.swift:
  - the catalog comes from https://sideloading.net/api/certificates/list/all,
  - an item is signed, revoked or expired (expiry is checked before status),
  - versions of the same certificate are grouped when the name ends in " (...)",
  - files come from /download/<id>/cert.p12, /cert.mobileprovision and /password,
  - the Apple status check posts the .p12 and password to the certificate checker,
  - the provisioning profile is the plist inside the .mobileprovision file.
"""

import calendar
import datetime
import json
import os
import plistlib
import re
import time
import uuid

from . import CERT_CHECKER_URL, NEXCERTS_API, NEXCERTS_LIST_URL
from . import net

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
MAX_CATALOG = 4 << 20
MAX_CERT_FILE = 16 << 20
XML_PLIST = re.compile(rb"<\?xml.*?</plist>", re.S)
STATUS_TITLES = {"signed": "Signed", "revoked": "Revoked", "expired": "Expired", "unknown": "Unknown"}
DATE_FORMATS = (
    "%b %d %H:%M:%S %Y %Z",
    "%b %d %H:%M:%S %Y",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d",
    "%d %b %Y %H:%M:%S %Z",
)


class CertError(Exception):
    """A certificate action failed, with a sentence for the page."""


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def parse_date(value):
    """Turn a date string or plistlib datetime into a UTC timestamp (0 if unknown)."""
    if isinstance(value, datetime.datetime):
        if value.tzinfo is not None:
            return float(value.astimezone(datetime.timezone.utc).timestamp())
        return float(calendar.timegm(value.utctimetuple()))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value > 1e12:
            value = value / 1000.0
        return float(value)
    text = _text(value)
    if not text:
        return 0.0
    collapsed = re.sub(r"\s+", " ", text)
    for fmt in DATE_FORMATS:
        try:
            return float(calendar.timegm(time.strptime(collapsed, fmt)))
        except ValueError:
            continue
    try:
        parsed = datetime.datetime.fromisoformat(collapsed.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=datetime.timezone.utc)
        return parsed.timestamp()
    except ValueError:
        return 0.0


def _iso(timestamp):
    if not timestamp:
        return ""
    try:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(timestamp))
    except (OverflowError, OSError, ValueError):
        return ""


def normalize_status(raw_status, valid_to_ts=0, now=None):
    """Status of a catalog certificate: expired first, then revoked, then signed."""
    now = time.time() if now is None else now
    if valid_to_ts and valid_to_ts < now:
        return "expired"
    raw = raw_status if isinstance(raw_status, str) else ""
    low = raw.lower()
    if "revoked" in low or "\u274c" in raw:
        return "revoked"
    if "signed" in low or "\u2705" in raw:
        return "signed"
    return "unknown"


def apple_status_value(raw_status):
    raw = raw_status if isinstance(raw_status, str) else ""
    low = raw.lower()
    if "signed" in low or "\u2705" in raw:
        return "signed"
    if "revoked" in low or "\u274c" in raw:
        return "revoked"
    if "expired" in low:
        return "expired"
    return "unknown"


def status_title(status):
    return STATUS_TITLES.get(status, "Unknown")


def aggregate_status(statuses):
    if "signed" in statuses:
        return "signed"
    if "revoked" in statuses:
        return "revoked"
    if "expired" in statuses:
        return "expired"
    return "unknown"


def group_base(name):
    """The name without a trailing " (...)", or "" when there is none."""
    match = re.search(r"\s+\([^()]+\)$", name or "")
    if not match:
        return ""
    base = (name or "")[: match.start()].strip()
    return base


def parse_catalog(data):
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise CertError("The NexCerts API response could not be parsed.") from e
    if isinstance(doc, dict):
        for key in ("certificates", "data", "items"):
            if isinstance(doc.get(key), list):
                doc = doc[key]
                break
    if not isinstance(doc, list):
        raise CertError("The NexCerts API response could not be parsed.")
    items = []
    for index, raw in enumerate(doc[:500]):
        if not isinstance(raw, dict):
            continue
        cert_id = raw.get("id")
        try:
            cert_id = int(cert_id)
        except (TypeError, ValueError):
            cert_id = index + 1
        name = _text(raw.get("name")) or _text(raw.get("folder_name")) or ("Certificate %s" % cert_id)
        valid_from = _text(raw.get("valid_from"))
        valid_to = _text(raw.get("valid_to"))
        items.append({
            "id": cert_id,
            "name": name,
            "nickname": _text(raw.get("nickname")),
            "folder_name": _text(raw.get("folder_name")),
            "raw_status": _text(raw.get("status")),
            "valid_from": valid_from,
            "valid_to": valid_to,
            "valid_from_ts": parse_date(valid_from),
            "valid_to_ts": parse_date(valid_to),
        })
    if not items:
        raise CertError("NexCerts did not return any certificates.")
    return items


def fetch_catalog(timeout=25):
    data = net.fetch_bytes(NEXCERTS_LIST_URL, MAX_CATALOG, timeout=timeout, accept="application/json")
    return {
        "items": parse_catalog(data),
        "fetched_at": int(time.time()),
        "via": "NexCerts API",
        "note": "",
    }


def read_bundled_catalog():
    path = os.path.join(PACKAGE_DIR, "nexcerts_fallback.json")
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_CATALOG + 1)
    except OSError as e:
        raise CertError("The bundled NexCerts snapshot is missing.") from e
    if len(data) > MAX_CATALOG:
        raise CertError("The bundled NexCerts snapshot is too large.")
    return {
        "items": parse_catalog(data),
        "fetched_at": int(time.time()),
        "via": "bundled snapshot",
        "note": "Loaded the bundled NexCerts snapshot.",
    }


def build_catalog_view(catalog, imported_ids=None, now=None):
    """Annotate catalog items with fresh statuses and build grouped sections."""
    now = time.time() if now is None else now
    raw_items = catalog.get("items") if isinstance(catalog, dict) else None
    items = []
    for raw in raw_items or []:
        if not isinstance(raw, dict):
            continue
        item = dict(raw)
        status = normalize_status(item.get("raw_status"), item.get("valid_to_ts") or 0, now)
        item["status"] = status
        item["status_title"] = status_title(status)
        item["display_name"] = item.get("nickname") or item.get("name") or ""
        name = item.get("name") or ""
        item["group_base"] = group_base(name)
        valid_to = item.get("valid_to") or ""
        item["subtitle"] = "Development" + (" \u2022 Valid To: " + valid_to if valid_to else "")
        item["p12_url"] = "%s/download/%s/cert.p12" % (NEXCERTS_API, item.get("id"))
        item["provision_url"] = "%s/download/%s/cert.mobileprovision" % (NEXCERTS_API, item.get("id"))
        item["password_url"] = "%s/download/%s/password" % (NEXCERTS_API, item.get("id"))
        items.append(item)

    groups = {}
    for item in items:
        base = item.get("group_base")
        if base:
            groups.setdefault(base, []).append(item)

    rendered = set()
    sections = []
    for item in items:
        base = item.get("group_base")
        bucket = groups.get(base) if base else None
        if base and bucket and len(bucket) > 1:
            if base in rendered:
                continue
            rendered.add(base)
            statuses = [entry["status"] for entry in bucket]
            whole = aggregate_status(statuses)
            sections.append({
                "id": "group-" + base,
                "title": "%s - %d Versions" % (base, len(bucket)),
                "subtitle": "%d versions available" % len(bucket),
                "status": whole,
                "status_title": status_title(whole),
                "is_group": True,
                "certificates": bucket,
            })
        else:
            sections.append({
                "id": "single-%s-%s" % (item.get("id"), item.get("name")),
                "title": item.get("name") or "",
                "subtitle": item.get("subtitle") or "",
                "status": item.get("status"),
                "status_title": item.get("status_title"),
                "is_group": False,
                "certificates": [item],
            })
    imported = []
    for value in imported_ids or []:
        try:
            imported.append(int(value))
        except (TypeError, ValueError):
            continue
    return {
        "items": items,
        "sections": sections,
        "fetched_at": catalog.get("fetched_at", 0) if isinstance(catalog, dict) else 0,
        "via": catalog.get("via", "") if isinstance(catalog, dict) else "",
        "note": catalog.get("note", "") if isinstance(catalog, dict) else "",
        "count": len(items),
        "imported_ids": sorted(set(imported)),
    }


def download_certificate(item):
    """Download a NexCerts item's .p12, .mobileprovision and password."""
    cert_id = item.get("id")
    base = "%s/download/%s" % (NEXCERTS_API, cert_id)
    p12 = net.fetch_bytes(base + "/cert.p12", MAX_CERT_FILE, timeout=30, accept="*/*")
    provision = net.fetch_bytes(base + "/cert.mobileprovision", MAX_CERT_FILE, timeout=30, accept="*/*")
    password_bytes = net.fetch_bytes(base + "/password", 8192, timeout=25, accept="text/plain")
    if not p12 or not provision:
        raise CertError("The NexCerts certificate files are empty.")
    password = password_bytes.decode("utf-8", "replace").strip()
    return p12, provision, password


def _jsonable(value, depth=0):
    if depth > 6:
        return str(value)
    if isinstance(value, dict):
        return {str(k): _jsonable(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v, depth + 1) for v in value[:200]]
    if isinstance(value, (bytes, bytearray)):
        return "<%d bytes>" % len(value)
    if isinstance(value, datetime.datetime):
        return _iso(parse_date(value))
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def decode_provision(data):
    """Read the plist inside a .mobileprovision file; {} if it cannot be read."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        return {}
    raw = bytes(data)
    match = XML_PLIST.search(raw)
    payload = match.group(0) if match else raw
    parsed = None
    try:
        parsed = plistlib.loads(payload)
    except Exception:  # noqa: BLE001
        start = raw.find(b"bplist00")
        if start >= 0:
            try:
                parsed = plistlib.loads(raw[start:])
            except Exception:  # noqa: BLE001
                parsed = None
    if not isinstance(parsed, dict):
        return {}
    entitlements = parsed.get("Entitlements") if isinstance(parsed.get("Entitlements"), dict) else {}
    creation_ts = parse_date(parsed.get("CreationDate"))
    expiration_ts = parse_date(parsed.get("ExpirationDate"))
    team_ids = parsed.get("TeamIdentifier")
    devices = parsed.get("ProvisionedDevices")
    platforms = parsed.get("Platform")
    ppq = parsed.get("PPQCheck")
    return {
        "Name": _text(parsed.get("Name")),
        "AppIDName": _text(parsed.get("AppIDName")),
        "TeamName": _text(parsed.get("TeamName")),
        "TeamIdentifier": [str(item) for item in team_ids] if isinstance(team_ids, list) else [],
        "UUID": _text(parsed.get("UUID")),
        "CreationDate": _iso(creation_ts),
        "ExpirationDate": _iso(expiration_ts),
        "creation_ts": creation_ts,
        "expiration_ts": expiration_ts,
        "ProvisionsAllDevices": bool(parsed.get("ProvisionsAllDevices")),
        "ProvisionedDevices": [str(item) for item in devices[:100]] if isinstance(devices, list) else [],
        "provisioned_device_count": len(devices) if isinstance(devices, list) else 0,
        "platforms": [str(item) for item in platforms] if isinstance(platforms, list) else [],
        "Entitlements": _jsonable(entitlements),
        "PPQCheck": bool(ppq) if isinstance(ppq, bool) else False,
        "get_task_allow": bool(entitlements.get("get-task-allow")) if isinstance(entitlements, dict) else False,
        "IsXcodeManaged": bool(parsed.get("IsXcodeManaged")),
        "TimeToLive": parsed.get("TimeToLive") if isinstance(parsed.get("TimeToLive"), int) else 0,
        "Version": parsed.get("Version") if isinstance(parsed.get("Version"), int) else 0,
    }


def decode_p12(data, password):
    """Read a .p12 with cryptography when a-Shell ships it; never required."""
    try:
        from cryptography.hazmat.primitives.serialization import pkcs12
        from cryptography.x509.oid import NameOID
    except Exception:  # noqa: BLE001 - optional library
        return {"available": False}
    try:
        obj = pkcs12.load_pkcs12(data, (password or "").encode("utf-8"))
        certificate = getattr(obj.cert, "certificate", obj.cert)
        if certificate is None:
            return {"available": True, "error": "The .p12 holds no certificate."}
    except ValueError as e:
        raise CertError("The certificate password is wrong.") from e
    except Exception as e:  # noqa: BLE001
        return {"available": True, "error": str(e)}

    def attribute(oid):
        values = certificate.subject.get_attributes_for_oid(oid)
        return values[0].value if values else ""

    not_before = getattr(certificate, "not_valid_before_utc", None)
    not_after = getattr(certificate, "not_valid_after_utc", None)
    if not_before is None:
        not_before = certificate.not_valid_before.replace(tzinfo=datetime.timezone.utc)
    if not_after is None:
        not_after = certificate.not_valid_after.replace(tzinfo=datetime.timezone.utc)
    return {
        "available": True,
        "common_name": attribute(NameOID.COMMON_NAME),
        "organization": attribute(NameOID.ORGANIZATION_NAME),
        "serial_number": format(certificate.serial_number, "x"),
        "not_valid_before": _iso(not_before.timestamp()),
        "not_valid_after": _iso(not_after.timestamp()),
    }


def check_p12(data, password):
    """Return (ok, message, info). Without cryptography the password is not checked."""
    try:
        info = decode_p12(data, password)
    except CertError as e:
        return False, str(e), {}
    return True, "", info


def check_apple_status(p12_bytes, password, timeout=30):
    """POST the .p12 to the certificate checker; returns an apple_status snapshot."""
    boundary = "----NexStore" + uuid.uuid4().hex
    body = bytearray()
    body += ("--%s\r\n" % boundary).encode("ascii")
    body += b'Content-Disposition: form-data; name="p12"; filename="cert.p12"\r\n'
    body += b"Content-Type: application/x-pkcs12\r\n\r\n"
    body += p12_bytes
    body += b"\r\n"
    body += ("--%s\r\n" % boundary).encode("ascii")
    body += b'Content-Disposition: form-data; name="password"\r\n\r\n'
    body += (password or "").encode("utf-8")
    body += b"\r\n"
    body += ("--%s--\r\n" % boundary).encode("ascii")
    data = net.fetch_bytes(
        CERT_CHECKER_URL,
        512 << 10,
        timeout=timeout,
        accept="application/json",
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
        data=bytes(body),
        method="POST",
    )
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise CertError("The certificate checker answer could not be parsed.") from e
    raw = ""
    if isinstance(doc, dict):
        p12 = doc.get("p12")
        if isinstance(p12, dict):
            raw = str(p12.get("Status") or p12.get("status") or "")
        if not raw and isinstance(doc.get("certificates"), list):
            statuses = []
            for entry in doc["certificates"]:
                if isinstance(entry, dict):
                    value = str(entry.get("Status") or entry.get("status") or "").strip()
                    if value:
                        statuses.append(value)
            lows = [value.lower() for value in statuses]
            if any("revoked" in value for value in lows):
                raw = statuses[next(i for i, value in enumerate(lows) if "revoked" in value)]
            elif any("expired" in value for value in lows):
                raw = statuses[next(i for i, value in enumerate(lows) if "expired" in value)]
            elif statuses:
                raw = statuses[0]
        if not raw:
            raw = str(doc.get("status") or doc.get("Status") or "")
    return {
        "status": apple_status_value(raw),
        "raw": raw.strip(),
        "checked_at": int(time.time()),
    }


def expiration_info(expiration_ts, now=None):
    """(days_left, sentence) for a certificate expiry timestamp."""
    now = time.time() if now is None else now
    if not expiration_ts:
        return None, "Unknown"
    remaining = expiration_ts - now
    if remaining <= 0:
        overdue = int((now - expiration_ts) // 86400)
        if overdue <= 0:
            return 0, "Expired today"
        return -overdue, "Expired %d day%s ago" % (overdue, "" if overdue == 1 else "s")
    days = int(remaining // 86400)
    if days == 0:
        return 0, "Expires today"
    return days, "%d day%s left" % (days, "" if days == 1 else "s")


def cert_effective_status(record, now=None):
    """Apple status if it is known; otherwise local revoked/expired/signed."""
    now = time.time() if now is None else now
    apple = record.get("apple_status") if isinstance(record.get("apple_status"), dict) else {}
    apple_status = apple.get("status")
    if apple_status in ("signed", "revoked"):
        return apple_status
    if record.get("revoked"):
        return "revoked"
    expiration = record.get("expiration") or 0
    if expiration and expiration < now:
        return "expired"
    return "signed"

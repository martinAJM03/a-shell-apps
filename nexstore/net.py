"""Small HTTP helpers for the NexStore clone.

Only the Python standard library is used, so it runs in a-Shell's Python
without a pip step. Every request has a size limit and an error message that
can be shown on the page.
"""

import urllib.error
import urllib.parse
import urllib.request


class NetError(Exception):
    """A request failed, with a sentence for the page."""


def request(url, accept="application/json", headers=None, data=None, method=None):
    """Build a Request with this app's User-Agent."""
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        raise NetError("The address must start with http:// or https://.")
    hdrs = {"Accept": accept, "User-Agent": "NexStore/1.0", "Cache-Control": "no-cache"}
    if headers:
        hdrs.update(headers)
    return urllib.request.Request(url, data=data, headers=hdrs, method=method)


def fetch_bytes(url, limit, timeout=20, accept="application/json", headers=None, data=None, method=None):
    """GET (or send) a URL, read at most `limit` bytes; raise NetError on failure.

    Redirects are followed by hand so a 308 on a POST keeps its method and
    body (urllib does not follow 307/308 for POST), as the NexCerts status
    checker needs.
    """
    if not isinstance(limit, int) or limit <= 0:
        limit = 1 << 20
    current = url
    method_now = method
    data_now = data
    headers_now = dict(headers) if headers else None
    for _attempt in range(5):
        req = request(current, accept, headers_now, data_now, method_now)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status = getattr(r, "status", 200)
                if status != 200:
                    raise NetError("It answered HTTP %d." % status)
                stated = r.headers.get("Content-Length")
                if stated and stated.isdigit() and int(stated) > limit:
                    raise NetError("The file is too large.")
                chunks = []
                total = 0
                while True:
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > limit:
                        raise NetError("The file is too large.")
                    chunks.append(chunk)
                return b"".join(chunks)
        except urllib.error.HTTPError as e:
            location = e.headers.get("Location") if e.headers else None
            if e.code in (301, 302, 303, 307, 308) and location:
                current = urllib.parse.urljoin(current, location)
                if e.code in (301, 302, 303) and method_now == "POST":
                    method_now = None
                    data_now = None
                    if headers_now:
                        headers_now = {
                            key: value for key, value in headers_now.items()
                            if key.lower() != "content-type"
                        }
                continue
            raise NetError("It answered HTTP %d." % e.code) from e
        except urllib.error.URLError as e:
            raise NetError("It could not be reached (%s)." % (e.reason,)) from e
        except NetError:
            raise
        except (TimeoutError, OSError, ValueError) as e:
            raise NetError("It could not be reached (%s)." % e) from e
    raise NetError("It answered too many redirects.")


def fetch_text(url, limit, timeout=20, accept="text/plain, */*"):
    data = fetch_bytes(url, limit, timeout=timeout, accept=accept)
    return data.decode("utf-8", "replace")

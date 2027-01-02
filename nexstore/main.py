"""The NexStore command for a-Shell (the NexStore clone).

    nexstore                  open NexStore in a-Shell's web view
    nexstore refresh          pull all sources and print the catalog
    nexstore certs            pull the NexCerts catalog and print it
    nexstore sources          print the sources and their apps
    nexstore library          print signed and imported apps
    nexstore import PATH|URL  import an IPA into the Library
    nexstore add-source URL   add an AltSource repository
    nexstore update           install the latest NexStore package
    nexstore --version

NexStore serves a page on 127.0.0.1 under a random key and opens it with
a-Shell's `internalbrowser`, the same way BariStore does.
"""

import argparse
import os
import queue
import secrets
import subprocess
import sys
import threading

from . import INSTALL_URL, VERSION
from . import bridge as bridge_mod
from . import certs, ipa, net, sources
from .store import Store
from .web import Web

TABS = ("sources", "library", "certificates", "settings")


def say(text=""):
    """A line for the terminal; never fails (a closed window)."""
    try:
        print(text, flush=True)
    except (OSError, ValueError):
        pass


def data_dir():
    override = os.environ.get("NEXSTORE_HOME")
    if override:
        return override
    return os.path.join(os.path.expanduser("~"), "Documents", ".nexstore")


def show_page(url):
    """Open the page in a-Shell's own web view; whether it could."""
    if os.environ.get("TERM_PROGRAM") != "a-Shell":
        return False
    try:
        return subprocess.run(["internalbrowser", url], timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _size_text(size):
    if not size:
        return ""
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return ("%d %s" if unit == "B" else "%.1f %s") % (value, unit)
        value /= 1024.0
    return ""


def _load_store():
    return Store(data_dir())


def sources_only():
    store = _load_store()
    state = store.snapshot()
    if not state["sources"]:
        say("No sources yet. Add one with: nexstore add-source URL")
        return 0
    for source in state["sources"]:
        say("Source: %s" % source["name"])
        say("  Address: %s" % source["url"])
        if source.get("error"):
            say("  Error: %s" % source["error"])
        apps = source.get("apps") or []
        say("  Apps: %d" % len(apps))
        for app in apps:
            latest = (app.get("versions") or [{}])[0]
            size = _size_text(latest.get("size") or app.get("size") or 0)
            say("    %s %s [%s]%s" % (
                app.get("name"), latest.get("version") or "?", app.get("bundle_id"),
                (" (" + size + ")") if size else "",
            ))
    return 0


def refresh_only():
    store = _load_store()
    try:
        result = store.refresh_now()
    except (net.NetError, sources.RepoError) as e:
        say("Could not refresh the sources. %s" % e)
        return 1
    say(result.get("title", "Sources refreshed"))
    say(result.get("message", ""))
    state = store.snapshot()
    for source in state["sources"]:
        say("")
        say("%s - %d apps%s" % (
            source["name"], source["app_count"],
            (" - " + source["error"]) if source.get("error") else "",
        ))
        for app in source.get("apps") or []:
            latest = (app.get("versions") or [{}])[0]
            say("  %s %s [%s]" % (app.get("name"), latest.get("version") or "?", app.get("bundle_id")))
    return 0


def certs_only():
    store = _load_store()
    try:
        result = store.cert_catalog_now()
    except (net.NetError, certs.CertError) as e:
        say("Could not pull the NexCerts catalog. %s" % e)
        return 1
    say(result.get("title", "NexCerts refreshed"))
    say(result.get("message", ""))
    view = certs.build_catalog_view(store.state.get("cert_catalog") or {})
    say("Via: %s" % (view.get("via") or "?"))
    for item in view["items"]:
        say("  [%s] #%s %s%s" % (
            item["status_title"], item["id"], item["name"],
            (" (valid to %s)" % item["valid_to"]) if item.get("valid_to") else "",
        ))
    return 0


def library_only():
    store = _load_store()
    state = store.snapshot()
    say("Signed apps: %d" % len(state["signed"]))
    for app in state["signed"]:
        cert = app.get("certificate_name") or "no certificate"
        installed = "installed" if app.get("installed") else "not installed"
        say("  %s %s [%s] - %s, %s, %s" % (
            app.get("name"), app.get("version"), app.get("identifier"),
            cert, installed, app.get("signer") or "?",
        ))
        if app.get("export_path"):
            say("    Export: %s" % app["export_path"])
    say("Imported apps: %d" % len(state["imported"]))
    for app in state["imported"]:
        say("  %s %s [%s]" % (app.get("name"), app.get("version"), app.get("identifier")))
    say("Certificates: %d" % len(state["certificates"]))
    for cert in state["certificates"]:
        say("  %s - %s, %s%s" % (
            cert.get("display_name"), cert.get("status_title"), cert.get("expiration_text"),
            " (default)" if cert.get("is_default") else "",
        ))
    return 0


def import_only(target):
    store = _load_store()
    try:
        result = store.import_now(target)
    except (net.NetError, ipa.IPAError, certs.CertError) as e:
        say("Could not import the IPA. %s" % e)
        return 1
    say(result.get("message", "Imported."))
    return 0


def add_source_only(url):
    store = _load_store()
    try:
        result = store.add_source_now(url)
    except (net.NetError, sources.RepoError) as e:
        say("Could not add the source. %s" % e)
        return 1
    say(result.get("message", "Source added."))
    return 0


def update_only():
    say("Downloading the latest NexStore package...")
    try:
        script = net.fetch_bytes(INSTALL_URL, 1 << 20, timeout=30, accept="*/*")
    except net.NetError as e:
        say("The installer could not be downloaded. %s" % e)
        return 1
    try:
        proc = subprocess.run(["sh"], input=script, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        say("The installer could not run. %s" % e)
        return 1
    if proc.returncode == 0:
        say("Type nexstore again to use the new version.")
    return proc.returncode


def _print_all_logs(store, bridge=None):
    store.print_logs()
    if bridge is not None:
        lines = bridge_mod.recent()
        if lines:
            say("")
            say("Bridge (full screen):")
            for line in lines[-100:]:
                say(line)


def serve(port, no_browser, tab):
    store = _load_store()
    quit_flag = threading.Event()
    bridge = bridge_mod.Bridge.make()
    web = Web(store, secrets.token_hex(16), port=port, bridge=bridge, on_quit=quit_flag.set)
    try:
        web.start()
    except OSError as e:
        say("Cannot serve the page on port %d: %s" % (port, e))
        return 1
    url = web.url()
    tab = (tab or "").strip().lower()
    if tab in TABS:
        url += "?tab=" + tab
    say("NexStore for a-Shell %s" % VERSION)
    say()
    say("Data: %s" % store.data_dir)
    say("Sources: %s" % ", ".join(s.get("name", s.get("url", "")) for s in store.state["sources"]))
    shown = False
    own_view = False
    if not no_browser:
        own_view = bridge.present(url, bridge_mod.context(), "system")
        if own_view:
            shown = True
            store.log("bridge: page opened full screen")
        else:
            shown = show_page(url)
    if own_view:
        say("NexStore runs full screen.")
        say("Type quit to close it, log for its log.")
    elif shown:
        say("NexStore runs in this window.")
        say("Type quit to close it, log for its log.")
    else:
        say("Open this address in a browser:")
        say(url)

    # The page is up before the pull starts, so the first poll sees the task.
    ok, message = store.start_action("refresh", {})
    if not ok:
        say(message)

    lines = queue.Queue()

    def read_lines():
        while True:
            try:
                line = sys.stdin.readline()
            except (OSError, ValueError):
                return
            if line == "":
                return
            lines.put(line.strip())

    threading.Thread(target=read_lines, daemon=True, name="stdin").start()
    try:
        while not quit_flag.is_set():
            try:
                line = lines.get(timeout=0.25)
            except queue.Empty:
                continue
            if line == "quit":
                break
            if line == "log":
                _print_all_logs(store, bridge)
            elif line:
                say("Type quit to close it, log for its log.")
    except KeyboardInterrupt:
        pass
    finally:
        web.stop()
        bridge.stop(to_terminal=True)
    store.log("quit")
    say("NexStore closed. Type nexstore to open it again.")
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv or "-V" in argv:
        say("nexstore %s" % VERSION)
        return 0
    parser = argparse.ArgumentParser(
        prog="nexstore",
        description="NexStore for a-Shell: AltSource repos, NexCerts certificates, signing library.",
    )
    parser.add_argument(
        "command", nargs="?",
        choices=["refresh", "certs", "sources", "library", "import", "add-source", "update", "log"],
        help="run without the page",
    )
    parser.add_argument("value", nargs="?", default="", help="path or URL for import; URL for add-source")
    parser.add_argument("--port", type=int, default=0, help="local port (default: pick a free port)")
    parser.add_argument("--no-browser", action="store_true", help="do not open a-Shell's web view")
    parser.add_argument("--tab", default="", help="tab to show first (sources, library, certificates, settings)")
    args = parser.parse_args(argv)
    if args.command == "refresh":
        return refresh_only()
    if args.command == "certs":
        return certs_only()
    if args.command == "sources":
        return sources_only()
    if args.command == "library":
        return library_only()
    if args.command == "import":
        if not args.value:
            say("Give a path or URL: nexstore import PATH|URL")
            return 1
        return import_only(args.value)
    if args.command == "add-source":
        if not args.value:
            say("Give a source URL: nexstore add-source URL")
            return 1
        return add_source_only(args.value)
    if args.command == "update":
        return update_only()
    if args.command == "log":
        _print_all_logs(_load_store(), None)
        return 0
    if args.port < 0 or args.port > 65535:
        say("The port must be from 0 to 65535.")
        return 1
    return serve(args.port, args.no_browser, args.tab)


if __name__ == "__main__":
    sys.exit(main())

"""The `ashell-test` command.

    ashell-test             open the test app in a-Shell's web view
    ashell-test refresh     pull the source and print the catalog, no page
    ashell-test --version

The app serves a page on 127.0.0.1 under a random key and opens it with
a-Shell's `internalbrowser`. The page polls the local server, which pulls the
source JSON from GitHub and downloads a test build.
"""

import argparse
import os
import queue
import secrets
import subprocess
import sys
import threading

from . import DEFAULT_SOURCE_URL, VERSION
from . import source
from .store import Store
from .web import Web


def say(text=""):
    """A line for the terminal; never fails (a closed window)."""
    try:
        print(text, flush=True)
    except (OSError, ValueError):
        pass


def data_dir():
    override = os.environ.get("ASHELL_TEST_HOME")
    if override:
        return override
    return os.path.join(os.path.expanduser("~"), "Documents", ".ashell-test")


def show_page(url):
    """Open the page in a-Shell's own web view; whether it could."""
    if os.environ.get("TERM_PROGRAM") != "a-Shell":
        return False
    try:
        return subprocess.run(["internalbrowser", url], timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def refresh_only(source_url):
    store = Store(source_url, data_dir())
    try:
        result = store.refresh_now()
    except source.SourceError as e:
        say("Could not refresh the source. %s" % e)
        return 1
    state = store.snapshot()
    info = state["source"]
    say("Source: %s" % info["name"].strip())
    say("Address: %s" % info["url"])
    say("Pulled from: %s" % info["via"])
    if result.get("message"):
        say(result["message"])
    apps = state["apps"]
    if not apps:
        say("No apps in this source.")
    for app in apps:
        v = app["versions"][0]
        size = " (%d bytes)" % v["size"] if v["size"] else ""
        say("  %s %s [%s]%s" % (app["name"], v["version"] or "?", app["bundle_id"], size))
    return 0


def serve(source_url, port, no_browser):
    store = Store(source_url, data_dir())
    web = Web(store, secrets.token_hex(16), port=port)
    try:
        web.start()
    except OSError as e:
        say("Cannot serve the page on port %d: %s" % (port, e))
        return 1
    url = web.url()
    say("a-Shell Test App %s" % VERSION)
    say()
    say("Source: %s" % source_url)
    shown = False if no_browser else show_page(url)
    if shown:
        say("Test App runs in this window.")
        say("Type quit to close it, log for its log.")
    else:
        say("Open this address in a browser:")
        say(url)

    # The page is up before the pull starts, so the first poll sees the task.
    ok, message = store.start_refresh()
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
        while True:
            try:
                line = lines.get(timeout=0.25)
            except queue.Empty:
                continue
            if line == "quit":
                break
            if line == "log":
                store.print_logs()
            elif line:
                say("Type quit to close it, log for its log.")
    except KeyboardInterrupt:
        pass
    finally:
        web.stop()
    store.log("quit")
    say("Test App closed. Type ashell-test to open it again.")
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv or "-V" in argv:
        say("ashell-test %s" % VERSION)
        return 0
    parser = argparse.ArgumentParser(
        prog="ashell-test",
        description="A small a-Shell app that serves a local page and pulls a source from GitHub.",
    )
    parser.add_argument("command", nargs="?", choices=["refresh"], help="refresh prints the catalog and exits")
    parser.add_argument("--source", default=os.environ.get("ASHELL_TEST_SOURCE") or DEFAULT_SOURCE_URL,
                        help="source JSON address (default: this repository on GitHub)")
    parser.add_argument("--port", type=int, default=0, help="local port (default: pick a free port)")
    parser.add_argument("--no-browser", action="store_true", help="do not open a-Shell's web view")
    args = parser.parse_args(argv)
    if args.port < 0 or args.port > 65535:
        say("The port must be from 0 to 65535.")
        return 1
    if args.command == "refresh":
        return refresh_only(args.source)
    return serve(args.source, args.port, args.no_browser)

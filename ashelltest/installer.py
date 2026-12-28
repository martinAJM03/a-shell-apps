"""Run an app's install command: the same curl line the library shows.

The line is `curl -fsSL '<install script>' | sh`. Python inside a-Shell runs
a-Shell's own commands through subprocess (the way BariStore runs
internalbrowser, openurl and pbcopy), so `sh` is a-Shell's dash, and the
curl, sh and tar the script uses are a-Shell's commands.

If the curl line fails, Python fetches the install script and feeds it to sh
again, so a missing or unhappy curl does not stop the install.
"""

import re
import subprocess

from . import source

TIMEOUT = 240
MAX_OUTPUT = 4000
MAX_SCRIPT = 1 << 20
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
UNSAFE_URL = re.compile(r"""['"`$\\\s]""")


def install_command(url):
    """The command line for an install script URL, or "" if it is not safe."""
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        return ""
    if UNSAFE_URL.search(url):
        return ""
    return "curl -fsSL '%s' | sh" % url


def clean_output(data):
    """Plain text from a command's output: no ANSI colour codes, last lines."""
    if isinstance(data, bytes):
        text = data.decode("utf-8", "replace")
    else:
        text = str(data or "")
    text = ANSI.sub("", text).replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(text) > MAX_OUTPUT:
        text = "\u2026" + text[-MAX_OUTPUT:]
    return text


def run_sh(script, timeout=TIMEOUT):
    """Feed a shell script to sh (dash) on stdin. Returns (code, output)."""
    proc = subprocess.run(["sh"], input=script, capture_output=True, timeout=timeout)
    out = (proc.stdout or b"") + (proc.stderr or b"")
    return proc.returncode, clean_output(out)


def install_app(url, step=None, timeout=TIMEOUT):
    """Run `curl -fsSL '<url>' | sh`. Returns (ok, output, note).

    `step`, when given, is called with a short sentence as work goes on.
    `note` is "" on success, or a sentence that says what went wrong.
    """
    line = install_command(url)
    if not line:
        return False, "", "The app has no usable install address."
    tried = []
    output = ""
    try:
        if step:
            step("Running the curl command")
        code, output = run_sh((line + "\n").encode("utf-8"), timeout)
        if code == 0:
            return True, output, ""
        tried.append("The curl command stopped with code %d." % code)
    except subprocess.TimeoutExpired:
        return False, "", "The install command took too long and was stopped."
    except (OSError, subprocess.SubprocessError) as e:
        tried.append("The curl command could not run (%s)." % e)

    # Second try: fetch the install script with Python, then feed it to sh.
    try:
        if step:
            step("Trying the install script again")
        script = source.fetch_bytes(url, MAX_SCRIPT, timeout=30, accept="*/*")
    except source.SourceError as e:
        tried.append("The install script could not be fetched (%s)." % e)
        return False, output, " ".join(tried)
    try:
        code, output = run_sh(script, timeout)
    except subprocess.TimeoutExpired:
        tried.append("The install command took too long and was stopped.")
        return False, output, " ".join(tried)
    except (OSError, subprocess.SubprocessError) as e:
        tried.append("sh could not run the install script (%s)." % e)
        return False, output, " ".join(tried)
    if code == 0:
        return True, output, ""
    tried.append("The install script stopped with code %d." % code)
    return False, output, " ".join(tried)

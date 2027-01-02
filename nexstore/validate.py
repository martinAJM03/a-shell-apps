"""Checks a downloaded NexStore package before install.sh puts it in place.

Every Python file must compile, and every file the page, sources and NexCerts
need must be there. Prints nothing and exits 0 when the package is complete.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REQUIRED = (
    "__init__.py",
    "command.py",
    "main.py",
    "web.py",
    "store.py",
    "net.py",
    "options.py",
    "sources.py",
    "certs.py",
    "ipa.py",
    "esign_key.py",
    "ashell.py",
    "bridge.py",
    "crypto.py",
    "der.py",
    os.path.join("sign", "__init__.py"),
    os.path.join("sign", "codesign.py"),
    os.path.join("sign", "bundle.py"),
    os.path.join("sign", "p12.py"),
    os.path.join("sign", "zipwriter.py"),
    "validate.py",
    "install.sh",
    "default_source.json",
    "nexcerts_fallback.json",
    os.path.join("page", "index.html"),
    os.path.join("page", "style.css"),
    os.path.join("page", "app.js"),
)


def check(root=HERE):
    for rel in REQUIRED:
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            raise RuntimeError("missing %s" % rel)
    count = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(base, name)
            with open(path, "rb") as f:
                source = f.read()
            compile(source, path, "exec")
            count += 1
    if count == 0:
        raise RuntimeError("no Python files")


if __name__ == "__main__":
    try:
        check()
    except (OSError, RuntimeError, SyntaxError, ValueError) as e:
        print("Invalid package: %s" % e)
        sys.exit(1)

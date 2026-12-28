"""Checks a downloaded package before install.sh puts it in place.

Every Python file must compile, and every file the page and source pull need
must be there. Prints nothing and exits 0 when the package is complete.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REQUIRED = (
    "__init__.py",
    "command.py",
    "main.py",
    "installer.py",
    "source.py",
    "store.py",
    "web.py",
    "source.json",
    os.path.join("page", "index.html"),
    os.path.join("page", "style.css"),
    os.path.join("page", "app.js"),
    os.path.join("page", "hello.html"),
    os.path.join("page", "draw.html"),
    os.path.join("page", "draw.css"),
    os.path.join("page", "draw.js"),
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

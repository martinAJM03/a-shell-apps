#!/usr/bin/env python3
"""The App Library command.

install.sh copies this file to ~/Documents/bin/ashell-test, app-library, and
for an app pen-test or hello-ashell. a-Shell looks for commands in
~/Documents/bin and runs a file with `#!` through the interpreter it names.
The name it is run as picks the app page to open first.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), ".ashell-test", "app")
if not os.path.isdir(os.path.join(APP, "ashelltest")):
    # Run from the source tree, without install.sh.
    APP = os.path.dirname(HERE)

sys.path.insert(0, APP)

from ashelltest.main import main  # noqa: E402

COMMAND_PAGES = {
    "pen-test": "draw",
    "hello-ashell": "hello",
}

args = list(sys.argv[1:])
page = COMMAND_PAGES.get(os.path.basename(sys.argv[0] or ""))
if page and "--page" not in args:
    args = ["--page", page] + args

sys.exit(main(args))

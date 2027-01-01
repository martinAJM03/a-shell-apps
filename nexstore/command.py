#!/usr/bin/env python3
"""The NexStore command for a-Shell.

install.sh copies this file to ~/Documents/bin/nexstore. a-Shell looks for
commands in ~/Documents/bin and runs a file with `#!` through the interpreter
it names.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), ".nexstore", "app")
if not os.path.isdir(os.path.join(APP, "nexstore")):
    # Run from the source tree, without install.sh.
    APP = os.path.dirname(HERE)

sys.path.insert(0, APP)

from nexstore.main import main  # noqa: E402

sys.exit(main(sys.argv[1:]))

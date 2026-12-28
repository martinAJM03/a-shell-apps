#!/usr/bin/env python3
"""The `ashell-test` command.

install.sh copies this file to ~/Documents/bin/ashell-test (a-Shell looks for
commands in ~/Documents/bin and runs a file with `#!` through the interpreter
it names). It runs the package installed in ~/Documents/.ashell-test/app.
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

sys.exit(main(sys.argv[1:]))

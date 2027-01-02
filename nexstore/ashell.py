"""What NexStore asks of a-Shell itself.

Only the small check the bridge needs: a-Shell names itself in TERM_PROGRAM
(Util/CommandEnvironment.swift), a-Shell mini too.
"""

import os


def is_ashell():
    """Whether NexStore runs inside a-Shell or a-Shell mini."""
    return os.environ.get("TERM_PROGRAM") == "a-Shell"

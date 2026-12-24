"""The one way to put a finished file in place of the old one."""
from __future__ import annotations

import os
import time

ATTEMPTS = 20
WAIT_SECONDS = 0.05


def atomic_replace(source, target, *, check=None) -> None:
    """``os.replace`` that waits out Windows refusals.

    Windows refuses the rename while another program (a virus scanner, an indexer, a reader) holds either file open, usually
    for an instant.  A refusal that lasts about a second is a real one and is raised; elsewhere nothing is retried.
    ``check`` runs before every attempt, for a caller whose path must still be safe after a wait.
    """
    for attempt in range(ATTEMPTS):
        if check is not None:
            check()
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if os.name != "nt" or attempt == ATTEMPTS - 1:
                raise
            time.sleep(WAIT_SECONDS)

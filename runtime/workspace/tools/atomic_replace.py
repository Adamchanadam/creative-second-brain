"""The one way to put a finished file in place of the old one."""
from __future__ import annotations

import os
import time
from pathlib import Path
from uuid import uuid4

ATTEMPTS = 20
WAIT_SECONDS = 0.05


def atomic_text(target, text: str) -> None:
    """Write a complete UTF-8 file beside its destination and replace it."""
    target = Path(target)
    pending = target.with_name('.' + target.name + '.' + uuid4().hex + '.reader-pending')
    try:
        with pending.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        atomic_replace(pending, target)
    finally:
        try:
            pending.unlink(missing_ok=True)
        except PermissionError:
            pass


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

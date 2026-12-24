"""Read-only checks for active workspace writers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import time


OPEN_STATUSES = {"accepted", "queued", "running", "awaiting_imagegen", "blocked", "committing"}


def _compiler_locked(path):
    try:
        handle = path.open("r+b")
    except FileNotFoundError:
        return False
    except OSError:
        return True
    with handle:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            return True
    return False


def active_writers(root, vault, fresh_minutes):
    """Return current locks and open jobs without creating or changing files."""
    root, vault = Path(root), Path(vault)
    if not vault.is_absolute():
        vault = root / vault
    jobs = root / "outputs" / "compiler_worker_v2" / "_jobs"
    blockers = []
    if _compiler_locked(jobs / ".compiler.lock"):
        blockers.append("compiler worker lock is held or unreadable")
    if (vault / "_registry" / ".write.lock").exists():
        blockers.append("vault write lock exists: " + str(vault / "_registry" / ".write.lock") + " (left behind if no ingest is running; its text names the process)")
    open_jobs = []
    for path in sorted(jobs.glob("*.json")):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(row, dict) or row.get("schema_version") != "compiler_worker_v2_job_v1" or row.get("status") not in OPEN_STATUSES:
                continue
            age = max(0.0, (time.time() - path.stat().st_mtime) / 60)
            progress = fresh_minutes > 0 and age < fresh_minutes
            entry = {"job_id": row.get("job_id"), "source_id": row.get("source_id"), "status": row["status"], "age_minutes": round(age, 1), "in_progress": progress}
            open_jobs.append(entry)
            if progress:
                blockers.append("recent open compiler job: " + str(row.get("job_id")))
        except (OSError, UnicodeError, ValueError, TypeError):
            continue
    return {"blockers": blockers, "open_jobs": open_jobs,
            "stale_open_jobs": sum(not item["in_progress"] for item in open_jobs)}

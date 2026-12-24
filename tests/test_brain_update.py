"""Exercise the offline upgrade guard against the last pre-updater release."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
LEGACY = ROOT.parents[1] / "releases" / "1.9.15" / "creative-second-brain"


def assert_update_helpers(work: Path, package: Path) -> None:
    tools = package / "runtime" / "workspace" / "tools"
    sys.path.insert(0, str(tools))
    import reader_handoff
    import writer_activity

    root = work / "helper-workspace"
    jobs = root / "outputs" / "compiler_worker_v2" / "_jobs"
    jobs.mkdir(parents=True)
    vault = root / "Vault"
    (vault / "_registry").mkdir(parents=True)
    job = jobs / "job.json"
    job.write_text(json.dumps({"schema_version": "compiler_worker_v2_job_v1", "job_id": "job", "source_id": "source", "status": "committing"}), encoding="utf-8")
    assert writer_activity.active_writers(root, vault, 60)["open_jobs"][0]["in_progress"]
    assert not writer_activity.active_writers(root, vault, 0)["blockers"]
    old = job.stat().st_mtime - 7200
    os.utime(job, (old, old))
    assert writer_activity.active_writers(root, vault, 60)["stale_open_jobs"] == 1
    lock = vault / "_registry" / ".write.lock"
    lock.write_bytes(b"lock")
    assert writer_activity.active_writers(root, vault, 0)["blockers"]
    compiler = jobs / ".compiler.lock"
    with compiler.open("w+b") as handle:
        handle.write(b"0"); handle.flush(); handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            assert writer_activity._compiler_locked(compiler)
        finally:
            handle.seek(0)
            if os.name == "nt": msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else: fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    origin = "http://127.0.0.1:54321"
    requests = []
    def request(url, **kwargs):
        requests.append((url, kwargs))
        return 200, b'{"status":"retiring"}'
    assert reader_handoff.request_retirement(origin, {}, "knowledge-nebula-server-v11", page_token=lambda *_: "token", request=request)
    assert json.loads(requests[0][1]["data"])["generation"] == "knowledge-nebula-server-v11"
    with patch.object(reader_handoff, "find_running", return_value=(None, None)):
        lease = reader_handoff.hold_reader_stopped(root, vault, wait_seconds=1)
        assert lease.handle is not None
        lease.release()
    state = {"generation": "knowledge-nebula-server-v10", "retiring": False}
    with patch.object(reader_handoff, "find_running", side_effect=[(origin, state), (origin, state), (None, None), (None, None)]), \
         patch.object(reader_handoff, "request_retirement", return_value=True) as handoff, \
         patch.object(reader_handoff.time, "sleep"):
        lease = reader_handoff.hold_reader_stopped(root, vault, wait_seconds=1)
        assert handoff.call_args.args[2] == "knowledge-nebula-server-v11"
        lease.release()


def digest_tree(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file() and ".brain-management" not in path.relative_to(root).parts and ".reader-runtime" not in path.relative_to(root).parts and "__pycache__" not in path.parts
    }


def run(command: list[str], *, cwd: Path, expected: int = 0) -> dict:
    env = dict(os.environ)
    env["BRAIN_UPDATE_TEMP_ROOT"] = str(cwd)
    result = subprocess.run([PYTHON, "-B", *command], cwd=cwd, text=True, encoding="utf-8", errors="replace", capture_output=True, env=env)
    if result.returncode != expected:
        raise AssertionError(result.stdout + result.stderr)
    return json.loads(result.stdout)


def setup(work: Path, legacy: Path, name: str) -> Path:
    workspace = work / name
    run([str(legacy / "scripts" / "setup_workspace.py"), "--profile", "public-portable", "--workspace", str(workspace), "--vault", "My Notes", "--display-name", name], cwd=work)
    for relative, content in {
        "inputs/sentinel.txt": "input", "outputs/sentinel.txt": "output", "receipts/sentinel.txt": "receipt", "registry/sentinel.txt": "registry",
        "My Notes/private-note.md": "# private", "My Notes/.obsidian/appearance.json": "{\"private\":true}",
    }.items():
        path = workspace / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return workspace


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-root", required=True, type=Path)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--legacy-package", type=Path, default=LEGACY)
    args = parser.parse_args()
    work = args.work_root.absolute()
    package, legacy = args.package.absolute(), args.legacy_package.absolute()
    if work.exists() and any(work.iterdir()):
        raise SystemExit("work root must be new or empty; existing evidence is preserved")
    if not legacy.is_dir():
        raise SystemExit("verified 1.9.15 legacy package is required")
    work.mkdir(parents=True, exist_ok=True)
    assert_update_helpers(work, package)
    updater = package / "runtime" / "workspace" / "tools" / "brain_update.py"
    candidate_version = json.loads((package / "profiles" / "profiles.json").read_text(encoding="utf-8"))["version"]

    workspace = setup(work, legacy, "upgrade")
    before = digest_tree(workspace)
    before_paths = {p.relative_to(workspace).as_posix() for p in workspace.rglob("*")}
    checked = run([str(updater), "--workspace", str(workspace), "--package", str(package), "--check"], cwd=work)
    assert checked["status"] == "checked" and checked["candidate_version"] == candidate_version and digest_tree(workspace) == before
    assert {p.relative_to(workspace).as_posix() for p in workspace.rglob("*")} == before_paths
    updated = run([str(updater), "--workspace", str(workspace), "--package", str(package), "--apply"], cwd=work)
    assert updated["status"] == "updated" and updated["manager_status"] == "ready" and updated["doctor"] == "ready"
    private = {path: value for path, value in digest_tree(workspace).items() if path.startswith(("inputs/", "outputs/", "receipts/", "registry/", "My Notes/"))}
    assert private == {path: value for path, value in before.items() if path.startswith(("inputs/", "outputs/", "receipts/", "registry/", "My Notes/"))}
    no_op = run([str(workspace / "tools" / "brain_update.py"), "--workspace", str(workspace), "--package", str(package), "--apply"], cwd=work)
    assert no_op["status"] == "up_to_date" and no_op["writes"] == 0

    downgrade_before = digest_tree(workspace)
    downgrade = run([str(workspace / "tools" / "brain_update.py"), "--workspace", str(workspace), "--package", str(legacy), "--check"], cwd=work, expected=2)
    assert downgrade["status"] == "blocked" and digest_tree(workspace) == downgrade_before

    conflict = setup(work, legacy, "conflict")
    (conflict / "tools" / "brain.py").write_text("changed", encoding="utf-8")
    conflict_before = digest_tree(conflict)
    conflict_paths = {p.relative_to(conflict).as_posix() for p in conflict.rglob("*")}
    blocked = run([str(updater), "--workspace", str(conflict), "--package", str(package), "--check"], cwd=work, expected=2)
    assert blocked["status"] == "blocked" and digest_tree(conflict) == conflict_before
    assert {p.relative_to(conflict).as_posix() for p in conflict.rglob("*")} == conflict_paths

    fake = work / "fake-package"; (fake / "profiles").mkdir(parents=True); (fake / "scripts").mkdir()
    (fake / "profiles" / "profiles.json").write_text('{"version":"1.9.18"}', encoding="utf-8")
    marker = work / "candidate-code-executed.txt"
    (fake / "scripts" / "verify_package.py").write_text("from pathlib import Path\nPath(r'" + str(marker).replace("\\", "\\\\") + "').write_text('executed')\n", encoding="utf-8")
    fake_before = digest_tree(conflict)
    rejected = run([str(updater), "--workspace", str(conflict), "--package", str(fake), "--check"], cwd=work, expected=2)
    assert rejected["status"] == "blocked" and not marker.exists() and digest_tree(conflict) == fake_before

    interrupted = setup(work, legacy, "interrupted")
    interrupted_before = digest_tree(interrupted)
    stopped = run([str(updater), "--workspace", str(interrupted), "--package", str(package), "--apply", "--test-interrupt", "after_target"], cwd=work, expected=2)
    assert stopped["status"] == "interrupted" and isinstance(stopped["transaction_id"], str) and isinstance(stopped["recovery_argv"], list)
    order = [row["action"] for row in json.loads((interrupted / ".brain-management" / "transactions" / stopped["transaction_id"] / "intent.json").read_text(encoding="utf-8"))["actions"]]
    assert "add" in order and "add" not in order[order.count("add"):], "new files must be installed before any file is replaced"
    restored = run(stopped["recovery_argv"][2:], cwd=work)
    assert restored["status"] == "rolled_back" and digest_tree(interrupted) == interrupted_before

    print(json.dumps({"status": "passed", "coverage": ["1.9.15 offline bootstrap", "private sentinel preservation", "same-version no-op", "downgrade zero-write", "modified runtime conflict zero-write", "untrusted candidate code never executes", "interrupted apply rollback restores original bytes"], "not_proven": ["live GitHub release download", "POSIX filesystem lock" ]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

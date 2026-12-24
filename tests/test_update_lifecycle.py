"""Exercise update lifecycle and recovery against a genuinely newer package."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run(command, cwd, expected=0):
    env = dict(os.environ)
    env["BRAIN_UPDATE_TEMP_ROOT"] = str(cwd)
    p = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", creationflags=FLAGS)
    if p.returncode != expected:
        raise AssertionError(p.stdout + p.stderr)
    return json.loads(p.stdout)


def build_next(work):
    source = work / "s"
    shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "AGENTS.md", "CLAUDE.md", "SESSION_HANDOFF.md", "SESSION_LOG.md"))
    profiles = source / "profiles" / "profiles.json"
    data = json.loads(profiles.read_text(encoding="utf-8"))
    parts = data["version"].split(".")
    parts[-1] = str(int(parts[-1]) + 1)
    data["version"] = ".".join(parts)
    profiles.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    css = source / "runtime" / "workspace" / "tools" / "reader_theme.css"
    with css.open("a", encoding="utf-8") as stream:
        stream.write("\n/* update lifecycle candidate */\n")
    run([sys.executable, "-B", str(source / "scripts" / "build_delivery.py"), "--output", str(work / "c"),
         "--staging-root", str(work / "b")], work)
    return work / "c" / "creative-second-brain"


def setup(work, package, name):
    workspace = work / name
    run([sys.executable, "-B", str(package / "scripts" / "setup_workspace.py"), "--profile", "public-portable",
         "--workspace", str(workspace), "--vault", "Vault", "--display-name", name], work)
    return workspace


def configure(workspace, checks):
    path = workspace / "brain.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["update_checks"] = checks
    path.write_bytes((json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"))


def snapshot(workspace):
    return {p.relative_to(workspace).as_posix(): p.read_bytes() for p in workspace.rglob("*")
            if p.is_file() and not {".brain-management", ".reader-runtime", "__pycache__"}.intersection(p.parts)}


def update(work, package, workspace, *args, expected=0):
    """As a user does it: the updater installed in the workspace, which replaces itself."""
    return run([sys.executable, "-B", str(workspace / "tools" / "brain_update.py"),
                "--workspace", str(workspace), "--package", str(package), *args], work, expected)


def load_updater(package):
    path = package / "runtime" / "workspace" / "tools" / "brain_update.py"
    spec = importlib.util.spec_from_file_location("lifecycle_updater", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def in_process(module, workspace, package, **kwargs):
    args = argparse.Namespace(workspace=workspace, package=package, archive=None, rollback=None, check=False,
                              apply=True, resolution=None, fresh_job_minutes=60, test_interrupt="")
    for key, value in kwargs.items():
        setattr(args, key, value)
    return module.execute(args)


def scenario1(work, package, next_package):
    workspace = setup(work, package, "w1")
    updater = load_updater(next_package)
    try:
        first = run([sys.executable, "-B", str(workspace / "tools" / "brain.py"), "nebula"], work)
        assert first["service"] == "started", first
        assert updater.reader_handoff.find_running(workspace)[1] is not None
        result = update(work, next_package, workspace, "--apply")
        assert result["status"] == "updated", result
        assert updater.reader_handoff.find_running(workspace)[1] is None
        second = run([sys.executable, "-B", str(workspace / "tools" / "brain.py"), "nebula"], work)
        assert second["service"] == "started", second
    finally:
        lease = updater.reader_handoff.hold_reader_stopped(workspace, "Vault", wait_seconds=90)
        lease.release()


def scenario2(work, package, next_package):
    workspace = setup(work, package, "w2")
    before = snapshot(workspace)
    tools = next_package / "runtime" / "workspace" / "tools"
    code = ("import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);"
            "from reader_service_lease import ReaderLease;lease=ReaderLease(Path(sys.argv[2]),'service');"
            "assert lease.acquire();print('held',flush=True);sys.stdin.readline();lease.release()")
    child = subprocess.Popen([sys.executable, "-B", "-c", code, str(tools), str(workspace)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, creationflags=FLAGS)
    try:
        assert child.stdout.readline().strip() == "held"
        updater = load_updater(next_package)
        with patch.object(updater, "READER_WAIT_SECONDS", .5):
            result = in_process(updater, workspace, next_package)
        assert result["status"] == "blocked", result
        assert snapshot(workspace) == before
        assert not (workspace / ".brain-management" / "transactions").exists()
    finally:
        child.communicate("\n", timeout=10)


def scenario3(work, package, next_package):
    workspace = setup(work, package, "w3")
    jobs = workspace / "outputs" / "compiler_worker_v2" / "_jobs"
    jobs.mkdir(parents=True, exist_ok=True)
    job = jobs / "job.json"
    job.write_text(json.dumps({"schema_version": "compiler_worker_v2_job_v1", "job_id": "job", "source_id": "source", "status": "running"}), encoding="utf-8")
    old = time.time() - 300
    os.utime(job, (old, old))
    updater = load_updater(next_package)
    assert run([sys.executable, "-B", str(workspace / "tools" / "brain.py"), "nebula"], work)["service"] == "started"
    try:
        with patch.object(updater.reader_handoff, "hold_reader_stopped", wraps=updater.reader_handoff.hold_reader_stopped) as hold:
            result = in_process(updater, workspace, next_package)
            assert result["status"] == "blocked" and not hold.called, result
        assert updater.reader_handoff.find_running(workspace)[1] is not None
    finally:
        lease = updater.reader_handoff.hold_reader_stopped(workspace, "Vault", wait_seconds=90)
        lease.release()
    vault_lock = workspace / "Vault" / "_registry" / ".write.lock"
    vault_lock.parent.mkdir(parents=True, exist_ok=True)
    vault_lock.write_text("lock", encoding="utf-8")
    assert in_process(updater, workspace, next_package, fresh_job_minutes=0)["status"] == "blocked"
    vault_lock.unlink()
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
            assert update(work, next_package, workspace, "--apply", "--fresh-job-minutes", "0", expected=2)["status"] == "blocked"
        finally:
            handle.seek(0)
            if os.name == "nt": msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else: fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    job.write_text(json.dumps({"schema_version": "compiler_worker_v2_job_v1", "job_id": "job", "source_id": "source", "status": "committing"}), encoding="utf-8")
    old = time.time() - 7200
    os.utime(job, (old, old))
    assert not updater.writer_activity.active_writers(workspace, "Vault", 60)["blockers"]
    job.write_text(json.dumps({"schema_version": "compiler_worker_v2_job_v1", "job_id": "job", "source_id": "source", "status": "running"}), encoding="utf-8")
    assert in_process(updater, workspace, next_package, fresh_job_minutes=0)["status"] == "updated"


def scenario4(work, package, next_package):
    workspace = setup(work, package, "w4")
    script = workspace / "checks.py"
    script.write_text("import os,sys\nfrom pathlib import Path\np=Path('check-log')\nwith p.open('a',encoding='utf-8') as f: f.write(sys.argv[1]+' '+os.environ['BRAIN_UPDATE_TRANSACTION_ID']+' '+os.environ['BRAIN_UPDATE_FROM_VERSION']+' '+os.environ['BRAIN_UPDATE_TO_VERSION']+'\\n')\nprint(sys.argv[1])\n", encoding="utf-8")
    checks = [{"name": "first", "argv": ["checks.py", "first"]}, {"name": "second", "argv": ["checks.py", "second"]}]
    configure(workspace, checks)
    result = update(work, next_package, workspace, "--apply")
    assert result["status"] == "updated" and [r["name"] for r in result["checks"]] == ["first", "second"]
    lines = (workspace / "check-log").read_text(encoding="utf-8").splitlines()
    assert [line.split()[0] for line in lines] == ["first", "second"]
    assert all(result["transaction_id"] in line and result["from_version"] in line and result["to_version"] in line for line in lines)
    assert (workspace / ".brain-management" / "update-verified.json").is_file()
    assert update(work, next_package, workspace, "--apply")["status"] == "up_to_date"
    assert (workspace / "check-log").read_text(encoding="utf-8").splitlines() == lines
    configure(workspace, checks[:1])
    again = update(work, next_package, workspace, "--apply")
    assert again["status"] == "up_to_date" and len(again["checks"]) == 1
    assert len((workspace / "check-log").read_text(encoding="utf-8").splitlines()) == 3


def scenario5(work, package, next_package):
    workspace = setup(work, package, "w5")
    script = workspace / "check.py"
    script.write_text("raise SystemExit(1)\n", encoding="utf-8")
    configure(workspace, [{"name": "check", "argv": ["check.py"]}])
    before = snapshot(workspace)
    result = update(work, next_package, workspace, "--apply", expected=2)
    assert result["status"] == "update_rolled_back" and result["failed_check"] == "check", result
    assert snapshot(workspace) == before
    assert not (workspace / ".brain-management" / "update-verified.json").exists()
    script.write_text("pass\n", encoding="utf-8")
    assert update(work, next_package, workspace, "--apply")["status"] == "updated"


def scenario6(work, package, next_package):
    workspace = setup(work, package, "w6")
    script = workspace / "check.py"
    script.write_text("import os,subprocess,sys,time\nfrom pathlib import Path\n"
                      "child=subprocess.Popen([sys.executable,'-B','-c',\"import time;from pathlib import Path;time.sleep(5);Path('child-survived').write_text('yes')\"],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))\n"
                      "Path('pids').write_text(str(os.getpid())+' '+str(child.pid))\ntime.sleep(60)\n", encoding="utf-8")
    configure(workspace, [{"name": "timeout", "argv": ["check.py"], "timeout_seconds": 2}])
    before = snapshot(workspace)
    result = update(work, next_package, workspace, "--apply", expected=2)
    assert result["status"] == "update_rolled_back" and result["failed_check"] == "timeout", result
    assert result["checks"][0]["exit_code"] is None
    after = snapshot(workspace)
    after.pop("pids", None)
    assert after == before
    time.sleep(5)
    assert not (workspace / "child-survived").exists()


def scenario7(work, package, next_package):
    workspace = setup(work, package, "w7")
    (workspace / "check.py").write_text("print('verified')\n", encoding="utf-8")
    configure(workspace, [{"name": "check", "argv": ["check.py"]}])
    updater = load_updater(next_package)
    with patch.object(updater, "_verify", side_effect=KeyboardInterrupt):
        try:
            in_process(updater, workspace, next_package)
            raise AssertionError("interruption was swallowed")
        except KeyboardInterrupt:
            pass
    result = update(work, next_package, workspace, "--apply")
    assert result["status"] == "up_to_date" and result["checks"][0]["name"] == "check", result


def scenario8(work, package, next_package):
    workspace = setup(work, package, "w8")
    before = snapshot(workspace)
    first = update(work, next_package, workspace, "--apply", "--test-interrupt", "after_target", expected=2)
    assert first["status"] == "interrupted"
    second = update(work, next_package, workspace, "--apply", expected=2)
    assert second["status"] == "interrupted" and second["transaction_id"] == first["transaction_id"]
    restored = run(second["recovery_argv"], work)
    assert restored["status"] == "rolled_back" and snapshot(workspace) == before
    assert update(work, next_package, workspace, "--apply")["status"] == "updated"


def scenario9(work, package, next_package):
    workspace = setup(work, package, "w9")
    before = snapshot(workspace)
    updater = load_updater(next_package)
    manager = updater._manager(next_package)
    stage = manager.stage
    failed = [False]
    def fail_once(*args, **kwargs):
        stage(*args, **kwargs)
        if not failed[0]:
            failed[0] = True
            raise OSError("simulated ordinary apply failure")
    with patch.object(updater, "_manager", return_value=manager), patch.object(manager, "stage", side_effect=fail_once):
        result = in_process(updater, workspace, next_package)
    assert result["status"] == "update_rolled_back" and result["failed_stage"] == "apply", result
    assert snapshot(workspace) == before


def scenario10(work, package, next_package):
    workspace = setup(work, package, "w10")
    updater = load_updater(next_package)
    job = workspace / "outputs" / "compiler_worker_v2" / "_jobs" / "new.json"
    def fail(*args):
        job.parent.mkdir(parents=True, exist_ok=True)
        job.write_text(json.dumps({"schema_version": "compiler_worker_v2_job_v1", "job_id": "different-id", "source_id": "source", "status": "running"}), encoding="utf-8")
        return "doctor", "simulated verification failure", []
    with patch.object(updater, "_verify", side_effect=fail):
        result = in_process(updater, workspace, next_package)
    assert result["status"] == "postcommit_verification_failed" and result.get("recovery_argv"), result
    assert json.loads((workspace / "brain.json").read_text(encoding="utf-8"))["package_version"] == result["to_version"]
    job.unlink()
    assert run(result["recovery_argv"], work)["status"] == "rolled_back"


def scenario11(work, package, next_package):
    paths = ["tools/reader_theme.css", "tools/reader_visual.css"]
    def prepared(name, failing):
        workspace = setup(work, package, name)
        config_path = workspace / "brain.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        records = {}
        for path in paths:
            target = workspace / path
            with target.open("a", encoding="utf-8") as stream:
                stream.write("\n/* local adaptation */\n")
            records[path] = {"base_sha256": config["managed_files"][path],
                             "host_sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
        config["host_runtime_overrides"] = {"schema": "creative_second_brain_host_runtime_overrides_v1", "files": records}
        config_path.write_bytes((json.dumps(config, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"))
        if failing:
            (workspace / "check.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
            configure(workspace, [{"name": "check", "argv": ["check.py"]}])
        before = snapshot(workspace)
        blocked = update(work, next_package, workspace, "--check", expected=2)
        request = blocked["resolution_request"]
        assert [entry["path"] for entry in request["entries"]] == [paths[0]], request
        for entry in request["entries"]:
            entry["classification"] = "approved_host_runtime_adaptation"
            entry["review"] = {"reviewed_at": "2026-01-01T00:00:00Z", "rationale": "Keep the host adaptation"}
        resolution = work / (name + "-resolution.json")
        resolution.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        return workspace, before, resolution
    workspace, _, resolution = prepared("w11", False)
    result = update(work, next_package, workspace, "--apply", "--resolution", str(resolution))
    assert result["status"] == "updated" and sorted(result["kept_host_files"]) == sorted(paths), result
    again = update(work, next_package, workspace, "--apply", "--resolution", str(resolution))
    assert again["status"] == "up_to_date" and again["resolution"] == "not_needed", again
    workspace, before, resolution = prepared("w11fail", True)
    result = update(work, next_package, workspace, "--apply", "--resolution", str(resolution), expected=2)
    assert result["status"] == "update_rolled_back" and snapshot(workspace) == before, result


def scenario13(work, package, next_package):
    workspace = setup(work, package, "w13")
    private = workspace / "Vault" / "private.md"
    private.write_text("before", encoding="utf-8")
    before = snapshot(workspace)
    updater = load_updater(next_package)
    verify = updater._verify
    def change_then_verify(*args):
        private.write_text("changed by user", encoding="utf-8")
        return verify(*args)
    with patch.object(updater, "_verify", side_effect=change_then_verify):
        result = in_process(updater, workspace, next_package)
    assert result["status"] == "update_rolled_back" and result["failed_check"] == "private_files", result
    assert private.read_text(encoding="utf-8") == "changed by user"
    after = snapshot(workspace)
    after["Vault/private.md"] = before["Vault/private.md"]
    assert after == before


def scenario12(work, package, next_package):
    workspace = setup(work, package, "w12")
    script = workspace / "check.py"
    script.write_text("pass\n", encoding="utf-8")
    invalid = [None, {}, [1], [{"name": "", "argv": ["check.py"]}],
               [{"name": "doctor", "argv": ["check.py"]}],
               [{"name": "x", "argv": ["check.py"]}, {"name": "x", "argv": ["check.py"]}],
               [{"name": "x", "argv": []}], [{"name": "x", "argv": ["../check.py"]}],
               [{"name": "x", "argv": ["missing.py"]}], [{"name": "x", "argv": ["check.py"], "extra": 1}],
               [{"name": "x", "argv": ["check.py"], "timeout_seconds": 0}],
               [{"name": "x", "argv": ["check.py"], "timeout_seconds": 7201}],
               [{"name": str(i), "argv": ["check.py"]} for i in range(6)]]
    for value in invalid:
        configure(workspace, value)
        before = snapshot(workspace)
        result = update(work, next_package, workspace, "--apply", expected=2)
        assert result["status"] == "blocked" and snapshot(workspace) == before, value


def scenario14(work, package, next_package):
    """An updater that died after taking the lock and before its transaction began must not block the workspace for ever."""
    workspace = setup(work, package, "w14")
    manager = load_updater(next_package)._manager(next_package)
    control = workspace / ".brain-management"
    if not control.exists():
        manager.bootstrap_guard(workspace)
    lock = control / "manager.lock"
    manager.write_new(lock, {"schema": "brain_management_writer_exclusion_v1", "transaction_id": "txn-" + "a" * 32, "workspace": str(workspace.resolve())})
    before = snapshot(workspace)
    code = ("import sys,importlib.util;sys.path.insert(0,sys.argv[1]);import manage_workspace as m;"
            "h=open(sys.argv[2],'r+b');m.lock_guard(h);print('held',flush=True);sys.stdin.readline()")
    child = subprocess.Popen([sys.executable, "-B", "-c", code, str(next_package / "scripts"), str(control / "manager.guard")],
                             cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, creationflags=FLAGS)
    try:
        assert child.stdout.readline().strip() == "held"
        assert update(work, next_package, workspace, "--check", expected=2)["status"] == "blocked"
        assert lock.exists() and snapshot(workspace) == before
    finally:
        child.communicate("\n", timeout=10)
    result = update(work, next_package, workspace, "--check")
    assert result["status"] == "checked" and result["cleared"] and not lock.exists() and snapshot(workspace) == before, result


def scenario15(work, package, next_package):
    """A verified version stays when only its record cannot be written; a lock left by a finished transaction is cleared."""
    workspace = setup(work, package, "w15")
    updater = load_updater(next_package)
    with patch.object(updater, "_write_record", side_effect=OSError("disk is full")):
        result = in_process(updater, workspace, next_package)
    assert result["status"] == "updated" and "disk is full" in result["verified_record"], result
    manager = updater._manager(next_package)
    manager.write_new(workspace / ".brain-management" / "manager.lock", {"schema": "brain_management_writer_exclusion_v1",
                      "transaction_id": result["transaction_id"], "workspace": str(workspace.resolve())})
    again = update(work, next_package, workspace, "--apply")
    assert again["status"] == "up_to_date" and again["cleared"], again
    assert not (workspace / ".brain-management" / "manager.lock").exists()


def owner_record(manager, workspace, transaction_id):
    manager.write_new(workspace / ".brain-management" / "manager.lock", {"schema": "brain_management_writer_exclusion_v1",
                      "transaction_id": transaction_id, "workspace": str(workspace.resolve())})


def hold_guard(work, package, workspace):
    """Another process that holds the guard byte: a live update."""
    code = ("import sys;sys.path.insert(0,sys.argv[1]);import manage_workspace as m;"
            "h=open(sys.argv[2],'r+b');m.lock_guard(h);print('held',flush=True);sys.stdin.readline()")
    child = subprocess.Popen([sys.executable, "-B", "-c", code, str(package / "scripts"), str(workspace / ".brain-management" / "manager.guard")],
                             cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, creationflags=FLAGS)
    assert child.stdout.readline().strip() == "held"
    return child


def scenario16(work, package, next_package):
    """A live update is never offered for rollback, and a finished one is never half undone."""
    workspace = setup(work, package, "w16")
    updater = load_updater(next_package)
    manager = updater._manager(next_package)
    first = update(work, next_package, workspace, "--apply")
    assert first["status"] == "updated", first
    owner_record(manager, workspace, first["transaction_id"])
    child = hold_guard(work, next_package, workspace)
    try:
        seen = update(work, next_package, workspace, "--check", expected=2)
        assert seen["status"] == "blocked" and "recovery_argv" not in seen and "running" in seen["reason"], seen
    finally:
        child.communicate("\n", timeout=10)
    manager.release_manager_lock(workspace, first["transaction_id"])
    # A later change of any file it wrote makes the old rollback impossible: refuse it whole, and leave no lock behind.
    target = workspace / "tools" / "reader_theme.css"
    target.write_bytes(target.read_bytes() + b"/* later change */\n")
    before = snapshot(workspace)
    refused = run([*updater._recovery_argv(workspace, first["transaction_id"], argparse.Namespace(package=next_package, archive=None))], work, 2)
    assert refused["status"] == "blocked" and snapshot(workspace) == before, refused
    assert not (workspace / ".brain-management" / "manager.lock").exists()


def scenario17(work, package, next_package):
    """Every new installation is verified for itself, also when the same version was verified before."""
    workspace = setup(work, package, "w17")
    updater = load_updater(next_package)
    first = in_process(updater, workspace, next_package)
    assert first["status"] == "updated", first
    record = workspace / ".brain-management" / "update-verified.json"
    assert record.is_file()
    undo = run(updater._recovery_argv(workspace, first["transaction_id"], argparse.Namespace(package=next_package, archive=None)), work)
    assert undo["status"] == "rolled_back", undo
    with patch.object(updater, "_verify", side_effect=KeyboardInterrupt):
        try:
            in_process(updater, workspace, next_package)
        except KeyboardInterrupt:
            pass
    assert not record.exists(), "an old record must not vouch for a new installation"
    with patch.object(updater, "_verify", wraps=updater._verify) as verify:
        assert in_process(updater, workspace, next_package)["status"] == "up_to_date" and verify.called


def scenario18(work, package, next_package):
    """A check that changes a program file fails; one that only rebuilds a page passes; a check added later cannot offer an impossible rollback."""
    workspace = setup(work, package, "w18")
    script = workspace / "check.py"
    script.write_text("from pathlib import Path\nPath('Vault/outcome-pages').mkdir(exist_ok=True)\nPath('Vault/outcome-pages/page.html').write_text('rebuilt')\n", encoding="utf-8")
    configure(workspace, [{"name": "page", "argv": ["check.py"]}])
    assert update(work, next_package, workspace, "--apply")["status"] == "updated"
    script.write_text("raise SystemExit(1)\n", encoding="utf-8")
    configure(workspace, [{"name": "later", "argv": ["check.py"]}])
    before = snapshot(workspace)
    failed = update(work, next_package, workspace, "--apply", expected=2)
    assert failed["status"] == "verification_failed" and "recovery_argv" not in failed and snapshot(workspace) == before, failed
    other = setup(work, package, "w18b")
    (other / "check.py").write_text("from pathlib import Path\np=Path('tools/reader_theme.css')\np.write_bytes(p.read_bytes()+b'/* edited */')\n", encoding="utf-8")
    configure(other, [{"name": "edits", "argv": ["check.py"]}])
    assert update(work, next_package, other, "--apply", expected=2)["status"] != "updated"


def scenario19(work, package, next_package):
    """An older installed updater prints only the manager's message: it must carry the id and the restore command."""
    workspace = setup(work, package, "w19")
    first = update(work, next_package, workspace, "--apply", "--test-interrupt", "after_target", expected=2)
    manager = load_updater(next_package)._manager(next_package)
    try:
        manager.plan("update", workspace, None, None)
        raise AssertionError("a stopped transaction must block the plan")
    except manager.ManagerError as error:
        assert first["transaction_id"] in str(error) and "--rollback" in str(error), error
    # A job left running since the update blocks the rollback of a finished one, not of a stopped one.
    assert run(first["recovery_argv"], work)["status"] == "rolled_back"


def scenario20(work, package, next_package):
    """A plan that is refused says why, and names the file."""
    workspace = setup(work, package, "w20")
    job = workspace / "outputs" / "compiler_worker_v2" / "_jobs" / "half-written.json"
    job.parent.mkdir(parents=True, exist_ok=True)
    job.write_text("{", encoding="utf-8")
    before = snapshot(workspace)
    for action in ("--check", "--apply"):
        result = update(work, next_package, workspace, action, expected=2)
        assert result["status"] == "blocked" and "half-written.json" in result["reason"] and snapshot(workspace) == before, result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-root", required=True, type=Path)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--next-package", type=Path)
    parser.add_argument("--only", default=",".join(str(i) for i in range(1, 21)))
    args = parser.parse_args()
    work = args.work_root.absolute()
    if work.exists() and any(work.iterdir()):
        raise SystemExit("work root must be new or empty")
    work.mkdir(parents=True, exist_ok=True)
    os.environ["BRAIN_UPDATE_TEMP_ROOT"] = str(work)
    package = args.package.absolute()
    next_package = args.next_package.absolute() if args.next_package else build_next(work)
    for number in (int(n) for n in args.only.split(",")):
        started = time.monotonic()
        globals()["scenario" + str(number)](work, package, next_package)
        print(json.dumps({"scenario": number, "status": "passed", "seconds": round(time.monotonic() - started, 2)}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

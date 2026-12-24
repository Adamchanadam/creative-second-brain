"""Safely update one managed Creative Second Brain workspace.

This coordinator deliberately has no remote override.  It accepts only the
product's recorded GitHub release source, or a local candidate explicitly
given by the operator for an offline / first-access upgrade.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import locale
import os
import re
import signal
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TOOLS = str(Path(__file__).resolve().parent)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import reader_service_lease
import reader_port_policy
import reader_handoff
import writer_activity
import atomic_replace
from workspace_paths import managed_vault_path

READER_WAIT_SECONDS = 90
UPDATE_RUNNING = "another update is running in this workspace; wait for it to finish, then run --check again"
SOURCE_PATH = ROOT / "tools" / "update-source.json"
SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class UpdateError(ValueError):
    pass


class CheckTreeStillRunning(UpdateError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _plain(path: Path) -> Path:
    # Name-surrogate reparse points (symlinks, junctions, third-party redirects) redirect
    # a path; cloud-sync placeholders lack that tag bit and are ordinary.
    for part in (path, *path.parents):
        try:
            meta = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(meta.st_mode) or (bool(getattr(meta, "st_file_attributes", 0) & 0x400) and bool(getattr(meta, "st_reparse_tag", 0) & 0x20000000)):
            raise UpdateError(f"update path contains a link or junction: {part}")
    return path


def _read_source(workspace: Path) -> dict[str, Any]:
    try:
        value = json.loads(SOURCE_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise UpdateError("installed update source is unreadable") from error
    required = {"schema", "repository", "latest_release_api", "release_page", "archive_name", "required_assets", "allowed_download_hosts"}
    if set(value) != required or value.get("schema") != "creative_second_brain_update_source_v1":
        raise UpdateError("installed update source is invalid")
    repository = value.get("repository")
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise UpdateError("installed update repository is invalid")
    if value.get("latest_release_api") != f"https://api.github.com/repos/{repository}/releases/latest" or value.get("release_page") != f"https://github.com/{repository}/releases":
        raise UpdateError("installed update source is internally inconsistent")
    try:
        marker = json.loads((workspace / "brain.json").read_text(encoding="utf-8"))
        expected = marker.get("managed_files", {}).get("tools/update-source.json")
    except (OSError, UnicodeError, json.JSONDecodeError, AttributeError):
        expected = None
    if expected is not None and (not isinstance(expected, str) or not SHA256.fullmatch(expected) or _sha(SOURCE_PATH) != expected):
        raise UpdateError("installed update source differs from the managed workspace record")
    if not isinstance(value["allowed_download_hosts"], list) or not all(isinstance(x, str) and x for x in value["allowed_download_hosts"]):
        raise UpdateError("installed update download host policy is invalid")
    return value


class _OfficialRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts: set[str]):
        super().__init__()
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        parsed = urllib.parse.urlparse(newurl)
        if parsed.scheme != "https" or parsed.username or parsed.password or parsed.hostname not in self.hosts:
            raise UpdateError("release asset redirect left the official GitHub hosts")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download(url: str, target: Path, hosts: set[str]) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.hostname not in hosts:
        raise UpdateError("update source URL is not an official HTTPS endpoint")
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "creative-second-brain-update"})
    try:
        with urllib.request.build_opener(_OfficialRedirects(hosts)).open(request, timeout=30) as response:
            final_host = urllib.parse.urlparse(response.geturl()).hostname
            final = urllib.parse.urlparse(response.geturl())
            if final.scheme != "https" or final.username or final.password or final.hostname not in hosts:
                raise UpdateError("release asset final URL left the official GitHub hosts")
            with target.open("xb") as output:
                shutil.copyfileobj(response, output)
    except (urllib.error.URLError, OSError) as error:
        raise UpdateError("official release download failed") from error


def _release_candidate(source: dict[str, Any], temporary: Path) -> tuple[Path, str, dict[str, Any]]:
    metadata = temporary / "release.json"
    _download(source["latest_release_api"], metadata, set(source["allowed_download_hosts"]))
    try:
        release = json.loads(metadata.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise UpdateError("official release metadata is malformed") from error
    tag = release.get("tag_name")
    if release.get("draft") is not False or release.get("prerelease") is not False or not isinstance(tag, str) or not tag.startswith("v") or not SEMVER.fullmatch(tag[1:]):
        raise UpdateError("official latest release is not a stable vX.Y.Z release")
    version = tag[1:]
    expected_names = {item.format(version=version) for item in source["required_assets"]}
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise UpdateError("official latest release has no assets")
    selected: dict[str, dict[str, Any]] = {}
    for asset in assets:
        if not isinstance(asset, dict) or not isinstance(asset.get("name"), str):
            continue
        asset_name = asset["name"]
        if asset_name in expected_names:
            if asset_name in selected:
                raise UpdateError("official latest release has duplicate required assets")
            selected[asset_name] = asset
    if set(selected) != expected_names:
        raise UpdateError("official latest release is missing required assets")
    for asset_name in sorted(expected_names):
        asset = selected[asset_name]
        url = asset.get("browser_download_url")
        if not isinstance(url, str):
            raise UpdateError("official release asset has no download URL")
        target = temporary / asset_name
        _download(url, target, set(source["allowed_download_hosts"]))
        digest = asset.get("digest")
        if digest is not None:
            if not isinstance(digest, str) or not digest.startswith("sha256:") or not SHA256.fullmatch(digest[7:]) or _sha(target) != digest[7:]:
                raise UpdateError("GitHub release asset digest does not match")
    archive = temporary / source["archive_name"].format(version=version)
    _verify_external_release(archive, temporary / "delivery-manifest.json", temporary / "SHA256SUMS.txt", version)
    return archive, version, {"kind": "github_latest", "tag": tag, "release": source["release_page"]}


def _verify_external_release(archive: Path, manifest_path: Path, sums_path: Path, version: str) -> None:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        sums = sums_path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise UpdateError("release delivery proof is unreadable") from error
    expected_name = f"creative-second-brain-{version}.zip"
    actual = _sha(archive)
    if archive.name != expected_name or manifest.get("version") != version or manifest.get("archive") != expected_name or manifest.get("archive_sha256") != actual or sums != f"SHA256 ({expected_name}) = {actual}":
        raise UpdateError("release archive hash, name, or version does not match its delivery proof")


def _local_archive(archive: Path, temporary: Path) -> tuple[Path, str, dict[str, Any]]:
    archive = _plain(archive.absolute())
    if not archive.is_file():
        raise UpdateError("offline archive is missing")
    copied = temporary / archive.name
    shutil.copyfile(archive, copied)
    manifest = archive.parent / "delivery-manifest.json"
    sums = archive.parent / "SHA256SUMS.txt"
    if manifest.is_file() or sums.is_file():
        if not manifest.is_file() or not sums.is_file():
            raise UpdateError("offline archive delivery proof is incomplete")
        shutil.copyfile(manifest, temporary / manifest.name)
        shutil.copyfile(sums, temporary / sums.name)
        try:
            version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
        except (OSError, UnicodeError, json.JSONDecodeError, KeyError) as error:
            raise UpdateError("offline archive delivery proof is malformed") from error
        if not isinstance(version, str) or not SEMVER.fullmatch(version):
            raise UpdateError("offline archive version is invalid")
        _verify_external_release(copied, temporary / manifest.name, temporary / sums.name, version)
        return copied, version, {"kind": "offline_archive", "external_hash_verified": True}
    return copied, "", {"kind": "offline_archive", "external_hash_verified": False}


def _load_delivery_contract() -> Any:
    path = ROOT / "tools" / "delivery_contract.py"
    spec = importlib.util.spec_from_file_location("brain_update_delivery_contract", path)
    if not spec or not spec.loader:
        raise UpdateError("installed delivery verifier is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _verify_archive(archive: Path, temporary: Path) -> tuple[Path, str]:
    contract = _load_delivery_contract()
    extracted = temporary / "extracted"
    identity, package = contract.safe_extract_archive(archive, extracted)
    version = identity.get("version")
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise UpdateError("candidate archive identity has an invalid version")
    return package, version


def _verify_package(package: Path) -> tuple[Path, str]:
    package = _plain(package.absolute())
    if not package.is_dir():
        raise UpdateError("offline package directory is missing")
    trusted = ROOT / "tools" / "verify_package.py"
    spec = importlib.util.spec_from_file_location("brain_update_trusted_verify_package", trusted)
    if not spec or not spec.loader:
        raise UpdateError("installed package verifier is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        module.verify(package)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        raise UpdateError("offline package integrity verification failed") from error
    try:
        version = json.loads((package / "profiles" / "profiles.json").read_text(encoding="utf-8"))["version"]
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError) as error:
        raise UpdateError("offline package profile is unreadable") from error
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise UpdateError("offline package version is invalid")
    return package, version


def _candidate(args: argparse.Namespace, temporary: Path) -> tuple[Path, str, dict[str, Any], Path | None]:
    if args.package is not None:
        package, version = _verify_package(args.package)
        return package, version, {"kind": "offline_package", "external_hash_verified": False}, None
    if args.archive is not None:
        archive, declared, source = _local_archive(args.archive, temporary)
        package, version = _verify_archive(archive, temporary)
        if declared and declared != version:
            raise UpdateError("offline archive and embedded package versions differ")
        return package, version, source, archive
    source = _read_source(args.workspace.absolute())
    archive, declared, origin = _release_candidate(source, temporary)
    package, version = _verify_archive(archive, temporary)
    if declared != version:
        raise UpdateError("GitHub tag and embedded package versions differ")
    return package, version, origin, archive


def _manager(package: Path) -> Any:
    path = package / "scripts" / "manage_workspace.py"
    spec = importlib.util.spec_from_file_location("brain_update_candidate_manager", path)
    if not spec or not spec.loader:
        raise UpdateError("candidate workspace manager is unavailable")
    module = importlib.util.module_from_spec(spec)
    scripts = str(path.parent)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec.loader.exec_module(module)
    return module


def _private_hashes(plan: dict[str, Any]) -> dict[str, str]:
    records = plan.get("private_preservation")
    if not isinstance(records, list):
        raise UpdateError("candidate update plan lacks private preservation evidence")
    result: dict[str, str] = {}
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("path"), str) or not isinstance(record.get("tree"), dict):
            raise UpdateError("candidate update private preservation evidence is malformed")
        digest = record["tree"].get("sha256")
        if not isinstance(digest, str):
            raise UpdateError("candidate update private preservation digest is malformed")
        result[record["path"]] = digest
    return result


def _recovery_argv(workspace: Path, transaction_id: str | None, args: argparse.Namespace) -> list[str] | None:
    if not transaction_id:
        return None
    result = [sys.executable, "-B", str(Path(__file__).resolve()), "--workspace", str(workspace), "--rollback", transaction_id]
    if args.package is not None:
        result.extend(["--package", str(args.package.absolute())])
    elif args.archive is not None:
        result.extend(["--archive", str(args.archive.absolute())])
    return result


def _interrupted_transaction(manager: Any, workspace: Path, transaction_id: object) -> str | None:
    if not isinstance(transaction_id, str) or not transaction_id:
        return None
    try:
        if manager.manager_lock_owner(workspace) != transaction_id:
            return None
        transaction = next(item for item in manager.txs(workspace) if item.name == transaction_id)
        state = manager.recorded_txstate(transaction, workspace)
    except (StopIteration, OSError, ValueError, TypeError):
        return None
    return transaction_id if state not in {"committed", "rolled_back"} else None


def _stopped_transaction(manager: Any, workspace: Path) -> str | None:
    """The transaction that still owns the management lock, whatever state it reached; its rollback also frees the lock."""
    owner = manager.manager_lock_owner(workspace)
    return owner if owner and (workspace / ".brain-management" / "transactions" / owner).is_dir() else None


def _temporary_root() -> str | None:
    configured = os.environ.get("BRAIN_UPDATE_TEMP_ROOT")
    if not configured:
        return None
    root = _plain(Path(configured).absolute())
    if not root.is_dir():
        raise UpdateError("configured update temporary directory is unavailable")
    return str(root)


def _checks(workspace: Path, config: dict) -> list[dict]:
    from pathlib import PurePosixPath, PureWindowsPath
    checks = config.get("update_checks", [])
    if not isinstance(checks, list) or len(checks) > 5:
        raise UpdateError("update_checks must be a list of at most five checks")
    names = {"manager_status", "private_files", "doctor"}
    for check in checks:
        if not isinstance(check, dict) or set(check) - {"name", "argv", "timeout_seconds"}:
            raise UpdateError("update check has invalid fields")
        name, argv = check.get("name"), check.get("argv")
        if not isinstance(name, str) or not name.strip() or name in names:
            raise UpdateError("update check name is empty, reserved or duplicated")
        names.add(name)
        if not isinstance(argv, list) or not argv or any(not isinstance(x, str) for x in argv):
            raise UpdateError("update check argv must be a nonempty list of strings")
        posix, windows = PurePosixPath(argv[0]), PureWindowsPath(argv[0])
        if (not argv[0] or posix.is_absolute() or windows.is_absolute() or windows.drive
                or ".." in posix.parts or ".." in windows.parts or windows.suffix.lower() != ".py"):
            raise UpdateError("update check script must be a workspace-relative Python file")
        script = _plain(workspace / Path(*windows.parts))
        if not script.is_file():
            raise UpdateError("update check script is not a regular file")
        timeout = check.get("timeout_seconds", 1800)
        if type(timeout) is not int or not 1 <= timeout <= 7200:
            raise UpdateError("update check timeout is invalid")
    return checks


def _record_matches(workspace: Path, binding: object, checks: list) -> bool:
    try:
        record = json.loads((workspace / ".brain-management" / "update-verified.json").read_text(encoding="utf-8"))
        return (isinstance(record, dict) and record.get("schema") == "creative_second_brain_update_verified_v1"
                and record.get("package_binding") == binding and record.get("update_checks") == checks)
    except (OSError, UnicodeError, ValueError):
        return False


def _drop_record(workspace: Path) -> None:
    """Before any program file changes: an old verification never vouches for a new installation."""
    _plain(workspace / ".brain-management" / "update-verified.json").unlink(missing_ok=True)


def _write_record(workspace: Path, binding: object, checks: list, transaction_id: str | None) -> None:
    control = workspace / ".brain-management"
    if not (control / "manager.guard").is_file():
        return
    target = _plain(control / "update-verified.json")
    record = {"schema": "creative_second_brain_update_verified_v1", "package_binding": binding,
              "update_checks": checks, "transaction_id": transaction_id,
              "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    fd, name = tempfile.mkstemp(prefix="verified-", suffix=".tmp", dir=control)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(record, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        atomic_replace.atomic_replace(name, target, check=lambda: _plain(target))
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _run_check(workspace: Path, temporary: Path, python: str, check: dict, transaction_id: str | None,
               from_version: str, to_version: str) -> dict:
    from pathlib import PureWindowsPath
    env = dict(os.environ)
    env.update(PYTHONUTF8="1", BRAIN_UPDATE_TRANSACTION_ID=transaction_id or "",
               BRAIN_UPDATE_FROM_VERSION=from_version, BRAIN_UPDATE_TO_VERSION=to_version)
    script = workspace.joinpath(*PureWindowsPath(check["argv"][0]).parts)
    started = time.monotonic()
    output = temporary / "check-output.txt"
    options = {"cwd": workspace, "env": env, "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    if os.name != "nt":
        options["start_new_session"] = True
    with output.open("wb") as stream:
        process = subprocess.Popen([python, "-B", str(script), *check["argv"][1:]], stdout=stream, stderr=subprocess.STDOUT, **options)
        try:
            code = process.wait(timeout=check.get("timeout_seconds", 1800))
        except subprocess.TimeoutExpired:
            try:
                if os.name == "nt":
                    killed = subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT,
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    if killed.returncode:
                        detail = killed.stdout.decode(locale.getencoding(), errors="replace").strip()
                        raise CheckTreeStillRunning("timed-out check process tree could not be confirmed stopped: " + detail)
                else:
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            except OSError as error:
                raise CheckTreeStillRunning("timed-out check process tree could not be confirmed stopped: " + str(error)) from error
            code = None
    tail = output.read_bytes()[-12000:].decode("utf-8", errors="replace")[-2000:]
    return {"name": check["name"], "exit_code": code, "seconds": round(time.monotonic() - started, 3), "output_tail": tail}


def _file_list(value: dict, *names: str) -> str:
    found = [name + " " + (", ".join(map(str, value[name][:5])) if isinstance(value[name], list) else str(value[name])) for name in names if value.get(name)]
    return ": " + "; ".join(found) if found else ""


def _blocked_reason(plan: dict) -> str:
    """What stopped the plan, with the files or topics to look at."""
    found = list(plan.get("blocking_reasons") or [])
    names = [row["path"] for row in plan.get("conflicts") or []]
    writers = plan.get("writer_compatibility") or {}
    for key in ("uninspectable_jobs", "active_lock_paths", "uninspectable_research", "active_research"):
        for row in writers.get(key) or []:
            names.append(str((row.get("path") or row.get("topic_id") or row) if isinstance(row, dict) else row))
    return ", ".join(found) + (": " + "; ".join(names[:10]) if names else "")


def _verify(manager: Any, workspace: Path, temporary: Path, checks: list, before: dict | None,
            transaction_id: str | None, from_version: str, to_version: str) -> tuple[str | None, str | None, list]:
    results = []
    try:
        status = manager.status(workspace)
        if status.get("status") != "ready":
            return "manager_status", "workspace manager status is " + str(status.get("status")) + _file_list(status, "missing", "modified"), results
    except Exception as error:
        return "manager_status", str(error), results
    if before is not None:
        try:
            after = {path: manager.tree(workspace / path.rstrip("/"))["sha256"] for path in before}
            if before != after:
                return "private_files", "private notes changed during the update; close Obsidian or other tools and retry", results
        except Exception as error:
            return "private_files", str(error), results
    try:
        config = json.loads((workspace / "brain.json").read_text(encoding="utf-8"))
        python = config.get("runtime_python")
        if not isinstance(python, str) or not python:
            raise UpdateError("workspace runtime Python is unavailable")
        doctor = subprocess.run([python, "-B", str(workspace / "tools" / "brain.py"), "doctor"],
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), cwd=workspace,
                                text=True, encoding="utf-8", errors="replace", capture_output=True)
        if doctor.returncode:
            try:
                detail = _file_list(json.loads(doctor.stdout), "configuration_error", "missing", "modified_runtime_files")
            except (ValueError, AttributeError):
                detail = ": " + (doctor.stdout + doctor.stderr)[-300:].strip()
            return "doctor", "workspace doctor failed" + detail, results
    except (OSError, ValueError, TypeError) as error:
        return "doctor", str(error), results
    for check in checks:
        try:
            result = _run_check(workspace, temporary, python, check, transaction_id, from_version, to_version)
            results.append(result)
            if result["exit_code"] != 0:
                return check["name"], "update check failed or timed out", results
            status = manager.status(workspace)
            if status.get("status") != "ready":
                return check["name"], "the check changed program files" + _file_list(status, "missing", "modified"), results
        except CheckTreeStillRunning as error:
            error.check_name = check["name"]
            raise
        except (OSError, ValueError, TypeError) as error:
            return check["name"], str(error), results
    return None, None, results


def _committed_transaction(manager: Any, workspace: Path, binding: object) -> str | None:
    matches = []
    for tx in manager.txs(workspace):
        intent, _ = manager.intent(tx, workspace)
        written = next((row["expected_sha256"] for row in intent["actions"] if row["path"] == "brain.json"), None)
        # Settings changed since then: that update can no longer be undone as a whole, so it is not offered.
        if (intent.get("mode") == "update" and intent.get("package_binding") == binding and written == _sha(workspace / "brain.json")
                and manager.recorded_txstate(tx, workspace) == "committed"):
            matches.append(tx.name)
    return matches[0] if len(matches) == 1 else None


def _restore(manager: Any, workspace: Path, args: argparse.Namespace, plan: dict, transaction_id: str,
             stage: str, failed_check: str | None, reason: str, commit_time: float | None) -> dict:
    recovery = _recovery_argv(workspace, transaction_id, args)
    failure = "interrupted" if stage == "apply" else "postcommit_verification_failed"
    try:
        if commit_time is not None:
            activity = writer_activity.active_writers(workspace, plan["vault"], 0)
            jobs = workspace / "outputs" / "compiler_worker_v2" / "_jobs"
            changed = False
            for path in jobs.glob("*.json"):
                try:
                    row = json.loads(path.read_text(encoding="utf-8"))
                    if (isinstance(row, dict) and row.get("schema_version") == "compiler_worker_v2_job_v1"
                            and row.get("status") in writer_activity.OPEN_STATUSES and path.stat().st_mtime >= commit_time):
                        changed = True
                        break
                except (OSError, ValueError, UnicodeError):
                    raise UpdateError("cannot confirm post-commit writer activity")
            if activity["blockers"] or changed:
                raise UpdateError("writer activity started after commit; restore after it stops")
        manager.rollback(workspace, transaction_id)
        for row in plan["actions"]:
            path = workspace / row["path"]
            expected = row["actual_sha256"]
            if (expected is None and path.exists()) or (expected is not None and (not path.is_file() or _sha(path) != expected)):
                raise UpdateError("restored file does not match the applied plan: " + row["path"])
        return {"status": "update_rolled_back", "failed_stage": stage, "failed_check": failed_check,
                "reason": reason, "transaction_id": transaction_id}
    except Exception as error:
        return {"status": failure, "failed_stage": stage, "failed_check": failed_check, "reason": reason,
                "transaction_id": transaction_id, "recovery_argv": recovery, "rollback_error": str(error)}


def execute(args: argparse.Namespace) -> dict[str, Any]:
    workspace = _plain(args.workspace.absolute())
    if not workspace.is_dir():
        raise UpdateError("existing workspace directory required")
    with tempfile.TemporaryDirectory(prefix="brain-update-", dir=_temporary_root(), ignore_cleanup_errors=True) as raw:
        temporary = Path(raw)
        package, candidate_version, origin, archive = _candidate(args, temporary)
        manager = _manager(package)
        config = json.loads((workspace / "brain.json").read_text(encoding="utf-8"))
        # Only where to look for writers and the reader; an inherited vault setting says nothing about this workspace.
        vault = managed_vault_path(workspace)
        # A candidate older than this function is refused by its own plan as a downgrade.
        stopped_before_start = hasattr(manager, "clear_orphan_lock") and manager.clear_orphan_lock(workspace)
        if args.rollback:
            tx = workspace / ".brain-management" / "transactions" / args.rollback
            if manager.manager_lock_owner(workspace) is None and manager.recorded_txstate(tx, workspace) == "rolled_back":
                return {"status": "already_rolled_back", "transaction_id": args.rollback}
            if getattr(manager, "update_running", lambda _: False)(workspace):
                return {"status": "blocked", "reason": UPDATE_RUNNING}
            # Nobody could start work while an unfinished update held the lock; after a finished one somebody may have.
            fresh = 0 if manager.manager_lock_owner(workspace) == args.rollback else args.fresh_job_minutes
            activity = writer_activity.active_writers(workspace, vault, fresh)
            if activity["blockers"]:
                return {"status": "blocked", "reason": "; ".join(activity["blockers"])}
            lease = reader_handoff.hold_reader_stopped(workspace, vault, wait_seconds=READER_WAIT_SECONDS)
            try:
                activity = writer_activity.active_writers(workspace, vault, fresh)
                if activity["blockers"]:
                    return {"status": "blocked", "reason": "; ".join(activity["blockers"])}
                _drop_record(workspace)
                outcome = manager.rollback(workspace, args.rollback, args.test_interrupt)
                return {"status": outcome["status"], "transaction_id": args.rollback, "candidate_version": candidate_version, "outcome": outcome}
            finally:
                lease.release()
        from_version = str(config.get("package_version", ""))
        result = {"candidate_version": candidate_version, "origin": origin, "kept_host_files": []}
        if args.apply:
            result.update(from_version=from_version, to_version=candidate_version)
        try:
            checks = _checks(workspace, config)
        except (OSError, ValueError, TypeError) as error:
            return dict(result, status="blocked", reason=str(error))
        if stopped_before_start:
            result["cleared"] = "the lock of an earlier update that stopped with nothing left to undo"
        def make_plan():
            plan = manager.plan("update", workspace, None, None)
            if plan.get("conflicts") and args.resolution:
                plan = manager.plan("update", workspace, None, None, update_resolution_path=args.resolution.absolute())
            elif args.resolution:
                result["resolution"] = "not_needed"
            return plan
        def report(plan):
            result.update(status=plan["status"], writes=plan.get("writes"), conflicts=plan.get("conflicts"),
                          private_hashes=_private_hashes(plan), plan_hash=plan.get("plan_hash"),
                          kept_host_files=[r["path"] for r in plan["actions"] if r["action"] == "keep_host"])
            if plan["status"] != "planned":
                result["reason"] = _blocked_reason(plan)
            resolution = plan.get("update_resolution", {})
            if resolution.get("status") == "required":
                result["resolution_request"] = {"schema": resolution["schema"], "mode": "update", "workspace": str(workspace),
                                                "vault": plan["vault"], "package_binding": plan["package_binding"],
                                                "entries": resolution["required_entries"]}
            if plan.get("incomplete_transactions"):
                result["incomplete_transactions"] = [dict(item, recovery_argv=_recovery_argv(workspace, item["transaction_id"], args))
                                                     for item in plan["incomplete_transactions"]]
        try:
            plan = make_plan()
        except Exception:
            if getattr(manager, "update_running", lambda _: False)(workspace):
                return dict(result, status="blocked", reason=UPDATE_RUNNING)
            transaction_id = _stopped_transaction(manager, workspace)
            if transaction_id:
                return dict(result, status="interrupted", reason="an earlier update stopped before it finished", transaction_id=transaction_id,
                            recovery_argv=_recovery_argv(workspace, transaction_id, args))
            # A held compiler lock also makes that file unreadable for the plan: name the writer, not the read error.
            blockers = writer_activity.active_writers(workspace, vault, 0)["blockers"]
            if blockers:
                return dict(result, status="blocked", reason="; ".join(blockers))
            raise
        report(plan)
        if plan["status"] != "planned":
            return result
        if not args.apply:
            result["status"] = "checked"
            return result
        binding = config.get("management", {}).get("package_binding")
        no_writes = plan["writes"] == 0
        if no_writes and _record_matches(workspace, binding, checks):
            result["status"] = "up_to_date"
            return result
        lease = None
        if not no_writes or checks:
            activity = writer_activity.active_writers(workspace, vault, args.fresh_job_minutes)
            if activity["blockers"]:
                return dict(result, status="blocked", reason="; ".join(activity["blockers"]))
            try:
                lease = reader_handoff.hold_reader_stopped(workspace, vault, wait_seconds=READER_WAIT_SECONDS)
            except reader_handoff.ReaderStopError as error:
                return dict(result, status="blocked", reason=str(error))
        try:
            if lease:
                activity = writer_activity.active_writers(workspace, vault, args.fresh_job_minutes)
                if activity["blockers"]:
                    return dict(result, status="blocked", reason="; ".join(activity["blockers"]))
                # Waiting for the reader may have taken minutes: read the settings and the plan as they are now.
                config = json.loads((workspace / "brain.json").read_text(encoding="utf-8"))
                checks, binding = _checks(workspace, config), config.get("management", {}).get("package_binding")
                plan = make_plan()
                report(plan)
                if plan["status"] != "planned":
                    return dict(result, status="blocked")
                no_writes = plan["writes"] == 0
                if no_writes and _record_matches(workspace, binding, checks):
                    result["status"] = "up_to_date"  # another update finished while this one waited
                    return result
            if not no_writes:
                _drop_record(workspace)
                before = _private_hashes(plan)
                started_at = time.time()  # no job can start while apply holds the lock, so anything newer came after the commit
                try:
                    outcome = manager.apply(plan, plan["plan_hash"], interrupt=args.test_interrupt,
                                            update_resolution_path=args.resolution.absolute() if args.resolution and plan.get("update_resolution", {}).get("status") == "accepted" else None)
                except Exception as error:
                    tid = _interrupted_transaction(manager, workspace, getattr(error, "transaction_id", None))
                    if not tid:
                        return dict(result, status="blocked", reason=str(error))
                    if args.test_interrupt:
                        return dict(result, status="interrupted", reason=str(error), transaction_id=tid, recovery_argv=_recovery_argv(workspace, tid, args))
                    result.update(_restore(manager, workspace, args, plan, tid, "apply", None, str(error), None))
                    return result
                tid = outcome["transaction_id"]
                committed_at = started_at
            else:
                before = None
                tid = _committed_transaction(manager, workspace, binding)
                committed_at = None
            try:
                failed, reason, check_results = _verify(manager, workspace, temporary, checks, before, tid, from_version, candidate_version)
            except CheckTreeStillRunning as error:
                result.update(status="verification_failed" if no_writes else "postcommit_verification_failed",
                              failed_stage="verification", failed_check=getattr(error, "check_name", None), reason=str(error))
                if tid:
                    result.update(transaction_id=tid, recovery_argv=_recovery_argv(workspace, tid, args))
                return result
            result["checks"] = check_results
            if failed:
                if no_writes:
                    result.update(status="verification_failed", failed_stage="verification", failed_check=failed, reason=reason)
                    if tid:
                        result.update(transaction_id=tid, recovery_argv=_recovery_argv(workspace, tid, args))
                else:
                    result.update(_restore(manager, workspace, args, plan, tid, "verification", failed, reason, committed_at))
                return result
            try:
                current = json.loads((workspace / "brain.json").read_text(encoding="utf-8"))
                _write_record(workspace, current.get("management", {}).get("package_binding"), checks, tid)
            except (OSError, ValueError, TypeError, AttributeError) as error:
                # The version itself passed; without the record the next --apply only verifies it once more.
                result["verified_record"] = "not written: " + str(error)
            result.update(status="up_to_date" if no_writes else "updated", manager_status="ready", doctor="ready")
            if not no_writes:
                result.update(transaction_id=tid, reader="stopped; the next open rebuilds the pages with the new version")
            return result
        finally:
            if lease:
                lease.release()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    candidate = parser.add_mutually_exclusive_group()
    candidate.add_argument("--package", type=Path)
    candidate.add_argument("--archive", type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true")
    action.add_argument("--apply", action="store_true")
    parser.add_argument("--rollback", metavar="TRANSACTION_ID")
    parser.add_argument("--resolution", type=Path)
    parser.add_argument("--fresh-job-minutes", type=int, default=60)
    parser.add_argument("--test-interrupt", choices=("after_intent", "after_stage", "after_target", "after_verified", "rollback_after_stage", "rollback_after_target"), default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not hasattr(args, "test_interrupt"):
        args.test_interrupt = ""
    if args.rollback and (args.check or args.apply):
        parser.error("--rollback cannot be combined with --check or --apply")
    if args.fresh_job_minutes < 0:
        parser.error("--fresh-job-minutes must be nonnegative")
    try:
        output = execute(args)
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return 0 if output["status"] in {"checked", "up_to_date", "updated", "rolled_back", "already_rolled_back"} else 2
    except (UpdateError, OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        print(json.dumps({"status": "blocked", "reason": str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

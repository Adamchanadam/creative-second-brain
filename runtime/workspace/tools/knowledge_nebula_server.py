"""Local, bounded reader with automatic projection refresh. No note writes."""
from __future__ import annotations
import argparse
from datetime import date
import hashlib
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import subprocess  # no longer used here: the doctor child runs in knowledge_nebula; the guard tests still patch it through this name
import sys
import threading
import time
from urllib.parse import unquote, urlsplit, quote
from urllib.request import build_opener, ProxyHandler
import webbrowser

import knowledge_nebula as nebula
try:
    from tools.atomic_replace import atomic_replace
except ModuleNotFoundError:
    from atomic_replace import atomic_replace  # type: ignore
try:
    import knowledge_cradle as cradle
except ImportError:
    # A workspace copy whose managed files (brain.json) do not list knowledge_cradle.py yet still serves the reader, only without 星之搖籃.
    cradle = None
# The one "may the reader layer be rebuilt now?" answer lives in knowledge_nebula (refresh_installed asks it too); same names here.
from knowledge_nebula import GUARD_DOCTOR_SECONDS, ProjectionPaused, doctor_python, projection_guard, record_projection_pause
from reader_port_policy import candidate_ports, find_reader_state
from workspace_paths import WorkspacePathError, bind_process_vault
from reader_service_lease import ReaderLease
from reader_shell import ReaderBusy
from workspace_home_renderer import reader_notice

# Retry an unanswered guard without waiting for the input to change.
GUARD_RETRY_SECONDS = 30

SERVICE_GENERATION = "knowledge-nebula-server-v10"
PREFERENCE_SCHEMA = "knowledge_nebula_preferences_v1"
DEFAULT_PREFERENCES = {"schema": PREFERENCE_SCHEMA, "palette": "violet", "reduced_motion": False, "entrance_enabled": True}
PALETTE_IDS = {"violet", "aurora", "rose", "amber"}
MAX_REFRESH_RECEIPTS = 32
_GENERATION =re.compile(r"knowledge-nebula-server-v([1-9]\d*)\Z")
_REFRESH_JOB_ID = re.compile(r"[a-f0-9]{32}\Z")


def error_reason(error):
    if isinstance(error, nebula.ReaderAssetError):
        return str(error)
    if isinstance(error, (ReaderBusy, OSError)):
        return None
    return '知識庫資料讀不到，暫時顯示上一版。請讓 AI 檢查。原因：' + str(error)[:200]


def is_newer_generation(candidate: str, current: str = SERVICE_GENERATION) -> bool:
    """Only a numerically newer compatible reader may request retirement."""
    requested = _GENERATION.fullmatch(candidate)
    active = _GENERATION.fullmatch(current)
    return bool(requested and active and int(requested.group(1)) > int(active.group(1)))


def preference_path(vault: Path) -> Path:
    """Keep reader-only preferences beside, but outside, user notes."""
    return nebula.inside(vault, ".reader/nebula-preferences.json")


def load_preferences(vault: Path) -> dict:
    path = preference_path(vault)
    if not path.exists():
        return dict(DEFAULT_PREFERENCES)
    nebula.plain(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Saved reader preferences are invalid") from error
    if not isinstance(value, dict) or set(value) != set(DEFAULT_PREFERENCES) or value.get("schema") != PREFERENCE_SCHEMA:
        raise ValueError("Saved reader preferences are invalid")
    if not isinstance(value.get("palette"), str) or value.get("palette") not in PALETTE_IDS or not isinstance(value.get("reduced_motion"), bool) or not isinstance(value.get("entrance_enabled"), bool):
        raise ValueError("Saved reader preferences are invalid")
    return dict(value)


def save_preferences(vault: Path, value: object) -> dict:
    """Atomically replace a validated reader-only preference record."""
    if not isinstance(value, dict) or set(value) != {"palette", "reduced_motion", "entrance_enabled"}:
        raise ValueError("Invalid reader preferences")
    if not isinstance(value["palette"], str) or value["palette"] not in PALETTE_IDS or not isinstance(value["reduced_motion"], bool) or not isinstance(value["entrance_enabled"], bool):
        raise ValueError("Invalid reader preferences")
    # Refuse to overwrite a malformed record; this preserves recoverable user state.
    load_preferences(vault)
    path = preference_path(vault)
    folder = path.parent
    folder.mkdir(parents=True, exist_ok=True)
    nebula.plain(folder)
    nebula.plain(path)
    saved = {"schema": PREFERENCE_SCHEMA, **value}
    temp = folder / (".nebula-preferences-" + secrets.token_hex(8) + ".tmp")
    try:
        with temp.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(saved, handle, ensure_ascii=False, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        nebula.plain(temp)
        atomic_replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()
    return saved


def save_constellations(vault: Path, value: object) -> dict:
    """Atomically replace the validated constellation record (vault/.reader/nebula-constellations.json). Same rules as the preferences: a malformed file is never overwritten,
    a temporary file in the same folder is written, flushed and renamed over the old one, and nothing outside this one file is touched (the notes and the registries are never written)."""
    saved = nebula.validate_constellations(value)
    nebula.load_constellations(vault)   # refuses (ValueError) to overwrite a file that is not valid
    path = constellation_write_path(vault)
    folder = path.parent
    folder.mkdir(parents=True, exist_ok=True)
    path = constellation_write_path(vault)
    folder = path.parent
    data = json.dumps(saved, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(data) > nebula.CONSTELLATION_LIMITS["bytes"]:
        raise ValueError("constellations: too large")
    temp = folder / (".nebula-constellations-" + secrets.token_hex(8) + ".tmp")
    try:
        with temp.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        nebula.plain(temp)
        atomic_replace(temp, path, check=lambda: constellation_write_path(vault))
    finally:
        if temp.exists():
            temp.unlink()
    return saved


def constellation_write_path(vault: Path) -> Path:
    """Check the complete new-write path every time; do not reuse the reader's read cache."""
    root = Path(vault)
    path = root / ".reader" / "nebula-constellations.json"
    for candidate in (root, path.parent, path):
        try:
            candidate_stat = candidate.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(candidate_stat.st_mode) or getattr(candidate_stat, "st_file_attributes", 0) & 0x400:
            raise ValueError("Link/junction paths are not supported")
    return path


def refresh_reader_projections(root: Path) -> dict:
    """Rebuild only reader projections from already-saved local truth.

    This deliberately avoids source ingestion, outcome-page regeneration and
    image work.  Existing completed outcome pages remain historical inputs;
    the catalogue, portal and nebula are the replaceable reader layer.
    """
    config = json.loads((root / "brain.json").read_text(encoding="utf-8-sig"))
    vault = nebula.vault_path(root, config.get("vault", "knowledge-base-vault"))
    try:
        from outcome_page_generator import refresh_outcome_index
    except ImportError:
        from tools.outcome_page_generator import refresh_outcome_index
    readers = refresh_outcome_index(vault=vault, output_dir=vault / "outcome-pages", portal=vault / "成果頁總覽.md",
                                    defer_nebula=True)
    try:
        from reader_shell import refresh_current_reader_visuals
    except ImportError:
        from tools.reader_shell import refresh_current_reader_visuals
    readers.update(refresh_current_reader_visuals(vault, root=root))
    graph = nebula.build(root)
    return {"readers": readers, "nebula": graph}


def reader_input_stamp(root: Path) -> tuple:
    """Track saved source truth, but never generated reader output (no loops)."""
    config = json.loads((root / "brain.json").read_text(encoding="utf-8-sig"))
    vault = nebula.vault_path(root, config.get("vault", "knowledge-base-vault"))
    paths = [root / "brain.json", vault / "_registry" / "sources.jsonl", vault / "_registry" / "relations.jsonl",
             vault / "_registry" / "knowledge_points.jsonl"]
    for folder, pattern in (("sources", "*.md"), ("applications", "*.md"), ("knowledge-points", "*.md"),
                            ("concepts", "*.md"), ("thinking", "*.json")):
        directory = vault / folder
        if directory.is_dir():
            paths.extend(directory.rglob(pattern))
    # Declared preview media are saved source truth shown in the nebula; a
    # replaced infographic must refresh the reader like an edited note.
    registry = vault / "_registry" / "sources.jsonl"
    if registry.is_file():
        for line in registry.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip(): continue
            row = json.loads(line)
            if not isinstance(row, dict): raise ValueError("Invalid source registry row")
            if row.get("status") in {"deleted", "retired", "archived"}: continue
            note = nebula.inside(vault, row.get("source_note_path", ""))
            if note.is_file():
                paths.extend(media for media, _ in nebula.preview_files(vault, nebula.read_markdown(note)[0]))
    stamps = []
    for path in sorted(set(paths)):
        nebula.plain(path)
        try:
            metadata = path.stat()
            stamps.append((str(path), metadata.st_mtime_ns, metadata.st_size))
        except FileNotFoundError:
            stamps.append((str(path), None, None))
    return tuple(stamps)


class NoCradle:
    """Stands in for the 星之搖籃 jobs when knowledge_cradle.py is not part of this workspace copy."""
    def close(self): pass
    def busy(self): return 0


class NebulaServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, root, port=0, idle_seconds=180):
        self.root = nebula.plain(Path(root).absolute()).resolve()
        self.identity = hashlib.sha256(str(self.root).casefold().encode()).hexdigest()[:20]
        config = json.loads((self.root/'brain.json').read_text(encoding='utf-8-sig')) if (self.root/'brain.json').exists() else {}
        self.vault = nebula.vault_path(self.root, config.get('vault', 'knowledge-base-vault'))
        nebula.plain(self.vault)
        self.page = self.vault/'outcome-pages/nebula.html'
        self.token = secrets.token_urlsafe(32)
        self.build_lock = threading.Lock()
        self.lifecycle_lock = threading.Lock()
        self.inbox_lock = threading.Lock()
        self.retiring = False
        self.retire_requested = threading.Event()
        self.last_active = time.monotonic()
        self.idle_seconds = idle_seconds
        self.update_error = False
        self.error_reason = None
        self.home_reason = None
        self.applied_reader_input: tuple | None = None
        self.projection_pause: dict | None = None  # why rebuilding is paused right now (shown by /api/status), else None
        self.paused_reader_input: tuple | None = None  # the input the gate was last asked about and refused
        self.refresh_jobs: dict[str, dict] = {}
        self.refresh_jobs_lock = threading.Lock()
        self.watch_stop = threading.Event()
        self.watch_thread = None
        # A port that cannot be bound closes this half-built server (and so its cradle) before the error reaches main(), which then tries
        # the next port: the stand-in keeps that close from replacing the OSError.
        self.cradle = NoCradle()
        super().__init__(('127.0.0.1', port), Handler)
        self.origin = f'http://127.0.0.1:{self.server_port}'
        self.page_url = self.origin+'/'+quote(self.page.relative_to(self.root).as_posix(), safe='/')
        self.home_url = self.origin + '/index.html#prompts'
        # The 星之搖籃 jobs and their single worker.  Construction only reads an existing runtime folder; none is created until a job is accepted.
        self.cradle = cradle.Cradle(self, lambda root: reader_input_stamp(root)) if cradle else NoCradle()

    def begin_write(self) -> bool:
        """Atomically reject new projection or preference writes after handoff."""
        if not self.lifecycle_lock.acquire(blocking=False):
            return False
        try:
            if self.retiring:
                return False
            return self.build_lock.acquire(blocking=False)
        finally:
            self.lifecycle_lock.release()

    def end_write(self) -> None:
        self.build_lock.release()

    def close_write_admission(self) -> bool:
        """Close admission, then drain the single previously admitted writer."""
        with self.lifecycle_lock:
            if self.retiring:
                return False
            self.retiring = True
            # Stop admitting cradle work and end its AI process first; an archive step already holding build_lock still finishes (the drain below waits for it).
            self.cradle.close()
            self.build_lock.acquire()
            self.build_lock.release()
            self.retire_requested.set()
            return True

    def begin_handoff(self) -> bool:
        return self.close_write_admission()

    def _job_snapshot(self, job: dict) -> dict:
        return {key: value for key, value in job.items() if key in {"job_id", "status", "result", "error"}}

    def refresh_job(self, job_id: str) -> dict | None:
        with self.refresh_jobs_lock:
            job = self.refresh_jobs.get(job_id)
            return self._job_snapshot(job) if job is not None else None

    def _update_refresh_job(self, job_id: str, **changes: object) -> None:
        with self.refresh_jobs_lock:
            job = self.refresh_jobs.get(job_id)
            if job is not None:
                job.update(changes)

    def _trim_refresh_jobs(self) -> bool:
        for job_id, job in list(self.refresh_jobs.items()):
            if len(self.refresh_jobs) < MAX_REFRESH_RECEIPTS:
                break
            if job.get("status") in {"ready", "failed"}:
                del self.refresh_jobs[job_id]
        return len(self.refresh_jobs) < MAX_REFRESH_RECEIPTS

    def submit_refresh_job(self, job_id: str) -> tuple[dict, bool]:
        """Reserve one idempotent reader refresh; a later poll owns its outcome."""
        with self.refresh_jobs_lock:
            existing = self.refresh_jobs.get(job_id)
            if existing is not None:
                return self._job_snapshot(existing), False
            for existing in self.refresh_jobs.values():
                if existing.get("status") in {"pending", "running"}:
                    return self._job_snapshot(existing), False
            if self.retiring:
                raise ValueError("reader service is retiring")
            if not self._trim_refresh_jobs():
                raise ValueError("reader refresh receipt capacity is busy")
            self.refresh_jobs[job_id] = {"job_id": job_id, "status": "pending"}
        return self.refresh_job(job_id) or {"job_id": job_id, "status": "pending"}, True

    def _publish_refresh(self, refreshed: dict) -> dict:
        result = refreshed["nebula"]
        self.page = nebula.inside(self.root, result["output"])
        self.vault = self.page.parent.parent
        self.page_url = self.origin+'/'+quote(result["output"], safe='/')
        public_result = {key: result[key] for key in ["status", "sources", "concepts", "edges", "snapshot", "warnings"]}
        public_result["url"] = self.page_url
        public_result["reader_sync"] = {"status": refreshed["readers"]["status"],
                                        "source_count": refreshed["readers"]["source_count"],
                                        "historical_pages_rewritten": refreshed["readers"]["historical_pages_rewritten"]}
        return public_result

    def refresh_projections(self) -> dict:
        """Refresh once and only share the watcher stamp if the input stayed stable.

        This is the one door every rebuild of a running service goes through (cold start, watcher, sync button, refresh job).
        While the release gate has not registered the code on disk, it raises ProjectionPaused and writes nothing."""
        before = reader_input_stamp(self.root)
        guard = projection_guard(self.root)
        if not guard["allowed"]:
            self.projection_pause = {"kind": guard["kind"], "reason": guard["reason"], "files": guard["files"]}
            self.paused_reader_input = before
            self.update_error = False
            self.home_reason = reader_notice({'status': 'kept', 'reason': guard['reason']})
            record_projection_pause(self.root, guard)
            raise ProjectionPaused(guard)
        self.projection_pause = None
        self.paused_reader_input = None
        refreshed = refresh_reader_projections(self.root)
        result = self._publish_refresh(refreshed)
        home = dict(refreshed['nebula'].get('home') or {})
        if refreshed['readers'].get('shell_failures'):
            home['shell_failures'] = refreshed['readers']['shell_failures']
        self.home_reason = reader_notice(home) or None
        after = reader_input_stamp(self.root)
        self.applied_reader_input = after if before == after else None
        self.update_error = False
        self.error_reason = None
        return result

    def initial_refresh(self) -> dict | None:
        """The refresh of a cold start.  When the gate says no, the existing pages are served as they are (None)."""
        if not self.begin_write():
            raise ValueError('reader service could not begin initial projection refresh')
        try:
            return self._first_refresh()
        finally:
            self.end_write()

    def _first_refresh(self) -> dict | None:
        try:
            return self.refresh_projections()
        except ProjectionPaused:
            return None

    def start_initial_refresh(self, on_ready) -> list:
        """The cold-start refresh beside the request loop, so an opener finds the service at once however long the rebuild takes
        (it grows with the library).  Write admission is taken before the thread starts, so /api/ping says updating and the watcher
        cannot begin a second rebuild meanwhile.  on_ready runs once the refresh is done, still holding write admission, so a stop
        (which drains the writer) cannot end the service before the ready line is out; a failure of either is put in the returned
        list and ends the service, as a failed cold start always has."""
        if not self.begin_write():
            raise ValueError('reader service could not begin initial projection refresh')
        failure: list = []
        def run():
            try:
                self._first_refresh()
                on_ready()
            except BaseException as error:
                failure.append(error)
            finally:
                self.last_active = time.monotonic()
                self.end_write()
            if failure: self.retire_requested.set()
        threading.Thread(target=run, daemon=True).start()
        return failure

    def _run_refresh_job(self, job_id: str) -> None:
        while not self.begin_write():
            if self.retiring or self.watch_stop.is_set():
                self._update_refresh_job(job_id, status="failed", error="reader service is retiring")
                return
            time.sleep(.1)
        self._update_refresh_job(job_id, status="running")
        try:
            try:
                result = self.refresh_projections()
            except ProjectionPaused as paused:
                if paused.guard["kind"] != "unverifiable":
                    raise
                result = self.refresh_projections()
            self._update_refresh_job(job_id, status="ready", result=result)
        except ProjectionPaused as paused:
            self._update_refresh_job(job_id, status="failed", error=paused.guard["notice"])
        except (ValueError, OSError, KeyError, TypeError) as error:
            self.update_error = True
            self.error_reason = error_reason(error)
            self._update_refresh_job(job_id, status="failed", error=self.error_reason or "reader synchronization failed")
        finally:
            self.last_active = time.monotonic()
            self.end_write()

    def start_watching(self, interval=2):
        if self.watch_thread: return
        self.watch_thread = threading.Thread(target=self.watch, args=(interval,), daemon=True)
        self.watch_thread.start()

    def watch(self, interval):
        pending = None
        last_question = time.monotonic()
        while not self.watch_stop.wait(interval):
            try:
                current = reader_input_stamp(self.root)
                # Two identical observations let multi-file saves settle.
                if current != pending:
                    pending = current
                elif current != self.applied_reader_input and (current != self.paused_reader_input
                        or (self.projection_pause and self.projection_pause.get("kind") == "unverifiable"
                            and time.monotonic() - last_question >= GUARD_RETRY_SECONDS)):
                    if not self.begin_write(): continue
                    try:
                        self.refresh_projections()
                    except ProjectionPaused:
                        last_question = time.monotonic()
                    finally:
                        self.end_write()
                elif current == self.applied_reader_input:
                    self.update_error = False
                    self.error_reason = None
            except (ValueError, OSError, KeyError, TypeError) as error:
                self.update_error = True
                self.error_reason = error_reason(error)

    def server_close(self):
        # A handler can have accepted a request before the idle loop exits.
        # Close its later write admission before releasing this service's lease.
        self.close_write_admission()
        self.cradle.close()
        self.watch_stop.set()
        if self.watch_thread: self.watch_thread.join()
        super().server_close()

    def serve_until_idle(self):
        self.timeout = 1
        self.start_watching()
        try:
            while (not self.retire_requested.is_set()
                   and (time.monotonic()-self.last_active < self.idle_seconds or self.build_lock.locked() or self.cradle.busy())):
                self.handle_request()
        finally:
            self.server_close()


class CountedBody:
    def __init__(self, stream):
        self.stream = stream
        self.count = 0

    def read(self, size=-1):
        data = self.stream.read(size)
        self.count += len(data)
        return data

    def __getattr__(self, name):
        return getattr(self.stream, name)


class Handler(BaseHTTPRequestHandler):
    def parse_request(self):
        result = super().parse_request()
        if result:
            self.rfile = CountedBody(self.rfile)
        return result

    def finish(self):
        stream = self.rfile
        raw_length = getattr(self, 'headers', {}).get('Content-Length', '')
        remaining = int(raw_length) - stream.count if isinstance(stream, CountedBody) and re.fullmatch(r'[0-9]+', raw_length) else 0
        if remaining > 0:
            try:
                self.wfile.flush()
                self.connection.shutdown(socket.SHUT_WR)
                deadline = time.monotonic() + 3
                remaining = min(remaining, 64 * 1024 * 1024)
                while remaining and time.monotonic() < deadline:
                    self.connection.settimeout(max(0.01, deadline - time.monotonic()))
                    chunk = stream.read1(min(remaining, 65536))
                    if not chunk: break
                    remaining -= len(chunk)
            except (OSError, ValueError):
                pass
        super().finish()

    def log_message(self, *args):
        pass  # Do not log local media names or capability tokens.

    def reply(self, status, content, kind='application/json; charset=utf-8'):
        data = json.dumps(content, ensure_ascii=False).encode() if isinstance(content, dict) else content
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        if getattr(self, 'reader_revision', None): self.send_header('X-Reader-Revision', self.reader_revision)
        self.send_header('Content-Security-Policy', "frame-ancestors 'none'")
        self.end_headers()
        if self.command != 'HEAD':
            try: self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError): pass

    def allowed_request(self):
        return (self.headers.get('Host') == urlsplit(self.server.origin).netloc
                and self.headers.get('Origin', self.server.origin) == self.server.origin
                and self.headers.get('Sec-Fetch-Site') not in {'cross-site'})

    def allowed_preference_request(self):
        return (self.allowed_request()
                and secrets.compare_digest(self.headers.get('X-Nebula-Token', ''), self.server.token))

    def allowed_lifecycle_request(self):
        """Handoff is never an unauthenticated local stop operation."""
        return (self.allowed_request()
                and self.headers.get('Origin') == self.server.origin
                and secrets.compare_digest(self.headers.get('X-Nebula-Token', ''), self.server.token))

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.allowed_request(): return self.reply(403, {'error':'此連線只供本機星雲使用。'})
        self.server.last_active = time.monotonic()
        path = urlsplit(self.path).path
        if path.startswith('/api/cradle/'): return self.cradle_request('GET', path)
        if path == '/api/status':
            pause = self.server.projection_pause
            return self.reply(200, {'app':'knowledge-nebula', 'identity':self.server.identity,
                                    'generation':SERVICE_GENERATION, 'retiring':self.server.retiring,
                                    'projection_paused':pause is not None,
                                    'projection_pause_reason':pause['reason'] if pause else None,
                                    'projection_pause_files':list(pause['files']) if pause else []})
        if path == '/api/ping':
            ready = self.server.page.is_file() and not self.server.build_lock.locked() and not self.server.update_error and not self.server.retiring
            return self.reply(200, {'ready':ready, 'revision':nebula.digest(self.server.page),
                                     'updating':self.server.build_lock.locked(), 'error':self.server.update_error, 'error_reason':self.server.error_reason,
                                     'home_reason':self.server.home_reason})
        if path.startswith('/api/refresh-jobs/'):
            if not self.allowed_preference_request():
                return self.reply(403, {'error':'此同步收據只供目前本機閱讀服務使用。'})
            job_id = path.removeprefix('/api/refresh-jobs/')
            if not _REFRESH_JOB_ID.fullmatch(job_id):
                return self.reply(404, {'status':'unknown'})
            receipt = self.server.refresh_job(job_id)
            return self.reply(200, receipt) if receipt is not None else self.reply(404, {'job_id':job_id, 'status':'unknown'})
        if path == '/api/preferences':
            if not self.allowed_preference_request():
                return self.reply(403, {'error':'此設定只供目前本機星雲使用。'})
            try:
                return self.reply(200, {'preferences': load_preferences(self.server.vault)})
            except ValueError:
                return self.reply(422, {'error':'已保存的星雲偏好無法讀取，沒有覆寫原有設定。'})
        if path == '/api/home-state':
            if not self.allowed_preference_request():
                return self.reply(403, {'error':'這頁與閱讀服務的連線已過期。'})
            store = self.server.cradle
            runner = None if os.name != 'nt' or isinstance(store, NoCradle) else store.summaries()['runner']
            rows = {row['name']: row for row in store.runner_state['runners']} if runner else {}
            # ready: true, false, or null while the first detection is still running
            ais = {name: {'label': ai['label'], 'prefix': ai['prefix'],
                          'installed': rows.get(name, {}).get('installed'), 'reason': rows.get(name, {}).get('reason'),
                          'ready': rows.get(name, {}).get('ready') if runner else False}
                   for name, ai in (cradle.AIS if cradle else {'claude': {'label': 'Claude', 'prefix': '/'}, 'codex': {'label': 'Codex', 'prefix': '$'}}).items()}
            return self.reply(200, {'ais': ais, 'runner': runner, 'supported': os.name == 'nt'})
        if path == '/api/constellations':
            if not self.allowed_preference_request():
                return self.reply(403, {'error':'星座只供目前本機星雲使用。'})
            try:
                return self.reply(200, {'constellations': nebula.load_constellations(self.server.vault)['constellations'], 'limits': nebula.CONSTELLATION_LIMITS})
            except ValueError:
                return self.reply(422, {'error':'已保存的星座無法讀取，沒有覆寫原有內容。'})
        if path == '/':
            self.send_response(302); self.send_header('Location', self.server.page_url); self.end_headers(); return
        try:
            target = nebula.inside(self.server.root, unquote(path.lstrip('/')))
            if target.is_relative_to(self.server.root/'.reader-runtime'): return self.reply(404, {'error':'沒有此閱讀資源。'})
            if target.resolve() != target or not target.resolve().is_relative_to(self.server.root):
                return self.reply(404, {'error':'沒有此閱讀資源。'})
            suffix = target.suffix.lower()
            readable = (target == self.server.root/'index.html'
                        or target.is_relative_to(self.server.vault/'outcome-pages')
                        or target.is_relative_to(self.server.vault/'assets')
                        or target.is_relative_to(self.server.root/'assets'))
            if not readable or suffix not in {'.html','.css','.js','.png','.jpg','.jpeg','.webp','.gif','.svg','.woff','.woff2'}:
                return self.reply(404, {'error':'沒有此閱讀資源。'})
            if not target.is_file(): return self.reply(404, {'error':'檔案不存在。'})
            body = target.read_bytes()
            self.reader_revision = hashlib.sha256(body).hexdigest()
            if target == self.server.page:
                injection = 'const LOCAL_SYNC='+json.dumps({'token':self.server.token,
                            'revision':hashlib.sha256(body).hexdigest()})+';'
                body = body.replace(b'const LOCAL_SYNC=null;', injection.encode(), 1)
            elif target == self.server.root/'index.html' or (target.parent == self.server.page.parent and target.name in {'index.html','knowledge.html','thinking.html'}):
                if target == self.server.root/'index.html':
                    body = body.replace(b'const HOME_SYNC=null;', ('const HOME_SYNC='+json.dumps({'token':self.server.token, 'workspace':str(self.server.root)})+';').encode(), 1)
                # Catalogue filters already live in the URL. Preserve scroll on
                # automatic reload; never rewrite or inject the files on disk.
                script = """<script>(function(){const revision=REVISION,key='reader-auto:'+location.pathname;let busy=0;for(const e of ['keydown','input','pointerdown','wheel'])document.addEventListener(e,()=>busy=Date.now(),{passive:true});try{const saved=JSON.parse(sessionStorage.getItem(key)||'null');if(saved){sessionStorage.removeItem(key);requestAnimationFrame(()=>{scrollTo(0,saved.y);if(saved.focus)document.getElementById(saved.focus)?.focus({preventScroll:true});});}}catch{}setInterval(async()=>{try{const r=await fetch(location.href,{method:'HEAD',cache:'no-store'});if(!r.ok||document.hidden||Date.now()-busy<2500)return;if(r.headers.get('X-Reader-Revision')!==revision){try{sessionStorage.setItem(key,JSON.stringify({y:scrollY,focus:document.activeElement?.id}));}catch{}location.reload();}}catch{}},5000);})();</script>""".replace('REVISION', json.dumps(self.reader_revision))
                script = script.replace("document.hidden||Date.now()-busy<2500", "document.hidden||document.documentElement.hasAttribute('data-reader-hold')||Date.now()-busy<2500")
                script = script.replace('location.reload();', 'window.__home?.saveState?.();location.reload();')
                body += script.encode()
            kind = mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
            if suffix in {'.html','.js','.css'}: kind += '; charset=utf-8'
            return self.reply(200, body, kind)
        except (ValueError, OSError): return self.reply(404, {'error':'沒有此閱讀資源。'})

    def cradle_body(self, raw, length):
        try:
            if length < 1 or length > 16384 or not self.headers.get('Content-Type', '').startswith('application/json'): raise ValueError('Invalid cradle request')
            return json.loads(raw.decode('utf-8'))
        except (ValueError, TypeError, UnicodeDecodeError):
            raise cradle.CradleError(400, '孕育要求格式不正確，沒有開始孕育。') from None

    def cradle_request(self, method, path):
        """Every /api/cradle/ call.  Same origin and the page token (a POST also needs the exact Origin); the work itself lives in knowledge_cradle."""
        raw, length = b'', 0
        if method == 'POST':
            try: length = int(self.headers.get('Content-Length', '0'))
            except ValueError: length = 0
        allowed = self.allowed_lifecycle_request() if method == 'POST' else self.allowed_preference_request()
        if not allowed: return self.reply(403, {'error':'這項功能只供目前本機星雲頁面使用。'})
        if cradle is None: return self.reply(404, {'error':'這個工作區還沒有安裝這項功能。'})
        if method == 'POST' and 0 < length <= 65536: raw = self.rfile.read(length)
        self.server.last_active = time.monotonic()
        store, missing = self.server.cradle, {'error':'沒有此孕育工作。'}
        parts = path.removeprefix('/api/cradle/').split('/')
        is_ask = parts[0] == 'ask'
        is_ingest, is_think = parts[0] == 'home', False
        try:
            if parts == ['ask'] and method == 'GET': return self.reply(200, store.current_ask())
            if parts == ['home'] and method == 'GET': return self.reply(200, {'jobs':store.home_jobs()})
            if parts == ['ask', 'clear'] and method == 'POST': return self.reply(200, store.clear_ask())
            if parts == ['runners'] and method == 'GET':
                return self.reply(200, store.runners(refresh='refresh=1' in urlsplit(self.path).query.split('&')))
            if parts == ['settings'] and method == 'POST':
                try: body = self.cradle_body(raw, length)
                except cradle.CradleError: raise cradle.CradleError(400, 'AI 設置的要求格式不正確。') from None
                return self.reply(200, store.set_runner(body))
            if parts == ['jobs']:
                if method == 'GET': return self.reply(200, store.summaries())
                body = self.cradle_body(raw, length)
                is_ask = isinstance(body, dict) and body.get('kind') == 'ask'
                is_ingest = isinstance(body, dict) and body.get('kind') == 'ingest'
                is_think = isinstance(body, dict) and body.get('kind') == 'home_think'
                return self.reply(202, store.create(body))
            if len(parts) >= 2 and parts[0] == 'jobs' and re.fullmatch(r'CJ-\d{8}-\d{4}', parts[1]):
                job_id, action = parts[1], '/'.join(parts[2:])
                status = store.status(job_id)
                if status is None:
                    if method == 'POST' and action == 'cancel' and job_id in getattr(store, 'removed_asks', ()):
                        return self.reply(200, {'job':None})
                    return self.reply(404, missing)
                is_ask = status.get('kind') == 'ask'
                is_ingest = status.get('kind') in {'ingest', 'home_think'}
                is_think = status.get('kind') == 'home_think'
                if is_ingest: missing = {'error':'沒有此操作。'}
                if method == 'GET' and action == '': return self.reply(200, status)
                if method == 'GET' and action == 'draft':
                    draft = store.draft(job_id)
                    return self.reply(200, draft) if draft else self.reply(404, missing)
                if method == 'POST' and action == 'retry':
                    if is_ingest and length:
                        return self.reply(200, store.retry(job_id, self.cradle_body(raw, length)))
                    return self.reply(200, store.retry(job_id))
                if method == 'POST' and action == 'cancel': return self.reply(200, store.cancel(job_id))
                if method == 'POST' and action == 'answer' and is_ingest: return self.reply(200, store.answer(job_id, self.cradle_body(raw, length)))
                if method == 'POST' and action == 'clear' and is_ingest:
                    if length > 16384: raise cradle.CradleError(400, '清除要求格式不正確。')
                    return self.reply(200, store.clear(job_id))
        except cradle.CradleError as error:
            message = error.message
            if is_ask:
                message = message.replace('孕育工作', '快答').replace('孕育', '作答').replace('搖籃', '背景工作')
            elif is_think:
                message = message.replace('孕育工作', '工作').replace('孕育', '深入想').replace('搖籃', '背景工作')
            elif is_ingest:
                message = message.replace('孕育工作', '工作').replace('孕育', '存入').replace('搖籃', '背景工作')
            return self.reply(error.status, {'error':message})
        except (ValueError, OSError):
            return self.reply(500, {'error':'快答的資料夾無法使用。' if is_ask else '深入想的資料夾無法使用。' if is_think else '存入工作的資料夾無法使用。' if is_ingest else '孕育工作的資料夾無法使用，沒有開始孕育。'})
        return self.reply(404, missing)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == '/api/inbox-image': return self.inbox_image()
        if path == '/api/inbox-text': return self.inbox_text()
        if path.startswith('/api/cradle/'): return self.cradle_request('POST', path)
        if path == '/api/refresh-jobs':
            if not self.allowed_preference_request():
                return self.reply(403, {'error':'此同步收據只供目前本機閱讀服務使用。'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if length < 1 or length > 128:
                    raise ValueError('Invalid reader refresh receipt')
                value = json.loads(self.rfile.read(length).decode('utf-8'))
                job_id = value.get('job_id') if isinstance(value, dict) else None
                if not isinstance(job_id, str) or not _REFRESH_JOB_ID.fullmatch(job_id):
                    raise ValueError('Invalid reader refresh receipt')
                receipt, created = self.server.submit_refresh_job(job_id)
            except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
                return self.reply(400, {'error':'同步收據無效，沒有開始新的同步。'})
            self.server.last_active = time.monotonic()
            if not created:
                return self.reply(202, receipt)
            # This handler owns the accepted job.  ThreadingHTTPServer can
            # still answer receipt polls after a deliberately short client
            # request times out, without another worker or duplicate build.
            self.server._run_refresh_job(job_id)
            return self.reply(200, self.server.refresh_job(job_id) or {'job_id':job_id, 'status':'unknown'})
        if path == '/api/preferences':
            if not self.allowed_preference_request():
                return self.reply(403, {'error':'此設定只供目前本機星雲使用。'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if length < 1 or length > 1024: raise ValueError("Invalid reader preferences")
                value = json.loads(self.rfile.read(length).decode('utf-8'))
                if not self.server.begin_write():
                    return self.reply(409, {'error':'閱讀服務正在安全接替，沒有寫入偏好設定。'})
                try:
                    saved = save_preferences(self.server.vault, value)
                finally:
                    self.server.end_write()
            except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError, OSError):
                return self.reply(400, {'error':'星雲偏好格式不正確，原有設定沒有改動。'})
            self.server.last_active = time.monotonic()
            return self.reply(200, {'preferences': saved})
        if path == '/api/constellations':
            if not self.allowed_preference_request():
                return self.reply(403, {'error':'星座只供目前本機星雲使用。'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if length > nebula.CONSTELLATION_LIMITS['bytes']:
                    return self.reply(413, {'error':'星座資料太大，原有內容沒有改動。'})
                if length < 1 or not self.headers.get('Content-Type', '').startswith('application/json'): raise ValueError("Invalid constellations")
                value = json.loads(self.rfile.read(length).decode('utf-8'))
                if not self.server.begin_write():
                    return self.reply(409, {'error':'閱讀服務正在安全接替，沒有寫入星座。'})
                try:
                    saved = save_constellations(self.server.vault, value)
                finally:
                    self.server.end_write()
            except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError, OSError):
                return self.reply(400, {'error':'星座格式不正確，原有內容沒有改動。'})
            self.server.last_active = time.monotonic()
            return self.reply(200, {'constellations': saved['constellations'], 'limits': nebula.CONSTELLATION_LIMITS})
        if path == '/api/handoff':
            # Keep the auth test adjacent to this destructive lifecycle action:
            # same origin and a token injected only into the current page.
            if not self.allowed_lifecycle_request():
                return self.reply(403, {'error':'閱讀服務接替只供目前本機星雲頁面使用。'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if length < 1 or length > 256: raise ValueError("Invalid reader handoff")
                value = json.loads(self.rfile.read(length).decode('utf-8'))
                target_generation = value.get('generation') if isinstance(value, dict) else None
                if not isinstance(target_generation, str) or not is_newer_generation(target_generation):
                    raise ValueError("Invalid reader handoff")
            except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
                return self.reply(400, {'error':'閱讀服務接替要求無效，原有服務仍在運作。'})
            if not self.server.begin_handoff():
                return self.reply(409, {'error':'閱讀服務已在接替中，沒有新增寫入。'})
            return self.reply(200, {'status':'retiring', 'generation':SERVICE_GENERATION})
        if (not self.allowed_request() or self.headers.get('Origin') != self.server.origin
                or not secrets.compare_digest(self.headers.get('X-Nebula-Token', ''), self.server.token)):
            return self.reply(403, {'error':'請由知識星雲頁面使用同步按鈕。'})
        if path != '/api/refresh': return self.reply(404, {'error':'沒有此操作。'})
        if not self.server.begin_write(): return self.reply(409, {'error':'另一個同步正在進行或服務正在安全接替，請稍後再試。'})
        self.server.last_active = time.monotonic()
        try:
            return self.reply(200, self.server.refresh_projections())
        except ProjectionPaused as paused:
            # 409 with an ``error`` sentence: the page shows exactly that text (a refused sync, not a connection fault).
            return self.reply(409, {'error':paused.guard['notice'], 'projection_paused':True,
                                    'reason':paused.guard['reason'], 'files':paused.guard['files']})
        except (ValueError, OSError, KeyError, TypeError) as error:
            self.server.update_error = True
            self.server.error_reason = error_reason(error)
            return self.reply(422, {'error':self.server.error_reason or '同步未完成：資料正在修改或格式有問題。原有星雲已保留，請稍後再試。'})
        finally:
            self.server.last_active = time.monotonic()
            self.server.end_write()

    def save_inbox(self, data, suffix, kind):
        relative = '.reader-runtime/inbox/' + date.today().isoformat() + '-' + hashlib.sha256(data).hexdigest()[:12] + '.' + suffix
        def safe_path():
            path = nebula.inside(self.server.root, relative)
            for part in (self.server.root/'.reader-runtime', path.parent, path):
                try: st = part.lstat()
                except FileNotFoundError: continue
                if stat.S_ISLNK(st.st_mode) or getattr(st, 'st_file_attributes', 0) & 0x400: raise ValueError('Link/junction paths are not supported')
            return path
        with self.server.lifecycle_lock:
            if self.server.retiring: return self.reply(409, {'error':'閱讀服務正在安全接替，' + kind + '沒有存入。'})
            try:
                with self.server.inbox_lock:
                    target = safe_path()
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target = safe_path()
                    if not target.exists():
                        temp = target.parent / ('.image-' + secrets.token_hex(8) + '.tmp')
                        try:
                            with temp.open('xb') as handle:
                                handle.write(data); handle.flush(); os.fsync(handle.fileno())
                            atomic_replace(temp, target, check=safe_path)
                        finally:
                            if temp.exists(): temp.unlink()
            except (ValueError, OSError):
                return self.reply(400, {'error':kind + '資料夾無法使用，' + kind + '沒有存入。'})
        self.server.last_active = time.monotonic()
        return self.reply(200, {'path':relative, 'bytes':len(data)})

    def inbox_text(self):
        if not self.allowed_lifecycle_request():
            return self.reply(403, {'error':'這頁與閱讀服務的連線已過期，文字沒有存入。'})
        self.server.last_active = time.monotonic()
        raw_length = self.headers.get('Content-Length', '')
        if not re.fullmatch(r'[0-9]+', raw_length):
            self.close_connection = True
            return self.reply(400, {'error':'文字長度不正確，沒有存入。'})
        length = int(raw_length)
        if length > 1048576:
            self.close_connection = True
            return self.reply(413, {'error':'文字超過 1 MB，沒有存入。'})
        data = self.rfile.read(length)
        try:
            if len(data) != length or not data.decode('utf-8').strip(): raise ValueError()
        except (ValueError, UnicodeDecodeError):
            return self.reply(400, {'error':'文字為空或格式不正確，沒有存入。'})
        return self.save_inbox(data, 'txt', '文字')

    def inbox_image(self):
        limit = 25 * 1024 * 1024
        try:
            raw_length = self.headers.get('Content-Length')
            if raw_length is None or not re.fullmatch(r'[0-9]+', raw_length): raise ValueError()
            length = int(raw_length)
        except ValueError:
            self.close_connection = True
            return self.reply(400, {'error':'圖片長度不正確，沒有存入。'})
        allowed = self.allowed_lifecycle_request()
        if not allowed:
            return self.reply(403, {'error':'這頁與閱讀服務的連線已過期，圖片沒有存入。請重新載入這頁再試。'})
        if length > limit:
            self.close_connection = True
            return self.reply(413, {'error':'圖片超過 25 MB，沒有存入。請先縮小再試。'})
        chunks, remaining = [], length
        while remaining:
            chunk = self.rfile.read(min(remaining, 65536))
            if not chunk: break
            chunks.append(chunk)
            remaining -= len(chunk)
        if remaining or not length: return self.reply(400, {'error':'圖片長度不正確，沒有存入。'})
        data = b''.join(chunks)
        suffix = 'png' if data.startswith(b'\x89PNG\r\n\x1a\n') else 'jpg' if data.startswith(b'\xff\xd8\xff') else 'webp' if data[:4] == b'RIFF' and data[8:12] == b'WEBP' else ''
        if not suffix: return self.reply(415, {'error':'這個檔案不是 PNG、JPEG 或 WebP 圖片，沒有存入。'})
        return self.save_inbox(data, suffix, '圖片')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--idle-seconds', type=int, default=180)
    parser.add_argument('--page', choices=('nebula', 'home'), default='nebula')
    parser.add_argument('--require-generation', default='')
    args = parser.parse_args()
    root = nebula.plain(args.root.absolute()).resolve()
    try:
        bind_process_vault(root)
    except WorkspacePathError as exc:
        raise SystemExit(str(exc)) from exc
    identity = hashlib.sha256(str(root).casefold().encode()).hexdigest()[:20]
    config = json.loads((root / 'brain.json').read_text(encoding='utf-8-sig'))
    vault = nebula.vault_path(root, config.get('vault', 'knowledge-base-vault'))
    nebula_page = vault / 'outcome-pages' / 'nebula.html'
    local_open = build_opener(ProxyHandler({})).open
    def existing_reader():
        def probe(origin, timeout):
            try:
                with local_open(origin+'/api/status', timeout=timeout) as response:
                    return json.load(response)
            except (OSError, HTTPException, ValueError, json.JSONDecodeError):
                return None
        return find_reader_state(identity, probe, timeout=.3)

    origin, current = existing_reader()
    if current is not None:
        if current.get('generation') != SERVICE_GENERATION:
            raise SystemExit('現有閱讀服務屬較舊版本，不能安全自動接替；請先由已授權的工作區助手完成遷移。')
        if current.get('retiring'):
            raise SystemExit('同一工作區的閱讀服務正在安全接替；請稍候並重用已驗證的本機網址。')
        url = (origin + '/index.html#prompts' if args.page == 'home'
               else origin + '/' + quote(nebula_page.relative_to(root).as_posix(), safe='/'))
        if not args.no_browser: webbrowser.open(url)
        print(json.dumps({'status':'already-running','url':url}), flush=True)
        return 0

    # This lease is held by the server, never by the spawning opener.  A
    # concurrent direct launch therefore cannot bind a second fallback port.
    lease = ReaderLease(root, 'service')
    if not lease.acquire():
        raise SystemExit('同一工作區的閱讀服務正在啟動；請稍候並重用已驗證的本機網址。')
    try:
        origin, current = existing_reader()
        if current is not None:
            if current.get('generation') != SERVICE_GENERATION:
                raise SystemExit('現有閱讀服務屬較舊版本，不能安全自動接替；請先由已授權的工作區助手完成遷移。')
            if current.get('retiring'):
                raise SystemExit('同一工作區的閱讀服務正在安全接替；請稍候並重用已驗證的本機網址。')
            url = (origin + '/index.html#prompts' if args.page == 'home'
                   else origin + '/' + quote(nebula_page.relative_to(root).as_posix(), safe='/'))
            print(json.dumps({'status':'already-running','url':url}), flush=True)
            return 0
        for port in candidate_ports(identity):
            try: server = NebulaServer(root, port, args.idle_seconds)
            except OSError: continue
            failure: list = []
            try:
                url = server.home_url if args.page == 'home' else server.page_url
                def announce():
                    ready = {'status':'ready','url':url}
                    if server.projection_pause: ready.update(projection_paused=True, reason=server.projection_pause['reason'])
                    print(json.dumps(ready), flush=True)
                # Not released through the gate yet: serve the existing pages, rebuild nothing.  With no page to serve yet (a new
                # workspace) the first build still comes before any request; otherwise the existing pages are served while it runs,
                # so the browser opens at once and the open page reloads itself if the rebuild changes it (its revision check).
                if server.page.is_file():
                    failure = server.start_initial_refresh(announce)
                else:
                    server.initial_refresh()
                    announce()
                if not args.no_browser: webbrowser.open(url)
                # Initial projection work can take longer than a deliberately
                # short test idle period.  Start the inactivity clock only once
                # the loopback endpoint can actually accept its first request.
                server.last_active = time.monotonic()
                server.serve_until_idle()
            finally: server.server_close()
            if failure: raise failure[0]  # the same record and notice as a cold start that failed before serving
            return 0
    finally:
        lease.release()
    raise SystemExit('本機連線無法啟動，請稍後重試。')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        # A windowless launch has no console: keep the cause so the workspace assistant can diagnose it.
        try:
            import sys, traceback
            log = Path(__file__).resolve().parents[1] / '.reader-runtime' / 'last-error.log'
            log.parent.mkdir(exist_ok=True)
            log.write_text(time.strftime('%Y-%m-%d %H:%M:%S') + '\n' + ' '.join(sys.argv) + '\n' + traceback.format_exc(), encoding='utf-8')
        except Exception:
            pass
        if os.name == 'nt':
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, '知識星雲未能開啟。原有筆記沒有改動，請交由 工作區助手檢查本機資料與連線。', '知識星雲', 16)
        raise


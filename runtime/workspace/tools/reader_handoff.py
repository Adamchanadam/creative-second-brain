"""Retire a workspace reader through its authenticated lifecycle endpoint."""
from __future__ import annotations

import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

from reader_port_policy import find_reader_state
from reader_service_lease import ReaderLease


class ReaderStopError(ValueError):
    """The reader or another updater did not leave within the wait."""


def _request(url, *, data=None, headers=None, timeout=2):
    request = Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=timeout) as response:
            return int(response.status), response.read()
    except HTTPException as error:
        raise URLError(error) from error


def _page_token(origin, cfg):
    page = Path(str(cfg["vault"])) / "outcome-pages" / "nebula.html"
    _, body = _request(origin + "/" + quote(page.as_posix(), safe="/"), timeout=5)
    match = re.search(r"const LOCAL_SYNC=(\{.*?\});", body.decode("utf-8"), re.S)
    if not match:
        raise ValueError("current reader service did not issue a local sync token")
    token = json.loads(match.group(1)).get("token")
    if not isinstance(token, str) or not token:
        raise ValueError("current reader service token is invalid")
    return token


def request_retirement(origin, cfg, generation, *, page_token=None, request=None, request_seconds=20):
    """Ask once; false denotes a transport race, and 409 means already retiring."""
    page_token = page_token or _page_token
    request = request or _request
    try:
        token = page_token(origin, cfg)
        _, body = request(origin + "/api/handoff", data=json.dumps({"generation": generation}).encode("utf-8"),
                          headers={"Origin": origin, "X-Nebula-Token": token, "Content-Type": "application/json"},
                          timeout=request_seconds)
        result = json.loads(body.decode("utf-8"))
        if not isinstance(result, dict) or result.get("status") != "retiring":
            raise ValueError("reader handoff was not accepted")
        return True
    except HTTPError as error:
        if error.code == 409:
            return True
        if error.code in {404, 405}:
            raise ValueError("existing reader is an older generation without safe handoff; close it through an authorized migration, then retry") from error
        raise ValueError("existing reader did not accept authenticated handoff: HTTP " + str(error.code)) from error
    except (URLError, OSError):
        return False
    except (ValueError, json.JSONDecodeError) as error:
        raise ValueError("existing reader did not complete safe handoff: " + str(error)) from error


def find_running(root):
    identity = hashlib.sha256(str(Path(root).resolve()).casefold().encode()).hexdigest()[:20]
    def probe(origin, timeout):
        try:
            status, body = _request(origin + "/api/status", timeout=timeout)
            return json.loads(body.decode("utf-8")) if status == 200 else None
        except (HTTPError, URLError, OSError, ValueError, UnicodeError):
            return None
    return find_reader_state(identity, probe, timeout=.5)


def hold_reader_stopped(root, vault, *, wait_seconds, request_seconds=120):
    root = Path(root).resolve()
    vault = Path(vault)
    if vault.is_absolute():
        vault = vault.resolve().relative_to(root)
    deadline = time.monotonic() + wait_seconds
    lease = ReaderLease(root, "service")
    requested = False
    refusal = None
    try:
        while True:
            # Every status question restarts a reader's idle clock: once it was asked to leave, watch only its lease.
            origin, state = (None, None) if requested else find_running(root)
            if state is not None and state.get("retiring"):
                requested = True
            elif state is not None:
                try:
                    generation = state.get("generation")
                    match = re.fullmatch(r"knowledge-nebula-server-v([1-9]\d*)", generation) if isinstance(generation, str) else None
                    if not match:
                        raise ValueError("existing reader has an unsupported generation identity")
                    requested = request_retirement(origin, {"vault": vault},
                                                   "knowledge-nebula-server-v" + str(int(match.group(1)) + 1),
                                                   request_seconds=request_seconds)
                    if requested:  # the request may have waited for a running rebuild; the exit is only starting now
                        deadline = max(deadline, time.monotonic() + wait_seconds)
                except ValueError as error:
                    refusal = str(error)
                    requested = True
            if lease.acquire():
                _, still_running = find_running(root)
                if still_running is None:
                    return lease
                lease.release()
            if time.monotonic() >= deadline:
                message = "reader service or another update is still running; close the nebula page and retry after about three minutes"
                if refusal:
                    message += ": " + refusal
                raise ReaderStopError(message)
            time.sleep(.25)
    except BaseException:
        lease.release()
        raise

"""MCP stdio endpoint for checking the draft of one bound ingest job."""
from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
import sys

import ingest_rail
from workspace_paths import bind_process_vault

MAX_DRAFT = 4 * 1024 * 1024
TOOL = {"name": "check_draft", "description": "Check this job's draft_plan.json.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}


def plain_chain(root, path):
    """Reject links and junctions along a path inside the workspace."""
    root, path = Path(os.path.abspath(root)), Path(os.path.abspath(path))
    parts = path.relative_to(root).parts
    current = root
    for part in (None, *parts):
        if part is not None:
            current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("links are not allowed")


def check(root, job_id, run, target, python, mode="plan", image=None):
    try:
        root, run, target = (Path(os.path.abspath(p)) for p in (root, run, target))
        if mode in {"image", "attach"}:
            from image_source_contract import inspect_image, validate_visual_analysis
            image = Path(os.path.abspath(image))
            plain_chain(root, image)
            draft = run / "draft_plan.json"
            plain_chain(root, draft)
            with draft.open("rb") as stream:
                raw = stream.read(MAX_DRAFT + 1)
            if len(raw) > MAX_DRAFT:
                raise ValueError("draft exceeds 4 MB")
            data = json.loads(raw.decode("utf-8-sig"))
            if mode == "image":
                seen = inspect_image(image)
                issues = validate_visual_analysis(data.get("image_analysis") or data, expected_image_sha256=seen.sha256,
                                                  expected_width=seen.width, expected_height=seen.height)
            else:
                context = ingest_rail.source_attachment_context(root, job_id)
                _, seen = ingest_rail.source_attachment_image(root, image)
                issues = ingest_rail.source_attachment_response_issues(data, seen, context["knowledge_points"])
            return {"status": "failed" if issues else "passed",
                    "errors": [f"{item.get('code')}: {item.get('message')}" for item in issues], "related_candidates": []}
        if mode != "plan":
            raise ValueError("invalid check mode")
        job_file = ingest_rail.worker.job_file(root, job_id)
        plain_chain(root, job_file)
        job = json.loads(job_file.read_text(encoding="utf-8"))
        if job.get("job_id") != job_id or not isinstance(job.get("package_dir"), str):
            raise ValueError("job identity is invalid")
        package = Path(os.path.abspath(root / job["package_dir"]))
        plain_chain(root, package / "input_bundle.json")
        expected = package / ingest_rail.WORK_ORDER_DIR / ingest_rail.DRAFT_PLAN_FILE
        if target != expected:
            raise ValueError("draft does not belong to this job")
        plain_chain(root, target)
        if target.exists() and target.stat().st_nlink > 1:
            raise ValueError("hard-linked draft is not allowed")
        ingest_rail.paths(root, job_id)
        draft = run / "draft_plan.json"
        plain_chain(root, draft)
        with draft.open("rb") as stream:
            raw = stream.read(MAX_DRAFT + 1)
        if len(raw) > MAX_DRAFT:
            raise ValueError("draft exceeds 4 MB")
        json.loads(raw.decode("utf-8-sig"))
        target.write_bytes(raw)
        command = [str(python), "-X", "utf8", "-B", str(root / "tools" / "ingest_rail.py"), "--root", str(root),
                   "check-plan", "--job-id", job_id, "--response-file", target.relative_to(root).as_posix()]
        completed = subprocess.run(command, cwd=root, stdin=subprocess.DEVNULL, capture_output=True,
                                   encoding="utf-8", errors="replace", timeout=300,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        result = json.loads(completed.stdout)
        if not isinstance(result, dict) or result.get("status") not in {"passed", "failed"}:
            raise ValueError("invalid check result")
        return {"status": result["status"], "errors": result.get("errors") or [],
                "related_candidates": result.get("related_candidates") or []}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as error:
        return {"status": "failed", "errors": [f"{type(error).__name__}: {str(error)[:300]}"],
                "related_candidates": []}


def serve(root, job_id, run, target, python, input_stream=None, output_stream=None, mode="plan", image=None):
    bind_process_vault(Path(root))
    source = input_stream or sys.stdin.buffer
    sink = output_stream or sys.stdout.buffer
    for line in source:
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or "id" not in request:
                continue
            method, params = request.get("method"), request.get("params", {})
            reply = {"jsonrpc": "2.0", "id": request["id"]}
            if method == "initialize" and isinstance(params, dict):
                reply["result"] = {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                                   "capabilities": {"tools": {}}, "serverInfo": {"name": "brain", "version": "1"}}
            elif method == "tools/list":
                reply["result"] = {"tools": [TOOL]}
            elif method == "ping":
                reply["result"] = {}
            elif method == "tools/call" and isinstance(params, dict) and params.get("name") == "check_draft":
                if params.get("arguments") not in (None, {}):  # clients also send their own protocol fields (for example _meta)
                    result = {"status": "failed", "errors": ["check_draft accepts no arguments"], "related_candidates": []}
                    is_error = True
                else:
                    result = check(root, job_id, run, target, python, mode, image)
                    is_error = False
                reply["result"] = {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": is_error}
            else:
                reply["error"] = {"code": -32601, "message": "unsupported"}
            sink.write((json.dumps(reply, ensure_ascii=False) + "\n").encode("utf-8"))
            sink.flush()
        except (ValueError, TypeError):
            continue


if __name__ == "__main__":
    if len(sys.argv) not in (6, 8):
        raise SystemExit("expected workspace, job id, run, draft path and Python executable")
    serve(*sys.argv[1:6], **({"mode": sys.argv[6], "image": sys.argv[7]} if len(sys.argv) == 8 else {}))

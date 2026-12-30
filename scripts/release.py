"""Local release acceptance and source placement. Run with --help for usage."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

MARKER = ".release-run"
MARKER_TEXT = "creative-second-brain release run v1\n"
TIMEOUT = 60 * 60  # only ends a test that hangs: Windows may run a background program at a quarter of its speed
EXCLUDED = {  # test filename: reason
    "test_nebula.py": "needs a library that already holds articles; run by hand with --real-root",
    "test_nebula_natural_load.cjs": "compares the shaders with an older copy given by hand; test_nebula_behaviour.cjs checks the behaviour",
}
ALONE = {"test_reader_opening.py", "test_knowledge_cradle_page.py"}
LONG = {"test_candidate_identity.py", "test_workspace_management.py",
        "test_knowledge_cradle.py", "test_update_lifecycle.py", "test_candidate.py"}
ARGUMENTS = {
    "test_candidate_identity.py": ["--work-root", "{work}/d"],
    "test_update_lifecycle.py": ["--work-root", "{work}/d", "--package", "{package}"],
    "test_workspace_management.py": ["--work-root", "{work}/d", "--package", "{package}"],
    "test_custom_vault_direct_rail.py": ["--package", "{package}", "--work-root", "{work}/d"],
    "test_research_lanes.py": ["--work-root", "{work}/d", "--package", "{package}"],
    "test_public_index_contract.py": ["--delivery", "{delivery}", "--temp-root", "{work}/d"],
    "test_runtime_portability_parity.py": ["--workspace", "{workspace}"],
    "test_ingest_rail_contract.py": ["--work-root", "{long_root}"],
    "test_brain_update.py": ["--work-root", "{work}/d", "--package", "{package}", "--legacy-package", "{oldest_release}"],
    "test_previous_release_upgrade.py": ["--work-root", "{work}/d", "--package", "{package}", "--legacy-package", "{previous_release}"],
    "test_delivery.py": ["--delivery", "{delivery}", "--work-root", "{work}/d"],
    "test_installation.py": ["--work-root", "{work}/d", "--package", "{package}"],
    "test_install_contract.py": ["--delivery", "{delivery}", "--work-root", "{work}/d", "--venv-python", "{python}"],
    "test_research_integrity.py": ["--workspace", "{workspace}"],
    "test_nebula_preferences.py": ["--tools", "{source}/runtime/workspace/tools", "--scratch", "{work}/d"],
    "test_candidate.py": ["--work-root", "{work}/d", "--package", "{package}"],
    "test_reader_opening.py": ["--work-root", "{work}/d", "--package", "{package}"],
    "test_shared_surface_sync.py": ["--work-root", "{work}/d"],
    "test_all_entries.py": ["--work-root", "{work}/d", "--package", "{package}"],
    "test_build_delivery_status.py": ["--temp-root", "{work}/d"],
    "test_prompt_parity.py": ["--work-root", "{work}/d"],
    "test_delivery_external_proofs.py": ["--delivery", "{delivery}", "--work-root", "{work}/d"],
    "test_candidate_local_paths.py": ["--delivery", "{delivery}"],
    "test_install_prompt_contract.py": ["--delivery", "{delivery}"],
    "test_ops_home_projection.py": ["--workspace", "{workspace}"],
}
LONG_ROOT = 57  # characters: the longest folder the ingest contract is checked in, whatever the output folder is
PARTS = ("1,2,4,16", "3,5,7,14,17", "6,8,9,15,18", "10,11,12,13,19,20")
ACTIVE_RUNS = []


def lock_marker(path: Path, create: bool = False):
    plain(path)
    stream = path.open("x+b" if create else "r+b")
    try:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return stream
    except OSError:
        stream.close()
        raise ValueError(f"release run is in use: {path.parent}")


def link(path: Path) -> bool:
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def plain(path: Path) -> None:
    for item in (path, *path.parents):
        if item.exists() or item.is_symlink():
            if link(item):
                raise ValueError(f"link or junction is not allowed: {item}")


def plain_tree(root: Path) -> None:
    plain(root)
    def fail(error):
        raise error
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=fail):
        for name in dirs + files:
            path = Path(directory) / name
            if link(path):
                raise ValueError(f"link or junction is not allowed: {path}")


def cleanup(output: Path, run: Path, version: str, marker_stream) -> None:
    work = run / "w"
    if not work.exists() and not work.is_symlink():
        return
    plain(run)
    marker = run / MARKER
    plain(marker)
    marker_stream.seek(0)
    if marker_stream.read().decode("utf-8") != MARKER_TEXT:
        raise ValueError(f"invalid release marker: {run}")
    if not re.fullmatch(re.escape(version) + r"-\d{2,}", run.name):
        raise ValueError(f"invalid release folder: {run}")
    if work.resolve() != (output.resolve() / run.name / "w"):
        raise ValueError(f"invalid work path: {work}")
    plain_tree(work)
    shutil.rmtree(work)


def files(root: Path) -> dict[str, Path]:
    plain(root)
    result = {}
    def fail(error):
        raise error
    for directory, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        dirs[:] = [name for name in dirs if name not in {".git", "__pycache__"}]
        for name in dirs + names:
            path = Path(directory) / name
            if name.endswith(".pyc"):
                continue
            if link(path):
                raise ValueError(f"link or junction is not allowed: {path}")
            if path.is_file():
                result[path.relative_to(root).as_posix()] = path
    return result


def digest(path: Path | None) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path else None


def place(source: Path, destination: Path, base: Path, apply: bool) -> int:
    for path in (source, destination, base):
        if not path.is_dir():
            raise ValueError(f"folder missing: {path}")
        plain(path)
    source, destination, base = (p.resolve() for p in (source, destination, base))
    for a, b in ((source, destination), (base, destination)):
        if a == b or a in b.parents or b in a.parents:
            raise ValueError("source, base and destination must not overlap")
    if not ((destination / "profiles/profiles.json").is_file() or (destination / ".git").exists()):
        raise ValueError("destination is not a product folder or repository")
    src, dst, old = files(source), files(destination), files(base)
    drift = sorted(p for p in dst.keys() | old.keys() if digest(dst.get(p)) != digest(old.get(p)))
    changes = sorted(p for p in src.keys() | dst.keys() if digest(src.get(p)) != digest(dst.get(p)))
    print(json.dumps({"changes": changes, "destination_changed": drift}, ensure_ascii=False, indent=2))
    if drift:
        return 1
    if apply:
        for name in changes:
            target = destination / name
            if name not in src:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src[name], target)
        actual = files(destination)
        if set(actual) != set(src) or any(digest(actual[p]) != digest(src[p]) for p in src):
            raise ValueError("destination readback differs from source")
        print("destination readback passed")
    return 0


def vault_words(source: Path, vault: Path) -> set[str]:
    tools = source / "runtime/workspace/tools"
    sys.path.insert(0, str(tools))
    import obsidian_vault_adapter as adapter
    from outcome_page_generator import read_markdown_record
    rows = [row for _, row in adapter.read_source_registry_rows(vault)]
    rows += [row for _, row in adapter.read_jsonl_rows(adapter.knowledge_point_registry_file(vault))]
    notes = [p for name in ("concepts", "thinking", "sources") for p in (vault / name).rglob("*.md")]
    words = {p.stem for p in notes}
    for path in notes:
        fields, body = read_markdown_record(path)
        rows.append(fields)
        words.update(re.findall(r"https?://[^\s)>]+", body))
        words.update(re.findall(r"\[\[([^\]|#]+)", body))
    for row in rows:
        for key in ("title", "source_title", "knowledge_point", "source_url", "canonical_url", "author"):
            value = row.get(key)
            values = value if isinstance(value, list) else [value]
            words.update(item.strip().rstrip("。.；;") for item in values if isinstance(item, str) and item.strip())
    words = {w for w in words if len(w) >= 5 and not re.fullmatch(r"https?://[^/]+/?", w)}
    if len(words) < 100:
        raise ValueError(f"vault contains only {len(words)} usable words; scan proves nothing")
    return words


def readable(path: Path) -> tuple[str, str]:
    """The whole text for words, and the text for patterns: of a binary file only its readable runs, because compressed bytes spell short names by chance."""
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        data = data.decode("utf-16", "ignore").encode("utf-8")
    text = data.decode("utf-8", "ignore")
    return text, "\n".join(run.decode("ascii") for run in re.findall(rb"[\x20-\x7e]{8,}", data)) if b"\0" in data else text


def scan(source: Path, root: Path, config: dict) -> None:
    """Private content (words, vault, private_patterns) has no exception per file: only "allowed": {"*": ...} applies to it."""
    words = set(config.get("words", []))
    if config.get("vault"):
        words.update(vault_words(source, Path(config["vault"])))
    private = [re.compile(p, re.IGNORECASE) for p in config.get("private_patterns", [])]
    patterns = [re.compile(p, re.IGNORECASE) for p in config.get("patterns", [])]
    allowed = config.get("allowed", {})
    hits = []
    for relative, path in sorted(files(root).items()):
        text, data = readable(path)
        for phrase in allowed.get("*", []):
            text, data = text.replace(phrase, ""), data.replace(phrase, "")
        hits += [(relative, pattern.pattern) for pattern in private if pattern.search(data)]
        hits += [(relative, word) for word in sorted(words) if word and word in text]
        for phrase in allowed.get(relative, []):
            data = data.replace(phrase, "")
        hits += [(relative, pattern.pattern) for pattern in patterns if pattern.search(data)]
    if hits:
        raise ValueError("private terms found: " + json.dumps(hits, ensure_ascii=False))


def short_name(name: str) -> str:
    """Folder name of one step. Short, because nested tests come close to the Windows limit of 256 characters."""
    return hashlib.sha256(name.encode()).hexdigest()[:5]


def execute(name: str, command: list[str], work: Path, logs: Path, extra: dict) -> tuple[str, str, float]:
    start = time.monotonic()
    directory = work / short_name(name)
    directory.mkdir(parents=True)
    temporary = directory / "t"
    temporary.mkdir()
    if name in {"test_build_delivery_status.py", "test_public_index_contract.py"}:
        (directory / "d").mkdir()
    log = logs / name
    log.mkdir(parents=True)
    env = os.environ.copy()
    env.update({"TEMP": str(temporary), "TMP": str(temporary), "BRAIN_TEST_TMPDIR": str(temporary),
                "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "BRAIN_TEST_PYTHON": sys.executable})
    if extra.get("node_modules"):
        env["NODE_PATH"] = extra["node_modules"]
        env["NEBULA_PLAYWRIGHT"] = str(Path(extra["node_modules"]) / "playwright")
    try:
        result = subprocess.run(command, cwd=directory, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=TIMEOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        (log / "stdout.log").write_bytes(result.stdout)
        (log / "stderr.log").write_bytes(result.stderr)
        status = "passed" if result.returncode == 0 else "failed"
    except (OSError, subprocess.TimeoutExpired) as error:
        (log / "error.log").write_text(str(error), encoding="utf-8")
        status = "failed"
    return name, status, time.monotonic() - start


def use_ready_python(config: dict) -> int | None:
    """Stops before any test when this Python lacks the locked packages; hands over to the local file's "python" when it names another one."""
    from check_environment import check as environment
    handed_over = os.environ.pop("BRAIN_RELEASE_HANDED_OVER", None)  # not for the tests started from here
    errors = environment()["errors"]
    if not errors:
        return None
    wanted = config.get("python")
    if wanted and not handed_over:  # once: a launcher never reports the path it was started by
        return subprocess.run([wanted, "-B", *sys.argv], env={**os.environ, "BRAIN_RELEASE_HANDED_OVER": "1"}, stdout=sys.stdout, stderr=sys.stderr,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
    raise ValueError(f"{sys.executable} cannot run the tests ({'; '.join(errors)}); set \"python\" in the local file to a virtual environment with runtime/workspace/requirements.txt installed")


def check(source: Path, version: str, local: Path, output: Path) -> int:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", version):
        raise ValueError("invalid version")
    source = source.resolve()
    profile = json.loads((source / "profiles/profiles.json").read_text(encoding="utf-8"))
    if profile.get("version") != version:
        raise ValueError("version does not match candidate")
    local = local.resolve()
    config = json.loads(local.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("local file must contain an object")
    for key in ("patterns", "private_patterns", "words"):
        value = config.get(key, [])
        if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
            raise ValueError(f"local {key} must be a list of nonempty strings")
    for pattern in config.get("patterns", []) + config.get("private_patterns", []):
        re.compile(pattern)
    allowed = config.get("allowed", {})
    if not isinstance(allowed, dict) or any(not isinstance(key, str) or not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value) for key, value in allowed.items()):
        raise ValueError("local allowed must map paths to lists of nonempty phrases")
    for key in ("vault", "previous_release", "oldest_release", "node_modules"):
        if key in config:
            if not isinstance(config[key], str) or not config[key]:
                raise ValueError(f"local {key} must be a folder path")
            value = Path(config[key])
            config[key] = str((value if value.is_absolute() else local.parent / value).resolve())
    if "python" in config:
        if not isinstance(config["python"], str) or not (local.parent / config["python"]).is_file():
            raise ValueError("local python must be the path of an existing interpreter")
        config["python"] = os.path.abspath(local.parent / config["python"])  # not resolve(): it would leave the virtual environment
    handed_over = use_ready_python(config)
    if handed_over is not None:
        return handed_over
    output = output.absolute()
    plain(output)
    output = output.resolve()
    if output == source or output in source.parents or source in output.parents:
        raise ValueError("output must not overlap source")
    output.mkdir(parents=True, exist_ok=True)
    for previous in sorted(output.iterdir()):
        if re.fullmatch(re.escape(version) + r"-\d{2,}", previous.name) and (previous / MARKER).is_file():
            with lock_marker(previous / MARKER) as marker_stream:
                cleanup(output, previous, version, marker_stream)
    number = 1
    while True:
        run = output / f"{version}-{number:02d}"
        try:
            run.mkdir()
            break
        except FileExistsError:
            number += 1
    marker_stream = lock_marker(run / MARKER, create=True)
    ACTIVE_RUNS.append(marker_stream)
    marker_stream.write(MARKER_TEXT.encode("utf-8"))
    marker_stream.flush()
    work, logs = run / "w", run / "log"
    work.mkdir(); logs.mkdir()
    results = []
    python = sys.executable
    delivery = work / "d"
    package = delivery / "creative-second-brain"
    workspace = work / "workspace"
    scripts = source / "scripts"
    def step(name, cmd):
        result = execute(name, [str(x) for x in cmd], work, logs, config)
        results.append(result)
        return result[1] == "passed"
    def internal(name, fn):
        start = time.monotonic(); log = logs / name; log.mkdir()
        try:
            fn(); status = "passed"
        except Exception as error:
            (log / "error.log").write_text(str(error), encoding="utf-8"); status = "failed"
        results.append((name, status, time.monotonic() - start))
        return status == "passed"
    step("build", [python, "-B", scripts / "build_delivery.py", "--output", delivery, "--staging-root", work / "bs"])
    step("verify_package", [python, "-B", scripts / "verify_package.py", "--package", package])
    step("verify_delivery", [python, "-B", scripts / "verify_delivery.py", "--delivery", delivery])
    archive = delivery / f"creative-second-brain-{version}.zip"
    step("verify_zip", [python, "-B", scripts / "verify_delivery.py", "--archive", archive, "--extract-to", work / "unzip"])
    step("setup_workspace", [python, "-B", package / "scripts/setup_workspace.py", "--profile", "public-portable", "--workspace", workspace, "--vault", "Example Vault", "--display-name", "Example"])
    internal("private_source", lambda: scan(source, source, config))
    internal("private_package", lambda: scan(source, package, config) if package.is_dir() else (_ for _ in ()).throw(ValueError("package missing")))
    tests = sorted(p for p in (source / "tests").iterdir() if p.name.startswith("test_") and p.suffix in {".py", ".cjs"})
    known_path = source / "tests/known-failures.json"
    known = json.loads(known_path.read_text(encoding="utf-8"))
    names = {p.name for p in tests}
    stale = sorted(set(known) - names)
    for name in stale:
        print(f"known failure entry must be removed: {name}")
        internal("stale_" + name, lambda: (_ for _ in ()).throw(ValueError("known failure entry must be removed")))
    jobs = []
    for test in tests:
        if test.name in EXCLUDED:
            print(f"not run: {test.name}: {EXCLUDED[test.name]}")
            continue
        parts = PARTS if test.name == "test_update_lifecycle.py" else (None,)
        for index, part in enumerate(parts):
            name = test.name + (f"-{index + 1}" if part else "")
            folder = work / short_name(name)
            values = {"work": str(folder), "long_root": str(folder / ("x" * max(1, LONG_ROOT - len(str(folder)) - 1))), "source": str(source), "delivery": str(delivery),
                      "package": str(package), "workspace": str(workspace), "python": python,
                      "previous_release": config.get("previous_release", ""), "oldest_release": config.get("oldest_release", "")}
            args = [arg.format(**values) for arg in ARGUMENTS.get(test.name, [])]
            if part: args += ["--only", part]
            cmd = ([python, "-B"] if test.suffix == ".py" else ["node"]) + [str(test)] + args
            jobs.append((test, name, cmd))
    browser = source / "tests/browser_delivery_acceptance.cjs"
    if browser.is_file():
        jobs.append((browser, "browser_delivery_acceptance", ["node", str(browser), "--delivery", str(delivery), "--evidence", "browser-evidence"]))
    jobs.sort(key=lambda job: (job[0].name not in LONG, job[0].name, job[1]))
    def run_job(job):
        test, name, cmd = job
        result = execute(name, cmd, work, logs, config)
        if test.name in known:
            if result[1] == "passed":
                print(f"known failure entry must be removed: {test.name}")
                (logs / name / "known.txt").write_text("known failure entry must be removed\n", encoding="utf-8")
                return (name, "failed", result[2])
            return (name, "known", result[2])
        return result
    parallel = [j for j in jobs if j[0].name not in ALONE]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results.extend(pool.map(run_job, parallel))
    for job in jobs:
        if job[0].name in ALONE:
            results.append(run_job(job))
    ok = all(status == "passed" for _, status, _ in results)
    if ok:
        formal = work / "formal"
        ok = step("formal_build", [python, "-B", scripts / "build_delivery.py", "--output", formal, "--staging-root", work / "fs", "--formal"])
        if ok:
            ok = step("formal_verify_package", [python, "-B", scripts / "verify_package.py", "--package", formal / "creative-second-brain"])
        if ok:
            ok = step("formal_verify", [python, "-B", scripts / "verify_delivery.py", "--delivery", formal])
        if ok:
            archive = formal / f"creative-second-brain-{version}.zip"
            ok = step("formal_verify_zip", [python, "-B", scripts / "verify_delivery.py", "--archive", archive, "--extract-to", work / "formal-unzip"])
        if ok:
            ok = internal("formal_private_package", lambda: scan(source, formal / "creative-second-brain", config))
        if ok:
            print("ZIP SHA256:", digest(archive))
            formal.rename(run / ".release-pending")
    excluded = "".join(f"# not run\t{name}\t{reason}\n" for name, reason in sorted(EXCLUDED.items()))
    (run / "results.tsv").write_text("".join(f"{name}\t{status}\t{seconds:.3f}\n" for name, status, seconds in sorted(results)) + excluded, encoding="utf-8")
    print(f"results: {run / 'results.tsv'}")
    if ok:
        cleanup(output, run, version, marker_stream)
        (run / ".release-pending").rename(run / "release")
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog='Local JSON example: {"patterns": ["example-internal-pattern"], "private_patterns": ["example-private-pattern"], "words": ["example-private-word"], "allowed": {"*": ["example phrase"]}, "vault": "example-vault", "previous_release": "previous-package", "oldest_release": "old-package", "node_modules": "node_modules", "python": "venv/Scripts/python.exe"}')
    subs = parser.add_subparsers(dest="action", required=True)
    accept = subs.add_parser("check", help="check a candidate and build a local release only on success")
    for name in ("source", "version", "local", "output"):
        accept.add_argument(name)
    put = subs.add_parser("place", help="show changes and optionally place source into a destination")
    put.add_argument("source", type=Path); put.add_argument("destination", type=Path)
    put.add_argument("--base", type=Path, required=True); put.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "place":
            return place(args.source, args.destination, args.base, args.apply)
        return check(Path(args.source), args.version, Path(args.local), Path(args.output))
    except (OSError, ValueError, TypeError, KeyError, re.error, json.JSONDecodeError) as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

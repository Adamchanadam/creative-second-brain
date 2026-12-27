"""Acceptance tests for the release maintenance program."""
from __future__ import annotations

import json
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[1] / "scripts" / "release.py"


class ReleaseProgramTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        for folder in ("profiles", "scripts", "tests", "spec", "runtime/workspace/tools"):
            (self.source / folder).mkdir(parents=True, exist_ok=True)
        self.write("profiles/profiles.json", json.dumps({"version": "1.0.0"}))
        self.write("tests/known-failures.json", "{}")
        self.write("tests/test_sample.py", "print('fixture passed')\n")
        self.write("runtime/workspace/requirements.txt", "")
        self.write("runtime/workspace/tools/reader_visual.css", "body {}")
        self.inventory = {"schema": "creative_second_brain_package_inventory_v1", "package": "creative-second-brain", "profile": "public-portable", "runtime": {"source_root": "runtime", "public_runtime_allowlist": ["workspace/requirements.txt", "workspace/tools/reader_visual.css"]}}
        self.save_inventory()
        for name in ("package_paths.py", "package_inventory.py"):
            shutil.copyfile(PROGRAM.parent / name, self.source / "scripts" / name)
        self.write("scripts/build_delivery.py", '''import argparse, pathlib, zipfile
from package_inventory import load_inventory, listed_runtime_files
root = pathlib.Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(); p.add_argument('--output', required=True); p.add_argument('--staging-root'); p.add_argument('--formal', action='store_true'); a = p.parse_args()
listed_runtime_files(root / 'runtime', load_inventory(root))
out = pathlib.Path(a.output); package = out / 'creative-second-brain'; (package / 'scripts').mkdir(parents=True)
(package / 'scripts/setup_workspace.py').write_text("import sys,pathlib; pathlib.Path(sys.argv[sys.argv.index('--workspace')+1]).mkdir()", encoding='utf-8')
with zipfile.ZipFile(out / 'creative-second-brain-1.0.0.zip', 'w') as z: z.writestr('fixture.txt', 'fixture')
''')
        self.write("scripts/verify_package.py", "pass\n")
        self.write("scripts/verify_delivery.py", "pass\n")
        self.local = self.root / "local.json"
        self.local.write_text("{}", encoding="utf-8")
        self.output = self.root / "output"

    def write(self, name, content):
        (self.source / name).write_text(content, encoding="utf-8")

    def save_inventory(self):
        self.write("spec/package-inventory.json", json.dumps(self.inventory))

    def run_program(self, *args):
        return subprocess.run([sys.executable, "-B", str(PROGRAM), *map(str, args)],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def check(self):
        return self.run_program("check", self.source, "1.0.0", self.local, self.output)

    def assert_blocked(self, result):
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(any(self.output.glob("*/release")))

    def test_failed_test_blocks_release(self):
        self.write("tests/test_sample.py", "raise SystemExit(1)\n")
        self.assert_blocked(self.check())

    def test_failed_work_is_cleaned_on_next_run(self):
        self.write("tests/test_sample.py", "raise SystemExit(1)\n")
        self.assert_blocked(self.check())
        old = self.output / "1.0.0-01"
        self.assertTrue((old / "w").is_dir())
        self.write("tests/test_sample.py", "print('passed')\n")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((old / "w").exists())
        self.assertTrue((old / "results.tsv").is_file())

    def test_new_test_requiring_unknown_argument_blocks_release(self):
        self.write("tests/test_new.py", "import argparse\np=argparse.ArgumentParser(); p.add_argument('--required', required=True); p.parse_args()\n")
        self.assert_blocked(self.check())

    def test_private_word_blocks_release(self):
        self.write("private-fixture.txt", "unique-example-private-word")
        self.local.write_text(json.dumps({"words": ["unique-example-private-word"]}), encoding="utf-8")
        self.assert_blocked(self.check())

    def test_vault_words_use_candidate_readers_and_minimum(self):
        spec = importlib.util.spec_from_file_location("release_fixture", PROGRAM)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        vault = self.root / "vault"
        (vault / "concepts").mkdir(parents=True)
        (vault / "_registry").mkdir()
        (vault / "_registry/sources.jsonl").write_text(json.dumps({"title": "Fixture title", "author": "Fixture author", "source_url": "https://example.test/fixture"}) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "scan proves nothing"):
            module.vault_words(PROGRAM.parent.parent, vault)
        for index in range(100):
            (vault / "concepts" / f"fixture-{index:03}.md").write_text("---\ntitle: Fixture title\n---\nhttps://example.test/note\n", encoding="utf-8")
        words = module.vault_words(PROGRAM.parent.parent, vault)
        self.assertTrue({"Fixture author", "https://example.test/fixture", "https://example.test/note"}.issubset(words))

    def test_unlisted_product_file_blocks_release(self):
        self.inventory["runtime"]["public_runtime_allowlist"].remove("workspace/tools/reader_visual.css")
        self.save_inventory()
        self.assert_blocked(self.check())

    def test_known_failure_that_passes_blocks_release(self):
        self.write("tests/known-failures.json", json.dumps({"test_sample.py": "fixture"}))
        result = self.check()
        self.assert_blocked(result)
        self.assertIn("entry must be removed", (self.output / "1.0.0-01/log/test_sample.py/known.txt").read_text(encoding="utf-8"))

    def test_missing_known_failure_blocks_release(self):
        self.write("tests/known-failures.json", json.dumps({"test_missing.py": "fixture"}))
        result = self.check()
        self.assert_blocked(result)
        self.assertIn("entry must be removed", result.stdout)

    def test_repeat_and_cleanup(self):
        first = self.check()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second = self.check()
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        runs = [self.output / "1.0.0-01", self.output / "1.0.0-02"]
        for run in runs:
            self.assertFalse((run / "w").exists())
            self.assertTrue((run / "release").is_dir())
        def results(run):
            return [line.rsplit("\t", 1)[0] for line in (run / "results.tsv").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(results(runs[0]), results(runs[1]))

    def test_unmarked_folder_is_left_alone(self):
        unmarked = self.output / "1.0.0-01/w"
        unmarked.mkdir(parents=True)
        (unmarked / "keep").write_text("unchanged", encoding="utf-8")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((unmarked / "keep").read_text(encoding="utf-8"), "unchanged")

    def test_active_run_is_not_cleaned_by_another_run(self):
        self.write("tests/test_sample.py", "import time\ntime.sleep(5)\n")
        first = subprocess.Popen([sys.executable, "-B", str(PROGRAM), "check", str(self.source), "1.0.0", str(self.local), str(self.output)],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            run = self.output / "1.0.0-01"
            deadline = time.monotonic() + 20
            while not (run / "log/test_sample.py").is_dir() and first.poll() is None and time.monotonic() < deadline:
                time.sleep(.05)
            self.assertTrue((run / "log/test_sample.py").is_dir())
            second = self.check()
            self.assertNotEqual(second.returncode, 0)
            self.assertIn("in use", second.stderr)
            self.assertTrue((run / "w").is_dir())
            self.assertEqual(first.wait(timeout=30), 0)
        finally:
            if first.poll() is None:
                first.terminate()
                first.wait()

    def test_place_refuses_changed_destination(self):
        base = self.root / "base"; destination = self.root / "destination"
        shutil.copytree(self.source, base); shutil.copytree(base, destination)
        (destination / "tests/test_sample.py").write_text("someone else", encoding="utf-8")
        result = self.run_program("place", self.source, destination, "--base", base, "--apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("tests/test_sample.py", result.stdout)
        self.assertEqual((destination / "tests/test_sample.py").read_text(encoding="utf-8"), "someone else")

    def test_wrong_version_cannot_make_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            (source / "profiles").mkdir(parents=True)
            (source / "profiles" / "profiles.json").write_text(
                json.dumps({"version": "1.0.0"}), encoding="utf-8"
            )
            local = root / "local.json"
            local.write_text("{}", encoding="utf-8")
            output = root / "output"
            result = subprocess.run(
                [sys.executable, "-B", str(PROGRAM), "check", str(source),
                 "2.0.0", str(local), str(output)],
                stdin=subprocess.DEVNULL, capture_output=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"version", (result.stdout + result.stderr).lower())
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()

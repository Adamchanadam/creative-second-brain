"""release.py must refuse, or replace, a Python that lacks the locked packages before it runs any test."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT / "profiles/profiles.json").read_text(encoding="utf-8"))["version"]
BASE = getattr(sys, "_base_executable", sys.executable)


@unittest.skipIf(sys.prefix == sys.base_prefix, "needs to run from the prepared virtual environment")
class ReleaseEnvironmentTests(unittest.TestCase):
    def run_with_the_wrong_python(self, config: dict, output=None):
        with tempfile.TemporaryDirectory(dir=os.environ.get("BRAIN_TEST_TMPDIR")) as folder:
            local, target = Path(folder) / "local.json", Path(folder) / "out"
            local.write_text(json.dumps(config), encoding="utf-8")
            result = subprocess.run([BASE, "-B", str(ROOT / "scripts/release.py"), "check", str(ROOT), VERSION, str(local), str(output or target)],
                                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return result, target.exists()

    def test_stops_at_once_and_says_what_to_set(self):
        result, started = self.run_with_the_wrong_python({})
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot run the tests", result.stderr)
        self.assertIn('set "python" in the local file', result.stderr)
        self.assertFalse(started)

    def test_hands_over_to_the_named_python(self):
        # The source folder as output is refused only after the environment step, so nothing is built here.
        result, _ = self.run_with_the_wrong_python({"python": sys.executable}, output=ROOT)
        self.assertEqual(result.returncode, 1)
        self.assertIn("output must not overlap source", result.stderr)
        self.assertNotIn("cannot run the tests", result.stderr)

    def test_hands_over_only_once(self):
        # The named Python is not ready either, as a launcher would be: it must stop, not start itself again.
        result, started = self.run_with_the_wrong_python({"python": BASE})
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.count("cannot run the tests"), 1)
        self.assertFalse(started)

    def test_a_missing_python_is_reported(self):
        result, started = self.run_with_the_wrong_python({"python": "no-such-python.exe"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("local python must be", result.stderr)
        self.assertFalse(started)


if __name__ == "__main__":
    unittest.main()

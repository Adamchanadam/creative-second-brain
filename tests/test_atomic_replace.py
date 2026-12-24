"""Every product file is put in place through tools/atomic_replace.py, which waits out a moment's refusal by Windows."""
from __future__ import annotations

import ast
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = (ROOT / "runtime" / "workspace" if (ROOT / "runtime" / "workspace" / "tools").is_dir() else ROOT) / "tools"
sys.path.insert(0, str(TOOLS))
import atomic_replace as owner


def direct_replacements(source: str) -> list[int]:
    """os.replace(a, b) and path.replace(b): text always takes two arguments, so one argument means a file."""
    return [node.lineno for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in {"replace", "rename"}
            and ((isinstance(node.func.value, ast.Name) and node.func.value.id == "os")
                 or (len(node.args) == 1 and not isinstance(node.args[0], ast.Starred) and not node.keywords))]


class AtomicReplaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ.get("BRAIN_TEST_TMPDIR"))
        self.addCleanup(self.temp.cleanup)
        self.new, self.old = Path(self.temp.name) / "new", Path(self.temp.name) / "old"
        self.new.write_text("new", encoding="utf-8"); self.old.write_text("old", encoding="utf-8")

    @unittest.skipUnless(os.name == "nt", "only Windows refuses to replace an open file")
    def test_a_file_held_open_for_an_instant_is_waited_out(self):
        for path in (self.old, self.new):
            with self.subTest(held=path.name):
                self.new.write_text("new", encoding="utf-8")
                held = path.open("rb")
                threading.Timer(.2, held.close).start()
                owner.atomic_replace(self.new, self.old)
                self.assertEqual(self.old.read_text(encoding="utf-8"), "new")

    def test_a_lasting_refusal_is_raised_and_the_old_file_stays(self):
        with patch.object(owner.os, "replace", side_effect=PermissionError("never")), patch.object(owner.time, "sleep"), self.assertRaises(PermissionError):
            owner.atomic_replace(self.new, self.old)
        self.assertEqual(self.old.read_text(encoding="utf-8"), "old")

    def test_the_callers_check_runs_before_every_attempt(self):
        order = []
        real = os.replace

        def refused_once(source, target):
            order.append("replace")
            if order.count("replace") == 1:
                raise PermissionError("in use")
            real(source, target)

        with patch.object(owner.os, "replace", side_effect=refused_once), patch.object(owner.time, "sleep"), patch.object(owner.os, "name", "nt"):
            owner.atomic_replace(self.new, self.old, check=lambda: order.append("check"))
        self.assertEqual((order, self.old.read_text(encoding="utf-8")), (["check", "replace"] * 2, "new"))

    def test_two_image_reviews_never_share_a_waiting_file(self):
        import firecrawl_obsidian_pipeline as pipeline
        waiting = []
        with patch.object(pipeline, "atomic_replace", side_effect=lambda source, target: waiting.append(Path(source).name)):
            for value in (1, 2):
                pipeline.atomic_write_json(Path(self.temp.name) / "analysis.json", value)
        self.assertEqual(len(set(waiting)), 2)

    def test_a_star_name_file_whose_folder_turns_into_a_link_while_waiting_is_not_written(self):
        import knowledge_nebula_server as server
        vault = Path(self.temp.name) / "vault"
        vault.mkdir()
        good, calls = server.constellation_write_path(vault), []

        def path_check(_):
            if calls:
                raise ValueError("path contains a link")
            return good

        def refuse(source, target):
            calls.append(target)
            raise PermissionError("in use")

        with patch.object(server, "constellation_write_path", side_effect=path_check), patch.object(owner.os, "replace", side_effect=refuse), \
                patch.object(owner.time, "sleep"), patch.object(server.nebula, "validate_constellations", side_effect=lambda value: value), \
                patch.object(server.nebula, "load_constellations"), self.assertRaisesRegex(ValueError, "link"):
            server.save_constellations(vault, {})
        self.assertEqual(len(calls), 1)

    def test_any_other_error_is_raised_at_once(self):
        with patch.object(owner.os, "replace", side_effect=OSError("disk full")) as call, self.assertRaises(OSError):
            owner.atomic_replace(self.new, self.old)
        self.assertEqual(call.call_count, 1)

    @unittest.skipUnless(os.name == "nt" and (ROOT / "scripts" / "manage_workspace.py").is_file(), "the package manager on Windows")
    def test_an_update_waits_for_a_workspace_file_held_for_an_instant(self):
        """The manager runs from the package, before the workspace has any new tool, so it keeps the same rule itself."""
        sys.path.insert(0, str(ROOT / "scripts"))
        import manage_workspace as manager
        held = self.old.open("rb")
        threading.Timer(.2, held.close).start()
        manager.stage(self.old, "txn-test", b"updated", "target")
        self.assertEqual(self.old.read_bytes(), b"updated")

    def test_the_page_style_still_loads_without_the_other_tools(self):
        """The builder and the guide load reader_shell.py on its own."""
        done = subprocess.run([sys.executable, "-B", "-I", "-c", "import importlib.util as u, sys\ns = u.spec_from_file_location('shell', sys.argv[1])\nu.module_from_spec(s); s.loader.exec_module(u.module_from_spec(s))",
                               str(TOOLS / "reader_shell.py")], cwd=self.temp.name, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(done.returncode, 0, done.stderr[-400:])

    def test_no_tool_replaces_a_file_on_its_own(self):
        self.assertEqual(direct_replacements("import os\nos.replace(a, b)\npath.replace(target)\ntext.replace('a', 'b')\n"), [2, 3])
        found = {path.name: lines for path in sorted(TOOLS.glob("*.py")) if path.name != "atomic_replace.py"
                 if (lines := direct_replacements(path.read_text(encoding="utf-8-sig")))}
        self.assertEqual(found, {})


if __name__ == "__main__":
    unittest.main()

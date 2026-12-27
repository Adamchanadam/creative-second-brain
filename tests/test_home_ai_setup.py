"""AI setup link coverage for the portable home renderer."""
from __future__ import annotations

import re
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if (ROOT / "runtime" / "workspace").is_dir():
    ROOT = ROOT / "runtime" / "workspace"
sys.path.insert(0, str(ROOT / "tools"))
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import setup_workspace
import workspace_home_renderer as home


class HomeAiSetupTests(unittest.TestCase):
    def test_optional_link_is_unique_and_removing_it_restores_identical_page(self):
        with tempfile.TemporaryDirectory(prefix="home-ai-", dir=os.environ.get('BRAIN_TEST_TMPDIR')) as folder:
            workspace = Path(folder)
            runtime = workspace / "runtime"
            (runtime / "tools").mkdir(parents=True)
            shutil.copyfile(ROOT / "tools" / "daily_home.py", runtime / "tools" / "daily_home.py")
            shutil.copytree(ROOT / "assets" / "guide", runtime / "assets" / "guide")
            (runtime / 'assets' / 'knowledge-nebula').mkdir(parents=True)
            shutil.copyfile(ROOT / 'assets' / 'knowledge-nebula' / 'shaders.js', runtime / 'assets' / 'knowledge-nebula' / 'shaders.js')
            args = dict(
                runtime=runtime,
                workspace=workspace,
                vault_rel="My notes & ideas",
                display_name="測試",
                package_version="1.0.0",
                entries=setup_workspace.entry_contract("public-portable"),
            )
            absent = home.document(**args)
            self.assertNotIn('class="nebula-ai"', absent)
            (runtime / "tools" / "knowledge_cradle.py").write_text("# fixture", encoding="utf-8")
            present = home.document(**args)
            link = '<a class="nebula-ai" href="My%20notes%20%26%20ideas/outcome-pages/nebula.html#ai-setup">AI 設置</a>'
            self.assertEqual(present.count('class="nebula-ai"'), 1)
            self.assertIn(link, present)
            self.assertRegex(present, r'<summary>設定與說明</summary>.*?' + re.escape(link))
            self.assertEqual(present.replace(link, "", 1), absent)


if __name__ == "__main__":
    unittest.main()


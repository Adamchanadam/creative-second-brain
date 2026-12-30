import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "runtime" / "workspace"
sys.path.insert(0, str(ROOT))
from tools import obsidian_vault_adapter as adapter


class WriteLockRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.vault = Path(self.temp.name)
        self.registry = self.vault / "_registry"
        self.registry.mkdir()
        for name in ("sources.jsonl", "knowledge_points.jsonl", "relations.jsonl"):
            (self.registry / name).write_text(json.dumps({"id": "fictional"}) + "\n", encoding="utf-8")
        self.lock = self.registry / ".write.lock"

    def write_lock(self, pid, created=None):
        self.lock.write_text(f"pid={pid}\n" + (f"created={created}\n" if created else ""), encoding="utf-8")

    def test_absent_process_can_be_cleared(self):
        self.write_lock(99999999)
        with patch.object(adapter, "_process_exists", return_value=False):
            self.assertEqual(adapter.clear_stale_write_lock(self.vault)["status"], "cleared")
        self.assertFalse(self.lock.exists())

    def test_running_process_is_refused(self):
        self.write_lock(os.getpid(), datetime.now(timezone.utc).isoformat())
        self.assertEqual(adapter.clear_stale_write_lock(self.vault)["status"], "blocked")
        self.assertTrue(self.lock.exists())

    def test_before_boot_can_be_cleared_even_if_pid_reused(self):
        self.write_lock(os.getpid(), "2001-01-01T00:00:00+00:00")
        with patch.object(adapter, "_boot_time", return_value=1200000000):
            self.assertEqual(adapter.clear_stale_write_lock(self.vault)["status"], "cleared")

    def test_invalid_registry_preserves_lock(self):
        self.write_lock(99999999)
        (self.registry / "relations.jsonl").write_text("{broken", encoding="utf-8")
        with patch.object(adapter, "_process_exists", return_value=False):
            self.assertEqual(adapter.clear_stale_write_lock(self.vault)["status"], "blocked")
        self.assertTrue(self.lock.exists())

    def test_no_lock(self):
        self.assertEqual(adapter.clear_stale_write_lock(self.vault)["status"], "no_lock")

    def test_uncertain_owner_is_refused(self):
        self.write_lock(99999999)
        with patch.object(adapter, "_process_exists", return_value=None):
            self.assertEqual(adapter.clear_stale_write_lock(self.vault)["status"], "blocked")
        self.assertTrue(self.lock.exists())

    def test_running_pid_with_unknown_boot_is_uncertain(self):
        self.write_lock(os.getpid(), datetime.now(timezone.utc).isoformat())
        with patch.object(adapter, "_boot_time", return_value=None):
            status, reason = adapter.stale_write_lock(self.lock)
        self.assertIsNone(status)
        self.assertIn("cannot determine", reason)


if __name__ == "__main__":
    unittest.main()

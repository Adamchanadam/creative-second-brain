"""Tests for the job-bound draft checker and its stdio protocol."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "runtime" / "workspace" / "tools"
sys.path.insert(0, str(TOOLS))
import draft_check_tool as tool


class DraftCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run = self.root / "run"
        self.run.mkdir()
        self.package = self.root / "package"
        self.target = self.package / "work_order" / "plan.draft.json"
        self.target.parent.mkdir(parents=True)
        self.target.write_text('{"original":true}', encoding="utf-8")
        self.job_id = "test-job"
        job_file = tool.ingest_rail.worker.job_file(self.root, self.job_id)
        job_file.parent.mkdir(parents=True)
        job_file.write_text(json.dumps({"job_id": self.job_id, "package_dir": "package"}), encoding="utf-8")
        (self.run / "draft_plan.json").write_text('{"draft":true}', encoding="utf-8")

    def check(self, target=None):
        return tool.check(self.root, self.job_id, self.run, target or self.target, sys.executable)

    def test_passes_only_the_bound_draft_to_rail(self):
        completed = type("Result", (), {"stdout": '{"status":"passed","errors":[],"related_candidates":[{"id":"RK1"}]}'})()
        with patch.object(tool.ingest_rail, "paths"), patch.object(tool.subprocess, "run", return_value=completed) as launch:
            result = self.check()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["related_candidates"][0]["id"], "RK1")
        self.assertEqual(json.loads(self.target.read_text(encoding="utf-8")), {"draft": True})
        self.assertIn(self.job_id, launch.call_args.args[0])
        self.assertEqual(launch.call_args.kwargs["timeout"], 300)

    def test_other_job_draft_is_rejected_without_write(self):
        other = self.root / "other" / "work_order" / "plan.draft.json"
        other.parent.mkdir(parents=True)
        other.write_text("{}", encoding="utf-8")
        self.assertEqual(self.check(other)["status"], "failed")
        self.assertEqual(other.read_text(encoding="utf-8"), "{}")

    def test_invalid_and_oversized_drafts_do_not_replace_target(self):
        for raw in (b"not json", b" " * (tool.MAX_DRAFT + 1)):
            (self.run / "draft_plan.json").write_bytes(raw)
            with patch.object(tool.ingest_rail, "paths"):
                self.assertEqual(self.check()["status"], "failed")
            self.assertEqual(json.loads(self.target.read_text(encoding="utf-8")), {"original": True})

    def test_protocol_rejects_arguments_without_checking(self):
        requests = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "check_draft", "arguments": {"job": "other"}}},
                    {"jsonrpc": "2.0", "id": 4, "method": "ping"}]
        source = io.BytesIO(b"".join((json.dumps(item) + "\n").encode() for item in requests))
        sink = io.BytesIO()
        with patch.object(tool, "check") as check:
            tool.serve(self.root, self.job_id, self.run, self.target, sys.executable, source, sink)
        rows = [json.loads(line) for line in sink.getvalue().splitlines()]
        self.assertEqual([item["name"] for item in rows[1]["result"]["tools"]], ["check_draft"])
        self.assertTrue(rows[2]["result"]["isError"])
        check.assert_not_called()

    def test_stdio_process_rejects_parameters(self):
        request = {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                   "params": {"name": "check_draft", "arguments": {"job_id": "other"}}}
        process = subprocess.run([sys.executable, "-B", str(TOOLS / "draft_check_tool.py"), str(self.root),
                                  self.job_id, str(self.run), str(self.target), sys.executable],
                                 input=(json.dumps(request) + "\n").encode(), capture_output=True, timeout=20,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(process.returncode, 0)
        reply = json.loads(process.stdout)
        self.assertTrue(reply["result"]["isError"])
        self.assertEqual(json.loads(self.target.read_text(encoding="utf-8")), {"original": True})

    def test_stdio_process_invokes_bound_check(self):
        (self.package / "input_bundle.json").write_text(json.dumps({"job_id": self.job_id}), encoding="utf-8")
        (self.root / "tools").mkdir()
        (self.root / "tools" / "ingest_rail.py").write_text(
            'import json\nprint(json.dumps({"status":"passed","errors":[],"related_candidates":[]}))\n', encoding="utf-8")
        request = {"jsonrpc": "2.0", "id": 8, "method": "tools/call",
                   "params": {"name": "check_draft", "arguments": {}}}
        process = subprocess.run([sys.executable, "-B", str(TOOLS / "draft_check_tool.py"), str(self.root),
                                  self.job_id, str(self.run), str(self.target), sys.executable],
                                 input=(json.dumps(request) + "\n").encode(), capture_output=True, timeout=20,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(process.returncode, 0)
        result = json.loads(json.loads(process.stdout)["result"]["content"][0]["text"])
        self.assertEqual(result["status"], "passed")
        self.assertEqual(json.loads(self.target.read_text(encoding="utf-8")), {"draft": True})

    def test_hard_linked_target_is_rejected(self):
        alias = self.root / "other.json"
        try:
            os.link(self.target, alias)
        except OSError:
            self.skipTest("hard links unavailable")
        self.assertEqual(self.check()["status"], "failed")
        self.assertEqual(json.loads(alias.read_text(encoding="utf-8")), {"original": True})

    def test_image_and_attachment_checks_are_read_only(self):
        import image_source_contract
        import workspace_paths
        image = self.root / 'image.png'
        image.write_bytes(b'\x89PNG\r\n\x1a\n' + b'\x00\x00\x00\x0dIHDR' + b'\x00\x00\x00\x01\x00\x00\x00\x01')
        before = self.target.read_bytes()
        with patch.object(workspace_paths, 'bind_process_vault'), \
             patch.object(image_source_contract, 'validate_visual_analysis', return_value=[]) as visual:
            result = tool.check(self.root, self.job_id, self.run, self.target, sys.executable, 'image', image)
        self.assertEqual(result['status'], 'passed')
        visual.assert_called_once()
        with patch.object(workspace_paths, 'bind_process_vault'), \
             patch.object(tool.ingest_rail, 'source_attachment_context', return_value={'knowledge_points': []}), \
             patch.object(tool.ingest_rail, 'source_attachment_image', return_value=(image, object())), \
             patch.object(tool.ingest_rail, 'source_attachment_response_issues', return_value=[{'code': 'bad', 'message': 'synthetic'}]) as attach:
            result = tool.check(self.root, self.job_id, self.run, self.target, sys.executable, 'attach', image)
        self.assertEqual(result['status'], 'failed')
        attach.assert_called_once()
        self.assertEqual(self.target.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()

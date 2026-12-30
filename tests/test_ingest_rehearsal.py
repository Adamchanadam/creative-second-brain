import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "runtime" / "workspace"
sys.path.insert(0, str(ROOT))
from tools import compiler_worker_v2 as worker, ingest_rail as rail, ingest_plan_contract as contract
from tools import obsidian_vault_adapter as adapter


class RehearsalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = self.root / "source.txt"
        source.write_text("可靠的工作流程會保留資料來源，並讓團隊能夠核對每個結論。", encoding="utf-8")
        self.order = rail.start(SimpleNamespace(root=self.root, text_file=source, image_file=None, url=None,
            source_id="KS-VS-9001", job_id="REH-TEST", title="可靠工作流程", slug="fixture", profile="article"))
        _, self.package, _ = rail.paths(self.root, "REH-TEST")
        block_id = (self.root / self.order["reading_files"][0]).read_text(encoding="utf-8").splitlines()[0].split("\t", 1)[0]
        draft = worker.read_json(self.root / self.order["draft_file"])
        draft.update({"schema_version": contract.COMPACT_VERSION, "source_catalog_version": contract.CURRENT_SOURCE_CATALOG_VERSION,
            "input_fingerprint": contract.input_fingerprint(self.package, contract.CURRENT_SOURCE_CATALOG_VERSION),
            "summary": ["可靠的流程保存來源資料，讓團隊可以核對結論。"],
            "knowledge": [{"title": "來源核對", "claim": "可靠的工作流程會保留資料來源，並讓團隊能夠核對每個結論。",
                "layer": "原文主張", "confidence": "高", "evidence_block_ids": [block_id],
                "reusable_concept": {"status": "not_reusable", "reason": "這是單一情境的具體做法。"},
                "attribution": {"origin": "source_author", "cited_work": "", "relay": ""}}],
            "application": {"knowledge_use": "學習材料"}})
        self.response = self.root / "plan.json"
        worker.write_json(self.response, draft)

    def check(self):
        return rail.check_plan(self.root, "REH-TEST", self.response)

    def test_rehearsal_cache_and_registry_change(self):
        with patch.object(worker, "rehearse_project", wraps=worker.rehearse_project) as rehearsal:
            result = self.check()
            self.assertEqual(result["status"], "passed", result)
            self.assertEqual(self.check()["status"], "passed")
            self.assertEqual(rehearsal.call_count, 1)
            registry = rail.vault_dir(self.root) / "_registry" / "sources.jsonl"
            registry.parent.mkdir(parents=True, exist_ok=True)
            registry.write_text("", encoding="utf-8")
            result = self.check()
            self.assertEqual(result["status"], "passed", result)
            self.assertEqual(rehearsal.call_count, 2)
        self.assertTrue(json.loads((self.package / "work_order" / "rehearsal.json").read_text(encoding="utf-8"))["passed"])

    def test_unavailable_does_not_lock_and_can_retry(self):
        with patch.object(worker, "write_vault_and_readback", side_effect=OSError("fixture disk failure")):
            result = self.check()
        self.assertEqual(result["status"], "failed")
        self.assertTrue(any(e.startswith("rehearsal_unavailable:") for e in result["errors"]), result)
        self.assertFalse(worker.read_json(worker.job_file(self.root, "REH-TEST")).get("execution_contract"))
        self.assertEqual(self.check()["status"], "passed")

    def test_writer_diagnostic_is_reported_as_individual_issue(self):
        error = worker.CompilerWorkerV2Error("writer", diagnostic={"preflight": {"issues": [
            {"code": "fictional_issue", "missing_or_invalid": "fictional field"}]}})
        vault = rail.vault_dir(self.root)
        registry = vault / "_registry"
        registry.mkdir(parents=True)
        for name in ("sources.jsonl", "knowledge_points.jsonl", "relations.jsonl"):
            (registry / name).write_text("", encoding="utf-8")
        before = {p.relative_to(vault).as_posix(): worker.sha256_bytes(p.read_bytes()) for p in vault.rglob("*") if p.is_file()}
        with patch.object(worker, "write_vault_and_readback", side_effect=error):
            result = self.check()
            with self.assertRaisesRegex(worker.CompilerWorkerV2Error, "rehearsal_blocked"):
                rail.submit_plan(self.root, "REH-TEST", self.response)
        self.assertEqual(result["status"], "failed")
        self.assertTrue(any("rehearsal_blocked: write: fictional_issue: fictional field" in e for e in result["errors"]), result)
        self.assertFalse(worker.read_json(worker.job_file(self.root, "REH-TEST")).get("execution_contract"))
        after = {p.relative_to(vault).as_posix(): worker.sha256_bytes(p.read_bytes()) for p in vault.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        completed = rail.submit_plan_and_advance(self.root, "REH-TEST", self.response, vault)
        self.assertEqual(completed["status"], "completed", completed)

    def test_check_then_submit_completes_without_rehearsing_again(self):
        calls = []
        names = ("project_source_slice", "write_vault_and_readback", "project_concept_graph_for_sources",
                 "generate_incremental_outcome", "audit_outcome_reader_quality")
        originals = {name: getattr(worker, name) for name in names}
        def record(name):
            def call(*args, **kwargs):
                calls.append(name)
                return originals[name](*args, **kwargs)
            return call
        with patch.multiple(worker, **{name: record(name) for name in names}):
            result = self.check()
        self.assertEqual(result["status"], "passed", result)
        self.assertEqual(calls, list(names))
        with patch.object(worker, "rehearse_project", side_effect=AssertionError("repeated rehearsal")):
            result = rail.submit_plan_and_advance(self.root, "REH-TEST", self.response, rail.vault_dir(self.root))
        self.assertEqual(result["status"], "completed", result)
        self.assertTrue((self.package / "completion_receipt.json").is_file())

    def test_temporary_workspace_is_removed_after_failure(self):
        observed = []
        actual = worker.tempfile.TemporaryDirectory
        def make_temp(*args, **kwargs):
            temp = actual(*args, **kwargs)
            observed.append(Path(temp.name))
            return temp
        with patch.object(worker.tempfile, "TemporaryDirectory", side_effect=make_temp):
            with patch.object(worker, "write_vault_and_readback", side_effect=OSError("fixture disk failure")):
                self.assertEqual(self.check()["status"], "failed")
        self.assertEqual(len(observed), 1)
        self.assertFalse(observed[0].exists())

    def test_works_where_python_does_not_default_to_utf8(self):
        plain = {key: value for key, value in os.environ.items() if key not in {"PYTHONUTF8", "PYTHONIOENCODING"}}
        done = subprocess.run([sys.executable, "-X", "utf8", "-B", str(ROOT / "tools" / "ingest_rail.py"), "--root", str(self.root), "check-plan",
                               "--job-id", "REH-TEST", "--response-file", str(self.response)], capture_output=True, encoding="utf-8", errors="replace", env=plain)
        self.assertEqual(json.loads(done.stdout)["status"], "passed", done.stdout[:800])

    def test_copy_left_by_a_killed_rehearsal_is_removed_by_the_next_one(self):
        with tempfile.TemporaryDirectory() as base, patch.object(worker.tempfile, "gettempdir", return_value=base):
            old, recent, other = (Path(base) / name for name in (worker.REHEARSAL_PREFIX + "old", worker.REHEARSAL_PREFIX + "new", "someone-else"))
            for folder in (old, recent, other):
                (folder / "notes").mkdir(parents=True)
            for folder in (old, other):
                os.utime(folder, (1, 1))
            worker.remove_abandoned_rehearsals()
            self.assertEqual((old.exists(), recent.exists(), other.exists()), (False, True, True))

    def test_copy_of_an_ended_process_goes_at_once_and_a_live_one_stays(self):
        ended = subprocess.Popen([sys.executable, "-c", "pass"])
        ended.wait()
        with tempfile.TemporaryDirectory() as base, patch.object(worker.tempfile, "gettempdir", return_value=base):
            gone, live = (Path(base) / f"{worker.REHEARSAL_PREFIX}{pid}-x" for pid in (ended.pid, os.getpid()))
            for folder in (gone, live):
                (folder / "notes").mkdir(parents=True)
            with patch.object(adapter, "_process_exists", side_effect=lambda pid: pid == os.getpid()):
                worker.remove_abandoned_rehearsals()
            self.assertEqual((gone.exists(), live.exists()), (False, True))

    def test_placeholder_link_and_real_link_are_distinguished(self):
        metadata = {"compounding_insight_status": "no_compounding_insight", "compounding_insight_types": [],
                    "compounding_insight_links": [" 未建立 "],
                    "_compounding_section": "\n".join(f"{k}: 不成立" for k in adapter.VALID_COMPOUNDING_TYPES)}
        issues = adapter.compounding_metadata_issues(metadata)
        self.assertFalse(any("empty compounding_insight_links" in issue for issue in issues))
        metadata["compounding_insight_links"] = ["[[real-link]]"]
        self.assertTrue(any("empty compounding_insight_links" in issue for issue in adapter.compounding_metadata_issues(metadata)))
        metadata["compounding_insight_status"] = "has_insight"
        metadata["compounding_insight_links"] = ["未建立"]
        self.assertTrue(any("requires compounding_insight_links" in issue for issue in adapter.compounding_metadata_issues(metadata)))

    def test_no_new_insight_completes(self):
        plan = worker.read_json(self.response)
        plan["application"].update({"compounding_insight_status": "no_compounding_insight",
            "compounding_insight_types": [],
            "compounding_judgments": {kind: {"decision": "不成立", "reason": "目前沒有其他來源可供比較。"}
                for kind in adapter.VALID_COMPOUNDING_TYPES}})
        worker.write_json(self.response, plan)
        checked = self.check()
        self.assertEqual(checked["status"], "passed", checked)
        result = rail.submit_plan_and_advance(self.root, "REH-TEST", self.response, rail.vault_dir(self.root))
        self.assertEqual(result["status"], "completed", result)
        self.assertTrue((self.package / "completion_receipt.json").exists())

    def test_absolute_config_does_not_touch_original_vault_in_rehearsal(self):
        vault = self.root / "knowledge-base-vault"
        registry = vault / "_registry"
        registry.mkdir(parents=True)
        for name in ("sources.jsonl", "knowledge_points.jsonl", "relations.jsonl"):
            (registry / name).write_text("", encoding="utf-8")
        worker.write_json(self.root / "brain.json", {"vault": str(vault.resolve())})
        before = {p.relative_to(vault).as_posix(): worker.sha256_bytes(p.read_bytes()) for p in vault.rglob("*") if p.is_file()}
        kp = contract.build_kp(worker.read_json(self.response), self.package, root=self.root)
        worker.rehearse_project(self.root, vault, self.package, kp)
        after = {p.relative_to(vault).as_posix(): worker.sha256_bytes(p.read_bytes()) for p in vault.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_quoted_title_is_caught_at_audit_and_corrected(self):
        title = "這個虛構的工作流程會完整保留每一項來源，讓不同團隊日後可以核對所有重要結論。"
        other = "在開始討論之前，團隊先整理材料，避免不同版本造成混淆。"
        source = self.root / "quote.txt"
        source.write_text(title + "\n\n" + other, encoding="utf-8")
        order = rail.start(SimpleNamespace(root=self.root, text_file=source, image_file=None, url=None,
            source_id="KS-VS-9002", job_id="QUOTE-TEST", title=title, slug="quote", profile="article"))
        _, package, _ = rail.paths(self.root, "QUOTE-TEST")
        rows = [line.split("\t", 1) for name in order["reading_files"]
                for line in (self.root / name).read_text(encoding="utf-8").splitlines() if "\t" in line]
        first_id = next(block for block, text in rows if title in text)
        second_id = next(block for block, text in rows if other in text)
        plan = worker.read_json(self.response)
        plan["input_fingerprint"] = contract.input_fingerprint(package, contract.CURRENT_SOURCE_CATALOG_VERSION)
        plan["knowledge"][0].update(claim=title, evidence_block_ids=[first_id])
        response = self.root / "quote-plan.json"
        worker.write_json(response, plan)
        blocked = rail.check_plan(self.root, "QUOTE-TEST", response)
        self.assertEqual(blocked["status"], "failed", blocked)
        self.assertTrue(any(line.startswith("rehearsal_blocked: audit:") for line in blocked["errors"]), blocked)
        plan["knowledge"][0].update(claim=other, evidence_block_ids=[second_id])
        worker.write_json(response, plan)
        checked = rail.check_plan(self.root, "QUOTE-TEST", response)
        self.assertEqual(checked["status"], "passed", checked)
        result = rail.submit_plan_and_advance(self.root, "QUOTE-TEST", response, rail.vault_dir(self.root))
        self.assertEqual(result["status"], "completed", result)


if __name__ == "__main__":
    unittest.main()

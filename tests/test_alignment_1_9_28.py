"""Regression counterexamples for existing 1.9.28 product fixes."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get("BRAIN_TEST_CODE_ROOT") or Path(__file__).resolve().parents[1])
CODE = ROOT / "runtime" / "workspace" if (ROOT / "runtime" / "workspace" / "tools").is_dir() else ROOT
TOOLS = CODE / "tools"
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT / "scripts"))

from tools import obsidian_vault_adapter as adapter, ask_second_brain as ask
from tools import research_program as research, research_catalog as catalog
from tools import url_ingest_qc_router as router, ingest_rail as rail
from tools import infographic_visual_qc as image_qc, infographic_attempt_contract as image_contract
from tools import firecrawl_obsidian_pipeline as pipeline, source_ingest_jobs as jobs


class Parsed(Exception):
    pass


def parse_only(module, argv):
    original = argparse.ArgumentParser.parse_args
    result = []
    def capture(parser, *args, **kwargs):
        result.append(original(parser, *args, **kwargs))
        raise Parsed()
    with patch.object(sys, "argv", ["test", *argv]), patch.object(argparse.ArgumentParser, "parse_args", capture):
        try:
            module.main()
        except Parsed:
            pass
    return result[0]


class Scratch(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ.get("BRAIN_TEST_TMPDIR"))
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)


class Item1Adapter(Scratch):
    def test_optional_infographic_health(self):
        folder = self.root / "sources"
        folder.mkdir()
        def note(name, mode, status, *, infographics='[]', analysed=True):
            path = folder / (name + ".md")
            mode_line = f'asset_mode: "{mode}"\n' if mode is not None else ''
            analysis = 'complete' if analysed else 'missing'
            path.write_text(f'---\ntype: "source"\n{mode_line}infographic_status: "{status}"\ninfographics: {infographics}\nai_source_analysis_status: "{analysis}"\nai_source_analysis_evidence: "x"\npng_generation_method: "missing"\npng_semantic_validation_status: "missing"\npng_semantic_validation_evidence: ""\n---\n# x\n', encoding="utf-8")
            return path
        clean = [note("knowledge", "knowledge_only", "not_requested"), note("case", "case_evidence", "completed")]
        flagged = [note("formal", "formal_infographic", "not_requested"),
                   note("claims-completed", "knowledge_only", "completed"),
                   note("lists-missing", "knowledge_only", "not_requested", infographics='\n  - "assets/none.png"'),
                   note("legacy", None, "not_requested")]
        for report in (adapter.source_ai_validation_field_gaps, adapter.source_infographic_asset_gaps_report, adapter.source_infographic_coverage_gaps):
            with self.subTest(report=report.__name__):
                self.assertEqual({Path(row["path"]).stem for row in report(self.root, clean + flagged)}, {p.stem for p in flagged})
        unanalysed = note("unanalysed", "knowledge_only", "not_requested", analysed=False)
        self.assertEqual(adapter.source_ai_validation_field_gaps(self.root, [unanalysed])[0]["invalid_fields"], "ai_source_analysis_status")

    def test_short_concept_titles(self):
        for title in ("廟算", "用間", "形與勢", "自由", "參與", "超時", "折中"):
            self.assertEqual(adapter.concept_title_quality_issue(title), "", title)
        for title in ("術", "因為", "AI", "API"):
            self.assertEqual(adapter.concept_title_quality_issue(title), "concept_title_too_short", title)
        for title in ("這個結論只能由", "團隊合作需要"):
            self.assertEqual(adapter.concept_title_quality_issue(title), "concept_title_bad_ending", title)

    def test_saved_image_review_survives_specification_edit(self):
        spec = (CODE / "docs" / "資訊圖生成規格.md").read_text(encoding="utf-8")
        current = ("已按 docs/資訊圖生成規格.md 完成可見文字逐項反審、Bauhaus 手繪知識卡片版式語言反審與 footer / `(嘆)` 反審；"
                   "反例和失敗條件包括語義漂移、風格不符、footer 缺失，均未命中。 規格全文讀回 receipt: "
                   f"spec_path=docs/資訊圖生成規格.md; spec_full_sha256={hashlib.sha256(spec.encode('utf-8')).hexdigest()}; spec_chars={len(spec)}。")
        earlier = re.sub(r"spec_full_sha256=[0-9a-f]{64}; spec_chars=[0-9]+", "spec_full_sha256=" + "a" * 64 + "; spec_chars=19000", current)
        issue = adapter.png_reverse_review_evidence_issue
        self.assertIsNone(issue(current))
        self.assertIsNone(issue(current, saved=True))
        self.assertIn("spec_full_sha256", issue(earlier))
        self.assertIsNone(issue(earlier, saved=True))
        self.assertIn("spec_full_sha256", issue(earlier.replace("a" * 64, "none"), saved=True))

    def test_eight_points_and_limits(self):
        text = '# Source\n\n## 來源稽核\n| 欄位 | 值 |\n|---|---|\n| 來源輸入類型 | user_provided_image |\n| 資產模式 | knowledge_only |\n\n### 知識點草案\n| ID | 內容 | 類型 | 信心 | 證據 |\n|---|---|---|---|---|\n'
        text += ''.join(f'| KP-{i:03} | 第{i}項知識 | 事實 | 高 | IMG-001 |\n' for i in range(1, 9))
        path = self.root / "KS-TEST_slice.md"
        path.write_text(text, encoding="utf-8")
        self.assertEqual(len(adapter.parse_slice(path).knowledge_points), 8)

    def test_entry_limits_default_to_none(self):
        for module, argv in ((adapter, ["--source-slice", "x"]),
                             (pipeline, ["ingest", "--source-slice", "x"]),
                             (jobs, ["run-one-source-ingest", "--worker-envelope", "x", "--source-slice", "x", "--completion-report-out", "x"])):
            with self.subTest(module=module.__name__):
                self.assertIsNone(parse_only(module, argv).max_kp)

    def test_ingest_commands_omit_limit(self):
        path = self.root / "slice.md"
        with patch.object(pipeline.subprocess, "run") as run:
            pipeline.run_adapter(self.root, path, self.root / "vault", None)
            with self.subTest(command="adapter"):
                self.assertNotIn("--max-kp", run.call_args.args[0])
        report = self.root / "report.json"
        report.write_text('{}', encoding="utf-8")
        with patch.object(jobs.subprocess, "run") as run:
            run.return_value.stdout = '{"status": "ready"}'
            run.return_value.returncode = 0
            jobs.run_source_local_ingest(self.root, path, self.root / "vault", None, "job", self.root / "jobs", report)
            with self.subTest(command="ingest"):
                self.assertNotIn("--max-kp", run.call_args.args[0])

    def test_handwritten_idea_is_accepted(self):
        vault = self.root / "vault"
        (vault / "knowledge-points").mkdir(parents=True)
        (vault / "concepts").mkdir()
        (vault / "knowledge-points" / "KP-001.md").write_text('---\ntype: "knowledge-point"\nknowledge_point: "測試概念"\nconcept: "[[測試概念]]"\n---\n', encoding="utf-8")
        (vault / "concepts" / "測試概念.md").write_text('---\ntype: "idea"\nconcept: "測試概念"\n---\n# 測試概念\n', encoding="utf-8")
        health = adapter.vault_health_report(self.root, vault)
        with self.subTest(kind="idea"):
            self.assertNotIn("concept_note_missing_type_or_kp_record", [row["issue"] for row in health["concept_content_issues"]])
        (vault / "concepts" / "測試概念.md").write_text('---\ntype: "concept"\nconcept: "測試概念"\n---\n# 測試概念\n', encoding="utf-8")
        health = adapter.vault_health_report(self.root, vault)
        with self.subTest(kind="concept"):
            self.assertIn("concept_note_missing_type_or_kp_record", [row["issue"] for row in health["concept_content_issues"]])


class Item2Ask(Scratch):
    def test_missing_required_bundle_blocks_review(self):
        vault = self.root / "vault"
        (vault / "sources").mkdir(parents=True)
        (vault / "sources" / "readable.md").write_text("evidence", encoding="utf-8")
        graph = {"must_read_notes": [], "missing_or_weak_links": [], "path_text": "test"}
        for paths in (["sources/readable.md", "sources/missing.md"], ["sources/missing.md"]):
            with self.subTest(paths=paths), patch.object(ask, "select_materials", return_value={"candidates": [{"must_read": paths}], "blocked_reasons": []}), patch.object(ask, "retrieve_question", return_value=graph):
                packet = ask.prepare("question", vault)
                self.assertEqual(packet["status"], "needs_review")
                self.assertIn("required_source_bundle_unreadable", [gap.get("reason") for gap in packet["gaps"]])
                with self.assertRaises(ValueError):
                    ask.review_answer(packet, {"session_id": packet["session_id"], "claims": [{"kind": "gap", "text": "missing"}]})

    def test_a_candidate_without_its_application_note_is_incomplete(self):
        """The real selector leaves a note it cannot find out of must_read; the packet must still say so."""
        vault = self.root / "vault"
        for folder in ("_registry", "sources", "applications"):
            (vault / folder).mkdir(parents=True)
        note = '---\ntype: "{kind}"\nsource_id: "KS-VS-0001"\ntitle: "番茄工作法"\n---\n# 番茄工作法\n\n番茄工作法把工作切成專注時段。\n'
        (vault / "sources" / "KS-VS-0001_pomodoro.md").write_text(note.format(kind="source"), encoding="utf-8")
        row = {"source_id": "KS-VS-0001", "title": "番茄工作法", "source_note_path": "sources/KS-VS-0001_pomodoro.md", "status": "active"}
        (vault / "_registry" / "sources.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
        for name in ("knowledge_points", "relations"):
            (vault / "_registry" / (name + ".jsonl")).write_text("", encoding="utf-8")
        packet = ask.prepare("番茄工作法怎樣用", vault)
        self.assertEqual([row["source_id"] for row in packet["source_candidates"]], ["KS-VS-0001"])
        self.assertEqual(packet["status"], "needs_review")
        self.assertIn("KS-VS-0001: application_note", next(gap for gap in packet["gaps"] if gap.get("reason") == "required_source_bundle_unreadable")["paths"])
        (vault / "applications" / "APP-KS-VS-0001_pomodoro.md").write_text(note.format(kind="application"), encoding="utf-8")
        self.assertEqual(ask.prepare("番茄工作法怎樣用", vault)["status"], "context_ready")

    def test_intake_handoff_names_rail(self):
        vault = self.root / "vault"
        (vault / "sources").mkdir(parents=True)
        (vault / "sources" / "e.md").write_text("evidence", encoding="utf-8")
        graph = {"must_read_notes": [], "missing_or_weak_links": [], "path_text": "test"}
        with patch.object(ask, "select_materials", return_value={"candidates": [{"must_read": ["sources/e.md"]}], "blocked_reasons": []}), patch.object(ask, "retrieve_question", return_value=graph):
            packet = ask.prepare("question", vault)
        answer = {"session_id": packet["session_id"], "claims": [{"kind": "supported", "text": "evidence", "citations": [{"id": "L1", "quote": "evidence"}]}], "explorations": [], "web_reason": "need more", "web_sources": [{"id": "W1", "url": "https://example.com/new", "title": "Test", "retrieved_at": "2026-09-15", "readback": "evidence"}]}
        suitability = {k: {"decision": "suitable", "reason": "test"} for k in ("taste", "level", "claims", "novelty")}
        self.assertEqual(ask.intake_handoff(packet, answer, "W1", suitability)["entry"], "tools/brain.py rail start --url <url>")


class Item3Research(Scratch):
    def test_reserved_discovery_searches_before_binding(self):
        config = {"topic_id": "kb-topic", "enabled": True, "mode": "manual_research"}
        run = {"actions": []}
        state = {"day_runs": {"2026-10-04": "RUN-NEXT"}, "runs": {"RUN-NEXT": run}, "active_cases": {}, "discovery_slots": {"DISC-ONE": {"run_id": "RUN-NEXT", "discovery_id": "DISC-ONE", "status": "reserved"}}}
        def step(): return research.next_steps(self.root, config, state, "2026-10-04")[0][0]
        self.assertEqual(step()["action"], "reserve-action")
        self.assertIn("--discovery-id DISC-ONE --action search", step()["command"])
        self.assertEqual([item["action"] for item in step()["or"]], ["reject-discovery"])
        # Today's searches are used up: reserving one more would be refused, so only the way out is offered.
        config["budget"] = {"searches": 1, "candidate_summaries_target": 1, "deep_reads": 1}
        run["actions"] = [{"status": "completed", "action": "search", "budget_key": "searches", "discovery_id": "DISC-OLD", "effective_day": "2026-10-04"}]
        steps, notes = research.next_steps(self.root, config, state, "2026-10-04")
        self.assertEqual([item["action"] for item in steps], ["reject-discovery"])
        self.assertIn("search budget is used up", " ".join(notes))
        self.assertIn("on the next research day", " ".join(notes))
        # A manual allowance is valid on its own day only, and has its own search limit.
        run.update({"run_id": "RUN-NEXT", "manual_allowance_id": "ALLOW-1"})
        state["manual_allowances"] = {"ALLOW-1": {"consumed_by_run_id": "RUN-NEXT", "limits": {"searches": 2}}}
        self.assertEqual(step()["action"], "reserve-action")
        state["manual_allowances"]["ALLOW-1"]["limits"]["searches"] = 1
        steps, notes = research.next_steps(self.root, config, state, "2026-10-04")
        self.assertEqual([item["action"] for item in steps], ["reject-discovery"])
        self.assertNotIn("next research day", " ".join(notes))
        del run["manual_allowance_id"]
        del config["budget"]
        run["actions"] = [{"status": "reserved", "action": "search", "action_id": "SEARCH-1", "discovery_id": "DISC-ONE"}]
        self.assertEqual(step()["action"], "complete-action")
        run["actions"][0]["status"] = "completed"
        self.assertEqual(step()["action"], "bind-discovery")

    def test_catalogue_material_has_method_verification(self):
        state = {"accepted_cases": [{"source_id": "KS-1", "method_verification": {"state": "verified"}}]}
        with patch.object(catalog, "vault_for", return_value=self.root), patch.object(catalog, "load_topic", return_value=(self.root, {"topic_id": "topic"}, state)), patch.object(catalog, "source_rows", return_value={}), patch.object(catalog, "derived_application_records", return_value=[]), patch.object(catalog, "scheduler_status", return_value={"state": "none", "active": False}), patch.object(catalog, "work_status", return_value={"state": "none", "pending": False}):
            result = catalog.inspect_research_topic(self.root, "topic")
        self.assertEqual(result["materials"][0]["method_verification"], "verified")


class Item4Visual(Scratch):
    def test_formal_canvas(self):
        from PIL import Image, ImageDraw
        width, height = map(int, image_contract.FORMAL_INFOGRAPHIC_SIZE.split("x"))
        image = Image.new("RGB", (width, height), "#F7F2E8")
        ImageDraw.Draw(image).rectangle((0, height - 66, width - 1, height - 1), fill="#071A33")
        path = self.root / "canvas.png"
        image.save(path)
        checks = image_qc.inspect_png(path)
        self.assertFalse(any(row["name"] == "preferred_product_master_ratio" and not row["passed"] for row in checks))

    def test_url_qc(self):
        checks = "\n".join(router.build_qc_plan(source_kind="url", profile="article")["required_checks"])
        with self.subTest(check="explicit request"):
            self.assertIn("Only when an infographic was explicitly requested", checks)
        with self.subTest(check="no snapshot"):
            self.assertNotIn("HTML snapshot", checks)


class Item5Candidates(Scratch):
    def test_transcript_archive_is_not_a_candidate(self):
        jobdir = self.root / "jobs"
        jobdir.mkdir()
        for name in ("archive", "ordinary"):
            (jobdir / (name + ".json")).write_text(json.dumps({"status": "completed", "source_id": name, "job_id": name}), encoding="utf-8")
        def completed(root, source_id):
            source = {"asset_mode": rail.worker.ASSET_MODE_KNOWLEDGE, "title": source_id}
            if source_id == "archive": source["source_retention_mode"] = rail.worker.TRANSCRIPT_ARCHIVE_MODE
            return None, root / source_id, root / (source_id + ".json"), {"source": source}
        with patch.object(rail.worker, "job_root", return_value=jobdir), patch.object(rail, "completed_source_job", side_effect=completed), patch.object(rail.worker, "read_current_infographic_pointer", return_value=None):
            self.assertEqual([row["source_id"] for row in rail.list_infographic_candidates(self.root)], ["ordinary"])


@unittest.skipUnless((ROOT / "scripts" / "setup_workspace.py").is_file(), "setup_workspace.py is absent in installed layout")
class Item6Entries(unittest.TestCase):
    def test_public_skill_entries_and_parser(self):
        import setup_workspace
        entries = setup_workspace.skill_entry_payloads("public-portable")
        def entry(name):
            return next(value.decode("utf-8") for path, value in entries.items() if "brain-" + name + "/" in str(path).replace("\\", "/"))
        for name in ("url", "text"):
            self.assertIn("--asset-mode formal_infographic", entry(name))
        for term in ("think prepare", "--expand", "--no-expand"):
            self.assertIn(term, entry("grow"))
        self.assertIn("research resolve --topic-ref", entry("research"))
        self.assertEqual(parse_only(rail, ["start", "--url", "https://example.com/", "--asset-mode", "formal_infographic"]).asset_mode, "formal_infographic")


if __name__ == "__main__":
    unittest.main()

"""Workspace-owned retrieval questions and idea matching rules."""
from __future__ import annotations

import ast
import json
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = (ROOT / "runtime" / "workspace" if (ROOT / "runtime" / "workspace" / "tools").is_dir() else ROOT) / "tools"
sys.path.insert(0, str(TOOLS))
import obsidian_idea_retrieval as retrieval
import obsidian_semantic_maintenance as maintenance


class WorkspaceIdeaSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ.get("BRAIN_TEST_TMPDIR"))
        self.addCleanup(self.temp.cleanup)
        self.vault = Path(self.temp.name) / "vault"
        self.registry = self.vault / "_registry"
        self.registry.mkdir(parents=True)
        (self.vault / "concepts").mkdir()
        (self.vault / "applications").mkdir()
        self.output = Path(self.temp.name) / "out"
        self.questions = [dict(question_id=f"q{i}", question=f"Baking question {i}?", seed_title="Bread", purpose="Test") for i in range(5)]
        self.rules = [dict(title="Bread", idea_type="hub", relation="Related", terms=["flour"])]
        (self.vault / "concepts" / "Bread.md").write_text('---\ntitle: Bread\nidea_type: hub\nsource_records:\n  - KS-VS-9001\n---\n\n## 一句話\nBread\n', encoding="utf-8")
        (self.vault / "applications" / "APP-KS-VS-9001.md").write_text('---\ntitle: Baking\nsource_id: KS-VS-9001\nidea_candidate_status: no_reusable_idea\ncompounding_insight_links: flour evidence\n---\n\nflour\n', encoding="utf-8")

    def put(self, name, value):
        (self.registry / name).write_text(json.dumps(value), encoding="utf-8-sig")

    def five(self, write=False):
        return retrieval.run_five_question_acceptance(vault=self.vault, output_dir=self.output, write_receipts=write)

    def candidates(self):
        return maintenance.build_new_content_candidates_receipt(vault=self.vault, recent_limit=5, source_ids=[])

    def acceptance(self):
        return maintenance.run_acceptance(vault=self.vault, output_dir=self.output, recent_limit=5, max_review_items=50, source_ids=[], write_receipts=False)

    def test_missing_files(self):
        result = self.five(True)
        self.assertEqual(result["status"], "not_configured")
        self.assertEqual((result["ready_count"], result["needs_bridge_count"], result["insufficient_evidence_count"], result["receipts"]), (0, 0, 0, []))
        self.assertEqual(result["configuration_path"], "_registry/retrieval_questions.json")
        self.assertEqual([p.name for p in self.output.iterdir()], ["five_question_acceptance.json"])
        self.assertNotIn("idea_rules_error", self.candidates())
        self.assertFalse(self.acceptance()["five_question_retrieval"]["counted"])

    def test_valid_files(self):
        self.put("retrieval_questions.json", self.questions)
        self.put("idea_match_rules.json", self.rules)
        result = self.five(True)
        self.assertEqual(len(result["receipts"]), 5)
        self.assertEqual(len(list((self.output / "receipts").glob("*.json"))), 5)
        self.assertEqual(retrieval.seed_for_query(self.questions[0]["question"], self.vault), "Bread")
        self.assertEqual(self.candidates()["records"][0]["bridge_candidates"][0]["target"], "Bread")
        self.assertNotIn("idea_rules_error", self.candidates())

    def test_invalid_questions_are_safe(self):
        path = self.registry / "retrieval_questions.json"
        cases = {
            "four": self.questions[:4], "six": self.questions + [dict(self.questions[0], question_id="extra")],
            "extra": [dict(self.questions[0], extra=1)] + self.questions[1:],
            "blank": [dict(self.questions[0], question="  ")] + self.questions[1:],
            "duplicate": [self.questions[0], dict(self.questions[1], question_id="Q0")] + self.questions[2:],
            "unsafe": [dict(self.questions[0], question_id="../bad")] + self.questions[1:],
            "json": b"{", "utf8": b"\xff", "directory": None,
        }
        for name, value in cases.items():
            with self.subTest(name=name):
                if name == "directory":
                    path.mkdir()
                elif isinstance(value, bytes):
                    path.write_bytes(value)
                else:
                    self.put(path.name, value)
                self.output = Path(self.temp.name) / ("out-" + name)
                result = self.five(True)
                self.assertEqual(result["status"], "needs_review")
                self.assertIn("_registry/retrieval_questions.json", result["configuration_error"])
                self.assertEqual((result["ready_count"], result["needs_bridge_count"], result["insufficient_evidence_count"], result["receipts"]), (0, 0, 0, []))
                self.assertEqual([p.name for p in self.output.iterdir()], ["five_question_acceptance.json"])
                if name in {"extra", "blank", "duplicate", "unsafe"}:
                    self.assertIn("item ", result["configuration_error"])
                self.assertEqual(retrieval.seed_for_query("Anything", self.vault), "")
                self.assertIn("status", retrieval.retrieve_question(query="Anything", vault=self.vault))
                if name == "directory":
                    path.rmdir()
                else:
                    path.unlink()

    def test_invalid_rules_are_ignored_and_reported(self):
        baseline = self.candidates()["records"]
        self.assertEqual(self.acceptance()["status"], "ready")
        path = self.registry / "idea_match_rules.json"
        cases = [b"{", b"\xff", {}, [dict(self.rules[0], extra=1)], [dict(self.rules[0], title=" ")],
                 [dict(self.rules[0], idea_type="other")], [dict(self.rules[0], relation="")],
                 [dict(self.rules[0], terms=[])], [dict(self.rules[0], terms=[" "])], self.rules * 2]
        for value in cases:
            with self.subTest(value=value):
                if isinstance(value, bytes):
                    path.write_bytes(value)
                else:
                    self.put(path.name, value)
                result = self.candidates()
                self.assertEqual(result["records"], baseline)
                self.assertTrue(result["idea_rules_error"])
                overall = self.acceptance()
                self.assertEqual(overall["status"], "needs_review")
                self.assertTrue(overall["new_content_coupling"]["configuration_error"])
        path.unlink()
        path.mkdir()
        self.assertTrue(self.candidates()["idea_rules_error"])

    def test_plain_acceptance_prints_both_errors(self):
        (self.registry / "retrieval_questions.json").write_text("{", encoding="utf-8")
        (self.registry / "idea_match_rules.json").write_text("{", encoding="utf-8")
        result = self.acceptance()
        with patch("sys.stdout", new_callable=io.StringIO) as output:
            maintenance.print_result(result, False)
        self.assertIn("_registry/retrieval_questions.json", output.getvalue())
        self.assertIn("_registry/idea_match_rules.json", output.getvalue())

    def test_a_missing_entry_note_does_not_hide_other_notes(self):
        self.questions[0].update(question="Bread and flour?", seed_title="Old name")
        without = retrieval.retrieve_question(query="Bread and flour?", vault=self.vault)
        self.assertEqual(without["seed_note"]["title"], "Bread")
        self.put("retrieval_questions.json", self.questions)
        self.assertEqual(retrieval.retrieve_question(query="Bread and flour?", vault=self.vault)["seed_note"]["title"], "Bread")
        first = self.acceptance()["five_question_retrieval"]["questions"][0]
        self.assertEqual((first["status"], first["missing_or_weak_links"][0]["seed_title"]), ("insufficient_evidence", "Old name"))

    def test_the_overall_result_says_why_a_question_is_not_ready(self):
        self.put("retrieval_questions.json", self.questions)
        overall = self.acceptance()
        self.assertEqual(overall["status"], "needs_review")
        self.assertEqual([row["question_id"] for row in overall["five_question_retrieval"]["questions"]], [f"q{i}" for i in range(5)])
        for row in overall["five_question_retrieval"]["questions"]:
            self.assertEqual(row["status"], "needs_bridge")
            self.assertIn("missing_idea_layer_type", [link["reason"] for link in row["missing_or_weak_links"]])

    def test_the_programs_ship_no_questions_or_rules(self):
        for filename, kind in (("obsidian_idea_retrieval.py", "StandardQuestion"), ("obsidian_semantic_maintenance.py", "IdeaMatchRule")):
            tree = ast.parse((TOOLS / filename).read_text(encoding="utf-8-sig"))
            for call in ast.walk(tree):
                if isinstance(call, ast.Call) and getattr(call.func, "id", "") == kind:
                    values = [*call.args, *(item.value for item in call.keywords)]
                    self.assertFalse([value for value in values if isinstance(value, ast.Constant)], f"{filename}:{call.lineno}")


if __name__ == "__main__":
    unittest.main()

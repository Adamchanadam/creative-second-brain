"""A concept's name comes from the vault's own notes, never from a list inside the program."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime/workspace/tools"))
import obsidian_vault_adapter as adapter  # noqa: E402

GENERATED = """---
type: "concept"
concept_status: "graph_node"
graph_scope: "concept_links_only"
knowledge_point_records:
  - "KP-1"
---
"""
STATEMENT = "麵團要先在低溫慢慢發酵，香味才會出來。"


class ConceptNamesFromVaultTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory(dir=os.environ.get("BRAIN_TEST_TMPDIR"))
        self.addCleanup(folder.cleanup)
        self.vault = Path(folder.name) / "vault"
        (self.vault / "concepts").mkdir(parents=True)

    def note(self, name: str, *statements: str, head: str = GENERATED) -> Path:
        path = self.vault / "concepts" / f"{name}.md"
        path.write_text(head + f"# {name}\n\n## 定義來源\n\n" + "".join(f"- {line}\n" for line in statements) + "\n## 來源記錄\n", encoding="utf-8")
        return path

    def test_an_existing_note_keeps_its_name(self) -> None:
        note = self.note("低溫發酵", "另一句。", STATEMENT)
        self.assertEqual(adapter.concept_note_path(self.vault, STATEMENT), note)
        self.assertEqual(adapter.concept_note_path(self.vault, STATEMENT.rstrip("。")), note)

    def test_without_a_note_the_name_is_derived(self) -> None:
        derived = adapter.concept_note_path(self.vault, STATEMENT)
        self.assertFalse(derived.exists())
        self.assertEqual(derived.stem, adapter.concept_title_from_knowledge_point(STATEMENT))

    def test_a_note_with_the_derived_name_wins(self) -> None:
        derived = self.note(adapter.concept_title_from_knowledge_point(STATEMENT), "別的句子。")
        self.note("低溫發酵", STATEMENT)
        self.assertEqual(adapter.concept_note_path(self.vault, STATEMENT), derived)

    def test_a_note_added_or_changed_later_is_seen(self) -> None:
        self.assertFalse(adapter.concept_note_path(self.vault, STATEMENT).exists())
        note = self.note("低溫發酵", "未寫好。")
        self.assertNotEqual(adapter.concept_note_path(self.vault, STATEMENT), note)
        self.note("低溫發酵", "已寫好。", STATEMENT)
        self.assertEqual(adapter.concept_note_path(self.vault, STATEMENT), note)

    def test_handwritten_withdrawn_and_unreadable_notes_are_passed_over(self) -> None:
        self.note("A 手寫", STATEMENT, head="")
        self.note("B 已撤回", STATEMENT, head=GENERATED.replace("graph_node", "superseded"))
        (self.vault / "concepts" / "C 不是文字.md").write_bytes(b"\xff\xfe\x00\x81")
        note = self.note("低溫發酵", STATEMENT)
        self.assertEqual(adapter.concept_note_path(self.vault, STATEMENT), note)

    def test_a_vault_without_concepts_still_gets_a_name(self) -> None:
        (self.vault / "concepts").rmdir()
        self.assertEqual(adapter.concept_note_path(self.vault, STATEMENT).parent.name, "concepts")


if __name__ == "__main__":
    unittest.main()

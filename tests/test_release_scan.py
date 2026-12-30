"""The release scan: private content cannot be let through by an exception for one file."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import release  # noqa: E402


class ReleaseScanTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory(dir=os.environ.get("BRAIN_TEST_TMPDIR"))
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def scan(self, data: bytes, **config) -> None:
        (self.root / "tool.py").write_bytes(data)
        release.scan(self.root, self.root, config)

    def test_a_file_exception_never_covers_private_content(self) -> None:
        for private in ({"words": ["Rye Diary"]}, {"private_patterns": ["rye diary"]}):
            with self.subTest(private), self.assertRaisesRegex(ValueError, "private terms found"):
                self.scan(b'TITLE = "Rye Diary"', allowed={"tool.py": ["Rye Diary"]}, **private)

    def test_a_public_phrase_is_allowed_everywhere(self) -> None:
        self.scan(b"made by Rye Diary Studio", words=["Rye Diary"], allowed={"*": ["Rye Diary Studio"]})

    def test_a_file_exception_still_covers_an_internal_term(self) -> None:
        self.scan(b"see INTERNAL_NOTE", patterns=["INTERNAL_NOTE"], allowed={"tool.py": ["INTERNAL_NOTE"]})
        with self.assertRaisesRegex(ValueError, "private terms found"):
            self.scan(b"see INTERNAL_NOTE", patterns=["INTERNAL_NOTE"])

    def test_compressed_bytes_are_not_read_as_a_name_but_their_text_is(self) -> None:
        self.scan(b"\x00\x01Rye\x02\x00", private_patterns=["\\brye\\b"])
        with self.assertRaisesRegex(ValueError, "private terms found"):
            self.scan(b"\x00\x01made by Rye\x02\x00", private_patterns=["\\brye\\b"])

    def test_words_are_found_inside_binary_and_utf16_files(self) -> None:
        for data in (b"\x00\x01" + "低溫發酵筆記".encode("utf-8") + b"\x02\x00", "見低溫發酵筆記".encode("utf-16")):
            with self.subTest(data), self.assertRaisesRegex(ValueError, "private terms found"):
                self.scan(data, words=["低溫發酵筆記"])


if __name__ == "__main__":
    unittest.main()

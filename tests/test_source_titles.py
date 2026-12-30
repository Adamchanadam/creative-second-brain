import sys
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "runtime" / "workspace"
sys.path.insert(0, str(ROOT))
from tools import compiler_worker_v2 as worker, ingest_rail as rail


class SourceTitleTests(unittest.TestCase):
    def test_text_lines(self):
        samples = [
            ("這是一段完整說明。", ""),
            ("第一句。第二句！", ""),
            ("字" * 41, ""),
            ("### 一個標題\n正文。", "一個標題"),
            ("這是問題嗎？", "這是問題嗎？"),
            ("真的可行嗎？！", "真的可行嗎？！"),
            ("為何要寫作？三個理由", "為何要寫作？三個理由"),
            ("今天學到一件事。其實寫筆記不用追求完美", ""),
            ("I tried this tool today. It changed how I read", ""),
            ("「不要把第一句當標題。」", ""),
            ("Dr. Strange explains vs. repeats", "Dr. Strange explains vs. repeats"),
            *((title, title) for title in ("1. 如何建立個人知識庫", "Part 1. Overview", "John F. Kennedy on Leadership", "Vol. 2 Notes", "Apple Inc. Strategy")),
            ("這是主題：", "這是主題："),
            ("A" * 100, "A" * 100),
            ("短標題\n正文第一句。", "短標題"),
            ("An abbreviation e.g.", "An abbreviation e.g."),
            ("A pause...", "A pause..."),
        ]
        for body, expected in samples:
            with self.subTest(body=body):
                self.assertEqual(worker.source_derived_text_title(body), expected)

    def test_missing_title_creates_no_job(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.txt"
            source.write_text("這是一段沒有標題的完整說明。", encoding="utf-8")
            args = SimpleNamespace(root=root, text_file=source, title=None, image_file=None, url=None)
            before = sorted(p.name for p in root.iterdir())
            result = rail.start(args)
            self.assertEqual((result["status"], result["action"]), ("needs_input", "provide_title"))
            self.assertEqual(result["rerun"][-2:], ["--title", "<標題>"])
            self.assertEqual(sorted(p.name for p in root.iterdir()), before)
            args.title = "自行指定"
            self.assertIsNone(rail.text_title_request(args))
            untitled = SimpleNamespace(root=root, text_file=source, title=None, image_file=None, url=None)
            args.source_id, args.job_id, args.slug, args.profile = "KS-VS-9001", "TITLE-TEST", "fixture", "article"
            rail.start(args)
            _, package, _ = rail.paths(root, "TITLE-TEST")
            self.assertEqual(worker.read_json(package / "input_bundle.json")["title"], "自行指定")
            self.assertIsNone(rail.text_title_request(untitled), "已開始的同一份全文不用再問標題")

    def test_web_title_rules(self):
        cases = [("Example", "Article", "example", "Article"),
                 ("Example", "", "example", "Example"),
                 ("Story | Example", "", "Example", "Story"),
                 ("Story | Subtitle", "", "Example", "Story | Subtitle"),
                 ("Story — Part one | Example", "", "Example", "Story — Part one"),
                 ("owner - Story · Example — Maker", "", "Example — Maker", "owner - Story"),
                 ("StoryExample", "", "Example", "StoryExample"),
                 ("Example", "\n  Deep Dive | Example \n", "Example", "Deep Dive"),
                 ("為何我們需要知識庫｜關鍵評論", "", "關鍵評論", "為何我們需要知識庫"),
                 ("甲｜乙", "", "關鍵評論", "甲｜乙")]
        for title, share, site, expected in cases:
            with self.subTest(title=title):
                self.assertEqual(worker.normalize_web_title(title, share, site), expected)

    def test_html_meta_attribute_order(self):
        for meta in ('<meta property="og:title" content="Page"><meta content="Site" property="og:site_name">',
                     '<meta content="Page" property="og:title"><meta property="og:site_name" content="Site">'):
            self.assertEqual(worker.extract_title(meta + '<h1>Site</h1>'), "Page")
            self.assertEqual(worker.extract_title(meta + '<title>Topic | subtitle</title>'), "Topic | subtitle")

    def test_api_capture_uses_shared_rule_and_explicit_title_wins(self):
        for supplied, expected in ((None, "Actual page"), ("My choice | Site", "My choice | Site")):
            with self.subTest(supplied=supplied), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                payload = {"data": {"metadata": {"ogTitle": "Actual page", "ogSiteName": "Site"}}}
                capture = {"status": "captured", "raw_response": payload, "markdown": "Fictional article body.",
                           "title": "Site", "response_url": "https://example.test/article", "provider": "firecrawl",
                           "attempts": [], "elapsed_seconds": 0}
                args = SimpleNamespace(root=root, url="https://example.test/article", source_id="KS-VS-9001",
                    job_id="WEB-TEST", title=supplied, slug="fixture", profile="article", timeout_seconds=1,
                    asset_mode=worker.ASSET_MODE_KNOWLEDGE)
                with patch.object(worker, "capture_url_api_first", return_value=capture), contextlib.redirect_stdout(io.StringIO()):
                    worker.command_accept_url(args)
                bundle = worker.read_json(worker.package_dir(root, "KS-VS-9001", "fixture") / "input_bundle.json")
                self.assertEqual(bundle["title"], expected)


if __name__ == "__main__":
    unittest.main()

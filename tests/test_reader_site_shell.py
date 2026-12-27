"""Regression checks for the shared site shell."""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'runtime' / 'workspace' / 'tools'))
import reader_shell
import knowledge_nebula


class SiteShellTests(unittest.TestCase):
    def test_navigation_and_content_are_stable(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get('BRAIN_TEST_TMPDIR') or None) as tmp:
            parent = Path(tmp)
            vault = parent / 'vault'
            output = vault / 'outcome-pages'
            output.mkdir(parents=True)
            (parent / 'index.html').write_text('home', encoding='utf-8')
            (output / 'nebula.html').write_text('sky', encoding='utf-8')
            body = '<main><h1>內容</h1><p>原文 &amp; 標點。</p></main>'
            original = '<html><head></head><body>' + body + '</body></html>'
            for page, active in [('A_outcome.html', 'knowledge'), ('thinking/ASK-1.html', 'thinking'), ('notes/N-1.html', 'knowledge'), ('knowledge.html', 'knowledge'), ('thinking.html', 'thinking'), ('index.html', 'knowledge')]:
                result = reader_shell.apply_theme(original, output / page, vault, active)
                self.assertIn(body, result)
                self.assertEqual(result, reader_shell.apply_theme(result, output / page, vault, active))
                nav = result.split('id="brain-site-nav"', 1)[1].split('</nav>', 1)[0]
                names = ['工作首頁', '知識成果', '思考紀錄', '知識星雲']
                self.assertEqual(sorted(names, key=nav.index), names)
                self.assertNotIn('成果總覽', nav)
                current = nav.split('aria-current="page"', 1)[0]
                self.assertIn('title="' + ('思考紀錄' if active == 'thinking' else '知識成果') + '"', current.rsplit('<a ', 1)[-1])
            old = original.replace('<body>', '<body><aside id="brain-site-nav" class="brain-sidebar"><nav>成果總覽</nav></aside>')
            updated = reader_shell.apply_theme(old, output / 'knowledge.html', vault, 'knowledge')
            self.assertNotIn('成果總覽', updated.split('id="brain-site-nav"', 1)[1].split('</nav>', 1)[0])
            self.assertNotIn('<aside id="brain-site-nav"', updated)

    def test_search_file_and_star_link(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get('BRAIN_TEST_TMPDIR') or None) as tmp:
            root = Path(tmp)
            (root / 'index.html').write_text('home', encoding='utf-8')
            vault = root / 'knowledge-base-vault'
            output = vault / 'outcome-pages'
            output.mkdir(parents=True)
            article = output / 'A_outcome.html'
            article.write_text('<html><head></head><body><main>原文</main></body></html>', encoding='utf-8')
            nodes = [dict(id='A', kind='source', title='標題', copy='摘要 </script> 全文', href='A_outcome.html', date='2026-01-01'),
                     dict(id='B', kind='source', title='另一文章', copy='另一摘要', href='B_outcome.html', date='2026-01-02'),
                     dict(id='T', kind='thought', title='思考', copy='思考摘要', href='thinking/T.html', date='2026-01-03'),
                     dict(id='idea-1', kind='idea', title='概念', copy='摘要', href='')]
            (output/'knowledge.html').write_text('<script type="application/json" id="catalog-data">' + json.dumps({'items': [{'source_id': 'A', 'title': '目錄標題', 'summary': '目錄摘要 </script> 全文'}]}, ensure_ascii=False).replace('<', '\\u003c') + '</script>', encoding='utf-8')
            data = dict(nodes=nodes, sourceCount=1, ideaCount=1, edges=[], snapshot='test', warnings=[])
            with patch.object(knowledge_nebula, 'collect', return_value=data):
                knowledge_nebula.build(root)
                nebula = (output / 'nebula.html').read_text(encoding='utf-8')
                nav = nebula.split('id="brain-site-nav"', 1)[1].split('</nav>', 1)[0]
                names = ['工作首頁', '知識成果', '思考紀錄', '知識星雲']
                self.assertEqual(sorted(names, key=nav.index), names)
                self.assertIn('title="知識星雲" aria-current="page"', nav)
                search = output / 'reader-search.js'
                raw = search.read_text(encoding='utf-8')
                self.assertNotIn('</script>', raw)
                index = json.loads(raw.removeprefix('window.BRAIN_SEARCH=').rstrip().removesuffix(';'))
                self.assertCountEqual([n['i'] for n in index['nodes']], [n['id'] for n in nodes])
                self.assertEqual(len(index['nodes']), len({n['i'] for n in index['nodes']}))
                self.assertEqual((index['nodes'][0]['t'], index['nodes'][0]['c']), ('標題', '摘要 </script> 全文'))
                before = search.stat().st_mtime_ns
                knowledge_nebula.build(root)
                self.assertEqual(search.stat().st_mtime_ns, before)
            doc = article.read_text(encoding='utf-8')
            self.assertIn('在知識星雲打開', reader_shell.apply_theme(doc, article, vault, 'knowledge'))
            self.assertNotIn('class="brain-star-link"', reader_shell.apply_theme(doc, output/'other.html', vault, 'knowledge'))

    def test_home_uses_shared_header_style(self):
        css = reader_shell.site_header_css()
        self.assertIn('.fs-nav', css)
        home_css = (ROOT / 'runtime/workspace/assets/guide/home.css').read_text(encoding='utf-8')
        self.assertNotIn('.fs-nav{display:flex;align-items:center;gap:4px;margin-left:auto}', home_css)

    def test_header_does_not_style_nebula_and_shared_assets_have_no_tags(self):
        css = reader_shell.site_header_css()
        # Each ordinary selector is explicitly confined to reader or desk mode.
        css = re.sub(r'@media[^{}]+\{', '', re.sub(r'/\*.*?\*/', '', css, flags=re.S))
        for selectors in re.findall(r'([^{}]+)\{[^{}]*\}', css):
            for selector in selectors.split(','):
                self.assertRegex(selector, r'data-brain-visual=["\'](?:reader|desk)["\']')
        for name in ('reader_visual.css', 'reader_passage.js'):
            source = (ROOT / 'runtime/workspace/tools' / name).read_text(encoding='utf-8').lower()
            for forbidden in ('<main', '<body', '</head>'):
                self.assertNotIn(forbidden, source)

    def test_home_navigation_and_reader_header_markup(self):
        destinations = dict(guide='index.html', knowledge='knowledge.html', thinking='thinking.html', nebula='nebula.html')
        import daily_home
        sys.path.insert(0, str(ROOT / 'scripts'))
        import setup_workspace
        nav = daily_home.render(assets=ROOT / 'runtime/workspace/assets/guide',
                                entries=setup_workspace.entry_contract('public-portable'),
                                title='首頁', version='1.10.0', note='', base='vault/outcome-pages/',
                                data={}, direction='', ai_setup=False, core='/* core */', shaders='/* shaders */')
        nav = nav.split('id="brain-site-nav"', 1)[1].split('</nav>', 1)[0]
        names = ['工作首頁', '知識成果', '思考紀錄', '知識星雲']
        self.assertEqual(sorted(names, key=nav.index), names)
        self.assertIn('title="工作首頁" aria-current="page"', nav)
        with tempfile.TemporaryDirectory(dir=os.environ.get('BRAIN_TEST_TMPDIR') or None) as tmp:
            parent = Path(tmp)
            vault = parent / 'vault'
            vault.mkdir()
            (parent / 'index.html').write_text('home', encoding='utf-8')
            result = reader_shell.apply_theme('<html><head></head><body><main>內文</main></body></html>', vault / 'outcome-pages/notes/N-1.html', vault, 'knowledge')
            shell = result.split('data-brain-shell="site"', 1)[0].rsplit('<aside ', 1)[-1]
            self.assertIn('fs-bar', shell)
            self.assertIn('class="fs-brand"', result.split('data-brain-shell="site"', 1)[1].split('</aside>', 1)[0])

    def test_stale_job_does_not_block(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get('BRAIN_TEST_TMPDIR') or None) as tmp:
            jobs = Path(tmp) / 'outputs' / 'compiler_worker_v2' / '_jobs'
            jobs.mkdir(parents=True)
            job = jobs / 'job.json'
            job.write_text(json.dumps({'schema_version': 'compiler_worker_v2_job_v1', 'source_id': 'A', 'status': 'running'}), encoding='utf-8')
            for days, blocked in [(13, True), (15, False)]:
                stamp = time.time() - days * 86400
                os.utime(job, (stamp, stamp))
                before = job.read_bytes(), job.stat().st_mtime_ns
                self.assertEqual(reader_shell._active_compiler_job_for_source(Path(tmp), 'A'), blocked)
                self.assertEqual((job.read_bytes(), job.stat().st_mtime_ns), before)
            job.write_text(json.dumps({'schema_version': 'compiler_worker_v2_job_v1', 'source_id': 'A', 'status': 'running', 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}), encoding='utf-8')
            stamp = time.time() - 15 * 86400
            os.utime(job, (stamp, stamp))
            self.assertTrue(reader_shell._active_compiler_job_for_source(Path(tmp), 'A'))

class SharedShellIsNotArticleContentTests(unittest.TestCase):
    def test_no_shared_part_reads_as_an_unfinished_article(self):
        import outcome_page_quality_audit as audit
        for name in ('reader_passage.js', 'reader_visual.css', 'reader_theme.css'):
            self.assertEqual(audit.placeholder_terms_in(Path(reader_shell.__file__).with_name(name).read_text(encoding='utf-8')), [], name)


if __name__ == '__main__':
    unittest.main()

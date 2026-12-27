"""Regression checks for generated files and saved user text."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'runtime' / 'workspace' / 'tools'))
sys.path.insert(0, str(ROOT / 'scripts'))
import knowledge_nebula as nebula
import atomic_replace
import workspace_home_renderer as home
import reader_shell
import setup_workspace
import ingest_rail
import outcome_page_quality_audit as audit
import outcome_catalog
import thinking_archive
import knowledge_nebula_server as server
import outcome_page_generator as generator

RUNTIME = ROOT / 'runtime' / 'workspace'
ENTRIES = setup_workspace.entry_contract('public-portable')


class RebuildableFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get('BRAIN_TEST_TMPDIR'))
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.vault = self.root / 'vault'
        self.output = self.vault / 'outcome-pages'
        self.output.mkdir(parents=True)
        (self.root / 'brain.json').write_text(json.dumps({'vault': 'vault'}), encoding='utf-8')
        self.graph = {'nodes': [], 'edges': [], 'sourceCount': 0, 'ideaCount': 0,
                      'snapshot': 'test', 'warnings': []}
        self.args = dict(runtime=RUNTIME, workspace=self.root, vault_rel='vault',
                         display_name='測試', package_version='1.10.0', entries=ENTRIES)

    def build(self):
        with patch.object(nebula, 'collect', return_value=self.graph):
            return nebula.build(self.root)

    def test_title_containing_template_markers_is_preserved(self):
        registry = self.vault / '_registry' / 'sources.jsonl'
        registry.parent.mkdir()
        registry.write_text('', encoding='utf-8')
        graph = {'nodes': [dict(id='a', kind='source', group='unlinked',
                               title='@@ [] <main </script>', p=[0, 0, 0])], 'edges': []}
        with patch.object(home, 'compute_direction', return_value={'cross_source_relation_count': 0, 'signals': {}}):
            page = home.document(**self.args, graph=graph)
        self.assertIn('@@ []', page)

    def test_nebula_template_markers_in_user_text_remain_data(self):
        self.graph['nodes'] = [dict(id='a', kind='source', title='<!--SITE-NAV-->',
                                    copy='/*__SHADERS__*/', href='', date='')]
        self.build()
        page = (self.output / 'nebula.html').read_text(encoding='utf-8')
        self.assertTrue('\\u003c!--SITE-NAV-->' in page)
        self.assertTrue('/*__SHADERS__*/' in page)

    def test_source_title_placeholder_is_excluded_across_page(self):
        sources = self.vault / 'sources'
        sources.mkdir()
        title = '讀懂 [] 和 <main 及 </script> 的寫法'
        (sources / 'SRC-1_note.md').write_text('---\ntitle: "' + title + '"\n---\n', encoding='utf-8')
        page = self.output / 'SRC-1_outcome.html'
        page.write_text('<html><title>讀懂 [] 和 &lt;main 及 &lt;/script&gt; 的寫法</title><main><h1>讀懂 [] 和 的寫法</h1><p>AI 另寫 []，待補</p></main></html>', encoding='utf-8')
        result = audit.audit_page(page, self.vault)
        self.assertNotIn('[]', result['placeholder_issues'])
        self.assertFalse(any('[]' in issue for issue in result['reader_surface_issues']))
        self.assertIn('待補', result['placeholder_issues'])
        self.assertTrue(any('待補' in issue for issue in result['reader_surface_issues']))

    def test_title_backslashes_are_literal_in_legacy_heading(self):
        for title in (r'文字\1', r'文字\g<0>'):
            body = '# ' + title + '\\ — 個人應用'
            self.assertEqual(generator.reader_safe_application_body(body, title), '# ' + title + ' — 個人應用')

    def test_broken_catalogue_is_not_input_to_nebula(self):
        (self.output / 'knowledge.html').write_text('<script type="application/json" id="catalog-data">broken</script>', encoding='utf-8')
        self.build()
        self.assertTrue((self.output / 'reader-search.js').is_file())

    def test_search_title_and_summary_come_from_saved_note(self):
        note = self.vault / 'sources' / 'A.md'
        note.parent.mkdir()
        note.write_text('---\ntitle: "筆記標題"\nsummary: "筆記摘要"\n---\n', encoding='utf-8')
        self.graph['nodes'] = [dict(id='A', kind='source', title='其他標題', copy='其他摘要',
                                    sourcePath='sources/A.md', href='', date='')]
        self.build()
        raw = (self.output / 'reader-search.js').read_text(encoding='utf-8')
        row = json.loads(raw.removeprefix('window.BRAIN_SEARCH=').strip().removesuffix(';'))['nodes'][0]
        self.assertEqual((row['t'], row['c']), ('筆記標題', '筆記摘要'))

    def test_unreadable_search_file_is_rebuilt(self):
        (self.output / 'reader-search.js').write_bytes(b'\xff')
        self.build()
        self.assertTrue((self.output / 'reader-search.js').read_text(encoding='utf-8').startswith('window.BRAIN_SEARCH='))

    def test_damaged_nebula_is_rebuilt(self):
        target = self.output / 'nebula.html'
        for damaged in (b'', b'\xff', nebula.MARKER.encode() + b'\n\xff'):
            with self.subTest(damaged=damaged):
                target.write_bytes(damaged)
                self.build()
                self.assertIn(nebula.MARKER, target.read_text(encoding='utf-8'))

    def test_missing_registry_keeps_existing_home(self):
        destination = self.root / 'index.html'
        destination.write_bytes(b'previous home')
        home.render_result(**self.args)
        self.assertEqual(destination.read_bytes(), b'previous home')

    def test_bad_library_keeps_existing_home(self):
        registry = self.vault / '_registry' / 'sources.jsonl'
        registry.parent.mkdir()
        registry.write_text('bad', encoding='utf-8')
        destination = self.root / 'index.html'
        destination.write_bytes(b'previous home')
        with patch.object(nebula, 'collect', side_effect=ValueError('bad registry')):
            home.render_result(**self.args)
        self.assertEqual(destination.read_bytes(), b'previous home')

    def test_refresh_skips_unreadable_page(self):
        bad = self.output / 'notes' / 'N-bad.html'
        bad.parent.mkdir()
        bad.write_bytes(b'\xff')
        result = reader_shell.refresh_current_reader_visuals(self.vault, root=self.root)
        self.assertIn(str(bad), result['skipped_pages'])

    def test_refresh_skips_empty_note(self):
        bad = self.output / 'notes' / 'N-empty.html'
        bad.parent.mkdir()
        bad.write_bytes(b'')
        result = reader_shell.refresh_current_reader_visuals(self.vault, root=self.root)
        self.assertIn(str(bad), result['skipped_pages'])

    def test_refused_nebula_replacements_can_be_retried(self):
        self.graph['nodes'] = [dict(id='a', kind='source', title='新標題', copy='', href='', date='')]
        replace = atomic_replace.os.replace
        for name in ('reader-search.js', 'nebula.html'):
            def refuse(source, target):
                if Path(target).name == name:
                    raise PermissionError('locked')
                return replace(source, target)
            with self.subTest(name=name), patch.object(atomic_replace.os, 'replace', side_effect=refuse), \
                    patch.object(atomic_replace, 'WAIT_SECONDS', 0):
                with self.assertRaises(PermissionError):
                    self.build()
        self.build()
        self.assertIn('新標題', (self.output / 'nebula.html').read_text(encoding='utf-8'))
        self.assertFalse(list(self.output.glob('*.tmp-*')))
        self.assertFalse(list(self.output.glob('.*.reader-pending')))

    def test_legacy_pending_files_do_not_block_a_build(self):
        leftovers = [self.output / (name + '.tmp-' + str(os.getpid())) for name in ('reader-search.js', 'nebula.html')]
        for path in leftovers: path.write_bytes(b'old')
        self.build()
        self.assertTrue(all(path.read_bytes() == b'old' for path in leftovers))

    def test_pages_without_head_and_uppercase_head_get_relative_links(self):
        for name, source in [('notes/N-a.html', '<html><main>text</main></html>'),
                             ('knowledge.html', '<html><head></HEAD><body><main>text</main></body></html>')]:
            with self.subTest(name=name):
                page = self.output / name
                result = reader_shell.apply_theme(source, page, self.vault)
                self.assertIn(('../' if name.startswith('notes/') else './') + 'reader-shell.css', result)
                self.assertEqual(result, reader_shell.apply_theme(result, page, self.vault))

    def test_locked_shell_reports_failure_and_preserves_old_bytes(self):
        target = self.output / 'reader-shell.css'
        target.write_bytes(b'old')
        real = reader_shell.atomic_reader_write
        def replace(path, text):
            if path == target:
                raise PermissionError('[WinError 32] in use')
            real(path, text)
        with patch.object(reader_shell, 'atomic_reader_write', side_effect=replace):
            failures = reader_shell.write_shell(self.output)
        self.assertEqual(target.read_bytes(), b'old')
        self.assertEqual(len(failures), 1)
        self.assertIn('共用外殼未能更新', home.reader_notice({'shell_failures': failures}))

    def test_service_error_reason_distinguishes_busy_and_bad_data(self):
        self.assertIsNone(server.error_reason(reader_shell.ReaderBusy('busy')))
        self.assertIsNone(server.error_reason(OSError('busy')))
        self.assertEqual(server.error_reason(nebula.ReaderAssetError('asset')), 'asset')
        self.assertIn('知識庫資料讀不到', server.error_reason(ValueError('bad')))

    def test_catalogues_with_invalid_utf8_are_rebuilt(self):
        for name in ('index.html', 'knowledge.html', 'thinking.html'):
            (self.output / name).write_bytes(b'\xff')
        outcome_catalog.write_catalog_pages([], self.output, 20, vault=self.vault)
        for name in ('index.html', 'knowledge.html', 'thinking.html'):
            self.assertIn('catalog-data', (self.output / name).read_text(encoding='utf-8'))

    def test_unreadable_generated_note_and_thinking_readers_are_rebuilt(self):
        for name in ('notes/N-test.html', 'thinking/ASK-test.html'):
            page = self.output / name
            page.parent.mkdir(exist_ok=True)
            page.write_bytes(b'\xff')
            thinking_archive.atomic_text(self.vault, page, '<html>rebuilt</html>')
            self.assertEqual(page.read_text(encoding='utf-8'), '<html>rebuilt</html>')

    def test_unreadable_home_is_rebuilt_when_library_is_available(self):
        registry = self.vault / '_registry' / 'sources.jsonl'
        registry.parent.mkdir()
        registry.write_text('', encoding='utf-8')
        destination = self.root / 'index.html'
        destination.write_bytes(b'\xff')
        result = home.render_result(**self.args, graph={'nodes': [], 'edges': []})
        self.assertEqual(result['status'], 'updated')
        self.assertTrue(destination.read_text(encoding='utf-8').startswith('<!doctype html>'))

    def test_unreadable_old_note_with_unknown_source_is_skipped(self):
        (self.vault / 'thinking').mkdir()
        folder = self.output / 'notes'
        folder.mkdir()
        page = folder / 'N-old.html'
        page.write_bytes(b'\xff')
        self.assertEqual(thinking_archive.export_records(self.vault, self.output), [])
        self.assertEqual(page.read_bytes(), b'\xff')

    def test_locked_home_reports_the_reason(self):
        registry = self.vault / '_registry' / 'sources.jsonl'
        registry.parent.mkdir()
        registry.write_text('', encoding='utf-8')
        (self.root / 'index.html').write_bytes(b'old')
        with patch.object(home, 'atomic_text', side_effect=PermissionError('[WinError 32] in use')):
            result = home.render_result(**self.args, graph={'nodes': [], 'edges': []})
        self.assertEqual(result['status'], 'kept')
        self.assertIn('檔案正被其他程式使用', home.reader_notice(result))
        self.assertEqual((self.root / 'index.html').read_bytes(), b'old')

    def test_advance_reports_only_current_projection(self):
        kept = {'status': 'kept', 'reason': 'locked'}
        orders = [{'action': 'project_and_readback'}, {'action': 'stop', 'status': 'completed'}]
        with patch.object(ingest_rail, 'work_order', side_effect=orders), \
             patch.object(ingest_rail, 'paths', return_value=({}, self.root, self.root / 'kp.json')), \
             patch.object(ingest_rail, 'measured', return_value={'home': kept, 'reader_notice': 'current'}), \
             patch.object(ingest_rail.worker, 'read_json', return_value={'commit_home': {'reason': 'old'}}):
            result = ingest_rail.advance(self.root, 'job', self.vault)
        self.assertEqual(result['home'], kept)
        self.assertEqual(result['reader_notice'], 'current')
        with patch.object(ingest_rail, 'work_order', return_value={'action': 'stop', 'status': 'completed'}), \
             patch.object(ingest_rail, 'paths', return_value=({}, self.root, self.root / 'kp.json')), \
             patch.object(ingest_rail.worker, 'read_json', return_value={'commit_home': kept}):
            result = ingest_rail.advance(self.root, 'job', self.vault)
        self.assertNotIn('home', result)
        self.assertNotIn('reader_notice', result)

    def test_incremental_result_carries_home_separately(self):
        kept = {'status': 'kept', 'reason': '[WinError 32] in use'}
        def catalog(entries, output, size, **kwargs):
            kwargs['nebula_report']['nebula'] = {'status': 'unchanged', 'home': kept}
            return [output / 'index.html']
        with patch.object(generator, 'generate_outcome_page', return_value={'output': str(self.output / 'A_outcome.html')}), \
             patch.object(generator, 'cleanup_retired_taste_routes', return_value=[]), \
             patch.object(generator, 'discover_source_ids', return_value=[]), \
             patch.object(generator, 'write_paginated_index', side_effect=catalog), \
             patch.object(generator, 'render_portal_markdown', return_value='portal'):
            result = generator.generate_incremental_outcome(source_id='A', vault=self.vault,
                output_dir=self.output, portal=self.vault / 'portal.md', root=self.root)
        self.assertEqual(result['home'], kept)

    def test_permission_errors_have_plain_path_free_reasons(self):
        registry = self.vault / '_registry' / 'sources.jsonl'
        registry.parent.mkdir()
        registry.write_text('', encoding='utf-8')
        error = PermissionError(5, '存取被拒', 'C:/private/index.html')
        with patch.object(home, 'atomic_text', side_effect=error):
            result = home.render_result(**self.args, graph={'nodes': [], 'edges': []})
        self.assertEqual(result['reason'], '檔案正被其他程式使用或不可寫入')
        self.assertEqual(home.reader_notice(result), '工作首頁未能更新：檔案正被其他程式使用或不可寫入。關閉使用它的程式後，下次入庫或按同步便會補上；仍未更新請讓 AI 檢查。')
        with patch.object(reader_shell, 'atomic_reader_write', side_effect=error):
            failures = reader_shell.write_shell(self.output)
        self.assertTrue(all(row['reason'] == result['reason'] for row in failures))
        error = OSError(28, '磁碟已滿', 'C:/private/index.html')
        with patch.object(home, 'atomic_text', side_effect=error):
            result = home.render_result(**self.args, graph={'nodes': [], 'edges': []})
        self.assertEqual(result['reason'], '磁碟已滿')
        with patch.object(reader_shell, 'atomic_reader_write', side_effect=error):
            failures = reader_shell.write_shell(self.output)
        self.assertTrue(all(row['reason'] == '磁碟已滿' for row in failures))

    def test_only_latest_shell_attempt_is_reported(self):
        failure = {'reason': 'locked'}
        def catalog(entries, output, size, **kwargs):
            kwargs['nebula_report']['shell_failures'] = [failure]
            return [output / 'index.html']
        with patch.object(thinking_archive, 'write_shell', create=True) as writer:
            thinking_archive.export_records(self.vault, self.output)
        writer.assert_not_called()
        with patch.object(generator, 'generate_outcome_page', return_value={'output': str(self.output / 'A_outcome.html'), 'shell_failures': [failure]}), \
             patch.object(generator, 'cleanup_retired_taste_routes', return_value=[]), \
             patch.object(generator, 'discover_source_ids', return_value=[]), \
             patch.object(generator, 'write_paginated_index', side_effect=catalog), \
             patch.object(generator, 'render_portal_markdown', return_value='portal'):
            result = generator.generate_incremental_outcome(source_id='A', vault=self.vault, output_dir=self.output, portal=self.vault / 'portal.md', root=self.root)
        self.assertEqual(result['home']['shell_failures'], [failure])

    def test_service_clears_transient_error_and_retains_home_reason(self):
        from types import SimpleNamespace
        state = SimpleNamespace(root=self.root, applied_reader_input='same', paused_reader_input=None,
                                projection_pause=None, update_error=False, error_reason=None, home_reason='keep')
        state.watch_stop = SimpleNamespace(wait=unittest.mock.Mock(side_effect=[False, False, False, True]))
        with patch.object(server, 'reader_input_stamp', side_effect=[ValueError('bad'), 'same', 'same']):
            server.NebulaServer.watch(state, 0)
        self.assertFalse(state.update_error)
        self.assertIsNone(state.error_reason)
        self.assertEqual(state.home_reason, 'keep')
        state.update_error = True
        with patch.object(server, 'reader_input_stamp', return_value='same'), \
             patch.object(server, 'projection_guard', return_value={'allowed': False, 'kind': 'pause', 'reason': 'pause', 'files': []}), \
             patch.object(server, 'record_projection_pause'):
            with self.assertRaises(server.ProjectionPaused):
                server.NebulaServer.refresh_projections(state)
        self.assertFalse(state.update_error)
        self.assertTrue(state.home_reason)

    def test_zero_byte_nebula_is_rebuilt(self):
        target = self.output / 'nebula.html'
        target.write_bytes(b'\x00' * 1024)
        self.build()
        self.assertIn(nebula.MARKER, target.read_text(encoding='utf-8'))

    def test_resubmitting_locked_identical_plan_advances_without_event(self):
        plan = self.root / 'plan.json'
        plan.write_text('{"a": 1}', encoding='utf-8')
        digest = ingest_rail.plan_sha256({'a': 1})
        job = {'execution_contract': {'locked': True}, 'accepted_plan_sha256': digest}
        with patch.object(ingest_rail, 'paths', return_value=(job, self.root, self.root / 'kp.json')), \
             patch.object(ingest_rail, 'measured') as measured, \
             patch.object(ingest_rail, 'advance', return_value={'status': 'completed'}) as advance:
            result = ingest_rail.submit_plan_and_advance(self.root, 'job', plan, self.vault)
        self.assertEqual(result['status'], 'completed')
        measured.assert_not_called()
        advance.assert_called_once()

    def test_different_or_legacy_locked_plan_is_refused(self):
        plan = self.root / 'plan.json'
        plan.write_text('{"a": 2}', encoding='utf-8')
        for digest in (None, ingest_rail.plan_sha256({'a': 1})):
            job = {'execution_contract': {'locked': True}, 'accepted_plan_sha256': digest}
            with self.subTest(digest=digest), \
                 patch.object(ingest_rail, 'paths', return_value=(job, self.root, self.root / 'kp.json')), \
                 patch.object(ingest_rail, 'measured', side_effect=lambda *args, **kwargs: ingest_rail.submit_plan(**kwargs)):
                with self.assertRaisesRegex(ingest_rail.worker.CompilerWorkerV2Error, 'plan already locked'):
                    ingest_rail.submit_plan_and_advance(self.root, 'job', plan, self.vault)


if __name__ == '__main__':
    unittest.main()

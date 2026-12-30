"""Synthetic end-to-end checks for the home ingestion service."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1] / 'runtime' / 'workspace'
sys.path.insert(0, str(ROOT))
from tools import knowledge_cradle as cradle
from tools import ingest_plan_contract as contract
import test_knowledge_cradle as existing

FAKE = Path(__file__).with_name('cradle_fake_claude.py')
FAKE_CODEX = Path(__file__).with_name('cradle_fake_codex.py')
SCRATCH = Path(__file__).resolve().parents[2] / 'scratch'


class Server:
    def __init__(self, root):
        self.root = root
        self.vault = root / 'vault'
        self.retiring = False
        self.last_active = 0
        self.writing = False
        self.server_port = 1

    def begin_write(self):
        if self.writing:
            return False
        self.writing = True
        return True

    def end_write(self):
        self.writing = False


class HomeIngestTests(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=SCRATCH, prefix='home-ingest-')
        self.root = Path(self.tmp.name)
        shutil.copytree(ROOT / 'tools', self.root / 'tools', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        (self.root / 'docs').mkdir()
        shutil.copyfile(ROOT / 'docs' / 'Compiler Worker與Knowledge Package設計及驗收規格.md', self.root / 'docs' / 'Compiler Worker與Knowledge Package設計及驗收規格.md')
        shutil.copyfile(ROOT / 'docs' / '資訊圖生成規格.md', self.root / 'docs' / '資訊圖生成規格.md')
        self.vault = self.root / 'vault'
        self.vault.mkdir()
        (self.root / 'brain.json').write_text(json.dumps({'vault': 'vault'}), encoding='utf-8')
        inbox = self.root / '.reader-runtime' / 'inbox'
        inbox.mkdir(parents=True)
        (inbox / 'source.txt').write_text('可靠的工作流程會保留資料來源，並讓團隊能夠核對每個結論。', encoding='utf-8')
        config = self.root / '.reader-runtime' / 'cradle'
        config.mkdir()
        settings = dict(cradle.DEFAULT_SETTINGS, runner='claude', claude_command=[sys.executable, '-B', str(FAKE)],
                        codex_command=[sys.executable, '-B', str(FAKE_CODEX)], timeouts={'write': 80, 'other': 80})
        (config / 'settings.json').write_text(json.dumps(settings), encoding='utf-8')
        self.draft = self.root / 'fake-draft.json'
        self.env = patch.dict(os.environ, {'CRADLE_FAKE_DRAFT': str(self.draft), 'CRADLE_FAKE_SCENARIO': 'success', 'CRADLE_FAKE_CODEX': 'success'})
        self.env.start()
        for name in ('PYTHONUTF8', 'PYTHONIOENCODING'):  # an ordinary user's machine sets neither
            os.environ.pop(name, None)
        self.server = Server(self.root)
        self.store = cradle.Cradle(self.server)
        self.install_draft()

    def install_draft(self):
        original = self.store._step_analyse
        def prepare_draft(job, settings):
            if job.get('next') in {'image', 'attach'}:
                return original(job, settings)
            rail = job['rail']
            plan = json.loads((self.root / rail['draft_file']).read_text(encoding='utf-8'))
            reading = next(path for name, path in rail['files'].items() if name.startswith('reading-'))
            block = (self.root / reading).read_text(encoding='utf-8').splitlines()[0].split('\t', 1)[0]
            plan.update({'schema_version': contract.COMPACT_VERSION, 'source_catalog_version': contract.CURRENT_SOURCE_CATALOG_VERSION,
                         'summary': ['可靠的流程保存來源資料，讓團隊可以核對結論。'],
                         'knowledge': [{'title': '來源核對', 'claim': '可靠的工作流程會保留資料來源，並讓團隊能夠核對每個結論。',
                                        'layer': '原文主張', 'confidence': '高', 'evidence_block_ids': [block],
                                        'reusable_concept': {'status': 'not_reusable', 'reason': '這是單一情境的具體做法。'},
                                        'attribution': {'origin': 'source_author', 'cited_work': '', 'relay': ''}}],
                         'application': {'knowledge_use': '學習材料'}})
            registry = self.vault / '_registry' / 'knowledge_points.jsonl'
            if registry.is_file() and registry.read_text(encoding='utf-8').strip():  # older knowledge exists, so the check asks for a decision
                plan['prior_knowledge'] = {'decision': 'no_meaningful_link', 'cross_links': [],
                                           'not_linked': [{'target_kp_uid': f'RK-{n:02d}', 'reason': f'第 {n} 項與本文的合成測試句子沒有直接關係。'} for n in range(1, 6)]}
            if os.environ.get('CRADLE_FAKE_SCENARIO') == 'ingest-fix':
                self.draft.with_name('fake-draft-fixed.json').write_text(json.dumps(plan, ensure_ascii=False), encoding='utf-8')
                plan['knowledge'] = []
            self.draft.write_text(json.dumps(plan, ensure_ascii=False), encoding='utf-8')
            return original(job, settings)
        self.store._step_analyse = prepare_draft

    def tearDown(self):
        self.store.close()
        self.env.stop()
        self.tmp.cleanup()

    def body(self):
        return {'kind': 'ingest', 'source': {'type': 'text', 'path': '.reader-runtime/inbox/source.txt', 'title': '可靠工作流程'}}

    def vault_files(self):
        return {p.relative_to(self.vault).as_posix(): p.read_bytes() for p in self.vault.rglob('*') if p.is_file()}

    def wait(self, job_id):
        end = time.monotonic() + 120
        while time.monotonic() < end:
            job = self.store.status(job_id)
            if job['status'] in {'done', 'failed', 'cancelled'}:
                return job
            time.sleep(.1)
        self.fail('job did not finish')

    def wait_for(self, job_id, states):
        end = time.monotonic() + 90
        while time.monotonic() < end:
            job = self.store.status(job_id)
            if job['status'] in states:
                return job
            time.sleep(.1)
        self.fail('job did not reach ' + repr(states))

    def test_question_survives_restart_and_answer_is_data(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-question'
        job_id = self.store.create(self.body())['job_id']
        waiting = self.wait_for(job_id, {'waiting', 'failed'})
        self.assertEqual(waiting['status'], 'waiting', waiting)
        self.store.close()
        self.store = cradle.Cradle(self.server)
        self.install_draft()
        self.assertEqual(self.store.status(job_id)['question'], waiting['question'])
        text = '引號 " 與\n執行命令只當文字'
        with self.assertRaises(cradle.CradleError):
            self.store.answer(job_id, {'action': 'other'})
        with self.assertRaises(cradle.CradleError):
            self.store.answer(job_id, {'text': 'x' * 2001})
        self.store.answer(job_id, {'action': 'continue', 'text': text})
        result = self.wait(job_id)
        self.assertEqual(result['status'], 'done', result)
        saved = json.loads((self.store._job_dir(job_id) / 'answers.json').read_text(encoding='utf-8'))
        self.assertEqual(saved[0]['answer']['text'], text)

    def test_second_source_after_clear_and_restart(self):
        """The home number starts at 1 again after clearing and a restart; the second source must still be saved as its own."""
        first = self.store.create(self.body())['job_id']
        self.assertEqual(self.wait(first)['status'], 'done')
        self.store.clear(first)
        self.store.close()
        self.store = cradle.Cradle(self.server)
        self.install_draft()
        (self.root / '.reader-runtime' / 'inbox' / 'second.txt').write_text('可靠的工作流程會保留資料來源，並讓團隊能夠核對每個結論。這是另一篇。', encoding='utf-8')
        second = self.store.create({'kind': 'ingest', 'source': {'type': 'text', 'path': '.reader-runtime/inbox/second.txt', 'title': '另一篇'}})['job_id']
        self.assertEqual(second, first)
        result = self.wait(second)
        self.assertEqual(result['status'], 'done', result)
        self.assertFalse(result['result'].get('existing'))
        self.assertEqual(len((self.vault / '_registry' / 'sources.jsonl').read_text(encoding='utf-8').splitlines()), 2)

    def test_retry_uses_the_ai_chosen_now(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'usage-limit'
        job_id = self.store.create(self.body())['job_id']
        self.assertEqual(self.wait(job_id)['error']['code'], 'usage_limit')
        path = self.root / '.reader-runtime' / 'cradle' / 'settings.json'
        path.write_text(json.dumps(dict(json.loads(path.read_text(encoding='utf-8')), runner='codex')), encoding='utf-8')
        self.store.retry(job_id)
        self.assertEqual(self.store.status(job_id)['runner'], 'codex')
        self.assertEqual(self.wait(job_id)['status'], 'done')

    def test_cancelled_resume_can_be_retried(self):
        """A job bound to a plan locked earlier has no draft files; cancelled before saving, a retry must finish it."""
        from tools import ingest_rail
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-no-draft'
        first = self.store.create(self.body())['job_id']
        self.wait(first)
        ingest_rail.submit_plan(self.root, self.store.jobs[first]['rail']['job_id'], self.draft)
        self.store.clear(first)
        second = self.store.create(self.body())['job_id']
        self.assertEqual(self.wait_for(second, {'waiting', 'failed'})['status'], 'waiting')
        self.assertTrue(self.server.begin_write())
        try:
            self.store.answer(second, {'action': 'continue'})
            end = time.monotonic() + 40
            while self.store.jobs[second].get('next') != 'advance':
                self.assertLess(time.monotonic(), end)
                time.sleep(.05)
            self.store.cancel(second)
            self.assertEqual(self.wait_for(second, {'cancelled'})['status'], 'cancelled')
        finally:
            self.server.end_write()
        self.assertIsNone(self.store.status(second)['question'])
        self.store.retry(second)
        self.assertEqual(self.wait(second)['status'], 'done')

    def test_locked_out_draft_is_submitted_again_without_ai(self):
        original = self.store._write_with_lock_retry
        def busy(job, args, timeout):
            raise cradle.JobFailure('writer_busy', '另一處正在存入。', True, ['retry'])
        self.store._write_with_lock_retry = busy
        job_id = self.store.create(self.body())['job_id']
        failed = self.wait(job_id)
        self.assertEqual(failed['error']['code'], 'writer_busy', failed)
        started = sum(row['code'] == 'ai_started' for row in failed['progress'])
        self.store._write_with_lock_retry = original
        self.store.retry(job_id)
        self.assertFalse(self.store.jobs[job_id]['write_started'])
        done = self.wait(job_id)
        self.assertEqual(done['status'], 'done', done)
        self.assertEqual(sum(row['code'] == 'ai_started' for row in done['progress']), started)

    @unittest.skipUnless(os.name == 'nt', 'junctions are a Windows feature')
    def test_cleanup_never_follows_a_junction_out_of_the_run(self):
        """A nested library path: if the copy's parent is swapped for a junction to the real folder, nothing real is deleted."""
        nested = self.root / 'data' / 'vault'
        nested.parent.mkdir()
        shutil.move(str(self.vault), str(nested))
        (nested / 'keep.md').write_text('真正的筆記', encoding='utf-8')
        (self.root / 'brain.json').write_text(json.dumps({'vault': 'data/vault'}), encoding='utf-8')
        self.vault = self.server.vault = self.store.vault = nested
        original = self.store._run
        def swap(*args, **kwargs):
            run = original(*args, **kwargs)
            shutil.rmtree(run / 'data', ignore_errors=True)
            subprocess.run(['cmd', '/c', 'mklink', '/J', str(run / 'data'), str(nested.parent)], check=True, capture_output=True)
            return run
        self.store._run = swap
        job_id = self.store.create(self.body())['job_id']
        self.wait(job_id)
        self.assertEqual((nested / 'keep.md').read_text(encoding='utf-8'), '真正的筆記')

    def test_abort_question_and_clear(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-question'
        before = self.vault_files()
        job_id = self.store.create(self.body())['job_id']
        self.assertEqual(self.wait_for(job_id, {'waiting', 'failed'})['status'], 'waiting')
        result = self.store.answer(job_id, {'action': 'abort'})
        self.assertEqual((result['status'], result['ended_by']), ('cancelled', 'user_declined'))
        self.assertEqual(self.vault_files(), before)
        with self.assertRaises(cradle.CradleError):
            self.store.retry(job_id)
        end = time.monotonic() + 10
        while self.store.lanes['main']['working'] == job_id and time.monotonic() < end:
            time.sleep(.05)
        rail = self.store.jobs[job_id]['rail']
        self.store.clear(job_id)
        self.assertIsNone(self.store.status(job_id))
        self.assertTrue((self.root / rail['package_dir']).is_dir())

    def test_fourth_question_and_invalid_question(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-question-always'
        job_id = self.store.create(self.body())['job_id']
        for _ in range(3):
            state = self.wait_for(job_id, {'waiting', 'failed'})
            self.assertEqual(state['status'], 'waiting', state)
            self.store.answer(job_id, {'action': 'continue'})
        state = self.wait(job_id)
        self.assertEqual(state['error']['code'], 'too_many_questions')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-question-invalid-long'  # long but well formed: shown shortened, never thrown away
        self.store.retry(job_id)
        state = self.wait_for(job_id, {'waiting', 'failed'})
        self.assertEqual(state['status'], 'waiting', state)
        self.assertLessEqual(max(len(state['question'][k]) for k in ('question', 'reason')), 300)
        self.store.cancel(job_id)
        for scenario in ('ingest-question-invalid', 'ingest-question-invalid-five', 'ingest-question-invalid-action'):
            with self.subTest(scenario=scenario):
                os.environ['CRADLE_FAKE_SCENARIO'] = scenario
                self.store.retry(job_id)
                state = self.wait(job_id)
                self.assertEqual(state['error']['code'], 'agent_failed')

    def test_linked_question_is_rejected(self):
        target, link = self.root / 'link-probe-target', self.root / 'link-probe'
        target.write_text('test', encoding='utf-8')
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest('symbolic links unavailable')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-question-invalid-link'
        result = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(result['error']['code'], 'agent_failed', result)

    def test_duplicate_queued_job(self):
        with patch.object(self.store, '_ensure_worker'):
            first = self.store.create(self.body())
            second = self.store.create(self.body())
        self.assertEqual(first['job_id'], second['job_id'])
        self.assertTrue(second['existing_job'])
        with self.assertRaises(cradle.CradleError):
            self.store.answer(first['job_id'], {'text': 'not waiting'})
        with self.assertRaises(cradle.CradleError):
            self.store.clear(first['job_id'])

    def test_title_request_and_answer(self):
        body = self.body()
        del body['source']['title']
        job_id = self.store.create(body)['job_id']
        state = self.wait_for(job_id, {'waiting', 'failed'})
        self.assertEqual(state['status'], 'waiting', state)
        self.assertEqual(state['question']['type'], 'title')
        for text in (' ', 'x' * 201, 'one\ntwo'):
            with self.subTest(text=text), self.assertRaises(cradle.CradleError):
                self.store.answer(job_id, {'text': text})
        self.store.answer(job_id, {'text': '可靠工作流程'})
        result = self.wait(job_id)
        self.assertEqual(result['status'], 'done', result)

    def test_failure_reason_classification(self):
        cases = [('URL capture returned HTTP 403', 'capture_blocked', True),
                 ('yt-dlp found no verified original-language VTT item', 'no_captions', True),
                 ('source registry JSON is invalid at line 1', 'registry_unreadable', False),
                 ('rehearsal_unavailable: synthetic', 'rehearsal_unavailable', True),
                 ('other capture error', 'capture_failed', True)]
        for reason, code, retryable in cases:
            with self.subTest(reason=reason):
                error = cradle.ingest_program_failure({'status': 'blocked', 'reason': reason}, 'start', self.vault).error
                self.assertEqual((error['code'], error['retryable']), (code, retryable))

    def test_stale_lock_requires_consent_and_readable_registries(self):
        from tools import obsidian_vault_adapter as adapter
        registry = self.vault / '_registry'
        registry.mkdir()
        files = [registry / name for name in ('sources.jsonl', 'knowledge_points.jsonl', 'relations.jsonl')]
        for path in files:
            path.write_text('', encoding='utf-8')
        lock = registry / '.write.lock'
        lock.write_text('pid=123456\n', encoding='utf-8')
        with patch.object(self.store, '_ensure_worker'):
            job_id = self.store.create(self.body())['job_id']
            job = self.store.jobs[job_id]
            job.update(status='failed', error={'code': 'write_lock_stale', 'retryable': True})
            with self.assertRaises(cradle.CradleError):
                self.store.retry(job_id)
            self.server.retiring = True
            try:
                with self.assertRaises(cradle.CradleError):
                    self.store.retry(job_id, {'clear_stale_lock': True})
                self.assertTrue(lock.exists())
            finally:
                self.server.retiring = False
            with patch.object(adapter, '_process_exists', return_value=True), patch.object(adapter, '_boot_time', return_value=None):
                with self.assertRaises(cradle.CradleError):
                    self.store.retry(job_id, {'clear_stale_lock': True})
            files[0].write_text('{broken', encoding='utf-8')
            with patch.object(adapter, '_process_exists', return_value=False):
                with self.assertRaises(cradle.CradleError):
                    self.store.retry(job_id, {'clear_stale_lock': True})
                self.assertTrue(lock.exists())
                files[0].write_text('', encoding='utf-8')
                before = [p.read_bytes() for p in files]
                self.store.retry(job_id, {'clear_stale_lock': True})
            self.assertFalse(lock.exists())
            self.assertEqual([p.read_bytes() for p in files], before)

    def test_writer_lock_retry_and_stale_classification(self):
        from tools import obsidian_vault_adapter as adapter
        result = {'status': 'blocked', 'reason': 'vault write lock exists at _registry/.write.lock'}
        job = {'job_id': 'synthetic', 'kind': 'ingest'}
        with patch.object(adapter, 'stale_write_lock', return_value=(False, 'active')), \
             patch.object(self.store, '_program', return_value=result) as program, \
             patch.object(cradle.time, 'sleep') as sleep:
            with self.assertRaises(cradle.JobFailure) as failure:
                self.store._write_with_lock_retry(job, ['submit-plan'], 60)
            self.assertEqual(failure.exception.error['code'], 'writer_busy')
            self.assertEqual(program.call_count, 3)
            self.assertEqual(sleep.call_count, 2)
        with patch.object(adapter, 'stale_write_lock', return_value=(True, 'gone')):
            error = cradle.ingest_program_failure(result, 'submit-plan', self.vault).error
            self.assertEqual(error['code'], 'write_lock_stale')
            self.assertTrue(error['clearable'])

    def test_nonzero_program_json_reason_is_preserved(self):
        process = MagicMock()
        process.poll.return_value = 2
        job = {'job_id': 'synthetic', 'kind': 'ingest', 'status': 'running'}
        payload = b'{"status":"blocked","reason":"URL capture returned HTTP 403"}'
        with patch.object(cradle, 'AiProcess', return_value=process), \
             patch.object(self.store, '_wait_ai', return_value=(False, False, payload)):
            result = self.store._program(job, ['start'], 30)
        self.assertEqual(result['reason'], 'URL capture returned HTTP 403')
        self.assertEqual(cradle.ingest_program_failure(result, 'start', self.vault).error['code'], 'capture_blocked')
        with patch.object(cradle, 'AiProcess', return_value=process), \
             patch.object(self.store, '_wait_ai', return_value=(False, False, b'not JSON')):
            with self.assertRaises(cradle.JobFailure) as failure:
                self.store._program(job, ['advance'], 30)
        self.assertEqual(failure.exception.error['code'], 'save_unconfirmed')
        self.assertTrue(failure.exception.error['retryable'])
        changed = cradle.ingest_program_failure({'status': 'blocked', 'write_performed': True}, 'advance', self.vault).error
        self.assertFalse(changed['vault_unchanged'])

    def test_unreadable_registry_stops_before_ai(self):
        registry = self.vault / '_registry'
        registry.mkdir()
        (registry / 'sources.jsonl').write_text('{broken', encoding='utf-8')
        result = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(result['error']['code'], 'registry_unreadable', result)
        self.assertFalse(result['error']['retryable'])
        self.assertTrue(result['error']['vault_unchanged'])
        self.assertNotIn('ai_started', [row['code'] for row in result['progress']])

    def test_capture_errors_do_not_start_ai(self):
        cases = [('URL capture returned HTTP 403', 'capture_blocked'),
                 ('yt-dlp found no verified original-language VTT item', 'no_captions'),
                 ('synthetic read error', 'capture_failed')]
        job_id = None
        for reason, code in cases:
            with self.subTest(code=code), patch.object(self.store, '_program', return_value={'status': 'blocked', 'reason': reason}):
                if job_id is None:
                    job_id = self.store.create(self.body())['job_id']
                else:
                    self.store.retry(job_id)
                result = self.wait(job_id)
                self.assertEqual(result['error']['code'], code, result)
                self.assertTrue(result['error']['retryable'])
                self.assertTrue(result['error']['vault_unchanged'])
                self.assertNotIn('ai_started', [row['code'] for row in result['progress']])

    def test_internal_error_is_not_reported_as_success(self):
        with patch.object(self.store, '_step_start', side_effect=ValueError('synthetic')):
            result = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(result['error']['code'], 'internal_error')
        self.assertTrue(result['error']['retryable'])
        self.assertTrue(result['error']['vault_unchanged'])

    def test_bad_completion_receipt_is_not_reported_as_saved(self):
        job_id = self.store.create(self.body())['job_id']
        result = self.wait(job_id)
        self.assertEqual(result['status'], 'done', result)
        job = self.store.jobs[job_id]
        receipt = self.root / job['rail']['package_dir'] / 'completion_receipt.json'
        receipt.write_text('{broken', encoding='utf-8')
        with self.assertRaises(cradle.JobFailure) as failure:
            self.store._ingest_result(job, False)
        self.assertEqual(failure.exception.error['code'], 'save_unconfirmed')

    def test_unconfirmed_save_can_be_retried_without_a_second_copy(self):
        original, lost = self.store._program, []
        def lose_answer(job, args, timeout):
            result = original(job, args, timeout)
            if args[0] == 'submit-plan' and not lost:
                lost.append(result['status'])
                raise cradle.save_unconfirmed()
            return result
        self.store._program = lose_answer
        job_id = self.store.create(self.body())['job_id']
        failed = self.wait(job_id)
        self.assertEqual((failed['error']['code'], failed['error']['retryable'], failed['error']['vault_unchanged']), ('save_unconfirmed', True, None))
        before = self.vault_files()
        self.store.retry(job_id)
        done = self.wait(job_id)
        self.assertEqual(done['status'], 'done', done)
        self.assertEqual(sum(p['code'] == 'ai_started' for p in done['progress']), 1)
        registry = '_registry/sources.jsonl'
        self.assertEqual(self.vault_files()[registry], before[registry])

    def test_agent_failures_include_retry_and_vault_status(self):
        cases = [('not-logged-in', 'not_logged_in'), ('usage-limit-no-reset', 'usage_limit'), ('usage-limit', 'usage_limit'),
                 ('ingest-no-draft', 'agent_failed'), ('unsafe-tools', 'unsafe')]
        job_id = None
        for scenario, code in cases:
            with self.subTest(scenario=scenario):
                os.environ['CRADLE_FAKE_SCENARIO'] = scenario
                if job_id is None:
                    job_id = self.store.create(self.body())['job_id']
                else:
                    self.store.retry(job_id)
                result = self.wait(job_id)
                self.assertEqual(result['error']['code'], code, result)
                self.assertTrue(result['error']['retryable'])
                self.assertTrue(result['error']['vault_unchanged'])
                if scenario == 'usage-limit-no-reset':
                    self.assertIsNone(result['error']['hours'])
                elif scenario == 'usage-limit':
                    self.assertGreater(result['error']['hours'], 0)

    def test_agent_timeout_reports_minutes(self):
        config = self.root / '.reader-runtime/cradle/settings.json'
        settings = json.loads(config.read_text(encoding='utf-8'))
        settings['timeouts']['write'] = 1
        config.write_text(json.dumps(settings), encoding='utf-8')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-slow'
        os.environ['CRADLE_FAKE_DELAY'] = '5'
        result = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(result['error']['code'], 'timeout', result)
        self.assertEqual(result['error']['minutes'], 1)
        self.assertTrue(result['error']['vault_unchanged'])

    def test_existing_unfinished_source_requires_consent(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-no-draft'
        first_id = self.store.create(self.body())['job_id']
        first = self.wait(first_id)
        self.assertEqual(first['status'], 'failed', first)
        original_rail = self.store.jobs[first_id]['rail']['job_id']
        package = self.root / self.store.jobs[first_id]['rail']['package_dir']
        original_files = {p.relative_to(package).as_posix(): p.read_bytes() for p in package.rglob('*') if p.is_file()}
        self.store.clear(first_id)
        os.environ['CRADLE_FAKE_SCENARIO'] = 'success'
        second_id = self.store.create(self.body())['job_id']
        second = self.wait_for(second_id, {'waiting', 'failed'})
        self.assertEqual(second['status'], 'waiting', second)
        self.assertEqual(second['question']['type'], 'resume')
        self.store.answer(second_id, {'action': 'abort'})
        self.assertEqual({p.relative_to(package).as_posix(): p.read_bytes() for p in package.rglob('*') if p.is_file()}, original_files)
        third_id = self.store.create(self.body())['job_id']
        third = self.wait_for(third_id, {'waiting', 'failed'})
        self.assertEqual(third['status'], 'waiting', third)
        self.store.answer(third_id, {'action': 'continue'})
        third = self.wait(third_id)
        self.assertEqual(third['status'], 'done', third)
        self.assertEqual(self.store.jobs[third_id]['rail']['job_id'], original_rail)

    def test_waiting_does_not_block_following_work(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-question'
        first_id = self.store.create(self.body())['job_id']
        first = self.wait_for(first_id, {'waiting', 'failed'})
        self.assertEqual(first['status'], 'waiting', first)
        other = self.root / '.reader-runtime/inbox/other.txt'
        other.write_text('另一份合成資料可以記錄各項結論，並在事後核對。', encoding='utf-8')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'success'
        body = {'kind': 'ingest', 'source': {'type': 'text', 'path': '.reader-runtime/inbox/other.txt', 'title': '另一份資料'}}
        second = self.wait(self.store.create(body)['job_id'])
        self.assertEqual(second['status'], 'done', second)
        self.assertEqual(self.store.status(first_id)['status'], 'waiting')

    def test_resume_locked_plan_without_starting_ai(self):
        from tools import ingest_rail
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-no-draft'
        first_id = self.store.create(self.body())['job_id']
        first = self.wait(first_id)
        self.assertEqual(first['status'], 'failed', first)
        rail_id = self.store.jobs[first_id]['rail']['job_id']
        ingest_rail.submit_plan(self.root, rail_id, self.draft)
        self.store.clear(first_id)
        second_id = self.store.create(self.body())['job_id']
        second = self.wait_for(second_id, {'waiting', 'failed'})
        self.assertEqual(second['status'], 'waiting', second)
        self.store.answer(second_id, {'action': 'continue'})
        second = self.wait(second_id)
        self.assertEqual(second['status'], 'done', second)
        self.assertNotIn('ai_started', [row['code'] for row in second['progress']])
        self.assertEqual(self.store.jobs[second_id]['rail']['job_id'], rail_id)

    def test_stale_lock_retry_completes_locked_plan(self):
        from tools import ingest_rail
        registry = self.vault / '_registry'
        registry.mkdir()
        paths = [registry / name for name in ('sources.jsonl', 'knowledge_points.jsonl', 'relations.jsonl')]
        for path in paths:
            path.write_text('', encoding='utf-8')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-no-draft'
        first_id = self.store.create(self.body())['job_id']
        self.assertEqual(self.wait(first_id)['status'], 'failed')
        rail_id = self.store.jobs[first_id]['rail']['job_id']
        ingest_rail.submit_plan(self.root, rail_id, self.draft)
        self.store.clear(first_id)
        lock = registry / '.write.lock'
        lock.write_text('pid=4294967295\n', encoding='utf-8')
        job_id = self.store.create(self.body())['job_id']
        self.assertEqual(self.wait_for(job_id, {'waiting', 'failed'})['status'], 'waiting')
        self.store.answer(job_id, {'action': 'continue'})
        failed = self.wait(job_id)
        self.assertEqual(failed['error']['code'], 'write_lock_stale', failed)
        with self.assertRaises(cradle.CradleError):
            self.store.retry(job_id)
        self.store.retry(job_id, {'clear_stale_lock': True})
        result = self.wait(job_id)
        self.assertEqual(result['status'], 'done', result)
        self.assertFalse(lock.exists())
        self.assertNotIn('ai_started', [row['code'] for row in result['progress']])

    def test_killed_service_leaves_lock_for_explicit_recovery(self):
        from tools import ingest_rail, obsidian_vault_adapter as adapter
        registry = self.vault / '_registry'
        registry.mkdir()
        for name in ('sources.jsonl', 'knowledge_points.jsonl', 'relations.jsonl'):
            (registry / name).write_text('', encoding='utf-8')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-no-draft'
        job_id = self.store.create(self.body())['job_id']
        self.assertEqual(self.wait(job_id)['status'], 'failed')
        job = self.store.jobs[job_id]
        ingest_rail.submit_plan(self.root, job['rail']['job_id'], self.draft)
        old_source = self.root / '.reader-runtime/inbox/old.txt'
        old_source.write_text('一個獨立的合成來源，描述團隊如何保存舊記錄。', encoding='utf-8')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'success'
        old_body = {'kind': 'ingest', 'source': {'type': 'text', 'path': '.reader-runtime/inbox/old.txt', 'title': '舊有記錄'}}
        old_result = self.wait(self.store.create(old_body)['job_id'])
        self.assertEqual(old_result['status'], 'done', old_result)
        registry_files = [registry / name for name in ('sources.jsonl', 'knowledge_points.jsonl', 'relations.jsonl')]
        original_rows = [path.read_text(encoding='utf-8').splitlines() for path in registry_files]
        self.assertTrue(original_rows[0])
        job['write_started'] = True
        with patch.object(self.store, '_ensure_worker'):
            self.store.retry(job_id)
        self.store.close()
        adapter_file = self.root / 'tools' / 'obsidian_vault_adapter.py'
        code = adapter_file.read_text(encoding='utf-8')
        needle = '        yield\n    finally:\n        try:\n            lock_file.unlink()'
        self.assertEqual(code.count(needle), 1)
        code = code.replace(needle, '        __import__("time").sleep(30)\n' + needle)
        adapter_file.write_text(code, encoding='utf-8', newline='\n')
        script = '''import sys, time
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from tools.knowledge_cradle import Cradle
class Server:
    def __init__(self):
        self.root, self.vault = root, root / "vault"
        self.retiring, self.last_active, self.writing, self.server_port = False, 0, False, 1
    def begin_write(self):
        self.writing = True
        return True
    def end_write(self):
        self.writing = False
store = Cradle(Server())
while True:
    time.sleep(1)
'''
        process = subprocess.Popen([sys.executable, '-B', '-c', script, str(self.root)], cwd=self.root,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        lock = registry / '.write.lock'
        try:
            deadline = time.monotonic() + 50
            while not lock.exists():
                self.assertIsNone(process.poll(), 'test service stopped before writing')
                self.assertLess(time.monotonic(), deadline, 'test writer did not acquire lock')
                time.sleep(.05)
            process.kill()
            process.wait(timeout=15)
            while adapter.stale_write_lock(lock)[0] is not True:
                self.assertLess(time.monotonic(), deadline, 'test writer did not exit')
                time.sleep(.1)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=15)
        adapter_file.write_text(code.replace('        __import__("time").sleep(30)\n' + needle, needle), encoding='utf-8', newline='\n')
        self.store = cradle.Cradle(self.server)
        interrupted = self.store.status(job_id)
        self.assertEqual((interrupted['status'], interrupted['error']['code']), ('failed', 'interrupted'))
        self.assertTrue(lock.exists())
        self.store.retry(job_id)
        failed = self.wait(job_id)
        self.assertEqual(failed['error']['code'], 'write_lock_stale', failed)
        self.store.retry(job_id, {'clear_stale_lock': True})
        self.assertEqual(self.wait(job_id)['status'], 'done')
        for original, path in zip(original_rows, registry_files):
            remaining = path.read_text(encoding='utf-8').splitlines()
            self.assertTrue(all(row in remaining for row in original))

    def test_scan_removes_only_old_finished_home_records(self):
        with patch.object(self.store, '_ensure_worker'):
            job_id = self.store.create(self.body())['job_id']
            job = self.store.jobs[job_id]
            job.update(status='failed', ended_at='2000-01-01T00:00:00+00:00')
            self.store._save_locked(job)
        before = self.vault_files()
        self.store.close()
        self.store = cradle.Cradle(self.server)
        self.assertIsNone(self.store.status(job_id))
        self.assertEqual(self.vault_files(), before)

    def test_text_claude(self):
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['status'], 'done', job)
        codes = [row['code'] for row in job['progress']]
        for code in ('received', 'reading', 'read', 'ai_started', 'check', 'final_check', 'saving', 'saved'):
            self.assertIn(code, codes)
        expected = ('received', 'reading', 'read', 'ai_started', 'check', 'final_check', 'saving', 'saved')
        self.assertEqual([codes.index(code) for code in expected], sorted(codes.index(code) for code in expected))
        self.assertTrue(any(code == 'check' for code in codes[codes.index('final_check') + 1:]))
        self.assertTrue((self.root / self.store.jobs[job['job_id']]['rail']['package_dir'] / 'completion_receipt.json').is_file())
        self.assertFalse(job['result']['existing'])
        from tools import knowledge_nebula, workspace_home_renderer
        try:
            graph = knowledge_nebula.collect(self.root, self.vault / 'outcome-pages')
            direction = workspace_home_renderer.compute_direction(self.vault, top_n=100000)
            expected = next((node for node in workspace_home_renderer.home_data(graph, direction)['nodes']
                             if node['i'] == job['result']['source_id']), None)
        except (ValueError, OSError, KeyError, TypeError):
            expected = None
        self.assertEqual(job['result']['node'], expected)
        self.assertFalse(self.store.summaries()['jobs'])

    def test_invalid_input(self):
        for source in ({'type': 'url', 'url': 'not a url'}, {'type': 'url', 'url': 'https://a https://b'},
                       {'type': 'url', 'url': 'https://a,http://b'}, {'type': 'url', 'url': 'https://a/\u0085'},
                       {'type': 'text', 'path': 'outside.txt'}, {'type': 'text', 'path': '.reader-runtime/inbox/source.txt', 'title': None},
                       {'type': 'url', 'url': 'https://a', 'extra': 1}):
            with self.subTest(source=source), self.assertRaises(cradle.CradleError):
                self.store.create({'kind': 'ingest', 'source': source})
        self.assertEqual(self.store.jobs, {})

    def test_no_draft(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-no-draft'
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['status'], 'failed', job)
        self.assertFalse({'check', 'final_check', 'saving'} & {p['code'] for p in job['progress']})
        self.assertFalse(list(self.vault.rglob('*.md')))

    def test_capture_failure_returns_reason_without_ai(self):
        (self.root / '.reader-runtime/inbox/source.txt').write_text('', encoding='utf-8')
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['status'], 'failed', job)
        self.assertEqual(job['error']['code'], 'capture_failed')
        self.assertLessEqual(len(job['error'].get('detail') or ''), 200)
        self.assertNotIn('ai_started', [p['code'] for p in job['progress']])

    def test_text_codex(self):
        config = self.root / '.reader-runtime' / 'cradle' / 'settings.json'
        settings = json.loads(config.read_text(encoding='utf-8'))
        settings['runner'] = 'codex'
        config.write_text(json.dumps(settings), encoding='utf-8')
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['status'], 'done', job)
        self.assertIn('check', [row['code'] for row in job['progress']])

    def test_existing(self):
        first = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(first['status'], 'done', first)
        second = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(second['status'], 'done', second)
        self.assertTrue(second['result']['existing'])
        self.assertNotIn('ai_started', [row['code'] for row in second['progress']])
        untitled = self.body()
        del untitled['source']['title']
        third = self.wait(self.store.create(untitled)['job_id'])
        self.assertEqual(third['status'], 'done', third)
        self.assertTrue(third['result']['existing'])

    def test_service_checks_twice_then_success(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-service-bad-twice'
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['status'], 'done', job)
        self.assertEqual(self.store.jobs[job['job_id']]['service_checks'], 2)

    def test_service_checks_three_failures(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-service-bad-always'
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['status'], 'failed', job)
        self.assertEqual(job['error']['code'], 'check_failed')
        self.assertGreater(job['error']['remaining'], 0)
        self.assertEqual(job['error']['rounds'], sum(row['code'] == 'check' for row in job['progress']))
        self.assertTrue(job['error']['vault_unchanged'])

    def test_rehearsal_unavailable_stops(self):
        original = self.store._program
        def check(job, args, timeout):
            if args[0] == 'check-plan':
                return {'status': 'failed', 'errors': ['rehearsal_unavailable: synthetic']}
            return original(job, args, timeout)
        self.store._program = check
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['status'], 'failed', job)
        self.assertEqual(job['error']['code'], 'rehearsal_unavailable')
        self.assertEqual(sum(p['code'] == 'ai_started' for p in job['progress']), 1)
        self.assertNotIn('saving', [p['code'] for p in job['progress']])

    def test_cancel_and_retry_ai(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-slow'
        os.environ['CRADLE_FAKE_DELAY'] = '8'
        before = self.vault_files()
        job_id = self.store.create(self.body())['job_id']
        end = time.monotonic() + 30
        while 'ai_started' not in [row['code'] for row in self.store.status(job_id)['progress']]:
            self.assertLess(time.monotonic(), end)
            time.sleep(.1)
        runs = self.store._job_dir(job_id) / 'runs'
        while not any(p.read_bytes() == self.draft.read_bytes() for p in runs.glob('*/draft_plan.json')):
            self.assertLess(time.monotonic(), end)
            time.sleep(.1)
        self.assertEqual(self.store.cancel(job_id)['status'], 'cancelled')
        self.assertEqual(self.vault_files(), before)
        while not self.store.jobs[job_id].get('draft_path'):
            self.assertLess(time.monotonic(), end)
            time.sleep(.1)
        retained = self.store._job_dir(job_id) / self.store.jobs[job_id]['draft_path']
        self.assertEqual(retained.read_bytes(), self.draft.read_bytes())
        os.environ['CRADLE_FAKE_SCENARIO'] = 'success'
        self.store.retry(job_id)
        job = self.wait(job_id)
        self.assertEqual(job['status'], 'done', job)

    def test_cancel_reading_ends_process_and_retries(self):
        original = self.store._program
        started, processes = threading.Event(), []
        before = self.vault_files()
        def slow_start(job, args, timeout):
            if args[0] != 'start' or processes:
                return original(job, args, timeout)
            ap = cradle.AiProcess([sys.executable, '-c', 'import time; time.sleep(60)'], self.root, cradle.runner_env(), subprocess.PIPE, subprocess.PIPE)
            processes.append(ap)
            started.set()
            try:
                self.store._wait_ai(ap, job, 60, time.monotonic(), capture=True)
                self.store._check_stopped(job)
            finally:
                ap.finish()
        self.store._program = slow_start
        job_id = self.store.create(self.body())['job_id']
        self.assertTrue(started.wait(20))
        end = time.monotonic() + 10
        while self.store.lanes['main']['proc'] is None:
            self.assertLess(time.monotonic(), end)
            time.sleep(.01)
        self.assertEqual(self.store.cancel(job_id)['status'], 'cancelled')
        self.assertIsNotNone(processes[0].poll())
        self.assertEqual(self.vault_files(), before)
        self.store.retry(job_id)
        job = self.wait(job_id)
        self.assertEqual(job['status'], 'done', job)

    def test_cancel_after_capture_before_binding_can_resume(self):
        original = self.store._program
        captured = threading.Event()
        def pause(job, args, timeout):
            result = original(job, args, timeout)
            if args[0] == 'start' and not captured.is_set():
                captured.set()
                while job['status'] == 'running' and not job.get('cancel_requested'):
                    time.sleep(.05)
                self.store._check_stopped(job)
            return result
        self.store._program = pause
        job_id = self.store.create(self.body())['job_id']
        self.assertTrue(captured.wait(30))
        self.assertEqual(self.store.cancel(job_id)['status'], 'cancelled')
        self.store.retry(job_id)
        job = self.wait(job_id)
        self.assertEqual(job['status'], 'done', job)

    def test_unsafe_runner_and_cleanup(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'unsafe-tools'
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['error']['code'], 'unsafe', job)
        self.assertIsNone(self.store.jobs[job['job_id']]['draft_path'])
        runs = self.store._job_dir(job['job_id']) / 'runs'
        self.assertFalse(list(runs.glob('*.mcp.json')))
        self.assertFalse(list(runs.glob('*/rules')))
        self.assertFalse(list(runs.glob('*/vault')))
        self.assertFalse(list(self.vault.rglob('*.md')))

    def test_ai_fixes_failed_draft(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-fix'
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(job['status'], 'done', job)
        checks = [p['data']['passed'] for p in job['progress'] if p['code'] == 'check']
        self.assertEqual(checks, [False, True, True])
        remaining = [p['data']['remaining'] for p in job['progress'] if p['code'] == 'check']
        self.assertEqual((remaining[0] > 0, remaining[1]), (True, 0))

    def test_queue_full_and_no_runner(self):
        with patch.object(self.store, 'busy', return_value=cradle.MAX_ACTIVE_JOBS), patch.object(self.store, 'detect') as detect:
            with self.assertRaises(cradle.CradleError):
                self.store.create(self.body())
            detect.assert_not_called()
        config = self.root / '.reader-runtime' / 'cradle' / 'settings.json'
        settings = json.loads(config.read_text(encoding='utf-8'))
        settings['runner'] = None
        config.write_text(json.dumps(settings), encoding='utf-8')
        with self.assertRaises(cradle.CradleError):
            self.store.create(self.body())
        self.assertFalse(self.store.jobs)
        settings.update(runner='claude', claude_command=[str(self.root / 'missing-fake-executable.exe')])
        config.write_text(json.dumps(settings), encoding='utf-8')
        with self.assertRaises(cradle.CradleError):
            self.store.create(self.body())
        self.assertFalse(self.store.jobs)

    def test_queued_cancel_and_write_refusal(self):
        before = self.vault_files()
        with patch.object(self.store, '_ensure_worker'):
            job_id = self.store.create(self.body())['job_id']
        self.assertEqual(self.store.cancel(job_id)['status'], 'cancelled')
        self.assertEqual(self.vault_files(), before)
        job = self.store.jobs[job_id]
        job['status'] = 'running'
        self.store.admitted.add(job_id)
        with self.assertRaises(cradle.CradleError) as error:
            self.store.cancel(job_id)
        self.assertEqual(error.exception.message, '正在存入知識庫，這一步不能取消。')
        self.store.admitted.clear()
        job['status'] = 'cancelled'

    def test_cancel_refused_after_admission(self):
        original = self.store._program
        saving, release = threading.Event(), threading.Event()
        def pause(job, args, timeout):
            if args[0] == 'submit-plan':
                saving.set()
                if not release.wait(30):
                    raise RuntimeError('test did not release save')
            return original(job, args, timeout)
        self.store._program = pause
        job_id = self.store.create(self.body())['job_id']
        try:
            self.assertTrue(saving.wait(30))
            with self.assertRaises(cradle.CradleError) as error:
                self.store.cancel(job_id)
            self.assertEqual(error.exception.message, '正在存入知識庫，這一步不能取消。')
        finally:
            release.set()
        job = self.wait(job_id)
        self.assertEqual(job['status'], 'done', job)

    def test_url_video_flag_with_patched_capture(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-no-draft'
        original_program, original_read = self.store._program, cradle.read_json
        def capture(job, args, timeout):
            if args[0] == 'start':
                args = ['start', '--text-file', '.reader-runtime/inbox/source.txt', '--title', '可靠工作流程', '--job-id', 'INGEST-' + job['job_id']]
            return original_program(job, args, timeout)
        def read(path):
            value = original_read(path)
            if Path(path).name == 'input_bundle.json':
                value['youtube_caption_path'] = 'synthetic.vtt'
            return value
        self.store._program = capture
        with patch.object(cradle, 'read_json', side_effect=read):
            body = {'kind': 'ingest', 'source': {'type': 'url', 'url': 'https://example.invalid/synthetic'}}
            job = self.wait(self.store.create(body)['job_id'])
        self.assertTrue(next(p['data']['video'] for p in job['progress'] if p['code'] == 'read'))

    def test_restart_requires_retry(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-slow'
        os.environ['CRADLE_FAKE_DELAY'] = '8'
        job_id = self.store.create(self.body())['job_id']
        end = time.monotonic() + 30
        while 'ai_started' not in [row['code'] for row in self.store.status(job_id)['progress']]:
            self.assertLess(time.monotonic(), end)
            time.sleep(.1)
        self.store.close()
        self.store = cradle.Cradle(self.server)
        job = self.store.status(job_id)
        self.assertEqual(job['status'], 'failed', job)
        self.assertEqual(job['error']['code'], 'interrupted')
        self.assertTrue(job['error']['vault_unchanged'])
        time.sleep(.3)
        self.assertEqual(self.store.status(job_id)['status'], 'failed')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'success'
        self.install_draft()
        self.store.retry(job_id)
        resumed = self.wait(job_id)
        self.assertEqual(resumed['status'], 'done', resumed)

    def test_copied_files_do_not_change_vault(self):
        folder = self.vault / 'sources'
        folder.mkdir()
        note = folder / 'synthetic.md'
        note.write_text('合成測試：原有檔案。', encoding='utf-8')
        os.environ['CRADLE_FAKE_SCENARIO'] = 'ingest-modify-copies'
        job = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(note.read_text(encoding='utf-8'), '合成測試：原有檔案。')
        runs = self.store._job_dir(job['job_id']) / 'runs'
        self.assertFalse(list(runs.glob('*/rules')))
        self.assertFalse(list(runs.glob('*/vault')))
        self.assertFalse(list(runs.glob('*.mcp.json')))


    def image_body(self):
        import struct
        import zlib
        picture = self.root / '.reader-runtime/inbox/source.png'
        def chunk(kind, data):
            return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
        picture.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\x00\xff\xff\xff')) + chunk(b'IEND', b''))
        return {'kind': 'ingest', 'source': {'type': 'image', 'path': '.reader-runtime/inbox/source.png', 'note': '合成圖片'}}

    def test_image_two_stages_and_retry_rejections(self):
        original = self.store._program
        attempts, errors = [], []
        before = self.vault_files()
        def program(job, args, timeout):
            if args[0] == 'image-analysis':
                self.assertEqual(self.vault_files(), before)
                attempts.append(1)
                if len(attempts) < 3:
                    return {'status': 'blocked', 'reason': 'synthetic image rejection'}
                result = original(job, args, timeout)
                self.assertEqual(self.vault_files(), before)
                return result
            result = original(job, args, timeout)
            if args[0] == 'check-plan' and result.get('status') != 'passed':
                errors.extend(result.get('errors') or [])
            return result
        self.store._program = program
        job = self.wait(self.store.create(self.image_body())['job_id'])
        self.assertEqual(job['status'], 'done', (job, errors))
        self.assertTrue(job['result']['title'])
        self.assertEqual([p['code'] for p in job['progress'] if p['code'].startswith('image_')], ['image_rejected', 'image_rejected', 'image_accepted'])
        self.assertEqual(len(attempts), 3)
        self.assertEqual([s['step'] for s in self.store.jobs[job['job_id']]['steps']], ['image', 'image', 'image', 'analyse'])

    def test_image_three_rejections_fail(self):
        original = self.store._program
        attempts = []
        def program(job, args, timeout):
            if args[0] == 'image-analysis':
                attempts.append(1)
                return {'status': 'blocked', 'reason': 'synthetic image rejection'}
            return original(job, args, timeout)
        self.store._program = program
        before = self.vault_files()
        job = self.wait(self.store.create(self.image_body())['job_id'])
        self.assertEqual(job['error']['code'], 'image_unreadable', job)
        self.assertEqual(len(attempts), 3)
        self.assertEqual(self.vault_files(), before)

    def test_image_requires_same_work_receipt(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'image-no-check'
        original = self.store._program
        calls = []
        def program(job, args, timeout):
            calls.append(args[0])
            return original(job, args, timeout)
        self.store._program = program
        job = self.wait(self.store.create(self.image_body())['job_id'])
        self.assertEqual(job['status'], 'failed', job)
        self.assertNotIn('image-analysis', calls)

    def test_image_codex_attaches_only_for_image_step(self):
        config = self.root / '.reader-runtime/cradle/settings.json'
        settings = json.loads(config.read_text(encoding='utf-8'))
        settings['runner'] = 'codex'
        config.write_text(json.dumps(settings), encoding='utf-8')
        job = self.wait(self.store.create(self.image_body())['job_id'])
        self.assertEqual(job['status'], 'done', job)
        rows = [json.loads(line) for line in (self.store._job_dir(job['job_id']) / 'log.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertIn('-i', next(row['flags'] for row in rows if row['step'] == 'image'))
        self.assertNotIn('-i', next(row['flags'] for row in rows if row['step'] == 'analyse'))

    def test_image_invalid_attachment_question_rejected(self):
        os.environ['CRADLE_FAKE_SCENARIO'] = 'image-invalid-source'
        before = self.vault_files()
        job = self.wait(self.store.create(self.image_body())['job_id'])
        self.assertEqual(job['status'], 'failed', job)
        self.assertEqual(job['error']['code'], 'agent_failed')
        self.assertEqual(self.vault_files(), before)

    def test_image_attach_to_completed_source(self):
        first = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(first['status'], 'done', first)
        os.environ['CRADLE_FAKE_SCENARIO'] = 'image-question'
        os.environ['CRADLE_FAKE_SOURCE'] = first['result']['source_id']
        before = self.vault_files()
        original, calls = self.store._program, []
        def program(job, args, timeout):
            calls.append(args[0])
            return original(job, args, timeout)
        self.store._program = program
        job_id = self.store.create(self.image_body())['job_id']
        waiting = self.wait_for(job_id, {'waiting', 'failed'})
        self.assertEqual(waiting['status'], 'waiting', waiting)
        self.assertEqual(self.vault_files(), before)
        self.store.answer(job_id, {'action': 'attach_source'})
        result = self.wait(job_id)
        self.assertEqual(result['status'], 'done', result)
        self.assertEqual(result['result']['attached_to'], first['result']['source_id'])
        self.assertTrue({'attaching', 'attached'} <= {p['code'] for p in result['progress']})
        self.assertEqual(calls.count('attach-source-image'), 2)
        self.assertNotIn('image-analysis', calls)
        self.assertNotEqual(self.vault_files(), before)

    def test_image_new_source_answer_reaches_semantic_stage(self):
        first = self.wait(self.store.create(self.body())['job_id'])
        self.assertEqual(first['status'], 'done', first)
        os.environ['CRADLE_FAKE_SCENARIO'] = 'image-question'
        os.environ['CRADLE_FAKE_SOURCE'] = first['result']['source_id']
        job_id = self.store.create(self.image_body())['job_id']
        waiting = self.wait_for(job_id, {'waiting', 'failed'})
        self.assertEqual(waiting['status'], 'waiting', waiting)
        self.store.answer(job_id, {'action': 'new_source'})
        result = self.wait(job_id)
        error_file = self.store._job_dir(job_id) / 'service_errors.txt'
        self.assertEqual(result['status'], 'done', (result, error_file.read_text(encoding='utf-8') if error_file.exists() else ''))
        runs = self.store._job_dir(job_id) / 'runs'
        semantic = next(runs.glob('*-analyse'))
        self.assertIn('不要再問是否節錄', (semantic / 'task.md').read_text(encoding='utf-8'))
        self.assertEqual(json.loads((semantic / 'answers.json').read_text(encoding='utf-8'))[0]['answer']['action'], 'new_source')


class HomeApiTests(existing.CradleCase):
    def test_home_and_credentials(self):
        status, value = self.api('GET', '/api/cradle/home')
        self.assertEqual((status, value), (200, {'jobs': []}))
        body = {'kind': 'ingest', 'source': {'type': 'url', 'url': 'https://example.invalid/'}}
        status, _ = self.api('POST', '/api/cradle/jobs', body, headers={})
        self.assertEqual(status, 403)
        self.assertEqual(self.server.cradle.jobs, {})

    def test_existing_job_routes_dispatch_ingest(self):
        store = self.server.cradle
        body = {'kind': 'ingest', 'source': {'type': 'url', 'url': 'https://example.invalid/'}}
        job_id = 'CJ-20261230-0001'
        state = {'job_id': job_id, 'kind': 'ingest', 'status': 'running'}
        with patch.object(store, 'create', return_value={'job_id': job_id, 'position': 0}) as create, \
             patch.object(store, 'status', return_value=state), \
             patch.object(store, 'cancel', return_value=state) as cancel, \
             patch.object(store, 'retry', return_value=state) as retry:
            self.assertEqual(self.api('POST', '/api/cradle/jobs', body)[0], 202)
            create.assert_called_once_with(body)
            self.assertEqual(self.api('GET', '/api/cradle/jobs/' + job_id), (200, state))
            self.assertEqual(self.api('POST', '/api/cradle/jobs/' + job_id + '/cancel', b'')[0], 200)
            self.assertEqual(self.api('POST', '/api/cradle/jobs/' + job_id + '/retry', b'')[0], 200)
            cancel.assert_called_once_with(job_id)
            retry.assert_called_once_with(job_id)

    def test_answer_and_clear_require_credentials(self):
        store = self.server.cradle
        job_id = 'CJ-20261230-0001'
        state = {'job_id': job_id, 'kind': 'ingest', 'status': 'waiting'}
        route = '/api/cradle/jobs/' + job_id
        with patch.object(store, 'status', return_value=state), \
             patch.object(store, 'answer', return_value=state) as answer, \
             patch.object(store, 'clear', return_value={'job': None}) as clear:
            self.assertEqual(self.api('POST', route + '/answer', {'action': 'continue'}, headers={})[0], 403)
            answer.assert_not_called()
            self.assertEqual(self.api('POST', route + '/answer', {'action': 'continue'})[0], 200)
            answer.assert_called_once_with(job_id, {'action': 'continue'})
            self.assertEqual(self.api('POST', route + '/clear', b'')[0], 200)
            clear.assert_called_once_with(job_id)


if __name__ == '__main__':
    unittest.main()

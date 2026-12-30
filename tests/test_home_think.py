"""Synthetic coverage for home thinking and quick-answer conversations."""
import http.client
import json
import unittest
from unittest.mock import patch

import test_knowledge_cradle as existing

cradle = existing.cradle


class HomeThinkTests(existing.CradleCase):
    def start_think(self, question='園圃灌溉和巡查有甚麼關係？'):
        status, value = self.api('POST', '/api/cradle/jobs', {'kind': 'home_think', 'question': question})
        self.assertEqual(status, 202, value)
        return value['job_id']

    def packet(self):
        return cradle.ask.prepare('園圃灌溉和巡查有甚麼關係？', self.vault, notes=self.notes,
                                  selected_only=True, topic_ids=[], expansions=[],
                                  expansion_decision={'mode': 'not_applicable_selected_only'})

    def test_think_archives_and_reports_progress(self):
        packet = self.packet()
        packet['deferred_paths'] = ['one', 'two']
        packet['source_candidates'] = [{'source_id': 'SRC-1', 'title': '園圃'}]
        with patch.object(cradle.ask, 'prepare', return_value=packet):
            job_id = self.start_think()
            job = self.wait(job_id, 'done', 'failed')
        self.assertEqual(job['status'], 'done', job)
        self.assertEqual((job['result']['read_count'], job['result']['unread_count']), (2, 2))
        self.assertEqual(job['result']['title'], packet['question'])
        self.assertTrue((self.root / job['result']['href'].lstrip('/')).is_file())
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        try:
            connection.request('GET', job['result']['href'])
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            self.assertIn(b'<html', response.read().lower())
        finally:
            connection.close()
        codes = [item['code'] for item in job['progress']]
        for code in ('materials', 'materials_found', 'writing', 'checking', 'reviewing', 'archiving', 'archived'):
            self.assertIn(code, codes)
        self.assertEqual(self.api('GET', '/api/cradle/jobs')[1]['jobs'], [])
        self.assertEqual(self.api('GET', '/api/cradle/home')[1]['jobs'][0]['job_id'], job_id)

    def test_failures_say_the_library_is_unchanged_in_home_words(self):
        for scenario, code in (('unsafe-tools', 'unsafe'), ('usage-limit', 'usage_limit')):
            with self.subTest(scenario):
                self.scenario(scenario)
                with patch.object(cradle.ask, 'prepare', return_value=self.packet()):
                    job_id = self.start_think()
                    job = self.wait(job_id, 'done', 'failed')
                self.assertEqual(job['status'], 'failed', job)
                self.assertEqual(job['error']['code'], code)
                self.assertIs(job['error']['vault_unchanged'], True)
                self.assertTrue(job['error']['retryable'])
                self.assertFalse(any(word in job['error']['message'] for word in ('孕育', '搖籃', '新星')), job['error'])

    def test_broad_question_waits_and_appends_answer_before_final_lookup(self):
        self.scenario('think-broad')
        packet = self.packet()
        seen = []
        def prepare(question, *args, **kwargs):
            seen.append((question, kwargs.get('expansion_decision')))
            return dict(packet, source_candidates=[{'source_id': 'SRC-1', 'title': '園圃'}])
        with patch.object(cradle.ask, 'prepare', side_effect=prepare):
            job_id = self.start_think('所有園圃資料')
            waiting = self.wait(job_id, 'waiting', 'failed')
            self.assertEqual(waiting['status'], 'waiting', waiting)
            self.assertEqual(len(seen), 1)
            option = waiting['question']['options'][0]
            self.assertEqual(option['action'], 'narrow')
            code, _ = self.api('POST', f'/api/cradle/jobs/{job_id}/answer',
                               {'action': 'narrow', 'narrowed': option['narrowed']})
            self.assertEqual(code, 200)
            self.assertEqual(self.wait(job_id, 'done', 'failed')['status'], 'done')
        self.assertTrue(seen[-1][0].startswith('所有園圃資料'))
        self.assertIn(option['narrowed'], seen[-1][0])

    def test_empty_and_incomplete_materials(self):
        for status, deferred, expected in [('insufficient_evidence', [], 'done'), ('needs_review', [], 'failed'),
                                           ('context_ready', ['required'], 'failed')]:
            packet = dict(self.packet(), status=status, deferred_required_paths=deferred)
            with patch.object(cradle.ask, 'prepare', return_value=packet):
                job = self.wait(self.start_think(), 'done', 'failed')
            self.assertEqual(job['status'], expected, job)
            if expected == 'done':
                self.assertEqual(job['result'], {'status': 'no_material'})
            else:
                self.assertEqual((job['error']['code'], job['error']['retryable']), ('materials_incomplete', False))

    def test_followup_history_only_last_three_and_reset(self):
        note = self.vault / self.notes[0]
        material = {'status': 'ready', 'workspace_root': str(self.root), 'vault': str(self.vault),
                    'candidates': [{'source_id': 'SRC-1', 'title': '園圃', 'source_note_path': str(note)}]}
        ids = []
        with patch.object(cradle.brain_lookup, 'lookup', return_value=material) as lookup:
            for n in range(5):
                body = {'kind': 'ask', 'question': f'問題{n}'}
                if ids:
                    body['follow_up'] = ids[-1]
                status, value = self.api('POST', '/api/cradle/jobs', body)
                self.assertEqual(status, 202, value)
                ids.append(value['job_id'])
                job = self.wait(ids[-1], 'done', 'failed')
                self.assertEqual(job['status'], 'done', job)
            run = self.folder(ids[-1]) / 'runs' / '01-answer'
            history = json.loads((run / 'history.json').read_text(encoding='utf-8'))
            self.assertEqual([t['question'] for t in history], ['問題1', '問題2', '問題3'])
            self.assertEqual(lookup.call_args.args[1], '問題3 問題4')
            self.assertEqual(len(self.api('GET', '/api/cradle/ask')[1]['turns']), 4)
            self.assertEqual(self.api('POST', '/api/cradle/jobs', {'kind': 'ask', 'question': '錯誤', 'follow_up': ids[0]})[0], 400)
            status, value = self.api('POST', '/api/cradle/jobs', {'kind': 'ask', 'question': '新問題'})
            self.assertEqual(status, 202)
            self.assertEqual(self.wait(value['job_id'], 'done', 'failed')['status'], 'done')
            self.assertFalse((self.folder(value['job_id']) / 'runs' / '01-answer' / 'history.json').exists())
            self.assertEqual(self.api('GET', '/api/cradle/ask')[1]['turns'], [])

    def test_followup_keeps_previous_cited_note_and_failure_preserves_turn(self):
        def material(number):
            return {'status': 'ready', 'workspace_root': str(self.root), 'vault': str(self.vault),
                    'candidates': [{'source_id': f'SRC-{number}', 'title': f'來源{number}',
                                    'source_note_path': str(self.vault / self.notes[number - 1])}]}
        for number in (1, 2):
            (self.vault / 'outcome-pages' / f'SRC-{number}_outcome.html').write_text('測試', encoding='utf-8')
        with patch.object(cradle.brain_lookup, 'lookup', side_effect=[material(1), material(2), {'status': 'error'}]):
            status, first = self.api('POST', '/api/cradle/jobs', {'kind': 'ask', 'question': '第一問'})
            self.assertEqual(status, 202)
            self.assertEqual(self.wait(first['job_id'], 'done', 'failed')['status'], 'done')
            status, second = self.api('POST', '/api/cradle/jobs', {'kind': 'ask', 'question': '第二問', 'follow_up': first['job_id']})
            self.assertEqual(status, 202)
            self.assertEqual(self.wait(second['job_id'], 'done', 'failed')['status'], 'done')
            run = self.folder(second['job_id']) / 'runs' / '01-answer'
            packet = json.loads((run / 'packet.json').read_text(encoding='utf-8'))
            self.assertEqual({c['source_id'] for c in packet['candidates']}, {'SRC-1', 'SRC-2'})
            old = next(c for c in packet['candidates'] if c['source_id'] == 'SRC-1')
            self.assertTrue((run / old['note_file']).is_file())
            status, failed = self.api('POST', '/api/cradle/jobs', {'kind': 'ask', 'question': '第三問', 'follow_up': second['job_id']})
            self.assertEqual(status, 202)
            self.assertEqual(self.wait(failed['job_id'], 'done', 'failed')['status'], 'failed')
            turns = self.api('GET', '/api/cradle/ask')[1]['turns']
            self.assertEqual([t['question'] for t in turns], ['第一問', '第二問'])
            self.assertEqual(turns[0]['sources'][0]['href'], '/vault/outcome-pages/SRC-1_outcome.html')
            self.assertEqual(self.api('POST', '/api/cradle/ask/clear', b'')[0], 200)
            self.assertEqual(self.api('GET', '/api/cradle/ask')[1]['turns'], [])

    def test_fourth_question_fails_then_retry_can_ask_again(self):
        self.scenario('think-broad-always')
        with patch.object(cradle.ask, 'prepare', return_value=self.packet()):
            job_id = self.start_think()
            for _ in range(3):
                state = self.wait(job_id, 'waiting', 'failed')
                self.assertEqual(state['status'], 'waiting', state)
                self.assertEqual(self.api('POST', f'/api/cradle/jobs/{job_id}/answer', {'text': '只談灌溉'})[0], 200)
            state = self.wait(job_id, 'failed')
            self.assertEqual(state['error']['code'], 'too_many_questions')
            self.assertEqual(self.api('POST', f'/api/cradle/jobs/{job_id}/retry', b'')[0], 200)
            self.assertEqual(self.wait(job_id, 'waiting', 'failed')['status'], 'waiting')
            self.assertEqual(self.api('POST', f'/api/cradle/jobs/{job_id}/cancel', b'')[0], 200)
            self.assertEqual(self.api('POST', f'/api/cradle/jobs/{job_id}/clear', b'')[0], 200)

    def test_validation_keeps_think_contract_distinct(self):
        for body in ({'kind': 'home_think', 'question': ''}, {'kind': 'home_think', 'question': 'x' * 1901},
                     {'kind': 'home_think', 'question': 'x', 'notes': self.notes}, {'kind': 'think', 'question': 'x'}):
            self.assertEqual(self.api('POST', '/api/cradle/jobs', body)[0], 400)
        with patch.object(self.server.cradle, '_ensure_worker'):
            status, current = self.api('POST', '/api/cradle/jobs', {'kind': 'ask', 'question': '未回答'})
            self.assertEqual(status, 202)
            self.assertEqual(self.api('POST', '/api/cradle/jobs', {'kind': 'ask', 'question': '追問', 'follow_up': current['job_id']})[0], 400)
            self.assertEqual(self.api('POST', f"/api/cradle/jobs/{current['job_id']}/cancel", b'')[0], 200)

    def test_running_job_is_interrupted_at_restart(self):
        store = self.server.cradle
        with patch.object(store, '_ensure_worker'):
            job_id = self.start_think()
        job = store.jobs[job_id]
        job.update(status='running', next='materials', step='materials')
        store._save_locked(job)
        restarted = cradle.Cradle(self.server)
        try:
            state = restarted.status(job_id)
            self.assertEqual((state['status'], state['error']['code']), ('failed', 'interrupted'))
            self.assertIsNone(restarted.lanes['main']['working'])
        finally:
            restarted.close()

    def test_long_question_and_labels_are_shortened(self):
        self.scenario('think-broad-long')
        with patch.object(cradle.ask, 'prepare', return_value=self.packet()):
            job_id = self.start_think()
            state = self.wait(job_id, 'waiting', 'failed')
            self.assertEqual(state['status'], 'waiting', state)
            self.assertEqual(len(state['question']['question']), 100)
            self.assertEqual(len(state['question']['reason']), 100)
            self.assertEqual(len(state['question']['options'][0]['label']), 20)
            self.assertEqual(self.api('POST', f'/api/cradle/jobs/{job_id}/answer', {'text': '只看巡查'})[0], 200)
            self.assertEqual(self.wait(job_id, 'done', 'failed')['status'], 'done')


if __name__ == '__main__':
    unittest.main()

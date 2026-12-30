"""Regression tests for independent lanes and restricted runner profiles."""
import json
import subprocess
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import test_knowledge_cradle as existing

cradle = existing.cradle


class LaneTests(existing.CradleCase):
    def make_ask(self):
        status, value = self.api('POST', '/api/cradle/jobs', {'kind': 'ask', 'question': '自動灌溉？'})
        self.assertEqual(status, 202, value)
        self.assertEqual(value['position'], 0)
        return value['job_id']

    def material(self):
        return {'status': 'ready', 'question': '自動灌溉？', 'workspace_root': str(self.root), 'vault': str(self.vault),
                'answer_rules': list(cradle.brain_lookup.ANSWER_RULES), 'candidates': [{'source_id': 'SRC-1', 'title': '測試來源',
                'source_note_path': str(self.vault / self.notes[0]), 'summary': '測試內容', 'knowledge_points': [], 'evidence_snippets': []}]}

    def test_ask_finishes_while_main_hangs(self):
        self.scenario('hang')
        main = self.post_job()
        self.wait_trace(lambda row: 'grandchild' in row)
        self.scenario('success')
        with patch.object(cradle.brain_lookup, 'lookup', return_value=self.material()):
            ask = self.make_ask()
            self.assertEqual(self.wait(ask, 'done', 'failed', timeout=30)['status'], 'done')
        self.assertEqual(self.job(main)['status'], 'running')

    def test_cancel_ask_and_close_end_independent_processes(self):
        self.scenario('hang')
        main = self.post_job()
        self.wait_trace(lambda row: 'grandchild' in row)
        with patch.object(cradle.brain_lookup, 'lookup', return_value=self.material()):
            ask = self.make_ask()
            deadline = time.monotonic() + 30
            while len([row for row in self.traces() if 'grandchild' in row]) < 2:
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.1)
            store = self.server.cradle
            self.assertEqual(store.busy(), 2)
            with store.lock:
                main_job, ask_job = store.jobs[main], store.jobs[ask]
                queued_main = dict(main_job, status='queued', queue_seq=999, job_id='later-main')
                queued_ask = dict(ask_job, status='queued', queue_seq=999, job_id='later-ask')
                self.assertEqual(store._position(queued_main), 1)
                self.assertEqual(store._position(queued_ask), 1)
            self.assertEqual(self.api('GET', '/api/cradle/jobs')[1]['ahead'], 1)
            self.assertEqual(self.api('POST', f'/api/cradle/jobs/{ask}/cancel', b'')[0], 200)
            self.assertEqual(self.job(main)['status'], 'running')
            second = self.make_ask()
            deadline = time.monotonic() + 30
            while len([row for row in self.traces() if 'grandchild' in row]) < 3:
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.1)
            pids = self.hang_pids()
            store.close()
            self.assert_gone(pids)


class ProfileTests(unittest.TestCase):
    def test_default_commands_are_unchanged(self):
        run = Path('example')
        flags = ['--restricted', '--strict-mcp-config', '--tools', 'Read,Write,Edit,Glob,Grep', '--permission-mode', 'acceptEdits',
                 '--permission-prompts', 'none', '--no-session-persistence', '--output-format', 'stream-json', '--verbose']
        self.assertEqual(cradle.claude_run(run), (['-p', '讀 task.md 並完整照做。'] + flags, flags))
        flags = ['exec', '-C', str(run), '--skip-git-repo-check', '--ephemeral', '--ignore-user-config', '--ignore-rules', '--json',
                 '-c', 'windows.sandbox="mxc"', '-c', 'default_permissions="cradle"',
                 '-c', 'permissions.cradle.filesystem={":minimal"="read", ":workspace_roots"={"."="write"}}',
                 '-c', 'permissions.cradle.network.enabled=false', '-c', 'approval_policy="never"', '-c', 'web_search="disabled"',
                 '-c', 'project_doc_max_bytes=0', '-c', 'history.persistence="none"', '-c', 'forced_login_method="chatgpt"',
                 '--disable', 'apps', '--disable', 'plugins', '--disable', 'hooks', '--disable', 'memories', '--disable', 'multi_agent',
                 '--disable', 'browser_use', '--disable', 'computer_use', '--disable', 'image_generation', '--disable', 'view_image']
        self.assertEqual(cradle.codex_run(run), (flags + ['讀 task.md 並完整照做。'], flags))

    def test_ingest_commands(self):
        tool = {'command': 'python', 'args': ['測試.py', 'a'], 'config': 'outside.json'}
        default, _ = cradle.claude_run('run')
        args, flags = cradle.claude_run('run', 'ingest', tool)
        self.assertEqual(args, default + ['--mcp-config', 'outside.json', '--allowedTools', 'mcp__brain__check_draft'])
        self.assertEqual(flags, args[2:])
        default, _ = cradle.codex_run('run')
        args, flags = cradle.codex_run('run', 'ingest', tool)
        expected = {'mcp_servers.brain.command': 'python', 'mcp_servers.brain.args': ['測試.py', 'a'],
                    'mcp_servers.brain.default_tools_approval_mode': 'approve', 'mcp_servers.brain.tool_timeout_sec': 300,
                    'developer_instructions': cradle.BACKGROUND}
        added = [part for key, value in expected.items() for part in ('-c', key + '=' + json.dumps(value, ensure_ascii=False))]
        self.assertEqual(args, default[:-1] + added + default[-1:])
        self.assertEqual(flags, args[:-1])
        self.assertEqual(cradle.codex_run('run', 'home')[0], default[:-1] + ['-c', 'developer_instructions=' + json.dumps(cradle.BACKGROUND, ensure_ascii=False)] + default[-1:])
        self.assertEqual(cradle.claude_run('run', 'home'), cradle.claude_run('run'))

    def test_claude_ingest_safety(self):
        tools = existing.TOOLS + ['mcp__brain__check_draft']
        server = [{'name': 'brain', 'status': 'connected', 'source': 'dynamic'}]  # as the real program reports it
        init = {'tools': tools, 'mcp_servers': server, 'apiKeySource': 'none'}
        self.assertFalse(cradle.unsafe_runner(init, 0, 'ingest'))
        self.assertTrue(cradle.unsafe_runner(init, 0))
        for changes in ({'tools': tools[:-1]}, {'tools': tools + ['Bash']}, {'mcp_servers': server * 2},
                        {'mcp_servers': [{'name': 'other', 'status': 'connected'}]},
                        {'mcp_servers': [{'name': 'brain', 'status': 'failed'}]}):
            self.assertTrue(cradle.unsafe_runner(dict(init, **changes), 0, 'ingest'), changes)

    def test_codex_ingest_events(self):
        with existing.tempfile.TemporaryDirectory(prefix='cradle-b1-events-') as folder:
            path = Path(folder) / 'events.jsonl'
            for item, safe in [({'server': 'brain', 'tool': 'check_draft'}, True), ({'server': 'other', 'tool': 'check_draft'}, False),
                               ({'server': 'brain', 'tool': 'other'}, False), ({'server': 'brain'}, False), ({'tool': 'check_draft'}, False),
                               ({'server': 'codex', 'tool': 'list_mcp_resources'}, True), ({'server': 'codex', 'tool': 'list_mcp_resource_templates'}, True),
                               ({'server': 'codex', 'tool': 'read_mcp_resource'}, False)]:
                events = [{'type': 'thread.started'}, {'type': 'item.completed', 'item': dict(item, type='mcp_tool_call')}]
                path.write_text('\n'.join(json.dumps(event) for event in events), encoding='utf-8')
                found = cradle.read_codex_events(path)
                self.assertEqual(not cradle.unsafe_codex(found, 0, 'ingest'), safe)
                self.assertTrue(cradle.unsafe_codex(found, 0))


class RunTests(existing.CradleCase):
    def test_waiting_and_tick_failures(self):
        store = self.server.cradle
        with patch.object(store, '_ensure_worker'):
            job_id = self.post_job()
        job = store.jobs[job_id]
        job['status'] = 'running'
        ticks = []

        class Process:
            unsafe = False
            pid = 123456789
            created = None
            def __init__(self, argv, cwd, env, out, err):
                self.proc = self
                self.end = time.monotonic() + .7
                out.write((json.dumps({'type': 'system', 'subtype': 'init', 'tools': existing.TOOLS,
                                       'mcp_servers': [], 'apiKeySource': 'none'}) + '\n').encode())
                out.flush()
                (cwd / 'receipt.json').write_text(json.dumps({'status': 'waiting'}), encoding='utf-8')
            def poll(self):
                return 0 if time.monotonic() >= self.end else None
            def wait(self, timeout):
                time.sleep(timeout)
                raise subprocess.TimeoutExpired('fake', timeout)
            def finish(self):
                pass

        def tick():
            ticks.append(1)
            raise ValueError('ignored')

        def prepare(run):
            (run / 'question.json').write_text('{}', encoding='utf-8')

        with patch.object(cradle, 'AiProcess', Process):
            run = store._run(job, 'write', 'task', {}, 'write', ['output.txt'], store._settings(), prepare=prepare, tick=tick, waiting=True)
            self.assertTrue((run / 'question.json').exists())
            self.assertTrue(ticks)
            with self.assertRaises(cradle.JobFailure):
                store._run(job, 'write', 'task', {}, 'write', ['output.txt'], store._settings(), waiting=True)


if __name__ == '__main__':
    unittest.main()

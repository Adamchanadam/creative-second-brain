"""Cold-start server behavior over a synthetic portable workspace."""
from __future__ import annotations

import contextlib
import http.client
import hashlib
import io
import json
from pathlib import Path
import socketserver
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if (ROOT / "runtime" / "workspace").is_dir():
    ROOT = ROOT / "runtime" / "workspace"
sys.path.insert(0, str(ROOT / "tools"))

import knowledge_nebula as nebula
import knowledge_nebula_server as server_module
from knowledge_nebula_server import NebulaServer


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="nebula-service-")
        self.root = Path(self.temp.name)
        self.vault = self.root / "vault"
        for folder in ("_registry", "sources", "concepts", "outcome-pages", "assets"):
            (self.vault / folder).mkdir(parents=True, exist_ok=True)
        (self.root / "brain.json").write_text(json.dumps({"vault": "vault"}), encoding="utf-8")
        (self.vault / "_registry" / "sources.jsonl").write_text("", encoding="utf-8")
        nebula.build(self.root)
        self.server = NebulaServer(self.root)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(30)
        self.temp.cleanup()

    def request(self, path, method="GET", headers=None, body=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def upload(self, data, **overrides):
        headers = {'Origin': self.server.origin, 'X-Nebula-Token': self.server.token}
        headers.update(overrides)
        status, body = self.request('/api/inbox-image', 'POST', headers, data)
        return status, json.loads(body)

    def test_image_formats_dedup_and_refusals(self):
        samples = [(b'\x89PNG\r\n\x1a\nabc', 'png'), (b'\xff\xd8\xffabc', 'jpg'),
                   (b'RIFF\x04\x00\x00\x00WEBPabc', 'webp')]
        for data, suffix in samples:
            status, result = self.upload(data)
            self.assertEqual(status, 200)
            path = self.root / result['path']
            self.assertRegex(path.name, r'^\d{4}-\d\d-\d\d-' + hashlib.sha256(data).hexdigest()[:12] + r'\.' + suffix + '$')
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(result['bytes'], len(data))
            self.assertEqual(self.upload(data), (status, result))
        inbox = self.root / '.reader-runtime' / 'inbox'
        self.assertEqual(len(list(inbox.iterdir())), 3)
        for data, headers, code, sentence in [
            (b'false', {}, 415, '這個檔案不是 PNG、JPEG 或 WebP 圖片，沒有存入。'),
            (b'x' * (25 * 1024 * 1024 + 1), {}, 413, '圖片超過 25 MB，沒有存入。請先縮小再試。'),
            (samples[0][0], {'X-Nebula-Token': ''}, 403, '這頁與閱讀服務的連線已過期，圖片沒有存入。請重新載入這頁再試。'),
            (samples[0][0], {'Origin': 'http://example.invalid'}, 403, '這頁與閱讀服務的連線已過期，圖片沒有存入。請重新載入這頁再試。'),
            (b'', {}, 400, None)]:
            with self.subTest(code=code, headers=headers):
                status, result = self.upload(data, **headers)
                self.assertEqual(status, code)
                self.assertTrue(result['error'])
                if sentence: self.assertEqual(result['error'], sentence)
                self.assertEqual(len(list(inbox.iterdir())), 3)

    def test_upload_during_rebuild_and_retirement(self):
        self.server.build_lock.acquire()
        try:
            self.assertEqual(self.upload(b'\xff\xd8\xffduring')[0], 200)
        finally:
            self.server.build_lock.release()
        self.server.begin_handoff()
        self.assertEqual(self.upload(b'\xff\xd8\xffretire')[0], 409)
        self.assertEqual(len(list((self.root / '.reader-runtime' / 'inbox').iterdir())), 1)

    def test_home_token_and_reload_hold(self):
        disk = b'<script>const HOME_SYNC=null;</script>'
        (self.root / 'index.html').write_bytes(disk)
        status, served = self.request('/index.html')
        self.assertEqual(status, 200)
        self.assertNotIn(b'const HOME_SYNC=null;', served)
        self.assertIn(b'data-reader-hold', served)
        self.assertEqual((self.root / 'index.html').read_bytes(), disk)

    def test_quick_answer_routes_require_token_and_post_origin(self):
        token = {'X-Nebula-Token':self.server.token}
        self.assertEqual(self.request('/api/cradle/ask')[0], 403)
        self.assertEqual(self.request('/api/cradle/ask', headers=token)[0], 200)
        self.assertEqual(self.request('/api/cradle/ask/clear', 'POST')[0], 403)
        self.assertEqual(self.request('/api/cradle/ask/clear', 'POST', token)[0], 403)
        self.assertEqual(self.request('/api/cradle/ask/clear', 'POST', {**token, 'Origin':'http://example.invalid'})[0], 403)
        self.assertEqual(self.request('/api/cradle/ask/clear', 'POST', {**token, 'Origin':self.server.origin})[0], 200)

    def test_home_state_token_and_slow_detection(self):
        self.assertEqual(self.request('/api/home-state')[0], 403)
        started, release = threading.Event(), threading.Event()
        def slow_detection():
            started.set(); release.wait(5)
        worker = threading.Thread(target=slow_detection)
        def summaries():
            worker.start()
            self.assertTrue(started.wait(1))
            return {'runner': {'name':'claude', 'label':'Claude', 'ready':None}}
        try:
            with patch.object(self.server.cradle, 'summaries', side_effect=summaries):
                before = time.monotonic()
                status, data = self.request('/api/home-state', headers={'X-Nebula-Token':self.server.token})
                self.assertLess(time.monotonic() - before, 2)
                self.assertEqual(status, 200)
                self.assertIsNone(json.loads(data)['runner']['ready'])
                self.assertTrue(worker.is_alive())
            original = self.server.cradle
            self.server.cradle = server_module.NoCradle()
            try:
                self.assertIsNone(json.loads(self.request('/api/home-state', headers={'X-Nebula-Token':self.server.token})[1])['runner'])
            finally:
                self.server.cradle = original
        finally:
            release.set(); worker.join()

    def test_home_state_non_windows_only_offers_copy(self):
        with patch.object(server_module.os, 'name', 'posix'):
            status, data = self.request('/api/home-state', headers={'X-Nebula-Token':self.server.token})
        state = json.loads(data)
        self.assertEqual(status, 200)
        self.assertIsNone(state['runner'])
        self.assertIs(state['supported'], False)
        self.assertTrue(all(set(a) == {'label', 'prefix', 'installed', 'ready', 'reason'} for a in state['ais'].values()))

    def test_home_state_keeps_copy_choices_without_cradle_module(self):
        original, self.server.cradle = self.server.cradle, server_module.NoCradle()
        try:
            with patch.object(server_module, 'cradle', None):
                status, data = self.request('/api/home-state', headers={'X-Nebula-Token':self.server.token})
            ais = json.loads(data)['ais']
            self.assertEqual(status, 200)
            self.assertEqual({name: (ai['label'], ai['prefix']) for name, ai in ais.items()},
                             {'claude': ('Claude', '/'), 'codex': ('Codex', '$')})
            self.assertTrue(all(ai['ready'] is False for ai in ais.values()))
        finally:
            self.server.cradle = original

    def test_home_state_carries_what_each_ai_can_do(self):
        """The page derives everything about both AIs from this one answer."""
        rows = [{'name':'claude', 'installed':True, 'ready':False, 'reason':'只用 API key 登入'}, {'name':'antigravity', 'installed':True, 'ready':False, 'reason':'x'}]
        ask = lambda: json.loads(self.request('/api/home-state', headers={'X-Nebula-Token':self.server.token})[1])['ais']
        with patch.object(self.server.cradle, 'summaries', return_value={'runner': {'name':None, 'label':None, 'ready':False}}), \
                patch.object(self.server.cradle, 'runner_state', {'checked_at':'x', 'runners':rows}), patch.object(server_module.os, 'name', 'nt'):
            ais = ask()
            self.assertEqual(set(ais), {'claude', 'codex'})
            self.assertEqual([ais['claude'][k] for k in ('installed', 'ready', 'reason')], [True, False, '只用 API key 登入'])
            self.assertEqual([ais['codex'][k] for k in ('installed', 'ready', 'reason')], [None, None, None])
        original, self.server.cradle = self.server.cradle, server_module.NoCradle()
        try:
            self.assertEqual([a['ready'] for a in ask().values()], [False, False])
        finally:
            self.server.cradle = original

    def test_text_inbox_exact_bytes_and_limits(self):
        headers = {'Origin':self.server.origin, 'X-Nebula-Token':self.server.token}
        data = ('全文，。！？' * 500).encode('utf-8')
        status, body = self.request('/api/inbox-text', 'POST', headers, data)
        self.assertEqual(status, 200)
        self.assertEqual((self.root / json.loads(body)['path']).read_bytes(), data)
        inbox = self.root / '.reader-runtime' / 'inbox'
        for value in (b'', b'  \n\t', b'\xff', b'x' * 1048577):
            self.assertNotEqual(self.request('/api/inbox-text', 'POST', headers, value)[0], 200)
            self.assertEqual(len(list(inbox.iterdir())), 1)
        value = b'x' * 1048576
        status, body = self.request('/api/inbox-text', 'POST', headers, value)
        self.assertEqual(status, 200)
        self.assertEqual((self.root / json.loads(body)['path']).read_bytes(), value)

    def test_removed_open_route_reports_no_such_operation(self):
        headers = {'Origin':self.server.origin, 'X-Nebula-Token':self.server.token}
        status, body = self.request('/api/open-ai', 'POST', headers, b'')
        self.assertEqual((status, json.loads(body)), (404, {'error':'沒有此操作。'}))

    def test_asset_error_is_reported_without_replacing_pages(self):
        home = self.root / 'index.html'
        home.write_bytes(b'home before')
        old = self.server.page.read_bytes()
        assets = self.root / 'missing-assets'
        assets.mkdir()
        with patch.object(nebula, 'ASSETS', assets), patch.object(server_module, 'projection_guard', return_value={'allowed': True}):
            status, payload = self.request('/api/refresh', 'POST', {'Origin': self.server.origin, 'X-Nebula-Token': self.server.token}, b'')
        self.assertEqual(status, 422)
        message = json.loads(payload)['error']
        self.assertIn('繪圖核心', message)
        self.assertEqual(json.loads(self.request('/api/ping')[1])['error_reason'], message)
        self.assertEqual(home.read_bytes(), b'home before')
        self.assertEqual(self.server.page.read_bytes(), old)

    def test_a_port_that_cannot_be_bound_stays_an_os_error_so_the_next_port_is_tried(self):
        with patch.object(socketserver.TCPServer, "server_bind", side_effect=PermissionError(10013, "socket access denied")):
            with self.assertRaises(OSError):
                NebulaServer(self.root)

    def test_the_cold_start_rebuild_runs_beside_requests_so_an_opener_finds_the_service_at_once(self):
        entered, release, announced = threading.Event(), threading.Event(), threading.Event()

        def slow_refresh():
            entered.set()
            release.wait(10)

        with patch.object(self.server, "refresh_projections", side_effect=slow_refresh):
            failure = self.server.start_initial_refresh(announced.set)
            self.assertTrue(entered.wait(5))
            try:
                self.assertEqual(self.request("/api/status")[0], 200)
                ping = json.loads(self.request("/api/ping")[1])
                self.assertTrue(ping["updating"])
                self.assertFalse(ping["ready"])
                self.assertFalse(announced.is_set())
            finally:
                release.set()
            self.assertTrue(announced.wait(5))
        self.assertEqual(failure, [])
        self.assertTrue(json.loads(self.request("/api/ping")[1])["ready"])

    def test_a_direct_launch_opens_the_browser_at_once_and_says_ready_after_the_rebuild(self):
        root, vault = self.root / "direct", self.root / "direct" / "vault"
        for folder in ("_registry", "sources", "concepts", "outcome-pages", "assets"):
            (vault / folder).mkdir(parents=True, exist_ok=True)
        (root / "brain.json").write_text(json.dumps({"vault": "vault"}), encoding="utf-8")
        (vault / "_registry" / "sources.jsonl").write_text("", encoding="utf-8")
        nebula.build(root)
        out, release, seen = io.StringIO(), threading.Event(), []

        def slow_refresh(server):
            release.wait(10)

        def browse(url):
            seen.append(out.getvalue())
            release.set()

        def serve(server):
            deadline = time.monotonic() + 10
            while '"ready"' not in out.getvalue() and time.monotonic() < deadline:
                time.sleep(0.02)

        with patch.object(NebulaServer, "refresh_projections", autospec=True, side_effect=slow_refresh), \
             patch.object(NebulaServer, "serve_until_idle", autospec=True, side_effect=serve), \
             patch.object(server_module.webbrowser, "open", side_effect=browse), \
             patch.object(sys, "argv", ["knowledge_nebula_server.py", "--root", str(root)]), \
             contextlib.redirect_stdout(out):
            self.assertEqual(server_module.main(), 0)
        self.assertEqual(seen, [""])
        self.assertEqual(json.loads(out.getvalue())["status"], "ready")

    def test_a_failed_cold_start_rebuild_still_ends_the_service(self):
        with patch.object(self.server, "refresh_projections", side_effect=ValueError("unreadable registry")):
            failure = self.server.start_initial_refresh(lambda: failure.append("announced"))
            self.assertTrue(self.server.retire_requested.wait(5))
        self.assertEqual(len(failure), 1)
        self.assertIsInstance(failure[0], ValueError)
        self.assertFalse(self.server.build_lock.locked())

    def test_a_stop_during_the_cold_start_waits_for_the_ready_line(self):
        release, stopped, lines = threading.Event(), threading.Event(), []

        def announce():
            release.wait(10)
            lines.append("ready")

        with patch.object(self.server, "refresh_projections"):
            failure = self.server.start_initial_refresh(announce)
            threading.Thread(target=lambda: (self.server.close_write_admission(), stopped.set()), daemon=True).start()
            try:
                self.assertFalse(stopped.wait(0.5))
            finally:
                release.set()
            self.assertTrue(stopped.wait(5))
        self.assertEqual((lines, failure), (["ready"], []))

    def test_a_ready_line_that_cannot_be_written_ends_the_service(self):
        def announce():
            raise BrokenPipeError(32, "Broken pipe")

        with patch.object(self.server, "refresh_projections"):
            failure = self.server.start_initial_refresh(announce)
            self.assertTrue(self.server.retire_requested.wait(5))
        self.assertEqual(len(failure), 1)
        self.assertIsInstance(failure[0], BrokenPipeError)
        self.assertFalse(self.server.build_lock.locked())


if __name__ == "__main__":
    unittest.main()


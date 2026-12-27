"""Reader transport and transient integrity-check failures remain recoverable."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import socket
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "runtime" / "workspace" if (ROOT / "runtime" / "workspace" / "tools").is_dir() else ROOT
sys.path.insert(0, str(CODE / "tools"))
import knowledge_nebula_server as server

spec = importlib.util.spec_from_file_location("transient_brain", ROOT / "scripts" / "brain.py")
brain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brain)


class ReaderTransportTests(unittest.TestCase):
    def test_refused_posts_keep_their_status(self):
        from test_reader_service_lifecycle import make_workspace
        with tempfile.TemporaryDirectory(dir=__import__('os').environ.get('BRAIN_TEST_TMPDIR')) as folder:
            service = server.NebulaServer(make_workspace(Path(folder), 'refusal'), 0, 20)
            thread = threading.Thread(target=service.serve_forever, daemon=True)
            thread.start()
            try:
                opener = build_opener(ProxyHandler({}))
                for size, count in ((2, 200), (20000, 50)):
                    for _ in range(count):
                        request = Request(service.origin + '/api/handoff', data=b'x' * size,
                                          headers={'Origin': service.origin}, method='POST')
                        with self.assertRaises(HTTPError) as caught:
                            opener.open(request, timeout=5)
                        self.assertEqual(caught.exception.code, 403)
                request = Request(service.origin + '/api/inbox-image', data=b'x' * (25 * 1024 * 1024 + 1),
                                  headers={'Origin': service.origin}, method='POST')
                with self.assertRaises(HTTPError) as caught:
                    opener.open(request, timeout=10)
                self.assertEqual(caught.exception.code, 403)
            finally:
                service.shutdown()
                service.server_close()
                thread.join(5)

    def response(self, payload=None):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(1)
        origin = "http://127.0.0.1:" + str(listener.getsockname()[1])
        def serve():
            try:
                with listener.accept()[0] as connection:
                    # Read the whole request first: closing a socket with unread bytes resets the connection.
                    data = connection.recv(4096)
                    head, _, body = data.partition(b"\r\n\r\n")
                    length = re.search(rb"(?i)content-length: *(\d+)", head)
                    while length and len(body) < int(length.group(1)):
                        body += connection.recv(4096)
                    connection.sendall(data if payload is None else payload)
            finally:
                listener.close()
        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 1)
        return origin

    def test_malformed_reply_is_a_transport_failure(self):
        self.assertIsNone(brain._reader_status(self.response(), "test"))

    def test_another_local_program_answering_other_json_is_not_a_reader(self):
        """A candidate port may belong to another program; opening the reader must go on past it."""
        for body in (b"[]", b"null", b'"ok"', b"3", b"{}", b"plain text"):
            reply = b"HTTP/1.1 200 OK\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body
            with self.subTest(body=body):
                self.assertIsNone(brain._reader_status(self.response(reply), "test"))

    def test_malformed_reply_to_the_service_startup_probe_means_no_reader(self):
        """The service process looks for an existing reader itself before it binds a port."""
        class Stop(Exception):
            pass
        origin, answers = self.response(), []
        def capture(identity, probe, *, timeout):
            answers.append(probe(origin, 1))
            raise Stop()
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "vault").mkdir()
            (Path(folder) / "brain.json").write_text(json.dumps({"vault": "vault"}), encoding="utf-8")
            with patch.object(sys, "argv", ["server", "--root", folder, "--no-browser"]), patch.object(server, "bind_process_vault"), \
                    patch.object(server, "find_reader_state", side_effect=capture), self.assertRaises(Stop):
                server.main()
        self.assertEqual(answers, [None])

    def test_malformed_handoff_is_a_transport_failure(self):
        self.assertFalse(brain._handoff_existing_reader(self.response(), {"vault": "vault"}))

    def test_handoff_conflict_still_succeeds(self):
        origin = self.response(b"HTTP/1.1 409 Conflict\r\nContent-Length: 0\r\n\r\n")
        with patch.object(brain, "_reader_page_token", return_value="token"):
            self.assertTrue(brain._handoff_existing_reader(origin, {}))


class GuardRetryTests(unittest.TestCase):
    def make_server(self):
        obj = server.NebulaServer.__new__(server.NebulaServer)
        obj.root = Path("unused")
        obj.applied_reader_input = None
        obj.paused_reader_input = None
        obj.projection_pause = None
        obj.update_error = False
        obj.begin_write = Mock(return_value=True)
        obj.end_write = Mock()
        obj._update_refresh_job = Mock()
        return obj

    def pause(self, kind):
        return server.ProjectionPaused({"kind": kind, "reason": "refused", "notice": "refused"})

    def watch_attempts(self, kind):
        obj = self.make_server()
        clock = iter([0, 1, 29, 30, 31, 60, 61])
        now = [0]
        def wait(_):
            try:
                now[0] = next(clock)
                return False
            except StopIteration:
                return True
        obj.watch_stop = Mock(wait=wait)
        attempts = []
        def refresh():
            attempts.append(now[0])
            obj.paused_reader_input = ("same",)
            obj.projection_pause = {"kind": kind}
            raise self.pause(kind)
        obj.refresh_projections = refresh
        with patch.object(server, "reader_input_stamp", return_value=("same",)), patch.object(server.time, "monotonic", side_effect=lambda: now[0]):
            obj.watch(0)
        return attempts

    def test_unverifiable_retry_waits_and_repeats(self):
        self.assertEqual(self.watch_attempts("unverifiable"), [1, 31, 61])

    def test_unregistered_does_not_repeat_same_input(self):
        self.assertEqual(self.watch_attempts("unregistered"), [1])

    def test_job_recovers_once(self):
        obj = self.make_server()
        obj.refresh_projections = Mock(side_effect=[self.pause("unverifiable"), {"ok": True}])
        obj._run_refresh_job("job")
        self.assertEqual(obj.refresh_projections.call_count, 2)
        obj._update_refresh_job.assert_any_call("job", status="ready", result={"ok": True})

    def test_job_two_unverifiable_fail(self):
        obj = self.make_server()
        obj.refresh_projections = Mock(side_effect=[self.pause("unverifiable"), self.pause("unverifiable")])
        obj._run_refresh_job("job")
        self.assertEqual(obj.refresh_projections.call_count, 2)
        obj._update_refresh_job.assert_any_call("job", status="failed", error="refused")

    def test_job_unregistered_does_not_retry(self):
        obj = self.make_server()
        obj.refresh_projections = Mock(side_effect=self.pause("unregistered"))
        obj._run_refresh_job("job")
        self.assertEqual(obj.refresh_projections.call_count, 1)
        obj._update_refresh_job.assert_any_call("job", status="failed", error="refused")


if __name__ == "__main__":
    unittest.main()

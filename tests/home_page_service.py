"""Local, controllable fake cradle for the home page browser tests."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import sys
import threading
import time
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'runtime' / 'workspace' / 'tools'))
sys.path.insert(0, str(ROOT / 'scripts'))
import setup_workspace
import workspace_home_renderer

LOCK = threading.RLock()
STATE = {'jobs': [], 'ask': None, 'turns': [], 'ai': None, 'delay': 0, 'offline': False, 'answers': [], 'requests': []}
RUNTIME = ROOT / 'runtime' / 'workspace'
SCRATCH = ROOT.parent / 'scratch' / 'home-page-service'
SCRATCH.mkdir(parents=True, exist_ok=True)
(SCRATCH / 'vault' / '_registry').mkdir(parents=True, exist_ok=True)
(SCRATCH / 'vault' / '_registry' / 'sources.jsonl').write_text('', encoding='utf-8')
def page(count=3, thought=True):
    nodes = [dict(id='S' + str(i), kind='source', group='S1', title='文章 ' + str(i), p=[i, 0, 0]) for i in range(1, count + 1)]
    if thought:
        nodes.append(dict(id='T1', kind='thought', group='S1', title='思考', p=[4, 0, 0]))
    result = workspace_home_renderer.document(runtime=RUNTIME, workspace=SCRATCH, vault_rel='vault', display_name='測試',
        package_version='1.10.0', entries=setup_workspace.entry_contract('public-portable'), graph={'nodes': nodes, 'edges': []})
    return result.replace('const HOME_SYNC=null;', 'const HOME_SYNC={token:"test",workspace:"test"};')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, status=200, content_type='application/json'):
        raw = data.encode('utf-8') if isinstance(data, str) else json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type + '; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        with LOCK:
            parsed = urlsplit(self.path)
            if parsed.path == '/':
                query = parse_qs(parsed.query)
                count = max(0, min(100, int(query.get('count', ['3'])[0])))
                return self.reply(page(count, query.get('thought', ['1' if count == 3 else '0'])[0] == '1'), content_type='text/html')
            if parsed.path == '/assets/brand/creative-second-brain-nebula-logo-v4.png':
                raw = (RUNTIME / 'assets' / 'brand' / 'creative-second-brain-nebula-logo-v4.png').read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'image/png')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if self.path == '/test/state':
                return self.reply(STATE)
            if STATE['offline'] and self.path.startswith('/api/cradle/'):
                return self.reply({'error': 'offline'}, 503)
            if self.path == '/api/cradle/home':
                return self.reply({'jobs': STATE['jobs']})
            if self.path == '/api/cradle/ask':
                return self.reply({'job': STATE['ask'], 'turns': STATE['turns']})
            if self.path == '/api/home-state':
                return self.reply(STATE['ai'] or {'runner': {'name': 'claude'}, 'ais': {'claude': {'ready': True, 'installed': True, 'label': 'Claude', 'prefix': '/'}, 'codex': {'ready': True, 'installed': True, 'label': 'Codex', 'prefix': '$'}}})
            if self.path == '/api/ping':
                return self.reply({})
            if self.path.startswith('/api/cradle/jobs/'):
                job = next((j for j in STATE['jobs'] + ([STATE['ask']] if STATE['ask'] else []) if j['job_id'] == self.path.rsplit('/', 1)[-1]), None)
                return self.reply(job or {}, 200 if job else 404)
            return self.reply({}, 404)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        try:
            data = json.loads(body) if body else {}
        except (ValueError, UnicodeError):
            data = {}
        with LOCK:
            if self.path == '/test/state':
                if data.get('reset'):
                    STATE.update(jobs=[], ask=None, turns=[], ai=None, delay=0, offline=False, answers=[], requests=[])
                for key in ('jobs', 'ask', 'turns', 'ai', 'delay', 'offline'):
                    if key in data:
                        STATE[key] = data[key]
                return self.reply(STATE)
            STATE['requests'].append({'path': self.path, 'body': data})
            if self.path == '/api/inbox-text':
                return self.reply({'path': 'inbox/text.txt'})
            if self.path == '/api/inbox-image':
                return self.reply({'path': 'inbox/image.png'})
            if self.path == '/api/cradle/settings':
                if STATE['ai'] and STATE['ai'].get('runner') is not None and data.get('runner'):
                    STATE['ai']['runner']['name'] = data['runner']
                return self.reply({})
            if self.path == '/api/cradle/ask/clear':
                STATE['ask'] = None
                STATE['turns'] = []
                return self.reply({'job': None})
            if self.path == '/api/cradle/jobs':
                ident = 'J' + str(len(STATE['requests']))
                job = {'job_id': ident, 'kind': data['kind'], 'status': 'queued', 'position': 0,
                       'source': data.get('source'), 'question': data.get('question') if data['kind'] == 'ask' else None, 'title': None,
                       'runner': 'claude', 'progress': [{'at': '2026-12-30T10:00:00Z', 'code': 'received', 'data': {}}], 'result': None}
                if data['kind'] == 'ask':
                    old = STATE['ask']
                    if data.get('follow_up') and old and (old.get('result') or {}).get('status') == 'answered':
                        STATE['turns'].append({'job_id': old['job_id'], 'question': old['question'], 'answer': old['result']['answer'], 'sources': old['result'].get('sources', [])})
                    elif not data.get('follow_up'):
                        STATE['turns'] = []
                    STATE['ask'] = job
                else:
                    STATE['jobs'].insert(0, job)
                delay = STATE['delay']
            else:
                parts = self.path.split('/')
                job = next((j for j in STATE['jobs'] + ([STATE['ask']] if STATE['ask'] else []) if len(parts) > 5 and j['job_id'] == parts[4]), None)
                if not job:
                    return self.reply({'error': 'not found'}, 404)
                action = parts[5]
                if action == 'answer':
                    STATE['answers'].append(data)
                    job.update(status='queued', question=None)
                    job['progress'].append({'at': '2026-12-30T10:00:01Z', 'code': 'answered', 'data': {}})
                elif action == 'cancel':
                    job['status'] = 'cancelled'
                elif action == 'retry':
                    job.update(status='queued', error=None)
                elif action == 'clear':
                    STATE['jobs'].remove(job)
                return self.reply(job)
        if delay:
            time.sleep(delay)
        return self.reply({'job_id': ident, 'position': 0}, 202)


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    httpd = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    print(httpd.server_port, flush=True)
    httpd.serve_forever()

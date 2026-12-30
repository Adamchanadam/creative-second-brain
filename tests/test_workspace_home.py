"""Checks for the workspace home projection."""
from pathlib import Path
import json
import os
import re
import sys
import tempfile
import unittest
import io
from contextlib import redirect_stdout
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = (ROOT / 'runtime' / 'workspace' if (ROOT / 'runtime' / 'workspace' / 'tools').is_dir() else ROOT) / 'tools'
sys.path.insert(0, str(TOOLS))
import workspace_home_renderer as home
import daily_home
import knowledge_nebula
import knowledge_nebula_server as server
import atomic_replace
import outcome_page_generator
sys.path.insert(0, str(ROOT / 'scripts'))
import setup_workspace
import brain

RUNTIME = TOOLS.parent
ENTRIES = setup_workspace.entry_contract('public-portable')


def baking_vault(workspace, count=3):
    vault = workspace / 'vault'
    for folder in ('_registry', 'sources', 'concepts', 'thinking'):
        (vault / folder).mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(1, count + 1):
        sid = f'KS-BAKE-{i:04d}'
        name = f'sources/{sid}.md'
        (vault / name).write_text(f'---\ntitle: "烘焙文章 {i}"\ncapture_date: "2020-01-0{i}"\n---\n', encoding='utf-8')
        rows.append(json.dumps({'source_id': sid, 'source_note_path': name, 'status': 'linked'}))
    (vault / '_registry' / 'sources.jsonl').write_text('\n'.join(rows), encoding='utf-8')
    if count == 3:
        for name, source, links in [('麵粉', 1, '## 支持\n- [[水分]]\n## 限制\n- [[溫度]]\n'), ('水分', 2, ''), ('溫度', 2, '')]:
            (vault / 'concepts' / (name + '.md')).write_text(f'---\ntitle: "{name}"\nconcept_status: "graph_node"\nsource_records:\n  - "KS-BAKE-{source:04d}"\n---\n{links}', encoding='utf-8')
        ident = 'ASK-' + 'a' * 32
        record = {'schema': 'thinking_record_v1', 'id': ident, 'created_at': '2020-01-04',
                  'packet': {'question': '麵粉怎樣影響麵包？', 'evidence': [{'path': 'sources/KS-BAKE-0001.md'}]},
                  'answer': {'analysis': {'thesis': '麵粉影響口感。', 'insights': []}}}
        (vault / 'thinking' / (ident + '.json')).write_text(json.dumps(record, ensure_ascii=False), encoding='utf-8')
    (workspace / 'brain.json').write_text(json.dumps({'vault': 'vault', 'display_name': '烘焙', 'package_version': '1.10.0', 'entry_contract': ENTRIES}, ensure_ascii=False), encoding='utf-8')
    return vault


class HomeDataTests(unittest.TestCase):
    def test_projection_uses_ranked_registry_signals_and_deduplicates_edges(self):
        def node(ident, kind, group, position, **extra):
            return dict(id=ident, kind=kind, title=ident, group=group, p=position,
                        color=[.1, .2, .3], **extra)
        graph = {'nodes': [
            node('flour', 'idea', 'flour', [0, 0, 0], sourcePath='concepts/flour.md'),
            node('water', 'idea', 'flour', [1, 0, 0], sourcePath='concepts/water.md'),
            node('bread', 'source', 'flour', [2, 0, 0]),
            node('cake', 'source', 'flour', [3, 0, 0]),
            node('biscuit', 'source', 'unlinked', [4, 0, 0]),
            node('thought', 'thought', 'flour', [5, 0, 0]),
        ], 'edges': [
            dict(a='flour', b='water', family='support', type='支持', tier=3),
            dict(a='water', b='flour', family='support', type='支持', tier=3),
            dict(a='bread', b='flour', family='structural', type='查證來源', tier=4),
            dict(a='thought', b='bread', family='origin', type='孕育自', tier=4),
        ]}
        tension = {'concept_path': 'concepts/flour.md', 'text': '登記冊的句子',
                   'relations': {'supports': 2, 'extends': 3, 'contradicts': 1, 'limits': 1}}
        evidence = {'concept_path': 'concepts/water.md', 'text': '證據句子', 'relations': {}}
        direction = {'signals': {'tension_hotspot': [tension], 'evidence_building': [tension, evidence]}}
        result = home.home_data(graph, direction)
        nodes = {n['i']: n for n in result['nodes']}
        self.assertEqual(nodes['flour']['split'], [0, 5, 2, '登記冊的句子'])
        self.assertNotIn('firm', nodes['flour'])
        self.assertEqual(nodes['water']['firm'], [1, '證據句子'])
        self.assertEqual(nodes['bread']['used'], 1)
        self.assertEqual(nodes['thought']['used'], 1)
        self.assertNotIn('used', nodes['cake'])
        self.assertEqual(nodes['biscuit']['lone'], 1)
        self.assertEqual(result['groups'], [['flour', 'flour', True]])
        self.assertEqual(len(result['rel']), 3)
        self.assertEqual(result['rel'][0], [0, 1, 'support', '支持', 3])

    def test_groups_count_all_stars(self):
        nodes = [dict(id=i, kind=k, group=g, title=i, p=[0, 0, 0]) for i, k, g in [
            ('a', 'idea', 'a'), ('a2', 'idea', 'a'), ('a3', 'idea', 'a'),
            ('b', 'idea', 'b'), ('bread', 'source', 'b')]]
        data = home.home_data({'nodes': nodes, 'edges': []}, {'signals': {}})
        self.assertEqual([g[0] for g in data['groups']], ['a', 'b'])


class HomePageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get('BRAIN_TEST_TMPDIR'))
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name)
        self.args = dict(runtime=RUNTIME, workspace=self.workspace, vault_rel='vault',
                         display_name='烘焙', package_version='1.10.0', entries=ENTRIES)

    def test_markers_and_static_operations(self):
        page = home.document(**self.args)
        self.assertEqual(page.count('data-skill="brain-'), 15)
        self.assertEqual(len(re.findall(r'class="op"', page)), 16)
        self.assertIn('id="prompts"', page)
        self.assertIn('16 項</span>', page)
        self.assertIn('data-quick="brain-ask"', page)
        self.assertEqual(page.count('創造型第二大腦 | Adam Chan'), 1)
        fields = re.findall(r'<textarea\b[^>]* id="public-command-([^"]+)"', page)
        self.assertEqual(sorted(fields), sorted(e['key'] for e in ENTRIES))
        rows = re.findall(r'<div class="op" id="p-([^"]+)"', page)
        self.assertEqual(rows[:5] + rows[-2:], ['url', 'text', 'image', 'grow', 'think', 'guide', 'nebula'])   # keyboard order is the order on screen
        names = ['工作首頁', '知識成果', '思考紀錄', '知識星雲']
        nav = re.search(r'<nav class="fs-nav".*?</nav>', page).group()
        self.assertEqual(sorted(names, key=nav.index), names)
        self.assertEqual(len(re.findall(r'<script type="application/json" id="wd-data">', page)), 1)
        self.assertEqual(page.count('<script>const HOME_SYNC=null;</script>'), 1)
        self.assertIn('class="gb ai-choice"', page)
        self.assertIn('class="ai-list drop"', page)
        self.assertIn('/api/home-state', page)
        self.assertNotIn('/api/open-ai', page)
        self.assertIn('/api/inbox-text', page)
        self.assertNotRegex(page, r'@@[A-Z_]+@@')
        json.loads(re.search(r'<script type="application/json" id="wd-data">(.*?)</script>', page, re.S).group(1))

    def test_guide_reports_locked_and_unchanged_home(self):
        vault = baking_vault(self.workspace, 1)
        cfg = json.loads((self.workspace / 'brain.json').read_text(encoding='utf-8'))
        destination = self.workspace / 'index.html'
        destination.write_bytes(b'old home')
        document = home.document
        def local_document(**kwargs):
            kwargs['runtime'] = RUNTIME
            return document(**kwargs)
        with patch.object(brain, 'ROOT', self.workspace), \
             patch('management_exclusion.assert_management_idle'), \
             patch.object(home, 'document', side_effect=local_document), \
             patch.object(home, 'atomic_text', side_effect=PermissionError('locked')):
            result = brain._refresh_home_projection(cfg)
        self.assertEqual(result['status'], 'home_kept')
        self.assertEqual(result['writes'], 0)
        self.assertTrue(result['reader_notice'])
        self.assertEqual(destination.read_bytes(), b'old home')
        with patch.object(brain, 'require_ready', return_value=cfg), \
             patch.object(brain, '_refresh_home_projection', return_value=result), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(brain.guide(), 2)
        with patch.object(brain, 'ROOT', self.workspace), patch('management_exclusion.assert_management_idle'), \
             patch.object(home, 'document', side_effect=local_document):
            self.assertEqual(brain._refresh_home_projection(cfg)['writes'], 1)
            self.assertEqual(brain._refresh_home_projection(cfg)['writes'], 0)

    def test_setup_reports_locked_home_and_saved_name(self):
        baking_vault(self.workspace, 1)
        marker = self.workspace / 'brain.json'
        cfg = json.loads(marker.read_text(encoding='utf-8'))
        cfg['package_schema'] = 'creative_second_brain_portable_v1'
        marker.write_text(json.dumps(cfg, ensure_ascii=False), encoding='utf-8')
        destination = self.workspace / 'index.html'
        destination.write_bytes(b'old home')
        document = home.document
        def local_document(**kwargs):
            kwargs['runtime'] = RUNTIME
            return document(**kwargs)
        for option, expected, exit_code, writes in [('--refresh-home', 'home_kept', 2, 0),
                                                    ('--set-display-name', 'display_name_updated', 0, 1)]:
            args = ['setup', '--workspace', str(self.workspace), option]
            if option == '--set-display-name': args.append('新名字')
            output = io.StringIO()
            with patch.object(sys, 'argv', args), patch.object(home, 'document', side_effect=local_document), \
                 patch.object(home, 'atomic_text', side_effect=PermissionError('locked')), redirect_stdout(output):
                code = setup_workspace.main()
            answer = json.loads(output.getvalue())
            self.assertEqual((code, answer['status'], answer['writes']), (exit_code, expected, writes))
            self.assertTrue(answer['reason'] and answer['reader_notice'])
            self.assertEqual(destination.read_bytes(), b'old home')
        self.assertEqual(json.loads(marker.read_text(encoding='utf-8'))['display_name'], '新名字')
        args = ['setup', '--workspace', str(self.workspace), '--refresh-home']
        for expected_writes in (1, 0):
            output = io.StringIO()
            with patch.object(sys, 'argv', args), patch.object(home, 'document', side_effect=local_document), redirect_stdout(output):
                self.assertEqual(setup_workspace.main(), 0)
            answer = json.loads(output.getvalue())
            self.assertEqual((answer['status'], answer['writes']), ('home_refreshed', expected_writes))

    def test_open_home_retains_kept_result_for_new_and_existing_service(self):
        kept = {'status': 'home_kept', 'writes': 0, 'reason': 'locked', 'reader_notice': 'notice'}
        origin = 'http://127.0.0.1:12345'
        state = {'generation': brain._READER_SERVICE_GENERATION, 'retiring': False}
        for cold in (False, True):
            answers = [(None, None), (None, None)] if cold else [(origin, state)]
            emitted = []
            with self.subTest(cold=cold), patch.object(brain, 'require_ready', return_value={}), \
                 patch.object(brain, '_reader_origin', return_value=('identity', '12345')), \
                 patch.object(brain, '_reader_ports', return_value=(12345,)), \
                 patch.object(brain, '_find_reader_state', side_effect=answers), \
                 patch.object(brain, '_find_reader', return_value=origin), \
                 patch.object(brain, '_refresh_home_projection', return_value=kept), \
                 patch.object(brain, '_reader_refresh_job', return_value={'status': 'ready'}), \
                 patch.object(brain, '_reader_request', return_value=(200, b'<main id="prompts"></main>')), \
                 patch.object(brain, 'ReaderLease') as lease, \
                 patch.object(brain.subprocess, 'Popen') as process, \
                 patch.object(brain, 'emit', side_effect=lambda value: emitted.append(value) or 0):
                lease.return_value.acquire.return_value = True
                process.return_value.poll.return_value = None
                self.assertEqual(brain.open_reader('home'), 0)
            self.assertEqual(emitted[0]['synchronization']['home_projection'], kept)
            self.assertTrue(emitted[0]['url'].endswith('/index.html#prompts'))

    def test_service_recovers_after_lock_and_skips_empty_note(self):
        vault = baking_vault(self.workspace, 1)
        empty = vault / 'outcome-pages' / 'notes' / 'N-empty.html'
        empty.parent.mkdir(parents=True)
        empty.write_bytes(b'')
        service = server.NebulaServer.__new__(server.NebulaServer)
        service.root, service.origin = self.workspace, 'http://127.0.0.1:1'
        document = home.document
        def local_document(**kwargs):
            kwargs['runtime'] = RUNTIME
            return document(**kwargs)
        replace = atomic_replace.os.replace
        def refuse(source, target):
            if Path(target).name == 'reader-search.js': raise PermissionError('locked')
            return replace(source, target)
        readers = {'status': 'ready', 'source_count': 1, 'historical_pages_rewritten': 0}
        with patch.object(server, 'projection_guard', return_value={'allowed': True}), \
             patch.object(outcome_page_generator, 'refresh_outcome_index', return_value=readers), \
             patch.object(home, 'document', side_effect=local_document):
            with patch.object(atomic_replace.os, 'replace', side_effect=refuse), patch.object(atomic_replace, 'WAIT_SECONDS', 0):
                with self.assertRaises(PermissionError): service.refresh_projections()
            result = service.refresh_projections()
        self.assertEqual(result['status'], 'updated')
        self.assertIn('烘焙文章 1', (self.workspace / 'index.html').read_text(encoding='utf-8'))
        self.assertIn(str(empty), readers['skipped_pages'])
        self.assertFalse(list(empty.parent.parent.glob('*.tmp-*')))

    def test_baking_vault_counts_and_relations(self):
        vault = baking_vault(self.workspace)
        graph = knowledge_nebula.collect(self.workspace, vault / 'outcome-pages')
        data = home.home_data(graph, {'signals': {}})
        nodes = {n['i']: n for n in data['nodes']}
        self.assertEqual(sum(n['k'] == 's' for n in nodes.values()), 3)
        self.assertEqual(sum(n['k'] == 'c' for n in nodes.values()), 3)
        self.assertEqual(sum(n['k'] == 't' for n in nodes.values()), 1)
        self.assertEqual(nodes['KS-BAKE-0001']['used'], 1)
        self.assertEqual(nodes['KS-BAKE-0003']['lone'], 1)
        self.assertNotIn('used', nodes['KS-BAKE-0002'])
        self.assertEqual(sum(r[2] == 'support' for r in data['rel']), 1)
        self.assertEqual(sum(r[2] == 'limit' for r in data['rel']), 1)

    def test_bad_registry_reuses_existing_data(self):
        registry = self.workspace / 'vault' / '_registry' / 'sources.jsonl'
        registry.parent.mkdir(parents=True)
        registry.write_text('', encoding='utf-8')
        previous = {'nodes': [{'t': '麵包'}], 'groups': [], 'rel': []}
        (self.workspace / 'index.html').write_text('<script type="application/json" id="wd-data">' + json.dumps(previous) + '</script>', encoding='utf-8')
        before = (self.workspace / 'index.html').read_bytes()
        with patch.object(knowledge_nebula, 'collect', side_effect=ValueError('測試錯誤')):
            result = home.render_result(**self.args)
        self.assertEqual((self.workspace / 'index.html').read_bytes(), before)
        self.assertEqual(result, {'status': 'kept', 'reason': '測試錯誤'})

    def test_unexpected_error_is_not_swallowed(self):
        registry = self.workspace / 'vault' / '_registry' / 'sources.jsonl'
        registry.parent.mkdir(parents=True)
        registry.write_text('', encoding='utf-8')
        with patch.object(knowledge_nebula, 'collect', side_effect=RuntimeError('unexpected')):
            with self.assertRaises(RuntimeError):
                home.document(**self.args)

    def test_scenes_include_all_home_operations(self):
        scenes = daily_home.load_scenes(RUNTIME / 'assets' / 'guide', ENTRIES)
        operations = scenes['operations']
        self.assertEqual(len(operations), 14)
        self.assertEqual(set(operations), ({entry['skill'] for entry in ENTRIES} - {'brain-guide', 'brain-nebula'}) | {'brain-ask'})
        self.assertEqual({key for key, row in operations.items() if 'home' in row},
                         {'brain-url', 'brain-text', 'brain-image', 'brain-ask', 'brain-think'})
        page = home.document(**self.args)
        data = json.loads(re.search(r'<script type="application/json" id="wd-data">(.*?)</script>', page, re.S).group(1))
        for key, row in operations.items():
            self.assertEqual(data['ops'][key].get('home'), row.get('home'))

    def test_scenes_reject_unknown_skill(self):
        with patch.object(daily_home, 'json') as fake:
            fake.loads.return_value = {'schema': 'creative_second_brain_home_scenes_v1',
                'scenes': [{'key': k, 'skills': ['brain-unknown']} for k in ('save', 'find', 'think', 'make', 'care')], 'operations': {}}
            with self.assertRaises(ValueError):
                daily_home.load_scenes(RUNTIME / 'assets' / 'guide', ENTRIES)

    def test_script_end_is_escaped(self):
        registry = self.workspace / 'vault' / '_registry' / 'sources.jsonl'
        registry.parent.mkdir(parents=True)
        registry.write_text('', encoding='utf-8')
        graph = {'nodes': [dict(id='a', kind='source', group='unlinked', title='</script>麵包', p=[0, 0, 0])], 'edges': []}
        with patch.object(home, 'compute_direction', return_value={'cross_source_relation_count': 0, 'signals': {}}):
            page = home.document(**self.args, graph=graph)
        data = json.loads(re.search(r'<script type="application/json" id="wd-data">(.*?)</script>', page, re.S).group(1))
        self.assertEqual(data['nodes'][0]['t'], '</script>麵包')

    def test_sky_core_failure_preserves_both_pages(self):
        target = self.workspace / 'vault' / 'outcome-pages' / 'nebula.html'
        target.parent.mkdir(parents=True)
        (self.workspace / 'brain.json').write_text('{"vault":"vault"}', encoding='utf-8')
        (self.workspace / 'index.html').write_bytes(b'home before')
        old_nebula = (knowledge_nebula.MARKER + '\nnebula before').encode('utf-8')
        target.write_bytes(old_nebula)
        assets = self.workspace / 'bad-assets'
        assets.mkdir()
        for content in (None, '', 'cut short'):
            with self.subTest(content=content):
                core = assets / 'sky-core.js'
                if content is not None:
                    core.write_text(content, encoding='utf-8')
                with patch.object(knowledge_nebula, 'ASSETS', assets):
                    with self.assertRaisesRegex(ValueError, '繪圖核心'):
                        home.render_result(**self.args)
                    with self.assertRaisesRegex(ValueError, '繪圖核心'):
                        knowledge_nebula.build(self.workspace)
                self.assertEqual((self.workspace / 'index.html').read_bytes(), b'home before')
                self.assertEqual(target.read_bytes(), old_nebula)

    def test_nebula_build_updates_home_then_is_unchanged(self):
        vault = self.workspace / 'vault'
        registry = vault / '_registry' / 'sources.jsonl'
        registry.parent.mkdir(parents=True)
        (vault / 'sources').mkdir()
        config = {'vault': 'vault', 'display_name': '烘焙', 'package_version': '1.10.0', 'entry_contract': ENTRIES}
        (self.workspace / 'brain.json').write_text(json.dumps(config, ensure_ascii=False), encoding='utf-8')
        def sources(count):
            rows = []
            for i in range(count):
                sid = 'KS-BAKE-000' + str(i + 1)
                name = sid + '.md'
                (vault / 'sources' / name).write_text('---\ntitle: 麵包 ' + str(i + 1) + '\ncapture_date: "2020-01-01"\n---\n', encoding='utf-8')
                rows.append(json.dumps({'source_id': sid, 'source_note_path': 'sources/' + name}))
            registry.write_text('\n'.join(rows), encoding='utf-8')
        direction = {'cross_source_relation_count': 0, 'signals': {}}
        sources(1)
        with patch.object(home, 'compute_direction', return_value=direction):
            first = knowledge_nebula.build(self.workspace)
            self.assertEqual(first['home']['status'], 'updated')
            self.assertIn('麵包 1', (self.workspace / 'index.html').read_text(encoding='utf-8'))
            sources(2)
            second = knowledge_nebula.build(self.workspace)
            self.assertEqual(second['home']['status'], 'updated')
            self.assertIn('麵包 2', (self.workspace / 'index.html').read_text(encoding='utf-8'))
            third = knowledge_nebula.build(self.workspace)
            self.assertEqual(third['home']['status'], 'unchanged')
            custom = knowledge_nebula.build(self.workspace, 'vault/outcome-pages/other.html')
            self.assertEqual(custom['home']['status'], 'skipped')
            before = (self.workspace / 'index.html').read_bytes()
            with patch.object(home, 'render_result', side_effect=ValueError('無法更新')):
                failed = knowledge_nebula.build(self.workspace)
            self.assertEqual(failed['home'], {'status': 'kept', 'reason': '無法更新'})
            self.assertEqual((self.workspace / 'index.html').read_bytes(), before)
            config.pop('entry_contract')
            (self.workspace / 'brain.json').write_text(json.dumps(config, ensure_ascii=False), encoding='utf-8')
            self.assertEqual(knowledge_nebula.build(self.workspace)['home']['status'], 'skipped')

    def test_date_dependent_direction_does_not_change_other_data(self):
        registry = self.workspace / 'vault' / '_registry' / 'sources.jsonl'
        registry.parent.mkdir(parents=True)
        registry.write_text('', encoding='utf-8')
        graph = {'nodes': [dict(id='a', kind='source', group='unlinked', title='麵包', p=[0, 0, 0])], 'edges': []}
        signals = {'evidence_building': [], 'tension_hotspot': [], 'recent_growth': [], 'isolated_new': []}
        direction = {'cross_source_relation_count': 1, 'signals': signals}
        with patch.object(home, 'compute_direction', return_value=direction):
            first = home.document(**self.args, graph=graph)
        changed = dict(direction, signals=dict(signals, recent_growth=[{'concept_name': '麵粉', 'concept_path': 'concepts/麵粉.md', 'text': '近期增長'}]))
        with patch.object(home, 'compute_direction', return_value=changed):
            second = home.document(**self.args, graph=graph)
        strip_direction = lambda page: re.sub(r'<section id="direction".*?</section>', '', page, flags=re.S)
        self.assertNotEqual(first, second)
        self.assertEqual(strip_direction(first), strip_direction(second))


if __name__ == '__main__':
    unittest.main()

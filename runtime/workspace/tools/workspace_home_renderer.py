"""The one portable renderer for a configured workspace's daily home."""
from __future__ import annotations

import html
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

try:
    from .knowledge_direction import compute_direction
except ImportError:
    from knowledge_direction import compute_direction  # type: ignore


def _daily_home(runtime: Path):
    source = runtime / "tools" / "daily_home.py"
    source_parent = str(source.parent)
    if source_parent not in sys.path:
        sys.path.insert(0, source_parent)
    spec = importlib.util.spec_from_file_location("creative_second_brain_daily_home", source)
    if not spec or not spec.loader:
        raise ValueError("daily home renderer is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_entries(value: object) -> list[dict[str, str]]:
    if not isinstance(value, list) or len(value) != 15:
        raise ValueError("workspace entry contract is invalid")
    required = {"key", "skill", "home_title", "purpose", "host_prompt"}
    entries: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in value:
        if not isinstance(row, dict) or set(row) != required:
            raise ValueError("workspace entry contract is invalid")
        entry = {key: str(row[key]) for key in required}
        if not entry["key"] or entry["key"] in seen or not entry["skill"].startswith("brain-"):
            raise ValueError("workspace entry contract is invalid")
        seen.add(entry["key"])
        entries.append(entry)
    if seen != {"think", "url", "text", "image", "infographic", "grow", "create", "research", "tidy", "guide", "nebula", "check", "resume", "fix", "update"}:
        raise ValueError("workspace entry contract is invalid")
    return entries


def home_data(graph: dict, direction: dict) -> dict:
    """Project the nebula and the registry's ranked signals onto the home."""
    original = graph.get('nodes', [])
    by_id = {node['id']: node for node in original}
    members: dict[str, list[dict]] = {}
    for node in original:
        group = node.get('group', 'unlinked')
        if group != 'unlinked':
            members.setdefault(group, []).append(node)
    group_ids = sorted(members, key=lambda key: (
        by_id[key].get('kind') != 'idea',
        -len(members[key]), key))
    indexes = {key: i for i, key in enumerate(group_ids)}
    groups = [[key, by_id[key]['title'], by_id[key].get('kind') == 'idea'] for key in group_ids]
    paths = {node.get('sourcePath'): node['id'] for node in original if node.get('kind') == 'idea'}
    split, firm = {}, {}
    signals = direction.get('signals', {})
    for rank, row in enumerate(signals.get('tension_hotspot', [])):
        ident = paths.get(row['concept_path'])
        if ident:
            relations = row['relations']
            split[ident] = [rank, relations.get('supports', 0) + relations.get('extends', 0),
                            relations.get('contradicts', 0) + relations.get('limits', 0), row['text']]
    for rank, row in enumerate(signals.get('evidence_building', [])):
        ident = paths.get(row['concept_path'])
        if ident and ident not in split:
            firm[ident] = [rank, row['text']]
    order = {node['id']: i for i, node in enumerate(original)}
    relations = {}
    for edge in graph.get('edges', []):
        if edge['a'] not in order or edge['b'] not in order:
            continue
        a, b = sorted((order[edge['a']], order[edge['b']]))
        if a == b:
            continue
        family = edge.get('family', 'structural')
        key = (a, b, family)
        row = [a, b, family, edge.get('type', ''), edge.get('tier', 4)]
        if key not in relations or (row[4], row[3]) < (relations[key][4], relations[key][3]):
            relations[key] = row
    def edge_order(row):
        a, b = (original[i] for i in row[:2])
        same_group = a.get('group') == b.get('group') != 'unlinked'
        same_sub = same_group and a.get('subgroup') and a.get('subgroup') == b.get('subgroup')
        return (row[4], 0 if same_sub else 1 if same_group else 2,
                math.dist(a['p'], b['p']), row[0], row[1], row[2])
    rel = sorted(relations.values(), key=edge_order)
    used = {node['id'] for node in original if node.get('kind') == 'thought'}
    for a, b, *_ in rel:
        if original[a].get('kind') == 'thought': used.add(original[b]['id'])
        if original[b].get('kind') == 'thought': used.add(original[a]['id'])
    kinds = {'source': 's', 'thought': 't', 'idea': 'c'}
    nodes = []
    for node in original:
        ident = node['id']
        row = {'i': ident, 'k': kinds[node['kind']], 't': node['title'],
               'c': str(node.get('copy') or '')[:150], 'd': str(node.get('date') or '')[:10],
               'h': node.get('href') or '', 'p': [round(x, 2) for x in node['p']],
               'g': indexes.get(node.get('group'), -1), 'w': node.get('priorityDegree', 0),
               'deg': node.get('semanticDegree', 0), 'col': node.get('color', [1, 1, 1]),
               'q': node.get('question') or ''}
        if ident in used: row['used'] = 1
        if node['kind'] == 'source' and node.get('group') == 'unlinked': row['lone'] = 1
        if ident in split: row['split'] = split[ident]
        if ident in firm: row['firm'] = firm[ident]
        nodes.append(row)
    return {'nodes': nodes, 'groups': groups, 'rel': rel}


DIRECTION_EMPTY_LINE = "累積更多入庫後，這裏會顯示知識方向"
DIRECTION_BLOCKS = (
    ("evidence_building", "證據累積", "多個來源談到、而且互相支持的概念"),
    ("tension_hotspot", "分歧值得研究", "同時有支持與反例或限制的概念"),
    ("recent_growth", "近期增長", "最近有新跨來源連結的概念"),
    ("isolated_new", "剛入庫的概念", "目前只有一個來源、還沒有連結的新概念"),
)
DIRECTION_STYLE = (
    "<style>#direction .direction-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}"
    "#direction .direction-grid article{padding:14px;border:1px solid var(--line);border-radius:14px;background:rgba(255,255,255,.04)}"
    "#direction h3{margin:0 0 4px;font-size:1rem}#direction .direction-grid p,#direction li{color:var(--muted);font-size:.86rem;line-height:1.6}"
    "#direction ul{margin:8px 0 0;padding-left:1.2em}#direction li a{color:var(--gold)}"
    "@media (max-width:760px){#direction .direction-grid{grid-template-columns:1fr}}</style>"
)


def direction_section(direction: dict | None, graph: dict, vault_rel: str) -> str:
    head = '<section id="direction" class="help-panel" aria-labelledby="direction-heading"><h2 id="direction-heading">知識方向</h2>'
    if not direction['cross_source_relation_count']:
        return head + '<p>' + html.escape(DIRECTION_EMPTY_LINE) + '</p></section>'
    ids = {n.get('sourcePath'): n['id'] for n in graph.get('nodes', []) if n.get('kind') == 'idea'}
    base = quote(vault_rel.strip('/'), safe='/') + '/outcome-pages/nebula.html?star='
    blocks = []
    for key, title, note in DIRECTION_BLOCKS:
        items = direction['signals'][key][:5]
        if not items: continue
        rows = []
        for item in items:
            name = html.escape(item['concept_name'])
            if item['concept_path'] in ids:
                name = '<a href="' + html.escape(base + quote(ids[item['concept_path']], safe=''), quote=True) + '">' + name + '</a>'
            rows.append('<li>' + name + '：' + html.escape(item['text']) + '</li>')
        blocks.append('<article><h3>' + html.escape(title) + '</h3><p>' + html.escape(note) + '</p><ul>' + ''.join(rows) + '</ul></article>')
    body = '<div class="direction-grid">' + ''.join(blocks) + '</div>' if blocks else '<p>' + html.escape(DIRECTION_EMPTY_LINE) + '</p>'
    return DIRECTION_STYLE + head + '<p>由已核對的跨來源關係推算，不是 AI 臨時判斷。</p>' + body + '</section>'


class LibraryUnavailable(ValueError):
    """The saved library could not be projected."""


def reader_notice(home: dict | None) -> str:
    if not isinstance(home, dict):
        return ''
    reason = str(home.get('reason') or '')
    notice = ''
    if home.get('status') == 'kept':
        if reason == '檔案正被其他程式使用或不可寫入':
            notice = '工作首頁未能更新：檔案正被其他程式使用或不可寫入。關閉使用它的程式後，下次入庫或按同步便會補上；仍未更新請讓 AI 檢查。'
        else:
            notice = '工作首頁未能更新，暫時保留上一版。原因：' + reason
    failures = home.get('shell_failures') or []
    if failures:
        notice += (' ' if notice else '') + '閱讀頁共用外殼未能更新：' + '；'.join(str(row.get('reason') or '') for row in failures)
    return notice


def shared_version_note(workspace: Path, package_version: str) -> str:
    """The version of the synchronized common surface, when it is not the installed package's own version."""
    try:
        config = json.loads((workspace / "brain.json").read_text(encoding="utf-8-sig"))
        version = str(config["shared_surface"]["package_binding"]["package_version"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    return f"（共用功能已更新至 v{version}）" if re.fullmatch(r"[0-9]+(\.[0-9]+)+", version) and version != package_version.strip() else ""


def document(*, runtime: Path, workspace: Path, vault_rel: str, display_name: str,
             package_version: str, entries: object, graph: dict | None = None) -> str:
    daily_home = _daily_home(runtime)
    entry_rows = validate_entries(entries)
    vault_rel = daily_home.safe_relative(vault_rel)
    if not display_name.strip() or not package_version.strip(): raise ValueError('home identity is required')
    try:
        import knowledge_nebula
        core = knowledge_nebula.sky_core()
        shaders = (runtime / 'assets' / 'knowledge-nebula' / 'shaders.js').read_text(encoding='utf-8')
        if not shaders.strip(): raise ValueError('home shaders are empty')
    except (OSError, UnicodeError) as error:
        raise ValueError('home shaders are unavailable') from error
    vault = workspace / vault_rel
    direction = None
    if not (vault / '_registry' / 'sources.jsonl').is_file():
        graph = {'nodes': [], 'edges': []}
        data = {'nodes': [], 'groups': [], 'rel': []}
    else:
        try:
            if graph is None:
                graph = knowledge_nebula.collect(workspace, vault / 'outcome-pages')
            if any(n.get('kind') in ('source', 'thought') for n in graph['nodes']):
                direction = compute_direction(vault, top_n=100000)
                data = home_data(graph, direction)
            else:
                data = {'nodes': [], 'groups': [], 'rel': []}
        except (ValueError, OSError, KeyError, TypeError) as error:
            raise LibraryUnavailable(str(error)) from error
    base = quote(vault_rel, safe='/') + '/outcome-pages/'
    dirs = direction_section(direction, graph, vault_rel) if direction is not None else '<p>' + html.escape(DIRECTION_EMPTY_LINE) + '</p>'
    return daily_home.render(assets=runtime / 'assets' / 'guide', entries=entry_rows,
                             title=display_name.strip() + ' 的第二大腦', version=package_version.strip(),
                             note=shared_version_note(workspace, package_version), base=base, data=data,
                             direction=dirs, ai_setup=(runtime / 'tools' / 'knowledge_cradle.py').is_file(),
                             core=core, shaders=shaders)


def atomic_text(target, text: str) -> None:
    """Looked up when it is used, not when this file is loaded: the updater of an installed 1.9.30 or 1.9.31 loads this
    file while its own older ``atomic_replace``, which has no ``atomic_text``, is still in memory."""
    try:
        from .atomic_replace import atomic_text as write
    except ImportError:
        from atomic_replace import atomic_text as write  # type: ignore
    write(target, text)


def render_result(*, runtime: Path, workspace: Path, vault_rel: str, display_name: str,
                  package_version: str, entries: object, graph: dict | None = None) -> dict:
    destination = workspace / 'index.html'
    args = dict(runtime=runtime, workspace=workspace, vault_rel=vault_rel, display_name=display_name,
                package_version=package_version, entries=entries)
    reason = ''
    try:
        page = document(**args, graph=graph)
        if not (workspace / vault_rel / '_registry' / 'sources.jsonl').is_file():
            reason = '來源登記資料不存在'
    except LibraryUnavailable as error:
        reason = str(error)
        page = document(**args, graph={'nodes': [], 'edges': []})
    if reason and destination.exists():
        return {'status': 'kept', 'reason': reason}
    try:
        if destination.read_bytes() == page.encode('utf-8'):
            return {'status': 'unchanged', 'reason': ''}
    except OSError:
        pass
    try:
        atomic_text(destination, page)
    except OSError as error:
        return {'status': 'kept', 'reason': '檔案正被其他程式使用或不可寫入' if isinstance(error, PermissionError) else (error.strerror or '')}
    return {'status': 'updated', 'reason': ''}

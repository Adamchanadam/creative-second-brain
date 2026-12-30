"""Render the portable workspace desk from its template and entry contract."""
from pathlib import Path, PureWindowsPath
import html
import json
import re


def safe_relative(value: str) -> str:
    value = value.replace('\\', '/')
    if not value or value.startswith('/') or PureWindowsPath(value).drive or '..' in value.split('/') or value == '.':
        raise ValueError('expected a workspace-relative path')
    return value


def alias_data(assets: Path) -> dict:
    try:
        data = json.loads((assets / 'command-aliases.json').read_text(encoding='utf-8'))
        row = data['aliases']['think']
        if data['schema'] != 'creative_second_brain_home_aliases_v1' or any(
                not isinstance(row[key], str) or not row[key].strip() for key in ('home_title', 'host_prompt', 'purpose')):
            raise ValueError('invalid alias')
        return row
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as error:
        raise ValueError('compiled think alias metadata is invalid') from error


def think_alias_markup(assets: Path) -> str:
    row = alias_data(assets)
    return '<p class="command-alias"><strong>' + html.escape(row['home_title']) + '</strong> <code>' + html.escape(row['host_prompt']) + '</code><br><span>' + html.escape(row['purpose']) + '</span></p>'


def load_scenes(assets: Path, entries: list[dict]) -> dict:
    try:
        data = json.loads((assets / 'home-scenes.json').read_text(encoding='utf-8'))
        scenes, operations = data['scenes'], data['operations']
        if data['schema'] != 'creative_second_brain_home_scenes_v1' or [s['key'] for s in scenes] != ['save', 'find', 'think', 'make', 'care']:
            raise ValueError('invalid scene keys')
        expected = {e['skill'] for e in entries} - {'brain-guide', 'brain-nebula'} | {'brain-ask'}
        found = {skill for scene in scenes for skill in scene['skills']}
        if found != expected or set(operations) != expected:
            raise ValueError('invalid scene skills')
        for scene in scenes:
            if any(not isinstance(scene[k], str) or not scene[k].strip() for k in ('label', 'icon', 'situation', 'goal')) or not isinstance(scene['skills'], list):
                raise ValueError('invalid scene')
        for row in operations.values():
            if set(row) - {'icon', 'short', 'label', 'placeholder', 'after', 'home'} or not {'icon', 'short', 'label', 'placeholder', 'after'} <= set(row) or any(not isinstance(row[k], str) for k in ('icon', 'short', 'label', 'placeholder', 'after')) or not row['icon'] or not row['short'] or ('home' in row and (not isinstance(row['home'], dict) or set(row['home']) != {'button'} or not isinstance(row['home']['button'], str) or not row['home']['button'])):
                raise ValueError('invalid operation')
        return data
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as error:
        raise ValueError('home scenes are invalid: ' + str(error)) from error


def render(*, assets: Path, entries: list[dict], title: str, version: str, note: str,
           base: str, data: dict, direction: str, ai_setup: bool, core: str, shaders: str) -> str:
    scenes = load_scenes(assets, entries)
    alias = alias_data(assets)
    contract = {row['skill']: row for row in entries}
    contract['brain-ask'] = {'home_title': alias['home_title'], 'purpose': alias['purpose'], 'host_prompt': alias['host_prompt']}
    ops = {}
    for skill, op in scenes['operations'].items():
        row = contract[skill]
        ops[skill] = dict(icon=op['icon'], short=op['short'], label=op['label'], ph=op['placeholder'], after=op['after'],
                          title=row['home_title'], purpose=row['purpose'], prompt=row['host_prompt'])
        if 'home' in op:
            ops[skill]['home'] = op['home']
    data = dict(data, base=base, scenes=[[s['key'], s['situation'], s['goal'], s['skills'], s['icon'], s['label']] for s in scenes['scenes']], ops=ops)
    positions, rows = {}, []   # an operation stands under the first situation that has it
    number = 0
    for scene in scenes['scenes']:
        if scene['key'] == 'find': continue
        skills = sorted((s for s in scene['skills'] if s not in positions), key=lambda s: 'home' not in scenes['operations'][s])
        if not skills: continue
        rows.append((number, '<h3 data-tone="' + scene['key'] + '">' + html.escape(scene['situation']) + '</h3>'))
        for skill in skills:
            number += 1
            positions[skill] = (scene['key'], number)
        number += 1
    rows.append((number, '<h3>由 AI 對話打開頁面</h3>'))
    positions.update({'brain-guide': ('', number + 1), 'brain-nebula': ('', number + 2)})
    for row in entries + [dict(key='ask', skill='brain-ask', **contract['brain-ask'])]:
        key, skill = row['key'], row['skill']
        scene, position = positions[skill]
        heading, purpose, prompt = (html.escape(row[k]) for k in ('home_title', 'purpose', 'host_prompt'))
        icon = scenes['operations'][skill]['icon'] if scene else ('home' if skill == 'brain-guide' else 'star')
        marker = 'data-quick="brain-ask"' if skill == 'brain-ask' else 'data-skill="' + html.escape(skill, quote=True) + '"'
        field_id = '' if skill == 'brain-ask' else ' id="public-command-' + html.escape(key, quote=True) + '"'
        rows.append((position, '<div class="op" id="p-' + html.escape(key, quote=True) + '" ' + marker + ' data-scene="' + scene + '" data-icon="' + html.escape(icon, quote=True) + '" data-tone="' + (scene or 'top') + '"><span class="app"></span><div><b>' + heading + '</b><code>' + html.escape(row['host_prompt'].split()[0]) + '</code></div><p>' + purpose + '</p><button class="gb op-action" type="button">' + ('使用' if scene else '複製') + '</button><textarea class="vh"' + field_id + ' readonly tabindex="-1" aria-hidden="true">' + prompt + '</textarea></div>'))
    commands = [row for _, row in sorted(rows)]
    try:
        template = (assets / 'daily-home.html').read_text(encoding='utf-8')
        css = (assets / 'home.css').read_text(encoding='utf-8')
        js = (assets / 'home.js').read_text(encoding='utf-8')
        sky = (assets / 'home-sky.js').read_text(encoding='utf-8')
    except (OSError, UnicodeError) as error:
        raise ValueError('home template or asset unavailable') from error
    if not all((template.strip(), css.strip(), js.strip(), sky.strip(), shaders.strip(), core.strip())):
        raise ValueError('home template or asset is empty')
    if js.count('/*SKY*/') != 1 or sky.count('/*NEBULA-CORE*/') != 1:
        raise ValueError('home drawing slots invalid')
    js = js.replace('/*SKY*/', sky.replace('/*NEBULA-CORE*/', shaders + '\n' + core))
    encoded = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    from reader_shell import site_header, site_header_css
    css = site_header_css() + css
    nav = site_header({'guide': 'index.html', 'knowledge': base + 'knowledge.html',
                       'thinking': base + 'thinking.html', 'nebula': base + 'nebula.html'}, 'guide')
    values = {'TITLE': html.escape(title), 'VERSION': html.escape(version), 'VERSION_NOTE': html.escape(note),
              'BASE': html.escape(base, quote=True), 'COMMANDS': ''.join(commands), 'NAV': nav, 'COUNT': str(len(entries) + 1),
              'DIRECTION': direction, 'AI_SETUP': '<a class="nebula-ai" href="' + html.escape(base, quote=True) + 'nebula.html#ai-setup">AI 設置</a>' if ai_setup else '',
              'CSS': css, 'JS': js, 'DATA': encoded}
    parts = re.split(r'(@@[A-Z_]+@@)', template)
    slots = set(parts[1::2])
    for key in values:
        if '@@' + key + '@@' not in slots: raise ValueError('missing home template slot: ' + key)
    if any(slot[2:-2] not in values for slot in slots) or any('@@' in part for part in parts[::2]):
        raise ValueError('unresolved home template')
    template = ''.join(values[part[2:-2]] if i % 2 else part for i, part in enumerate(parts))
    try:
        from reader_shell import apply_visual
        return apply_visual(template, 'desk')
    except (OSError, UnicodeError) as error:
        raise ValueError('home passage unavailable') from error


def compatibility_redirect() -> str:
    mapping = {'purpose':'help','loop':'help','features':'prompts','studio':'prompts','reading':'main','maintenance':'help','limits':'help','sources':'help'}
    return '<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>工作首頁已移至 index.html</title><p><a href="index.html">開啟我的第二大腦</a></p><script>const map='+json.dumps(mapping)+';const key=location.hash.slice(1);location.replace("index.html"+location.search+(key?"#"+(map[key]||key):""));</script></html>'

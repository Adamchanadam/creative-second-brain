addEventListener('DOMContentLoaded', () => {
  const D = JSON.parse(document.getElementById('wd-data').textContent), OP = D.base;
  const root = document.getElementById('wd'), $ = q => root.querySelector(q), $$ = q => [...root.querySelectorAll(q)];
  const el = (tag, props = {}, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(props)) if (k === 'title') n.dataset.tip = v; else if (k.startsWith('aria') || k.startsWith('data-') || k === 'style') { if (v != null) n.setAttribute(k, v); } else n[k] = v; n.append(...kids.filter(k => k != null)); return n; };
  const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, phone = () => innerWidth <= 860, short = (t, n) => t.length > n ? t.slice(0, n - 1) + '…' : t;
  for (const [q, k] of [['.fs-nav', 'bar'], ['.fs-nav a[aria-current]', 'lens'], ['.fs-ib--search', 'bar']]) { const e = document.querySelector(q); if (e) e.dataset.glass = k; }
  { const img = document.querySelector('.fs-brand img'); if (img) { const a = document.createElement('span'); a.className = 'app brand7'; img.replaceWith(a); a.append(img); } }

  /* ── 控制件：圖示取自知識星雲同一組，另加四個首頁才有的 ── */
  const ICONS = {star:'<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',list:'<path d="M5 7h14M5 12h14M5 17h14"/>',pause:'<path d="M9 6v12M15 6v12"/>',play:'<path d="M8 5l11 7-11 7z"/>',
moon:'<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',ext:'<path d="M14 4h6v6M20 4l-8 8M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
sync:'<path d="M20 11a8 8 0 0 0-14.3-4.9L4 8M4 4v4h4M4 13a8 8 0 0 0 14.3 4.9L20 16M20 20v-4h-4"/>',search:'<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.2-4.2"/>',
filter:'<path d="M4 5h16l-6 7v6l-4 2v-8z"/>',basket:'<path d="M4 10h16l-1.5 9a1 1 0 0 1-1 .9h-11a1 1 0 0 1-1-.9zM8 10l3-6M16 10l-3-6"/>',
basketplus:'<path d="M3 10h14l-1.3 8a1 1 0 0 1-1 .9H5.3a1 1 0 0 1-1-.9zM7 10l2.5-5M13 10l-2.5-5M19 3v6M16 6h6"/>',basketcheck:'<path d="M3 10h14l-1.3 8a1 1 0 0 1-1 .9H5.3a1 1 0 0 1-1-.9zM7 10l2.5-5M13 10l-2.5-5M16.5 5.5l2 2 3.5-4"/>',
back:'<path d="M15 5l-7 7 7 7"/>',right:'<path d="M9 5l7 7-7 7"/>',x:'<path d="M6 6l12 12M18 6L6 18"/>',plus:'<path d="M12 5v14M5 12h14"/>',minus:'<path d="M5 12h14"/>',
target:'<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="1.5"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',eye:'<path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
trash:'<path d="M5 7h14M9 7V5h6v2M7 7l1 12h8l1-12"/>',link:'<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
pen:'<path d="M4 20l4-1 11-11-3-3L5 16z"/>',copy:'<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V5a1 1 0 0 1 1-1h11"/>',info:'<circle cx="12" cy="12" r="8"/><path d="M12 11v5M12 8h.01"/>',
bulb:'<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',help:'<circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.6 2.2c-.8.5-1.2 1-1.2 1.9M12 16.6h.01"/>',
check:'<path d="M5 12.5l4.5 4.5L19 7"/>',bolt:'<path d="M13 3L5 14h6l-1 7 8-11h-6z"/>',dots:'<circle cx="5.5" cy="12" r="2"/><circle cx="18.5" cy="12" r="2"/><path d="M10 12h.01M12 12h.01M14 12h.01"/>',
orbit:'<circle cx="12" cy="12" r="2"/><circle cx="12" cy="12" r="8.5" stroke-dasharray="2.2 3"/>',span:'<path d="M3 18c3-8 15-8 18 0M3 18v3M21 18v3M12 11v10"/>',
cradle:'<path d="M3.5 12.5h17c0 4.6-3.8 7.7-8.5 7.7s-8.5-3.1-8.5-7.7z"/><path d="M12 3.6l1.1 2.8 2.8 1.1-2.8 1.1L12 11.4l-1.1-2.8-2.8-1.1 2.8-1.1z"/><path d="M8 22.2h8"/>',
    save: '<path d="M12 4v10M8 10.5l4 4 4-4M5 16v3a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3"/>', image: '<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M5 17l5-4.5 3.5 3 2.5-2 3.5 3"/>',
    fix: '<path d="M14.6 5.2a4.2 4.2 0 0 0-5 5.6L4 16.4 7.6 20l5.6-5.6a4.2 4.2 0 0 0 5.6-5L16 12l-4-4z"/>', home: '<path d="M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z"/>' };
  const ic = n => { const s = document.createElement('span'); s.className = 'i'; s.innerHTML = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + ICONS[n] + '</svg>'; return s; };
  const face = (b, icon, label, tip) => { b.replaceChildren(ic(icon), ...(label ? [el('span', { className: 't', textContent: label })] : [])); if (tip) b.dataset.tip = tip; if (!label) b.setAttribute('aria-label', tip); return b; };
  const gb = (icon, label, tip, fn, link) => face(el(link ? 'a' : 'button', link ? { className: 'gb', href: link } : { className: 'gb', type: 'button', onclick: fn }), icon, label, tip);
  /* 複製成功：圖示變成剔號，字句同步改變，兩秒半後還原 */
  const flash = (b, ok, icon, label) => { clearTimeout(b.t0); b.classList.toggle('ok', ok); face(b, ok ? 'check' : 'info', label ? (ok ? '已複製，去 AI 對話貼上' : '未能複製') : '', b.dataset.tip); b.t0 = setTimeout(() => { b.classList.remove('ok'); face(b, icon, label, b.dataset.tip); }, 2500); };
  const toneOf = op => D.scenes.find(s => s[0] !== 'find' && s[3].includes(op))?.[0] || 'find';
  const MODE = Object.fromEntries(D.scenes.map(s => [s[0], [s[4], s[5]]]));
  const OPIC = Object.fromEntries(Object.entries(D.ops).map(([k, v]) => [k, v.icon]));

  /* ── 資料：全部由星雲資料推算，沒有寫死任何主題或文章 ── */
  const N = D.nodes.map((n, k) => ({ ...n, k0: k, yes: [], no: [], near: new Set() })), at = new Map(N.map(n => [n.i, n]));
  for (const [a, b, family] of D.rel) { const x = N[a], y = N[b]; x.near.add(y); y.near.add(x); const side = family === 'support' ? 'yes' : /^(limit|tension)$/.test(family) ? 'no' : ''; if (side && x.k === 'c' && y.k === 'c') { if (!x[side].includes(y)) x[side].push(y); if (!y[side].includes(x)) y[side].push(x); } }
  const G = D.groups.map(([id, title, hub], g) => { const all = N.filter(n => n.g === g), s = all.filter(n => n.k === 's'); return { g, id, title, hub, all, s, used: s.filter(n => n.used).length, c: all.filter(n => n.k === 'c').length, split: all.filter(n => n.split).length }; });
  const links = G.map(() => G.map(() => 0)); for (const [a, b] of D.rel) { const x = N[a].g, y = N[b].g; if (x >= 0 && y >= 0 && x !== y) { links[x][y]++; links[y][x]++; } }
  /* 同一句問題套在很多概念上，便不是真正的問題，不顯示 */
  const same = new Map(); for (const n of N) same.set(n.q, (same.get(n.q) || 0) + 1); for (const n of N) if (same.get(n.q) > 2) n.q = '';
  const day = d => { const m = /^(\d+)-(\d+)-(\d+)/.exec(d || ''); return m ? +m[2] + ' 月 ' + +m[3] + ' 日' : ''; };
  const href = n => n.k === 'c' || !n.h ? star(n) : OP + n.h;
  const star = n => OP + 'nebula.html?star=' + encodeURIComponent(n.i);
  const recent = (a, b) => (b.d || '').localeCompare(a.d || ''), KIND = { s: '文章', t: '思考', c: '概念' };

  /* ── 缺口：每種缺口有固定條件、原因及下一步 ── */
  const GAPS = {
    split: { label: '有分歧', tip: '登記資料同時有支持或延伸及反例或限制，且未思考', test: n => n.split && !n.used, sort: (a, b) => a.split[0] - b.split[0], why: n => '有分歧：支持 ' + n.split[1] + ' 條關係，限制 ' + n.split[2] + ' 條關係' },
    lone: { label: '未連上', tip: '沒有概念連到其他文章', test: n => n.lone, sort: recent, why: () => '未連上：沒有概念連到其他文章，日後很難找回' },
    idle: { label: '未思考', tip: '沒有任何思考紀錄用過', test: n => n.k === 's' && !n.used, sort: recent, why: n => '未思考：' + day(n.d) + (n.lone ? '存入，亦未連上' : '存入，帶來 ' + [...n.near].filter(m => m.k === 'c').length + ' 個概念') },
    firm: { label: '可下結論', tip: '登記資料顯示證據累積、沒有分歧，且未思考', test: n => n.firm && !n.used, sort: (a, b) => a.firm[0] - b.firm[0], why: n => n.firm[1] }
  };
  const gapOf = n => Object.keys(GAPS).find(k => GAPS[k].test(n));
  let focus = -1, gap = 'top', sel = null, aim = () => {}, readerNotice = '';
  const inScope = n => focus < 0 || n.g === focus;
  const list = k => N.filter(n => inScope(n) && GAPS[k].test(n)).sort(GAPS[k].sort);
  const top = () => { const L = Object.fromEntries(Object.keys(GAPS).map(k => [k, list(k)])); L.idle = L.idle.filter(n => !n.lone); return [L.split[0], L.idle[0], L.split[1], L.lone[0], L.firm[0], L.idle[1], L.split[2]].filter(Boolean); };

  /* 每一項的下一步：直接是一句完整、可以交給 AI 的指令 */
  const next = n => {
    const t = '「' + n.t + '」';
    if (n.k === 't') return ['brain-create', '根據思考紀錄' + t + '，寫一份一頁重點', '做成一頁重點', '成品在 AI 對話交給你，不會自動存入知識庫。'];
    if (n.lone) return ['brain-tidy', '替 ' + n.i + t + '找出可以連結的概念', '找出連結', 'AI 先提出建議，由你決定。'];
    if (n.k === 's') return ['brain-think', n.i + t + '最值得採用的是哪一點？和知識庫其他文章有沒有衝突？', '用它想清楚', '完成後會出現在「思考紀錄」。'];
    if (n.split) return ['brain-think', t + '在甚麼條件下成立，甚麼條件下不成立？', '想清楚分歧', '完成後會出現在「思考紀錄」。'];
    return ['brain-think', t + '目前可以下甚麼結論？還欠甚麼證據？', '想清楚', '完成後會出現在「思考紀錄」。'];
  };
  const fill = (op, v) => { const p = D.ops[op].prompt, hole = /\[[^\]]*\]|<[^>]*>/; return !v ? p : hole.test(p) ? p.replace(hole, () => v) : p.split(' ')[0] + ' ' + v; };
  const show = (box, full) => { const one = full.replace(/\s*\n\s*/g, ' ⏎ '), i = one.search(/\s/); box.replaceChildren(el('em', { textContent: i < 0 ? one : one.slice(0, i) }), i < 0 ? '' : one.slice(i)); box.title = full; };
  const copy = async (text, say) => { try { await navigator.clipboard.writeText(text); say(true); } catch { const t = el('textarea', { value: text }); t.style.cssText = 'position:fixed;opacity:0'; document.body.append(t); t.select(); const ok = document.execCommand('copy'); t.remove(); say(ok); } };
  const mk = n => el('i', { className: 'mk ' + (n.k === 't' ? 'thought' : n.split ? 'split' : n.lone ? 'lone' : n.k === 'c' ? 'idea' : n.used ? 'used' : '') });
  const bal = (n, relations = true) => { const b = el('div', { className: 'bal', 'aria-hidden': 'true' }), yes = relations && n.split ? n.split[1] : n.yes.length, no = relations && n.split ? n.split[2] : n.no.length, sum = yes + no || 1; b.append(el('i', { style: 'width:' + yes / sum * 100 + '%' })); if (no) b.append(el('i', { className: 'no', style: 'width:' + no / sum * 100 + '%' })); return b; };

  /* ── 左：先處理 ── */
  const drawQueue = () => {
    const sc = $('.scope'); sc.hidden = focus < 0; if (focus >= 0) { sc.replaceChildren(el('span', { className: 't', textContent: G[focus].title }), ic('x')); sc.dataset.tip = '取消，看回全部主題'; }
    const T = top(), tabs = [['top', '先看', T.length, '由四類缺口輪流選：分歧最多、最近存入而未思考、未連上、證據最多。'], ...Object.keys(GAPS).map(k => [k, GAPS[k].label, list(k).length, GAPS[k].tip])];
    $('.gaps').replaceChildren(...tabs.map(([k, label, c, tip]) => el('button', { type: 'button', title: tip, 'data-tone': k, 'aria-pressed': String(k === gap), onclick: () => { gap = k; drawQueue(); $('.rows').scrollTop = 0; } }, el('b', { textContent: c }), el('span', {}, k === 'top' ? ic('star') : el('i', { className: 'mk ' + ({ split: 'split', lone: 'lone', firm: 'firm' }[k] || '') }), label))));
    const items = gap === 'top' ? T : list(gap);
    $('.rows').replaceChildren(...items.slice(0, phone() ? 6 : 60).map(n => { const k = gap === 'top' ? gapOf(n) : gap, m = mk(n); if (k === 'firm') m.className = 'mk firm'; const s = next(n), q = face(el('button', { type: 'button', className: 'ib xs quick', onclick: () => copy(fill(s[0], s[1]), ok => flash(q, ok, 'copy', '')) }), 'copy', '', '直接複製給 AI：' + s[2]); return el('div', { className: 'row', 'data-tone': k, 'aria-current': String(n === sel) }, el('button', { type: 'button', className: 'main', onclick: () => pick(n) }, m, el('b', { textContent: n.t }), el('small', { textContent: GAPS[k].why(n) }), k === 'split' ? bal(n) : null), q); }));
    if (readerNotice) $('.rows').prepend(el('p', { className: 'none', textContent: readerNotice }));
    if (!items.length) $('.rows').append(el('p', { className: 'none', textContent: N.length ? '這個主題沒有這類缺口。' : '還沒有存入任何內容。' }));
  };
  $('.rows').addEventListener('keydown', e => { if (!/^Arrow(Up|Down)$/.test(e.key)) return; const r = $$('.row .main'), i = r.indexOf(document.activeElement), t = r[i + (e.key === 'ArrowDown' ? 1 : -1)]; if (t) { e.preventDefault(); const k = r.indexOf(t); t.click(); $$('.row .main')[k]?.focus(); } });
  $('.scope').onclick = () => setFocus(-1);

  /* ── 右：為甚麼、怎樣做 ── */
  const row = (n, note) => el('button', { type: 'button', className: 'lk', onclick: () => pick(n) }, mk(n), el('span', { textContent: n.t }), note ? el('small', { textContent: note }) : null, ic('right'));
  const side = (title, count, rows, tone) => rows.length ? el('div', { className: 'side ' + (tone || '') }, el('h3', {}, el('i'), title, el('b', { textContent: count })), ...rows) : null;
  const drawIns = () => {
    const body = $('.ins .body'), act = $('.ins .act'), B = []; let step, more = [];
    if (!sel && focus < 0) { $('.ins .kind').textContent = '詳情'; body.replaceChildren(el('p', { className: 'none', textContent: '還沒有存入任何內容。' })); act.replaceChildren(); return; }
    if (sel) {
      const n = sel, ideas = [...n.near].filter(m => m.k === 'c').sort((a, b) => b.split - a.split || b.w - a.w), k = gapOf(n);
      $('.ins .kind').replaceChildren(mk(n), el('span', { textContent: (k ? GAPS[k].label + '的' : '') + KIND[n.k] + (n.g >= 0 ? '，屬「' + short(G[n.g].title, n.k === 's' ? 9 : 14) + '」' : '') + (n.k === 's' && n.d ? '，' + n.d + ' 存入' : '') })); B.push(el('h2', { textContent: n.t }), el('p', { className: 'sum', textContent: n.c || '' }));
      if (n.k === 'c') { if (n.yes.length || n.no.length) { const b = bal(n, false); b.style.marginTop = '14px'; B.push(b); } B.push(side('支持或延伸它', n.yes.length + ' 個概念', n.yes.map(m => row(m)).concat(!n.yes.length && n.split ? [el('p', { textContent: '這些關係沒有連到另一個概念。' })] : []), 'yes'), side('限制它', n.no.length + ' 個概念', n.no.map(m => row(m)).concat(!n.no.length && n.split ? [el('p', { textContent: '這些關係沒有連到另一個概念。' })] : []), 'no'), side('出自', [...n.near].filter(m => m.k === 's').length + ' 篇文章', [...n.near].filter(m => m.k === 's').slice(0, 3).map(m => row(m, day(m.d))))); if (n.q) B.splice(2, 0, el('p', { className: 'ask' }, el('b', { textContent: '要弄清楚的問題' }), n.q)); }
      else { const other = new Map(); for (const c of ideas) for (const m of c.near) if (m.k === 's' && m !== n) other.set(m, (other.get(m) || 0) + 1); B.push(side('帶來的概念', ideas.length + ' 個概念', ideas.slice(0, 5).map(m => row(m, m.split ? '有分歧' : ''))), side('談到相同概念的文章', other.size + ' 篇文章', [...other].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([m, c]) => row(m, c + ' 個概念')))); }
      B.push(side('用過它的思考紀錄', [...n.near].filter(m => m.k === 't').length + ' 則紀錄', [...n.near].filter(m => m.k === 't').map(m => row(m, day(m.d))), 'used'));
      step = next(n); more = [n.k !== 'c' && gb('ext', n.k === 's' ? '閱讀全文' : '閱讀紀錄', '', null, href(n)), gb('star', '在知識星雲打開', '在知識星雲打開這一顆星', null, star(n)), gb('pen', '改寫', '先改寫指令，再交給 AI', () => { const [op, v] = next(n); openBar(D.scenes.find(s => s[3].includes(op))[0], op, v); })].filter(Boolean);
    } else {
      const g = G[focus], hub = at.get(g.id), main = g.all.filter(n => n.k === 'c' && n.i !== g.id).sort((a, b) => b.w - a.w).slice(0, 5), near = G.map(o => [o, links[g.g][o.g]]).filter(x => x[1]).sort((a, b) => b[1] - a[1]).slice(0, 4);
      $('.ins .kind').replaceChildren(ic('orbit'), el('span', { textContent: '主題' })); B.push(el('h2', { textContent: g.title }), g.hub && hub.q ? el('p', { className: 'ask' }, el('b', { textContent: '這個主題要回答的問題' }), hub.q) : el('p', { className: 'sum', textContent: hub.c || '' }),
        el('div', { className: 'figs' }, ...[[g.s.length, '文章'], [g.used, '已思考'], [g.c, '概念'], [g.split, '分歧']].map(([v, t]) => el('div', {}, el('b', { textContent: v }), el('span', { textContent: t })))),
        side('主要概念', '連結數', main.map(n => row(n, n.near.size + ' 條關係'))), side('和其他主題的關係', '條關係', near.map(([o, c]) => el('button', { type: 'button', className: 'lk', onclick: () => setFocus(o.g) }, el('i', { className: 'mk idea' }), el('span', { textContent: o.title }), el('small', { textContent: c + ' 條關係' }), ic('right')))));
      step = g.hub && hub.q ? ['brain-think', hub.q + '（按知識庫「' + g.title + '」主題的 ' + g.s.length + ' 篇文章回答）', '回答這個問題', '完成後會出現在「思考紀錄」。'] : next(hub);
      more = [gb('star', '在知識星雲打開', '在知識星雲打開這個主題', null, star(hub)), gb('pen', '做成報告', '綜合這個主題的文章', () => openBar('make', 'brain-create', '綜合「' + g.title + '」主題的文章，寫一份一頁報告'))];
    }
    body.replaceChildren(...B.filter(Boolean)); body.scrollTop = 0;
    const cmd = el('p', { className: 'cmd' }), full = fill(step[0], step[1]), after = el('p', { className: 'after', role: 'status', textContent: step[3] }); show(cmd, full);
    $('.ins').dataset.tone = toneOf(step[0]); $('.ins .kind').dataset.tone = sel ? gapOf(sel) || (sel.k === 't' || sel.used ? 'think' : sel.k === 's' ? 'idle' : 'top') : 'top'; const say = '複製給 AI：' + step[2], go = face(el('button', { type: 'button', className: 'go', onclick: () => copy(full, ok => { flash(go, ok, 'copy', say); if (!ok) after.textContent = '請自行選取上面的指令。'; }) }), 'copy', say); act.replaceChildren(cmd, go, el('div', { className: 'more' }, ...more), after); $('.ins .prev').disabled = !trail.length;
  };
  const trail = [];
  const pick = (n, quiet, back) => { if (sel && n !== sel && !back) { trail.push(sel); if (trail.length > 30) trail.shift(); } sel = n; if (n && focus >= 0 && n.g !== focus) focus = n.g; drawQueue(); drawIns(); drawData(); aim(); if (!quiet) $('.ins').classList.add('open'); };
  const setFocus = g => { focus = g; sky.reset?.(); trail.length = 0; gap = 'top'; sel = g < 0 ? top()[0] || N[0] : null; drawQueue(); drawIns(); drawData(); aim(); if (g >= 0) $('.ins').classList.add('open'); else $('.ins').classList.remove('open'); };
  face($('.ins .close'), 'x', '', '關閉').onclick = () => $('.ins').classList.remove('open'); face($('.ins .prev'), 'back', '', '返回上一項').onclick = () => { const n = trail.pop(); if (n) { if (focus >= 0 && n.g !== focus) focus = -1; pick(n, true, true); } };

  /* ── 下：整體數據 ── */
  const drawData = () => {
    const s = N.filter(n => n.k === 's' && inScope(n)), linked = s.filter(n => !n.lone).length, used = s.filter(n => n.used).length, idle = list('idle').length, lone = list('lone').length;
    const st = (label, v, gold, k, gapText) => el('div', { className: 'st' }, el('span', { textContent: label }), el('b', { textContent: v }), el('div', { className: 'tr' }, el('i', { className: gold ? 'g' : '', style: 'width:' + (s.length ? v / s.length * 100 : 0) + '%' })), gapText ? el('button', { type: 'button', className: 'chip', title: GAPS[k].tip, onclick: () => { gap = k; drawQueue(); if (phone()) $('.queue').scrollIntoView(); } }, el('i', { className: 'mk ' + (k === 'lone' ? 'lone' : '') }), gapText, ic('right')) : null);
    $('.flow>div').replaceChildren(st('存入', s.length), st('已連上', linked, 0, 'lone', lone ? '未連上 ' + lone : ''), st('已思考', used, 1, 'idle', idle ? '未思考 ' + idle : ''));
    const last = N.reduce((m, n) => n.d > m ? n.d : m, '').slice(0, 7), ms = []; if (!last) { $('.months>div').replaceChildren(el('p', { className: 'none', textContent: '存入後會在這裏顯示' })); $('.themes>div').replaceChildren(el('p', { className: 'none', textContent: N.length ? '還未有主題' : '存入後會在這裏顯示' })); return; } for (let [y, m] = last.split('-').map(Number), i = 0; i < 7; i++) { ms.unshift(y + '-' + String(m).padStart(2, '0')); if (!--m) { m = 12; y--; } }
    const cs = ms.map(m => s.filter(n => (n.d || '').startsWith(m)).length), ts = ms.map(m => N.filter(n => n.k === 't' && inScope(n) && (n.d || '').startsWith(m)).length), max = Math.max(1, ...cs), hi = cs.indexOf(Math.max(...cs));
    $('.months>div').replaceChildren(el('div', { className: 'cols' }, ...ms.map((m, i) => el('div', { className: 'col', title: +m.slice(5) + ' 月：存入 ' + cs[i] + ' 篇，思考 ' + ts[i] + ' 份' }, el('div', { className: 'b', style: 'height:' + cs[i] / max * 86 + '%' }, i === hi || i === ms.length - 1 ? el('span', { textContent: cs[i] }) : null), el('div', { className: 'd' }, ...Array.from({ length: ts[i] }, () => el('i'))), el('div', { textContent: +m.slice(5) })))));
    const big = G.filter(g => g.hub), rest = G.filter(g => !g.hub), maxS = Math.max(1, ...big.map(g => g.s.length)), bar = (t, n, u, press, fn) => el('button', { type: 'button', className: 'th', title: t + '：' + n + ' 篇，已思考 ' + u + ' 篇', 'aria-pressed': press, onclick: fn }, el('span', { textContent: t }), el('span', { className: 'tr', 'aria-hidden': 'true' }, u ? el('i', { className: 'g', style: 'width:' + u / maxS * 100 + '%' }) : null, el('i', { style: 'width:' + (n - u) / maxS * 100 + '%' })), el('small', { textContent: u + '／' + n }));
    $('.themes>div').replaceChildren(...(G.length ? [...big.map(g => bar(g.title, g.s.length, g.used, String(focus === g.g), () => setFocus(focus === g.g ? -1 : g.g))), bar('其他 ' + rest.length + ' 個小主題', rest.reduce((a, g) => a + g.s.length, 0), rest.reduce((a, g) => a + g.used, 0), 'false', () => setFocus(-1))] : [el('p', { className: 'none', textContent: '還未有主題' })]));
  };

/*SKY*/
  /* ── 上：指令列 ── */
  const box = $('#wd-in'), drop = $('.drop'), after = $('.drop .after'), seen = $('.seen'); let scene = 'save', op = 'brain-url', chosen = null, pic = null, uploading = false, picSeq = 0, picURL = '';
  const hold = () => document.documentElement.toggleAttribute('data-reader-hold', !!box.value || !!pic || uploading || !!document.querySelector('dialog[open]'));
  const ready = () => !!(op === 'brain-image' && pic?.path || value());   // something to hand over
  const command = () => op === 'brain-image' && pic ? fill(op, pic.path || '') + (box.value.trim() ? '\n' + box.value.trim() : '') : fill(op, value());
  const isUrl = v => /^https?:\/\/\S+$/i.test(v), scn = () => D.scenes.find(s => s[0] === scene), value = () => op === 'brain-infographic' ? chosen?.i || '' : box.value.trim();
  const find = (q, kinds) => { const W = q.toLowerCase().split(/\s+/).filter(Boolean); return N.filter(n => kinds.includes(n.k)).map(n => { let sc = 0; for (const x of W) { const t = n.t.toLowerCase(), p = t.startsWith(x) ? 5 : t.includes(x) ? 4 : n.i.toLowerCase().includes(x) ? 3 : (n.c || '').toLowerCase().includes(x) ? 1 : 0; if (!p) return null; sc += p; } return [sc + (n.k === 's' ? .5 : 0), n]; }).filter(Boolean).sort((a, b) => b[0] - a[0]).map(x => x[1]); };
  const drop7 = { l: 0, r: 0, tl: 0, tr: 0, run: 0 }, flow = (l, r) => { const s = drop7, th = $('.thumb').style, set = () => { th.width = Math.max(0, s.r - s.l) + 'px'; th.transform = 'translateX(' + s.l + 'px)'; }; s.tl = l; s.tr = r; if (calm || !s.r) { s.l = l; s.r = r; return set(); } if (s.run) return; const step = () => { const right = s.tl > s.l; s.l += (s.tl - s.l) * (right ? .13 : .27); s.r += (s.tr - s.r) * (right ? .27 : .13); set(); s.run = Math.abs(s.tl - s.l) + Math.abs(s.tr - s.r) > .4 ? requestAnimationFrame(step) : (s.l = s.tl, s.r = s.tr, set(), 0); }; s.run = requestAnimationFrame(step); };
  const drawBar = () => {
    const u = D.ops[op], pickArt = op === 'brain-infographic', q = box.value.trim();
    $$('.modes button').forEach(b => { const on = b.dataset.s === scene; b.setAttribute('aria-pressed', String(on)); if (on) { $('.cmdbar').dataset.tone = b.dataset.s; flow(b.offsetLeft, b.offsetLeft + b.offsetWidth); } }); $('.lead').replaceChildren(ic(OPIC[op] === 'bolt' && scene === 'find' ? 'search' : OPIC[op])); $('.clear').hidden = !box.value; { const c = !!box.value.trim() || ready(); root.classList.toggle('composing', c); const g = $('.cmdbar .go'); if (!g.classList.contains('ok')) face(g, 'copy', c || !u.label || scene === 'care' ? '複製給 AI' : '輸入後複製', '會複製：' + command()); }
    $('.ways').hidden = scn()[3].length < 2; $('.ways').replaceChildren(...scn()[3].map(k => { const b = face(el('button', { type: 'button', className: 'gb', 'aria-pressed': String(k === op), onclick: () => { op = k; chosen = null; seen.hidden = true; drawBar(); box.focus(); } }), OPIC[k], D.ops[k].short, D.ops[k].purpose); b.append(el('code', { textContent: k })); return b; }));
    box.placeholder = scene === 'find' ? '輸入標題、作者或概念的幾個字' : u.label ? u.label + (u.ph && u.ph !== 'https://' ? '，' + u.ph : '') : '不用填寫，直接複製給 AI'; box.style.height = ''; if (q) box.style.height = Math.min(180, Math.max(40, box.scrollHeight)) + 'px';
    const hits = $('.hits'), show5 = scene === 'find' || pickArt; hits.hidden = !show5;
    if (show5) { const all = q ? find(q, pickArt ? ['s'] : ['s', 't', 'c']) : N.filter(n => n.k === 's').sort(recent), some = chosen ? [chosen] : all.slice(0, 6); hits.replaceChildren(...some.map(n => el('button', { type: 'button', className: 'hit', onclick: () => { if (pickArt) { chosen = n; drawBar(); } else { shut(); pick(n); } } }, el('i', { textContent: KIND[n.k] }), el('span', { textContent: n.t }), el('small', { textContent: n.d ? n.d + (n.k === 's' ? ' 存入' : ' 思考') : '' })))); if (!some.length) hits.append(el('p', { className: 'none', textContent: '沒有字眼相同的內容。按「複製給 AI」，請 AI 按意思再找。' })); }
    const imageMode = op === 'brain-image', offline = imageMode && pic && !pic.path;
    $('.pic-choose').hidden = !imageMode; $('.pic-help').hidden = !imageMode;
    const detail = $('.pic-detail'); detail.hidden = !imageMode || !pic; detail.replaceChildren();
    if (imageMode && pic) detail.append(el('img', { src: picURL, alt: '' }), el('span', { textContent: pic.file.name + ' · ' + (pic.file.size / 1048576).toFixed(2) + ' MB' }), el('button', { type: 'button', className: 'gb', 'data-pic-remove': '', textContent: '移除', onclick: removePic }));
    const two = $('.pic-offline'); two.hidden = !offline; two.replaceChildren();
    if (offline) {
      const one = el('button', { type: 'button', className: 'gb', textContent: '1 複製指令' }), twoPic = el('button', { type: 'button', className: 'gb', textContent: '2 複製圖片' });
      one.onclick = () => copy(command(), ok => { if (ok) one.textContent = '1 複製指令 ✓'; else after.textContent = '未能複製，請自行選取指令。'; });
      twoPic.onclick = async () => { twoPic.textContent = '2 正在準備圖片…'; try { let blob = pic.file; if (pic.kind !== 'png') { const bitmap = await createImageBitmap(blob), canvas = document.createElement('canvas'); canvas.width = bitmap.width; canvas.height = bitmap.height; canvas.getContext('2d').drawImage(bitmap, 0, 0); bitmap.close(); blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png')); if (!blob) throw Error(); } await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]); twoPic.textContent = '2 複製圖片 ✓'; } catch { twoPic.textContent = '2 複製圖片'; after.textContent = '未能複製圖片，請在 AI 對話手動附上原本的圖片檔案。'; } };
      two.append(el('p', { textContent: '這頁未連接閱讀服務，要分兩步交給 AI：' }), one, twoPic, el('p', { textContent: '到 AI 對話先貼指令，再貼圖片。' }));
    }
    const go = $('.cmdbar .go'); go.hidden = !!offline; go.disabled = uploading; if (uploading) face(go, 'image', '正在準備圖片');
    show($('.preview'), command()); after.classList.remove('done'); after.textContent = imageMode && pic?.path ? '圖片已放在這部電腦，複製指令交給 AI 便可。' : offline ? '' : u.after; hold();
  };
  const openBar = (s, o, text, note) => { scene = s; op = o || D.scenes.find(x => x[0] === s)[3][0]; chosen = null; if (text != null) box.value = text; seen.hidden = !note; seen.textContent = note || ''; drop.hidden = false; $('.ins').classList.remove('open'); drawBar(); box.focus(); box.setSelectionRange(box.value.length, box.value.length); };
  const shut = () => { drop.hidden = true; };
  D.scenes.forEach(([k, , , list], i) => { const b = face(el('button', { type: 'button', onclick: () => openBar(k) }), MODE[k][0], MODE[k][1], D.scenes[i][1] + '：' + D.scenes[i][2] + '（按 ' + (i + 1) + '）。指令：' + D.scenes[i][3].join('、')); b.dataset.s = b.dataset.tone = k; $('.modes').append(b); });
  face($('.clear'), 'x', '', '清除').onclick = () => { box.value = ''; chosen = null; drawBar(); box.focus(); };
  document.addEventListener('keydown', e => { const i = +e.key - 1; if (D.scenes[i] && !e.ctrlKey && !e.metaKey && !e.altKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '') && !dlg.open) { e.preventDefault(); openBar(D.scenes[i][0]); } });
  addEventListener('resize', () => drawBar());
  box.addEventListener('focus', () => { drop.hidden = false; });
  box.addEventListener('input', () => { const v = box.value.trim(); chosen = null; if (isUrl(v) && (scene === 'find' || (scene === 'save' && op !== 'brain-url' && op !== 'brain-grow' && op !== 'brain-image'))) return openBar('save', 'brain-url', null, '這是網址，已轉為保存文章。'); if (scene === 'save' && op === 'brain-url' && !isUrl(v) && (v.length > 80 || v.includes('\n'))) return openBar('save', 'brain-text', null, '這是完整文字，已轉為「貼上全文」。'); seen.hidden = true; drop.hidden = false; drawBar(); });
  document.addEventListener('pointerdown', e => { if (!e.target.closest('.cmdbar')) shut(); }); root.addEventListener('keydown', e => { if (e.key === 'Escape') { shut(); $('.ins').classList.remove('open'); } });
  face($('.cmdbar .go'), 'copy', '輸入後複製').onclick = () => { drop.hidden = false; const v = value(), hole = /[[<]/.test(D.ops[op].prompt) && !(op === 'brain-image' && pic?.path) && !v; copy(command(), ok => { flash($('.cmdbar .go'), ok, 'copy', ready() ? '複製給 AI' : '輸入後複製'); after.classList.add('done'); after.textContent = !ok ? '未能複製，請自行選取指令。' : '已複製，到 AI 對話貼上' + (hole ? '，並補上括號內的內容' : '') + '。' + (op === 'brain-image' && pic?.path ? '圖片已放在這部電腦，複製指令交給 AI 便可。' : D.ops[op].after); }); };

  function removePic() { picSeq++; pic = null; uploading = false; if (picURL) URL.revokeObjectURL(picURL); picURL = ''; $('.pic-input').value = ''; drawBar(); }
  async function addPicture(file, count = 1) {
    const switched = op !== 'brain-image' || scene !== 'save';
    if (switched) openBar('save', 'brain-image', null, '已轉到「一張圖片」。'); else { drop.hidden = false; drawBar(); }
    const seq = ++picSeq, tell = s => { seen.hidden = false; seen.textContent = s; };
    if (file.size > 25 * 1024 * 1024) return tell('圖片超過 25 MB，沒有存入。請先縮小再試。');
    const b = new Uint8Array(await file.slice(0, 12).arrayBuffer()); if (seq !== picSeq) return;
    const kind = b.length >= 8 && [137,80,78,71,13,10,26,10].every((v, i) => b[i] === v) ? 'png' : b[0] === 255 && b[1] === 216 && b[2] === 255 ? 'jpg' : b.length >= 12 && String.fromCharCode(...b.slice(0,4)) === 'RIFF' && String.fromCharCode(...b.slice(8,12)) === 'WEBP' ? 'webp' : '';
    if (!kind) return tell('這個檔案不是 PNG、JPEG 或 WebP 圖片，沒有存入。');
    uploading = !!HOME_SYNC; drawBar(); let path = '';
    if (HOME_SYNC) { try { const r = await fetch('/api/inbox-image', { method: 'POST', headers: { 'X-Nebula-Token': HOME_SYNC.token }, body: file }); const result = await r.json(); if (!r.ok) { if (seq === picSeq) { uploading = false; drawBar(); tell(result.error || '圖片沒有存入，請再試。'); } return; } path = result.path; } catch { path = ''; } }
    if (seq !== picSeq) return;
    if (picURL) URL.revokeObjectURL(picURL); picURL = URL.createObjectURL(file); pic = { file, kind, path }; uploading = false; drawBar();
    if (count > 1) tell('每次只能加入一張圖片，已選第一張。'); else if (switched) tell('已轉到「一張圖片」。');
  }
  $('.pic-choose').onclick = () => $('.pic-input').click();
  $('.pic-input').onchange = e => { const files = [...e.target.files]; if (files.length) addPicture(files[0], files.length); e.target.value = ''; };
  document.addEventListener('paste', e => { const files = [...(e.clipboardData?.items || [])].filter(i => i.kind === 'file' && i.type.startsWith('image/')).map(i => i.getAsFile()).filter(Boolean); if (files.length) { e.preventDefault(); addPicture(files[0], files.length); } });
  let drag = 0; const overlay = $('.pic-overlay');
  document.addEventListener('dragenter', e => { if ([...(e.dataTransfer?.types || [])].includes('Files')) { e.preventDefault(); drag++; overlay.hidden = false; } });
  document.addEventListener('dragover', e => { if ([...(e.dataTransfer?.types || [])].includes('Files')) e.preventDefault(); });
  document.addEventListener('dragleave', () => { if (--drag <= 0) { drag = 0; overlay.hidden = true; } });
  document.addEventListener('drop', e => { if (![...(e.dataTransfer?.types || [])].includes('Files')) return; e.preventDefault(); drag = 0; overlay.hidden = true; const files = [...e.dataTransfer.files]; if (files.length) addPicture(files[0], files.length); });

  /* ── 全部操作 ── */
  const dlg = $('dialog');
  new MutationObserver(hold).observe(dlg, { attributes: true, attributeFilter: ['open'] });
  face($('.all-open'), 'list', '全部操作', '15 項操作及快答').onclick = () => dlg.showModal();
  face(dlg.querySelector('.shut'), 'x', '', '關閉').onclick = () => dlg.close();
  dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
  dlg.querySelectorAll('.op').forEach(row => { const b = row.querySelector('.op-action'), s = row.dataset.scene, k = row.dataset.skill || row.dataset.quick; row.querySelector('.app').append(ic(row.dataset.icon)); face(b, s ? 'right' : 'copy', s ? '使用' : '複製'); b.onclick = () => s ? (dlg.close(), openBar(s, k)) : copy(row.querySelector('textarea').value, ok => flash(b, ok, 'copy', '複製')); });
  const reveal = () => { let id; try { id = decodeURIComponent(location.hash.slice(1)); } catch { return; } if (!id.startsWith('p-')) return; const item = document.getElementById(id); if (item && item.classList.contains('op')) { if (!dlg.open) dlg.showModal(); item.scrollIntoView({ block: 'center' }); } };
  addEventListener('hashchange', reveal); reveal();
  document.querySelector('.fs-ib--search').onclick = () => openBar('find');
  document.addEventListener('keydown', e => { if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '') && !dlg.open) { e.preventDefault(); openBar('find'); } });

  /* ── 說明氣泡（與星雲同一款）及跟隨指標的光 ── */
  const bubble = document.getElementById('wd-tip'); let tipT = 0, tipFor = null;
  const hideTip = () => { clearTimeout(tipT); tipFor = null; bubble.hidden = true; };
  const showTip = e => { if (!e.isConnected || !e.dataset.tip) return; const host = e.closest('dialog') || root; if (bubble.parentNode !== host) host.append(bubble); bubble.textContent = e.dataset.tip; bubble.hidden = false; const r = e.getBoundingClientRect(), b = bubble.getBoundingClientRect(); let y = r.bottom + 8; if (y + b.height > innerHeight - 6) y = r.top - b.height - 8; bubble.style.left = Math.max(6, Math.min(innerWidth - b.width - 6, r.left + r.width / 2 - b.width / 2)) + 'px'; bubble.style.top = y + 'px'; };
  root.addEventListener('pointerover', e => { if (e.pointerType !== 'mouse') return; const t = e.target.closest('[data-tip]'); if (t === tipFor) return; hideTip(); if (t) { tipFor = t; tipT = setTimeout(showTip, 380, t); } });
  root.addEventListener('pointerleave', hideTip); root.addEventListener('pointerdown', hideTip); root.addEventListener('focusin', e => { const t = e.target.closest('[data-tip]'); if (t && t.matches(':focus-visible') && t.tagName !== 'TEXTAREA') { tipFor = t; showTip(t); } }); root.addEventListener('focusout', hideTip);
  root.addEventListener('pointermove', e => { const b = e.target.closest?.('.gb,.go,.ib,.modes button,.gaps button'); if (b) { const r = b.getBoundingClientRect(); b.style.setProperty('--mx', e.clientX - r.left + 'px'); b.style.setProperty('--my', e.clientY - r.top + 'px'); } });

  let restored = null; try { restored = JSON.parse(sessionStorage.getItem('home-auto:' + location.pathname) || 'null'); sessionStorage.removeItem('home-auto:' + location.pathname); } catch {}
  if (restored) { const group = G.find(g => g.id === restored.group); focus = group ? group.g : -1; gap = restored.gap === 'top' || GAPS[restored.gap] ? restored.gap : 'top'; }
  drawBar(); drop.hidden = true; pick((restored && at.get(restored.item)) || top()[0] || N[0], true); aim(true);
  if (HOME_SYNC) { const check = async () => { if (document.hidden) return; try { const r = await fetch('/api/ping', { cache: 'no-store' }); if (!r.ok) return; const s = await r.json(); const say = s.error_reason || (s.error ? '知識庫正在修改，暫時顯示上一版。' : s.home_reason || ''); if (say !== readerNotice) { readerNotice = say; drawQueue(); } } catch {} }; check(); setInterval(check, 15000); document.addEventListener('visibilitychange', check); }
  root.dataset.ready = '1'; window.__home = { G, get focus() { return focus; }, get sel() { return sel; }, get hits() { return sky.hits; }, get gpu() { return sky.gpu; }, get fine() { return sky.fine; }, saveState() { try { sessionStorage.setItem('home-auto:' + location.pathname, JSON.stringify({ group: G[focus]?.id, item: sel?.i, gap })); } catch {} } };
});

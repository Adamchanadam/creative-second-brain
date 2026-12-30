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
    fix: '<path d="M14.6 5.2a4.2 4.2 0 0 0-5 5.6L4 16.4 7.6 20l5.6-5.6a4.2 4.2 0 0 0 5.6-5L16 12l-4-4z"/>', ai: '<rect x="6.5" y="6.5" width="11" height="11" rx="2.5"/><path d="M10 3v3.5M14 3v3.5M10 17.5V21M14 17.5V21M3 10h3.5M3 14h3.5M17.5 10H21M17.5 14H21"/>', home: '<path d="M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z"/>' };
  const ic = n => { const s = document.createElement('span'); s.className = 'i'; s.innerHTML = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + ICONS[n] + '</svg>'; return s; };
  const face = (b, icon, label, tip) => { b.replaceChildren(ic(icon), ...(label ? [el('span', { className: 't', textContent: label })] : [])); if (tip) b.dataset.tip = tip; if (!label) b.setAttribute('aria-label', tip); return b; };
  const gb = (icon, label, tip, fn, link) => face(el(link ? 'a' : 'button', link ? { className: 'gb', href: link } : { className: 'gb', type: 'button', onclick: fn }), icon, label, tip);
  /* 複製成功：圖示變成剔號，字句同步改變，兩秒半後還原 */
  const flash = (b, ok, icon, label) => { clearTimeout(b.t0); b.classList.toggle('ok', ok); face(b, ok ? 'check' : 'info', label ? (ok ? '已複製，去 AI 對話貼上' : '未能複製') : '', b.dataset.tip); b.t0 = setTimeout(() => { b.classList.remove('ok'); face(b, icon, label, b.dataset.tip); }, 2500); };
  const toneOf = op => D.scenes.find(s => s[0] !== 'find' && s[3].includes(op))?.[0] || 'find';
  const MODE = Object.fromEntries(D.scenes.map(s => [s[0], [s[4], s[5]]]));
  const OPIC = Object.fromEntries(Object.entries(D.ops).map(([k, v]) => [k, v.icon]));
  const needsArticles = new Set(['brain-check','brain-fix','brain-tidy','brain-create','brain-infographic']);

  /* ── 資料：全部由星雲資料推算，沒有寫死任何主題或文章 ── */
  const makeNode = (n, k) => ({ ...n, k0: k, yes: [], no: [], near: new Set() });
  const N = D.nodes.map(makeNode), at = new Map(N.map(n => [n.i, n]));
  const refreshLone = () => { const sources = N.filter(n => n.k === 's'); for (const n of sources) { if (!('_lone' in n)) n._lone = n.lone; n.lone = sources.length < 2 ? false : n._lone; } };
  refreshLone();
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
  let homeState = null, selectedAI = null, detecting = false, failures = 0, serviceNotice = '', settingsPending = 0, settingsTurn = 0, runnerUpdate = Promise.resolve(), askSelecting = false, askJob = null, askPanel = false, askPoll = 0, askAction = false, check = () => Promise.resolve(), barNotice = null;   // barNotice: what happened to exactly this command; a later redraw must not wipe it
  const prefix = () => homeState?.ais[selectedAI]?.prefix || '/';
  const withPrefix = text => text.replace(/^[$/]/, prefix());
  const fill = (op, v) => { const p = withPrefix(D.ops[op].prompt), hole = /\[[^\]]*\]|<[^>]*>/; return !v ? p : hole.test(p) ? p.replace(hole, () => v) : p.split(' ')[0] + ' ' + v; };
  const show = (box, full) => { const one = full.replace(/\s*\n\s*/g, ' ⏎ '), i = one.search(/\s/); box.replaceChildren(el('em', { textContent: i < 0 ? one : one.slice(0, i) }), i < 0 ? '' : one.slice(i)); box.title = full; };
  const copy = async (text, say) => { try { await navigator.clipboard.writeText(text); say(true); } catch { const t = el('textarea', { value: text }); t.style.cssText = 'position:fixed;opacity:0'; document.body.append(t); t.select(); let ok = false; try { ok = document.execCommand('copy'); } catch {} t.remove(); say(ok); } };
  /* homeState (from the service) is the only source of what each AI can do; nothing about it is kept a second time */
  const answers = name => !!homeState?.runner && homeState.ais[name].ready === true;
  const storeChoice = choice => { try { const all = JSON.parse(localStorage.getItem('home-ai') || '{}'); if (choice) all[HOME_SYNC.workspace] = choice; else delete all[HOME_SYNC.workspace]; localStorage.setItem('home-ai', JSON.stringify(all)); } catch {} };
  const savedChoice = () => { try { return JSON.parse(localStorage.getItem('home-ai') || '{}')[HOME_SYNC.workspace]; } catch { return null; } };
  const api = async (path, options = {}) => { let r, data; try { r = await fetch(path, { ...options, cache: 'no-store', headers: { 'X-Nebula-Token': HOME_SYNC.token, ...options.headers }, signal: options.signal || AbortSignal.timeout(5000) }); data = await r.json(); } catch { throw Error('閱讀服務未有回應，請稍後再試。'); } if (!r.ok) { const e = Error(data.error || '操作未完成，請再試。'); e.status = r.status; throw e; } return data; };
  const settle = () => { if (calm) try { sky.kick?.(); } catch (e) { console.error(e); } };   // the glass is drawn once when motion is reduced
  const closeAI = () => { $('.ai-list').hidden = true; $('.ai-choice').setAttribute('aria-expanded', 'false'); askSelecting = false; };
  const drawAI = () => {
    const list = $('.ai-list'), rows = $('.ai-rows');
    document.querySelectorAll('dialog.all .op code').forEach(c => { c.textContent = withPrefix(c.textContent); }); $('.prefix-note').hidden = !!selectedAI;
    $('.ai-choice').hidden = !homeState;
    if (!homeState) { closeAI(); return; }
    const label = 'AI：' + (selectedAI ? homeState.ais[selectedAI].label : '未選');
    face($('.ai-choice'), 'ai', label); $('.ai-choice').setAttribute('aria-label', label);
    $('.ai-setup-link').hidden = !homeState.runner;
    rows.replaceChildren();
    if (Object.values(homeState.ais).every(a => !a.installed && a.ready === false)) rows.append(el('p', { textContent: '這部電腦未找到 Claude Code 或 Codex。' }));
    for (const name of ['claude', 'codex']) {
      const a = homeState.ais[name], status = a.ready === null ? '正在查看…' : !a.installed ? '未安裝' : a.ready === false || !homeState.runner ? '未能使用：' + (a.reason || '背景工作不可用') : '可以使用';
      const b = el('button', { type: 'button', className: 'gb', disabled: askSelecting && a.ready !== true, 'aria-pressed': String(name === selectedAI), onclick: () => chooseAI(name) }, el('b', { textContent: name === 'claude' ? 'Claude Code' : 'Codex' }), el('small', { textContent: askSelecting ? askReason(status) : status }));
      rows.append(b);
    }
    list.querySelector('h2').textContent = '用哪個 AI 替你處理？';
    $('.ai-intro').textContent = '只用你在這部電腦已登入的帳戶，會用它的訂閱額度。之後可以在這裏改。';
  };
  const detect = async () => {
    if (detecting || !homeState?.runner || !Object.values(homeState.ais).some(a => a.ready === null)) return;
    detecting = true; try { await api('/api/cradle/runners', { signal:AbortSignal.timeout(40000) }); } catch {} try { await check(); } finally { detecting = false; }
  };
  const syncRunner = name => {
    if (!homeState?.runner) return Promise.resolve(false);
    settingsPending++; settingsTurn++;
    const update = runnerUpdate.then(() => api('/api/cradle/settings', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({runner:name}), signal:AbortSignal.timeout(40000) }))
      .then(() => { storeChoice(null); if (barNotice?.failed) barNotice = null; return true; }, e => { storeChoice(null); $('.ai-error').textContent = askReason(e.message); $('.ai-list').hidden = false; $('.ai-choice').setAttribute('aria-expanded', 'true'); barSay(askReason(e.message), true); return false; })
      .then(async done => { settingsPending--; settingsTurn++; await check(); if (!done) { drawBar(); drawQueue(); drawIns(); } return done; });
    runnerUpdate = update; return update;
  };
  const chooseAI = async name => {
    /* the browser keeps the choice only until the service has taken it over */
    const asking = askSelecting; selectedAI = name; storeChoice({ name, runner:homeState.runner?.name ?? null }); closeAI(); drawAI(); drawBar(); settle();
    const update = syncRunner(name);
    drawQueue(); drawIns();
    if (asking && await update) await startWork();
  };
  const showAI = () => { $('.ai-list').hidden = false; $('.ai-choice').setAttribute('aria-expanded', 'true'); $('.ai-error').textContent = ''; drawAI(); detect(); $('.ai-rows button:not(:disabled)')?.focus(); };
  const prepared = async (op, text) => {
    if (op !== 'brain-text' || !homeState || !box.value.trim()) return text;
    const saved = await api('/api/inbox-text', { method:'POST', body:box.value });
    return prefix() + 'brain-text ' + saved.path;
  };
  const copyAction = async (op, text, done) => { try { copy(await prepared(op, text), done); } catch (e) { done(false, e.message); } };
  const mk = n => el('i', { className: 'mk ' + (n.k === 't' ? 'thought' : n.split ? 'split' : n.lone ? 'lone' : n.k === 'c' ? 'idea' : n.used ? 'used' : '') });
  const bal = (n, relations = true) => { const b = el('div', { className: 'bal', 'aria-hidden': 'true' }), yes = relations && n.split ? n.split[1] : n.yes.length, no = relations && n.split ? n.split[2] : n.no.length, sum = yes + no || 1; b.append(el('i', { style: 'width:' + yes / sum * 100 + '%' })); if (no) b.append(el('i', { className: 'no', style: 'width:' + no / sum * 100 + '%' })); return b; };

  /* ── 左：先處理 ── */
  const drawQueue = () => {
    const rows = $('.rows'), scroll = rows.scrollTop, active = document.activeElement, rowId = active?.closest('.row')?.dataset.node, gapId = active?.closest('.gaps button')?.dataset.tone, quickFocus = active?.classList.contains('quick');
    const sc = $('.scope'); sc.hidden = focus < 0; if (focus >= 0) { sc.replaceChildren(el('span', { className: 't', textContent: G[focus].title }), ic('x')); sc.dataset.tip = '取消，看回全部主題'; }
    const T = top(), tabs = [['top', '先看', T.length, '由四類缺口輪流選：分歧最多、最近存入而未思考、未連上、證據最多。'], ...Object.keys(GAPS).map(k => [k, GAPS[k].label, list(k).length, GAPS[k].tip])];
    $('.gaps').replaceChildren(...tabs.map(([k, label, c, tip]) => el('button', { type: 'button', title: tip, 'data-tone': k, 'aria-pressed': String(k === gap), onclick: () => { gap = k; drawQueue(); $('.rows').scrollTop = 0; } }, el('b', { textContent: c }), el('span', {}, k === 'top' ? ic('star') : el('i', { className: 'mk ' + ({ split: 'split', lone: 'lone', firm: 'firm' }[k] || '') }), label))));
    const items = gap === 'top' ? T : list(gap);
    $('.rows').replaceChildren(...items.slice(0, phone() ? 6 : 60).map(n => { const k = gap === 'top' ? gapOf(n) : gap, m = mk(n); if (k === 'firm') m.className = 'mk firm'; const s = next(n), text = fill(s[0], s[1]), direct = canRun(s[0]), q = face(el('button', { type: 'button', className: 'ib xs quick', onclick: () => direct ? startNext(s) : copy(text, ok => flash(q, ok, 'copy', '')) }), direct ? 'play' : 'copy', '', (direct ? '在首頁開始：' : '直接複製給 AI：') + s[2]); return el('div', { className: 'row', 'data-node': n.i, 'data-tone': k, 'aria-current': String(n === sel) }, el('button', { type: 'button', className: 'main', onclick: () => pick(n) }, m, el('b', { textContent: n.t }), el('small', { textContent: GAPS[k].why(n) }), k === 'split' ? bal(n) : null), q); }));
    if (readerNotice) $('.rows').prepend(el('p', { className: 'none', textContent: readerNotice }));
    if (!items.length) $('.rows').append(el('p', { className: 'none', textContent: stage() ? '存好的文章會在這裏出現。' : '這個主題沒有這類缺口。' }));
    $('.queue h2').textContent = stage() ? '存入之後' : '先處理'; rows.scrollTop = scroll; if (rowId) [...rows.querySelectorAll('.row')].find(r => r.dataset.node === rowId)?.querySelector(quickFocus ? '.quick' : '.main')?.focus({preventScroll:true}); else if (gapId) [...$('.gaps').querySelectorAll('button')].find(b => b.dataset.tone === gapId)?.focus({preventScroll:true});
  };
  $('.rows').addEventListener('keydown', e => { if (!/^Arrow(Up|Down)$/.test(e.key)) return; const r = $$('.row .main'), i = r.indexOf(document.activeElement), t = r[i + (e.key === 'ArrowDown' ? 1 : -1)]; if (t) { e.preventDefault(); const k = r.indexOf(t); t.click(); $$('.row .main')[k]?.focus(); } });
  $('.scope').onclick = () => setFocus(-1);

  /* ── 右：為甚麼、怎樣做 ── */
  const row = (n, note) => el('button', { type: 'button', className: 'lk', onclick: () => pick(n) }, mk(n), el('span', { textContent: n.t }), note ? el('small', { textContent: note }) : null, ic('right'));
  const side = (title, count, rows, tone) => rows.length ? el('div', { className: 'side ' + (tone || '') }, el('h3', {}, el('i'), title, el('b', { textContent: count })), ...rows) : null;
  const drawIns = () => {
    if (sending && jobPanel && !currentJob) return;
    if (jobPanel && currentJob) { const j = jobs.find(x => x.job_id === currentJob); if (j) return drawJob(j); }
    if (askPanel && askJob) return drawAsk();
    const body = $('.ins .body'), act = $('.ins .act'), B = []; let step, more = [];
    if (!sel && focus < 0) { $('.ins .kind').textContent = '進度'; body.replaceChildren(el('p', { className: 'none', textContent: '按下之後，每一步會在這裏顯示。' })); act.replaceChildren(); return; }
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
    $('.ins').dataset.tone = toneOf(step[0]); $('.ins .kind').dataset.tone = sel ? gapOf(sel) || (sel.k === 't' || sel.used ? 'think' : sel.k === 's' ? 'idle' : 'top') : 'top'; const direct = canRun(step[0]), say = direct ? step[2] : '複製給 AI：' + step[2], go = face(el('button', { type: 'button', className: 'go', onclick: () => direct ? startNext(step) : copy(full, ok => { flash(go, ok, 'copy', say); if (!ok) after.textContent = '請自行選取上面的指令。'; }) }), direct ? 'play' : 'copy', say); if (!direct && D.ops[step[0]].home) after.textContent = '到 AI 對話貼上，進度不會在這裏顯示。'; act.replaceChildren(cmd, go, el('div', { className: 'more' }, ...more), after); $('.ins .prev').disabled = !trail.length;
  };
  const trail = [];
  const pick = (n, quiet, back) => { askPanel = false; jobPanel = false; if (sel && n !== sel && !back) { trail.push(sel); if (trail.length > 30) trail.shift(); } sel = n; if (n && focus >= 0 && n.g !== focus) focus = n.g; drawQueue(); drawIns(); hold(); drawData(); aim(); if (!quiet) $('.ins').classList.add('open'); };
  const setFocus = g => { askPanel = false; jobPanel = false; focus = g; sky.reset?.(); trail.length = 0; gap = 'top'; sel = g < 0 ? top()[0] || N[0] : null; drawQueue(); drawIns(); hold(); drawData(); aim(); if (g >= 0) $('.ins').classList.add('open'); else $('.ins').classList.remove('open'); };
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
  const box = $('#wd-in'), drop = $('.command-drop'), after = $('.command-drop .after'), seen = $('.seen'); let scene = 'save', op = 'brain-url', chosen = null, pic = null, uploading = false, picSeq = 0, picURL = '';
  const typed = () => !!box.value || !!$('.text-title input')?.value || !!pic || uploading || !!$('.job-answer')?.value || !!$('.ask-follow-up')?.value || !!document.querySelector('dialog[open]');
  const hold = () => document.documentElement.toggleAttribute('data-reader-hold', typed() || jobPanel || askPanel);
  const ready = () => !!(op === 'brain-image' && pic?.path || value());   // something to hand over
  const command = () => op === 'brain-image' && pic ? fill(op, pic.path || '') + (box.value.trim() ? '\n' + box.value.trim() : '') : fill(op, value());
  const isUrl = v => { try { const u = new URL(v); return /^https?:$/.test(u.protocol) && !!u.hostname && !u.username && !u.password && !/\s/.test(v); } catch { return false; } }, scn = () => D.scenes.find(s => s[0] === scene), value = () => op === 'brain-infographic' ? chosen?.i || '' : box.value.trim();
  const askBusy = () => askJob && ['queued','running'].includes(askJob.status);
  const askReason = text => (text || '暫時不能在背景作答。').replaceAll('背景孕育', '背景作答').replaceAll('星之搖籃', '背景工作').replaceAll('孕育', '作答').replaceAll('搖籃', '背景工作');
  const canAnswer = () => !!homeState && Object.keys(homeState.ais).some(answers);
  /* the one decision about the main button of the command bar */
  const canRun = kind => !!D.ops[kind]?.home && (canAnswer() || !!homeState?.runner && Object.values(homeState.ais).some(a => a.ready === null) || !!HOME_SYNC && !homeState && failures < 2);
  const mainWay = () => canRun(op) ? 'run' : 'copy';
  let pressed = null;   // 仍在查看有哪個 AI 時已按下的一次；查到便自動開始，內容改了便作廢
  const looking = () => !!HOME_SYNC && (homeState ? !!homeState.runner && !(selectedAI && answers(selectedAI)) && Object.values(homeState.ais).some(a => a.ready === null) : failures < 2);
  const verdict = (input = box.value, kind = op, copyable = true) => {
    const text = input.trim(), count = Array.from(text).length, fail = why => ({ok:false, text:why, tone:text ? 'error' : 'info'}), good = text => ({ok:true, text, tone:'info'});
    if (!copyable && !canRun(kind)) return fail(serviceNotice || unavailable() || '暫時未能在首頁作答，請稍後再試。');
    if (!canRun(kind)) return good('到 AI 對話貼上，進度不會在這裏顯示。' + (!N.some(n => n.k === 's') && needsArticles.has(kind) ? ' 存入文章後才用得着。' : ''));
    if (kind === 'brain-image') return pic ? good('圖片已加入。') : fail('先加入一張圖片：貼上、拖入或按「選圖片」。');
    if (kind === 'brain-url') { if (!text) return fail('先貼上一篇文章的網址。'); if ((text.match(/https?:\/\//gi) || []).length > 1) return fail('每次存一個網址。'); if (!isUrl(text)) return fail('這不是網址。想存一段文字，請選「貼上全文」。'); return good(selectedAI ? '用 ' + aiName() + ' 處理，通常 2 至 5 分鐘，會用你的 AI 訂閱額度。' : '按下時會先問你用哪個 AI。'); }
    if (kind === 'brain-text') { if (!text) return fail('先貼上完整文字。'); if (new TextEncoder().encode(input).length > 1024 * 1024) return fail('全文太長（上限 1 MB），請分成幾篇。'); return good(count < 200 ? '只有 ' + count + ' 字。如果是節錄，AI 會先問你要不要照存。' : '共 ' + count + ' 字'); }
    if (!text) return fail('先寫下問題。'); if (count > 1900) return fail('問題太長（上限 1,900 字），請縮短。'); if (!N.some(n => n.k === 's')) return fail('還沒有內容可以回答，先存入第一篇。');
    return good(kind === 'brain-think' ? '通常 4 至 8 分鐘，用量是存一篇文章的兩三倍。完成後存成思考紀錄。' : '答案和出處會出現在這裏，不會存入知識庫。');
  };
  const jobList = j => orderedJobs().length > 1 ? el('div', {className:'job-list', 'aria-label':'工作清單'}, ...orderedJobs().map(x => el('button', {type:'button', className:'gb', textContent:(x.title || x.source?.url || (typeof x.question === 'string' ? x.question : '') || '工作'), 'aria-pressed':String(x.job_id === j.job_id), onclick:() => openJob(x)}))) : null;
  const drawAsk = () => {
    if (!askJob) return;
    const body = $('.ins .body'), act = $('.ins .act'), j = askJob, result = j.result || {}, buttons = [], previousInput = body.querySelector('.ask-follow-up'), savedInput = previousInput && {value:previousInput.value, start:previousInput.selectionStart, end:previousInput.selectionEnd, focused:document.activeElement === previousInput};
    $('.ins .kind').textContent = '快答'; $('.ins .prev').disabled = true;
    body.replaceChildren(); const list = jobList(j); if (list) body.append(list);
    for (const t of turns) { body.append(el('h2', {textContent:t.question}), el('p', {className:'ask-text', textContent:t.answer || ''})); for (const s of t.sources || []) body.append(el('p', {className:'ask-source'}, safeHref(s.href) ? el('a', {href:safeHref(s.href), textContent:'[' + s.id + '] ' + s.title}) : document.createTextNode('[' + s.id + '] ' + s.title))); }
    body.append(el('h2', { textContent:j.question }));
    const msg = text => body.append(el('p', { className:'ask-text', textContent:text }));
    const button = (label, fn, guarded = false) => { const b = el('button', { type:'button', className:['取消','清除'].includes(label) ? 'gb quiet' : 'gb', textContent:label, disabled:guarded && askAction }); b.onclick = async () => { if (guarded && askAction) return; if (guarded) { askAction = true; b.disabled = true; } try { await fn(b); } catch(e) { msg(e.message); } finally { if (guarded) { askAction = false; b.disabled = false; if (!b.isConnected && askPanel && askJob) drawAsk(); } } }; buttons.push(b); };
    const copyQuestion = () => button('複製問題', () => copy(fill('brain-ask', j.question), ok => msg(ok ? '已複製問題。' : '未能複製問題。')));
    const cancel = () => button('取消', async () => { await api('/api/cradle/jobs/' + j.job_id + '/cancel', {method:'POST', signal:AbortSignal.timeout(40000)}); await pollAsk(); }, true);
    const clear = () => button('新問題', async () => { await api('/api/cradle/ask/clear', {method:'POST', signal:AbortSignal.timeout(40000)}); askJob = null; turns = []; askPanel = false; badge(); drawIns(); hold(); openBar('find','brain-ask',''); }, true);
    if (j.status === 'queued') { msg('排隊中，前面還有 ' + (j.position || 0) + ' 件。'); cancel(); }
    else if (j.status === 'running') { msg((j.runner === 'codex' ? 'Codex' : 'Claude') + ' 正在作答，通常約一分鐘。'); body.append(el('p', {className:'job-wait', 'aria-hidden':'true'})); cancel(); }
    else if (result.status === 'answered') {
      const links = new Map(result.sources.filter(s => safeHref(s.href)).map(s => [s.id, safeHref(s.href)]));
      for (const paragraph of result.answer.split(/\n\s*\n/)) {
        const p = el('p', {className:'ask-text'}); let last = 0;
        for (const m of paragraph.matchAll(/\[([^\[\]\r\n]+)\]/g)) {
          p.append(document.createTextNode(paragraph.slice(last, m.index)));
          p.append(links.has(m[1]) ? el('a', {href:links.get(m[1]), textContent:m[0]}) : document.createTextNode(m[0])); last = m.index + m[0].length;
        }
        p.append(document.createTextNode(paragraph.slice(last))); body.append(p);
      }
      for (const s of result.sources) body.append(safeHref(s.href) ? el('p', {className:'ask-source'}, el('a', {href:safeHref(s.href), textContent:'[' + s.id + '] ' + s.title})) : el('p', {className:'ask-source', textContent:'[' + s.id + '] ' + s.title}));
      button('複製答案', () => copy(result.answer, ok => { if (!ok) msg('未能複製答案。'); }));
    } else if (result.status === 'no_material') msg('知識庫沒有相關材料。可以換個說法，或在 AI 對話問。');
    else if (j.status === 'failed') { msg(j.error?.message || '快答未能完成。'); if (j.error?.retryable) button('再試', async () => { await api('/api/cradle/jobs/' + j.job_id + '/retry', {method:'POST'}); await pollAsk(); }, true); }
    else if (j.status === 'cancelled') msg('這條快答已取消。');
    if (!['queued','running'].includes(j.status)) {
      const follow = el('textarea', {className:'ask-follow-up', placeholder:'接着問…', 'aria-label':'接着問', 'aria-describedby':'follow-verdict', value:savedInput?.value || ''}), hint = el('p', {id:'follow-verdict', role:'status', className:'job-dim'}); body.append(follow, hint);
      const showVerdict = () => { const v = verdict(follow.value, 'brain-ask', false); hint.textContent = v.text; followButton.setAttribute('aria-disabled', String(!v.ok)); hold(); };
      button(j.status === 'cancelled' || j.status === 'failed' ? '再問' : '追問', async () => { const question = follow.value.trim(), v = verdict(follow.value, 'brain-ask', false); if (!v.ok) { hint.textContent = v.text; follow.focus(); return; } const last = result.status === 'answered' ? j.job_id : turns.at(-1)?.job_id; await api('/api/cradle/jobs', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({kind:'ask', question, ...(last ? {follow_up:last} : {})})}); follow.value = ''; await pollAsk(); }, true);
      const followButton = buttons.at(-1); followButton.setAttribute('aria-describedby','follow-verdict'); follow.oninput = showVerdict; showVerdict();
      follow.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229 && !e.shiftKey) { e.preventDefault(); followButton.click(); } };
      if (savedInput) { follow.setSelectionRange(savedInput.start, savedInput.end); if (savedInput.focused) follow.focus({preventScroll:true}); }
      if (result.status === 'answered') buttons.unshift(buttons.pop());
      clear();
    } else copyQuestion();
    act.replaceChildren(); body.append(el('div', {className:'ask-actions'}, ...buttons)); updateJobTime();
  };
  const pollAsk = async (initial = false) => {
    if (!HOME_SYNC) return;
    try {
      const previous = JSON.stringify([askJob, turns]), oldAsk = askJob, data = await api('/api/cradle/ask'); askJob = data.job; if (document.hidden && oldAsk && inProgress(oldAsk) && askJob?.status === 'done') hiddenDone = true; turns = Array.isArray(data.turns) ? data.turns : [];
      badge(); if (previous !== JSON.stringify([askJob, turns])) { settle(); drawStage(); }
      if (initial && (restored?.ask || askBusy())) { askPanel = true; $('.ins').classList.add('open'); hold(); }
      if (!sending && askPanel && (initial || previous !== JSON.stringify([askJob, turns]))) { if (askJob) drawAsk(); else { askPanel = false; drawIns(); hold(); } }
    } catch {}
    clearTimeout(askPoll); if (askBusy()) askPoll = setTimeout(pollAsk, document.hidden ? 15000 : 1500);
  };
  $('.ask-return').onclick = () => openJob(orderedJobs()[0]);
  /* 首頁背景工作：只顯示服務記錄，時間本身不宣讀。 */
  const STEPS = {
    received: () => '已收到', reading: () => '正在讀取來源',
    read: (d, j) => j.source?.type === 'text' ? '已收到全文，共 ' + (d.chars ?? 0) + ' 字' : j.source?.type === 'image' ? '已收到圖片' : '已讀取《' + (d.title || j.title || '來源') + '》',
    ai_started: (d, j) => (j.runner === 'codex' ? 'Codex' : 'Claude') + (j.source?.type === 'image' ? ' 正在看圖' : ' 正在閱讀及分析'),
    check: d => '第 ' + d.number + ' 次檢查：' + (d.passed ? '通過' : '還有 ' + d.remaining + ' 項要改'),
    image_rejected: d => '圖片解讀被退回，第 ' + d.attempt + ' 次再做', image_accepted: () => '圖片解讀已接納',
    question: () => 'AI 有問題要問你', answered: (d, j) => '已收到你的回答，' + (j.runner === 'codex' ? 'Codex' : 'Claude') + ' 接着做。',
    final_check: () => '正在作最後檢查，知識庫還未改動', saving: () => '正在存入知識庫，這一步不能取消', saved: () => '已存入知識庫',
    attaching: (d, j) => '正在附到《' + (j.title || '文章') + '》', attached: () => '圖片已附到文章',
    materials: () => '正在換問法及找材料', materials_found: d => '讀了 ' + d.read + ' 份，另有 ' + d.unread + ' 份可能相關而未讀。',
    writing: () => '正在寫答案', checking: () => '正在檢查', reviewing: d => '正在覆核（第 ' + d.round + ' 次）',
    revising: () => '正在修訂', archiving: () => '正在存檔，這一步不能取消', archived: () => '已存成思考紀錄'
  };
  const STEP_GROUPS = {
    received:['received'], reading:['reading','read'], ai_started:['ai_started','check','image_rejected','image_accepted','question','answered'], final_check:['final_check'], saving:['saving','saved','attaching','attached'],
    materials:['materials','materials_found'], writing:['writing'], checking:['checking'], reviewing:['reviewing'], revising:['revising'], archiving:['archiving','archived']
  };
  const completedStep = (code, p, j) => ({
    received:'已收到', reading:STEPS.read(p?.data || {}, j), ai_started:(j.runner === 'codex' ? 'Codex' : 'Claude') + ' 已讀完並寫好草稿',
    final_check:'最後檢查通過', saving:p?.code === 'attached' || j.result?.attached_to ? '圖片已附到文章' : '已存入知識庫', materials:'已找好材料', writing:'已寫好答案', checking:'檢查通過', reviewing:'已覆核', revising:'已修訂', archiving:'已存成思考紀錄'
  })[code];
  const pendingStep = {reading:'讀取來源', ai_started:'AI 閱讀及分析', final_check:'最後檢查', saving:'存入知識庫', materials:'找材料', writing:'寫答案', checking:'檢查', reviewing:'覆核', revising:'修訂', archiving:'存檔'};
  const FAILS = Object.fromEntries(Object.entries({
    capture_blocked: () => '這個網站不讓程式讀取全文。可以自己複製文章內容，改用存全文。',
    no_captions: () => '這段影片沒有字幕，未能存入。如果你有文字稿，可以改用存全文。',
    not_logged_in: (e, j) => (j.runner === 'codex' ? 'Codex' : 'Claude Code') + ' 未登入。請在這部電腦登入一次，再按「再試」。',
    usage_limit: e => e.hours ? '已到用量上限，約 ' + e.hours + ' 小時後可再試。' : '已到用量上限，請稍後再試。',
    timeout: e => '做了 ' + (e.minutes || '') + ' 分鐘仍未完成，已停下。草稿保留，可以再試。',
    agent_failed: (e, j) => (j.runner === 'codex' ? 'Codex' : 'Claude') + ' 中途停了，沒有交回結果。草稿保留，可以再試。',
    check_failed: e => 'AI 檢查了 ' + (e.rounds ?? '') + ' 次，仍有 ' + (e.remaining ?? '') + ' 項未通過。草稿保留，可以再試。',
    rehearsal_unavailable: () => '暫時未能檢查草稿。草稿保留，可以再試。',
    too_many_questions: (e, j) => (j.runner === 'codex' ? 'Codex' : 'Claude') + ' 問了三次仍未能決定，已停下。草稿保留，可以再試，或在 AI 對話接着做。',
    writer_busy: () => '另一處正在存入知識庫，例如你在 AI 對話叫它存文章。等它完成後按「再試」。',
    registry_unreadable: () => '知識庫的登記資料讀不出，未能存入。要先在 AI 對話修復。',
    unsafe_runner: () => '安全檢查不通過，已停下。請更新第二大腦或那個 AI 後再試。',
    unsafe: () => '安全檢查不通過，已停下。請更新第二大腦或那個 AI 後再試。',
    image_unreadable: (e, j) => (j.runner === 'codex' ? 'Codex' : 'Claude') + ' 三次都未能讀清這張圖。可以換一張較清楚的，或在 AI 對話做。',
    write_lock_stale: () => '上次存入時中斷了。要先解除，再接着做。',
    interrupted: () => '上次中斷，按「再試」由草稿繼續。',
    materials_incomplete: () => '材料未能讀齊，請收窄或改問。'
  }).map(([code, text]) => [code, {text, buttons: ({capture_blocked:['text'], no_captions:['text'], registry_unreadable:['fix'], too_many_questions:['copy'], not_logged_in:['ai'], usage_limit:['ai']})[code] || []}]));
  const disconnected = '首頁的連線停了。請到第二大腦資料夾的 assets，按兩下「開啟知識星雲」，再按「工作首頁」。做到一半的工作可以在那裏再試。';
  const safeHref = h => typeof h === 'string' && /^\/(?!\/)[^?#\\]*\.html$/.test(h) ? h : '';
  const jobPath = j => '/api/cradle/jobs/' + encodeURIComponent(j.job_id);
  let jobs = [], turns = [], jobPanel = false, currentJob = null, jobTimer = 0, jobOffline = false, sending = false, cancelPending = false, jobAction = false, startedHome = false, hiddenDone = false;
  const stage = () => { const count = N.filter(n => n.k === 's').length; if (!count) return jobs.length || askJob || sending ? 'working' : 'first'; if (count === 1 && !N.some(n => n.k === 't') && !askJob && !turns.length) return 'one'; return ''; };
  const aiName = () => selectedAI === 'codex' ? 'Codex' : 'Claude';
  const unavailable = () => {
    if (!HOME_SYNC || (!homeState && failures >= 2)) return '這一頁沒有連線，暫時只能複製指令。想在這裏直接存入，請到第二大腦資料夾的 assets，按兩下「開啟知識星雲」，再按「工作首頁」。';
    if (!homeState) return '';
    const reason = [homeState.runner?.reason, ...Object.values(homeState.ais || {}).map(a => a.reason)].filter(Boolean).join(' ');
    if (homeState.supported === false) return '在首頁直接叫 AI 暫時只支援 Windows。';
    if (!homeState.runner) return '這部電腦目前無法在首頁直接叫 AI，暫時只能複製指令。';
    const ais = Object.values(homeState.ais || {}); if (ais.some(a => a.ready !== false)) return '';
    if (/api[ _-]?key/i.test(reason)) return '首頁暫時只支援用訂閱帳戶登入，現在只能複製指令。';
    if (ais.every(a => !a.installed)) return '這部電腦未找到 Claude Code 或 Codex。安裝並登入其中一個後，重新載入這一頁；用 Antigravity 的話，複製指令到 AI 對話便可。';
    if (reason) return reason + ' 暫時只能複製指令。';
    return '';
  };
  const intro = el('div', {className:'first-intro'}); $('.space').append(intro);
  /* 第一次使用的指位：頁面上的位置與中間步驟用同一個數字，依次亮起；開始輸入便停在當時要做的一步。看過四輪便只留數字。 */
  let tour = 0, tourTurn = 0;
  const guide = on => {
    const stop = n => { clearInterval(tour); tour = 0; root.dataset.point = n; };
    if (!on) { if (root.dataset.point != null) { stop(''); delete root.dataset.point; tourTurn = 0; } return; }
    if (box.value.trim()) return stop(verdict().ok ? '2' : '1');
    const steps = phone() ? 2 : 3, turns = steps * 4;
    if (calm || tourTurn >= turns) return stop('');
    if (tour) return;
    const next = () => { if (document.hidden) return; if (tourTurn >= turns) return stop(''); root.dataset.point = String(tourTurn++ % steps + 1); };
    next(); tour = setInterval(next, 2200);
  };
  const drawStage = () => {
    const s = stage(), why = unavailable(); if (N.some(n => n.k === 's')) $('.empty-map')?.remove(); root.classList.toggle('first-use', !!s); root.dataset.stage = s; root.toggleAttribute('data-copy-only', !!why); guide(s === 'first'); $$('.needs-articles').forEach(e => { e.hidden = N.some(n => n.k === 's'); }); intro.replaceChildren(); if (!s) return;
    if (s === 'first') {
      intro.append(el('h2', {textContent:'這是你自己電腦上的知識庫'}), el('p', {className:'first-desktop', textContent:'把讀過的文章、影片、筆記存進來，AI 會替你讀完、整理好；以後想找回、想弄清楚，直接在這裏問。'}), el('p', {className:'first-phone', textContent:'把文章、影片、筆記存進來，AI 替你讀完、整理好，以後直接在這裏問。'}));
      const action = why ? '複製指令' : '存入知識庫', last = why ? '到 AI 對話貼上，由它存入。進度不會在這裏顯示' : 'AI 會替你處理，通常 2 至 5 分鐘。做好的文章會在這一頁出現，按一下便可以看';
      intro.append(el('ol', {className:'first-desktop'}, ...['在上面貼上一篇文章的網址','按「' + action + '」',last].map((v,i) => el('li', {}, el('b', {textContent:String(i+1)}), el('span', {textContent:v})))), el('p', {className:'first-phone', textContent:why ? '在上面貼上網址，按「複製指令」。到 AI 對話貼上，由它存入。進度不會在這裏顯示' : '在上面貼上網址，按「存入知識庫」。AI 處理約 2 至 5 分鐘，做好的文章會在這一頁出現，按一下便可以看。'}), el('small', {textContent:why || (!homeState || selectedAI && homeState.ais[selectedAI]?.ready === null ? '正在查看這部電腦有哪個 AI 可用…' : selectedAI ? '會用你已登入的 ' + (selectedAI === 'codex' ? 'Codex' : 'Claude Code') + ' 及它的訂閱額度。' : '按下時會先問你用 Claude Code 還是 Codex。')}));
    } else if (s === 'working' && !sending && !jobs.some(inProgress) && !askBusy()) intro.append(el('h2', {textContent:'第一篇還未存好'}), el('p', {textContent:'原因在' + (phone() ? '下面' : '右邊') + '。可以再試，或在上面貼上另一篇文章的網址。'}));
    else if (s === 'working') { const waiting = jobs.find(j => j.status === 'waiting'); intro.append(el('h2', {textContent:waiting ? (waiting.runner === 'codex' ? 'Codex' : 'Claude') + ' 有問題想問你' : '第一篇正在處理'}), el('p', {textContent:waiting ? '請在' + (phone() ? '下面' : '右邊') + '回答，它便會接着做。' : '進度在' + (phone() ? '下面' : '右邊') + '。可以關掉這一頁，它會繼續。'})); }
    else { const n = N.find(n => n.k === 's'); intro.append(el('h2', {textContent:'第一篇存好了'}), el('p', {textContent:'打開文章，看看 AI 整理了甚麼。或者問一個問題，答案會附出處。'}), el('small', {textContent:'再存幾篇，AI 才能找出它們之間的關連。'})); if (n) intro.append(el('div', {className:'first-actions'}, gb('ext','打開文章','',null,href(n)), gb('bolt','問它一個問題','',() => openBar('find','brain-ask','《' + n.t + '》最值得記住的三點是甚麼？')))); }
  };
  const jobLive = el('span', {className:'vh', role:'status', 'aria-live':'polite'}); $('.ins>header').append(jobLive); let lastAnnouncement = '';
  const baseTitle = document.title;
  const inProgress = j => ['queued', 'running', 'waiting'].includes(j.status);
  const priority = j => ({waiting:0, running:1, queued:2, failed:3, cancelled:3, done:4})[j.status] ?? 5;
  const orderedJobs = () => [...jobs, ...(askJob ? [askJob] : [])].sort((a, b) => priority(a) - priority(b));
  const badge = () => {
    const list = orderedJobs(), b = $('.ask-return'), first = list[0]; b.hidden = !first;
    if (first) { const kind = first.status === 'waiting' ? '等你回答' : inProgress(first) ? '進行中' : first.status === 'done' ? '已完成' : '未完成'; b.textContent = kind === '等你回答' ? kind : kind + ' ' + list.filter(j => kind === '進行中' ? inProgress(j) && j.status !== 'waiting' : kind === '已完成' ? j.status === 'done' : ['failed','cancelled'].includes(j.status)).length; }
    document.title = (list.some(j => j.status === 'waiting') ? '（等你回答）' : hiddenDone ? '（已完成）' : '') + baseTitle;
  };
  const openJob = j => { if (j && j.kind !== 'ask') j = jobs.find(x => x.job_id === j.job_id); if (!j) { if (askPanel) drawAsk(); return; } hiddenDone = false; if (j.kind === 'ask') { jobPanel = false; askPanel = true; drawAsk(); } else { askPanel = false; jobPanel = true; currentJob = j.job_id; drawJob(j); } $('.ins').classList.add('open'); badge(); hold(); settle(); };
  const duration = ms => { const seconds = Math.max(0, Math.floor(ms / 1000)); return Math.floor(seconds / 60) + ' 分 ' + String(seconds % 60).padStart(2, '0') + ' 秒'; };
  const drafts = new Map();
  const drawJob = j => {
    if (!j) return;
    const body = $('.ins .body'), act = $('.ins .act'), old = body.querySelector('.job-answer');
    const key = JSON.stringify([j.job_id, j.question || null]), saved = old?.dataset.draftKey === key ? { value:old.value, start:old.selectionStart, end:old.selectionEnd, focus:document.activeElement === old } : drafts.get(key);
    const scroll = body.scrollTop, content = [], actions = el('div', {className:'ask-actions'});
    const msg = t => content.push(el('p', {className:'ask-text', textContent:String(t)}));
    const button = (label, fn) => { const b = el('button', {type:'button', className:['取消','清除'].includes(label) ? 'gb quiet' : 'gb', textContent:label, disabled:jobAction}); b.onclick = async () => { if (jobAction) return; jobAction = true; body.querySelectorAll('.ask-actions button, .job-options button').forEach(x => { x.disabled = true; }); try { await fn(); } catch(e) { const p = body.querySelector('.job-error'); if (p) p.textContent = e.message; } finally { jobAction = false; b.disabled = false; body.querySelectorAll('.ask-actions button, .job-options button').forEach(x => { x.disabled = false; }); } }; actions.append(b); };
    const call = async (suffix, data) => { await api(jobPath(j) + suffix, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data || {}), signal:AbortSignal.timeout(40000)}); await pollJobs(); };
    $('.ins .kind').textContent = j.status === 'waiting' ? '等你回答' : '背景工作'; $('.ins .prev').disabled = true;
    const list = jobList(j); if (list) content.push(list);
    if (inProgress(j) && j.status !== 'waiting') content.push(el('h2', {textContent:j.title || j.source?.url || (j.source?.type === 'text' ? '一段全文' : j.source?.type === 'image' ? '一張圖片' : typeof j.question === 'string' ? j.question : '深入想')}));
    if (jobOffline) msg(disconnected);
    if (j.status === 'queued') msg('排隊中，前面還有 ' + (j.position || 0) + ' 件。輪到時會自動開始，不用留在這一頁。');
    const progress = j.progress || [], lines = el('ol', {className:'job-steps'});
    const order = j.kind === 'home_think' ? ['received','materials','writing','checking','reviewing','revising','archiving'] : ['received','reading','ai_started','final_check','saving'];
    const reached = Math.max(-1, ...progress.map(p => order.findIndex(k => STEP_GROUPS[k].includes(p.code))));
    order.forEach((code, i) => {
      const events = progress.filter(p => STEP_GROUPS[code].includes(p.code)), p = events.at(-1), pending = i > reached || !events.length;
      if (pending && !inProgress(j)) return;
      const stopped = !pending && i === reached && ['waiting','failed','cancelled'].includes(j.status), current = !pending && i === reached && j.status === 'running' && !['read','saved','attached','archived'].includes(p?.code);
      let label = pending ? pendingStep[code] : current ? (STEPS[code === 'ai_started' && p?.code !== 'answered' ? code : p?.code]?.(p.data || {}, j) || pendingStep[code]) : completedStep(code, events.findLast(x => x.code === 'read') || p, j);
      if (code === 'received') label = '已收到';
      if (code === 'reading' && !events.some(x => x.code === 'read')) label = current ? '正在讀取來源' : '讀取來源';
      if (stopped) label = '停在這一步：' + (pendingStep[code] || label || '已收到');
      const text = el('span', {textContent:label || ''});
      if (code === 'ai_started') { const start = events.find(x => x.code === 'ai_started'); if (current && start) text.append(el('span', {className:'job-elapsed', 'aria-hidden':'true', 'data-at':start.at})); const imageEvent = events.findLast(x => x.code === 'image_rejected' || x.code === 'image_accepted'); if (imageEvent) text.append(el('small', {className:'job-check', textContent:STEPS[imageEvent.code](imageEvent.data || {}, j)})); const check = events.findLast(x => x.code === 'check'); if (check) text.append(el('small', {className:'job-check', textContent:STEPS.check(check.data || {}, j)})); }
      lines.append(el('li', {className:pending || stopped ? 'pending' : current ? 'current' : 'done'}, el('span', {'aria-hidden':'true', className:current ? 'job-spin' : '', textContent:current ? '' : pending || stopped ? '○' : '✓'}), text));
    });
    if (j.status === 'running' || j.status === 'queued') { content.push(lines, el('p', {className:'job-wait', 'aria-hidden':'true'})); msg((j.kind === 'home_think' ? '這一步通常要 4 至 8 分鐘，中間一兩分鐘沒有新消息是正常的。' : '這一步通常要 2 至 5 分鐘，中間一兩分鐘沒有新消息是正常的。') + ' 可以關掉這一頁或做別的事，它會繼續；只要不關電腦。想再看，按兩下「開啟知識星雲」，再按「工作首頁」。'); }
    if (j.status === 'waiting') {
      const q = j.question || {}; content.push(el('h2', {textContent:(j.runner === 'codex' ? 'Codex' : 'Claude') + ' 想問你'})); msg(q.question || 'AI 想問你'); if (q.reason) content.push(el('p', {className:'job-dim', textContent:'原因：' + q.reason}));
      const options = el('div', {className:'job-options'}); content.push(options);
      for (const o of q.options || []) { button(o.label, () => call('/answer', o.action === 'narrow' ? {action:o.action, narrowed:o.narrowed} : {action:o.action})); options.append(actions.lastChild); }
      if (q.free_text !== false) { const t = el('textarea', {className:'job-answer', placeholder:'或者自己寫回答', 'aria-label':'你的回答', value:saved?.value || '', maxLength:2001}); t.dataset.draftKey = key; t.oninput = () => { drafts.set(key, {value:t.value, start:t.selectionStart, end:t.selectionEnd, focus:false}); hold(); }; content.push(t); button('回答', async () => { const text = t.value.trim(), err = body.querySelector('.job-error'); if (!text) { err.textContent = '先選一項，或寫下你的回答。'; return; } if (Array.from(text).length > 2000) { err.textContent = '回答超過 2,000 字，請縮短後再送出。'; return; } await call('/answer', {text}); drafts.delete(key); }); }
    }
    if (j.status === 'done') {
      const r = j.result || {};
      if (r.status === 'no_material') { content.push(el('h2', {textContent:'知識庫未有相關文章。'})); msg('可以換個問法，或先存入相關文章。'); }
      else if (r.attached_to) content.push(el('h2', {textContent:'圖片已附到《' + (r.title || '文章') + '》'}));
      else if (j.kind === 'home_think') { content.push(el('h2', {textContent:'已存成思考紀錄《' + (r.title || j.title || '') + '》'})); msg('讀了 ' + (r.read_count || 0) + ' 份，另有 ' + (r.unread_count || 0) + ' 份可能相關而未讀。'); }
      else { content.push(el('h2', {textContent:r.existing ? '這篇已存入。' : '已存入《' + (r.title || j.title || '') + '》'})); if (r.points != null) msg('✓ 整理出 ' + r.points + ' 個重點'); if (r.video) msg('影片中提到的作品名稱未經上網核對。'); }
      if (safeHref(r.href)) actions.append(el('a', {className:'gb', href:safeHref(r.href), textContent:j.kind === 'home_think' ? '打開' : '打開文章'}));
      if (j.kind === 'ingest' && !r.attached_to) button('問它一個問題', () => openBar('find', 'brain-ask', '《' + (r.title || '') + '》最值得記住的三點是甚麼？'));
    }
    if (j.status === 'failed') { const e = j.error || {}, fail = FAILS[e.code], parts = (fail ? fail.text(e, j) : e.message || '工作未能完成。').split(/(?<=。)/); content.push(el('h2', {textContent:parts.shift()})); if (parts.length) msg(parts.join('')); msg(e.vault_unchanged === true ? '知識庫沒有改動。' : '未能確認有沒有存入。按「再試」會先核對，不會存成兩份。'); if (fail?.buttons.includes('text')) button('改用存全文', () => openBar('save', 'brain-text', '')); const copyResult = text => copy(text, ok => { const out = body.querySelector('.job-error'); out.replaceChildren(document.createTextNode(ok ? '已複製，到 AI 對話貼上。' : '未能自動複製。請選取下面的文字自行複製。')); if (!ok) out.append(el('pre', {textContent:text})); }); if (fail?.buttons.includes('fix')) button('複製修復指令', () => copyResult(fill('brain-fix', '修復知識庫登記資料'))); if (fail?.buttons.includes('copy')) button('複製指令', () => copyResult(fill('brain-resume', j.job_id))); }
    if (j.status === 'cancelled') msg(j.ended_by === 'user_declined' ? '已按你的意思不存。知識庫沒有改動。' : '已取消。草稿保留，再試時會由草稿繼續。');
    const last = progress.at(-1)?.code, writing = ['saving','attaching','archiving'].includes(last) && j.status === 'running';
    if (inProgress(j) && !writing) button('取消', () => call('/cancel'));
    if (writing) msg('這一步不能取消');
    if ((j.status === 'cancelled' && j.ended_by !== 'user_declined') || (j.status === 'failed' && j.error?.retryable)) button(j.error?.code === 'write_lock_stale' ? '解除並接着做' : '再試', () => call('/retry', j.error?.code === 'write_lock_stale' ? {clear_stale_lock:true} : {}));
    if (j.status === 'failed' && FAILS[j.error?.code]?.buttons.includes('ai')) button('改用另一個 AI', showAI);
    if (!inProgress(j)) button('清除', async () => { await call('/clear'); jobPanel = false; currentJob = null; drawIns(); hold(); });
    content.push(el('p', {className:'job-error', role:'status'}), actions); if (j.status === 'waiting') content.push(el('p', {className:'job-dim', textContent:'它會一直等你，等候期間不會用額度。答完它會接着做。'})); if (['waiting','done','failed','cancelled'].includes(j.status)) content.push(el('details', {className:'job-history'}, el('summary', {textContent:'看過程'}), lines)); body.replaceChildren(...content); act.replaceChildren(); body.scrollTop = scroll;
    if (saved) { const t = body.querySelector('.job-answer'); if (t) { t.setSelectionRange(saved.start, saved.end); if (saved.focus) t.focus({preventScroll:true}); } }
    const lastEvent = progress.at(-1), announcement = j.status === 'waiting' ? '等你回答。' + (j.question?.question || '') : j.status === 'failed' ? (FAILS[j.error?.code]?.text(j.error, j) || j.error?.message || '工作未能完成。') : lastEvent ? (STEPS[lastEvent.code]?.(lastEvent.data || {}, j) || '') : '';
    const announcementKey = j.job_id + ':' + j.status + ':' + announcement; if (announcementKey !== lastAnnouncement) { if (j.status === 'waiting' && phone() && !/^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName || '')) $('.ins').classList.add('open'); lastAnnouncement = announcementKey; jobLive.textContent = announcement; }
    updateJobTime(); hold();
  };
  const updateJobTime = () => { if (askPanel && askJob?.status === 'running') { const p = $('.job-wait'), start = Date.parse(askJob.started_at); if (p && Number.isFinite(start)) p.textContent = '已 ' + duration(Date.now() - start) + '。' + (Date.now() - start > 120000 ? '比平常久了。可以再等，或按「取消」。' : ''); return; } if (!jobPanel) return; const j = jobs.find(x => x.job_id === currentJob); if (!j) return; const now = Date.now(); $$('.job-elapsed').forEach(e => { const at = Date.parse(e.dataset.at); e.textContent = Number.isFinite(at) ? '（已 ' + duration(now - at) + '）' : ''; }); const p = $('.job-wait'), last = j.progress?.at(-1), at = Date.parse(last?.at); if (p && Number.isFinite(at)) { const age = now - at, start = Date.parse(j.started_at); p.textContent = (age >= 60000 ? '上一個進展是 ' + duration(age) + '前：' + (STEPS[last.code]?.(last.data || {}, j) || '') + '。' : '') + (Number.isFinite(start) && now - start > (j.kind === 'home_think' ? 480000 : 300000) ? '比平常久了。可以再等，或按「取消」；草稿會保留。' : ''); } };
  setInterval(updateJobTime, 1000);
  /* 新文章的主題編號是按新的星圖計算，與這一頁未必相同，所以重新載入前不歸入主題，位置照服務所給。 */
  const addNode = node => { if (!node || !node.i) return; let n = at.get(node.i); if (n) { const {g, p, ...rest} = node; Object.assign(n, rest); if ('lone' in node) n._lone = node.lone; } else { n = makeNode({...node, g:-1}, N.length); n.p ||= [0, 0, 0]; n.o = n.p; n.col ||= [.4, .65, 1]; N.push(n); at.set(n.i, n); } refreshLone(); drawQueue(); drawData(); drawStage(); };
  const pollJobs = async (initial = false) => {
    if (!HOME_SYNC) return; clearTimeout(jobTimer);
    try {
      const old = jobs, before = JSON.stringify(old), wasOffline = jobOffline, data = await api('/api/cradle/home');
      jobs = Array.isArray(data.jobs) ? data.jobs : []; jobOffline = false;
      const changed = before !== JSON.stringify(jobs);
      if (document.hidden && jobs.some(j => j.status === 'done' && old.some(x => x.job_id === j.job_id && inProgress(x)))) hiddenDone = true;
      if (changed || initial) {
        for (const j of jobs) if (j.status === 'done' && j.result?.node) addNode(j.result.node);
        drawStage(); drawQueue();
      }
      const active = jobs.find(j => j.job_id === restored?.job) || jobs.find(j => j.status === 'waiting' || j.status === 'running');
      if (initial && active && !startedHome && !restored?.ask && !sending) openJob(active); startedHome = true;
      if (!sending && jobPanel && (changed || wasOffline)) { const j = jobs.find(x => x.job_id === currentJob); if (j) drawJob(j); else { jobPanel = false; drawIns(); hold(); } }
      else if (!sending && changed && askPanel && askJob) drawAsk();   // its list of other jobs
      badge();
    } catch { jobOffline = true; if (!sending && jobPanel) { const j = jobs.find(x => x.job_id === currentJob); if (j) drawJob(j); } }
    jobTimer = setTimeout(pollJobs, document.hidden ? 15000 : jobs.some(inProgress) || askBusy() ? 1500 : 15000);
  };
  const startWork = async () => {
    if (sending || !verdict().ok) return;
    const chosenOp = op, value = box.value, title = $('.text-title input').value, image = pic, runner = selectedAI === 'codex' ? 'Codex' : 'Claude'; sending = true; cancelPending = false; askPanel = false; jobPanel = true; currentJob = null; shut();
    try { $('.ins .kind').textContent = '背景工作'; $('.ins .body').replaceChildren(el('p', {textContent:'正在交給 ' + runner}), el('button', {type:'button', className:'gb', textContent:'取消', onclick:() => { cancelPending = true; }})); $('.ins .act').replaceChildren(); $('.ins').classList.add('open'); drawBar();
      let payload; if (chosenOp === 'brain-ask') payload = {kind:'ask', question:value.trim()}; else if (chosenOp === 'brain-think') payload = {kind:'home_think', question:value.trim()}; else { let source; if (chosenOp === 'brain-text') { const saved = await api('/api/inbox-text', {method:'POST', body:value}); source = {type:'text', path:saved.path, ...(title.trim() ? {title:title.trim()} : {})}; } else if (chosenOp === 'brain-image') source = {type:'image', path:image.path, ...(value.trim() ? {note:value.trim()} : {})}; else source = {type:'url', url:value.trim()}; payload = {kind:'ingest', source}; } const result = await api('/api/cradle/jobs', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)}); if (box.value === value) box.value = ''; if (chosenOp === 'brain-text' && $('.text-title input').value === title) $('.text-title input').value = ''; if (chosenOp === 'brain-image' && pic === image) removePic(); if (cancelPending) await api('/api/cradle/jobs/' + encodeURIComponent(result.job_id) + '/cancel', {method:'POST'}); if (chosenOp === 'brain-ask') await pollAsk(); else await pollJobs(); if (jobPanel && !currentJob) { sending = false; const opened = chosenOp === 'brain-ask' ? askJob?.job_id === result.job_id && askJob : jobs.find(x => x.job_id === result.job_id); if (opened) openJob(opened); else { jobPanel = false; drawIns(); hold(); drop.hidden = false; barSay('工作已送出，但暫時未能讀取進度。請稍後按工作狀態查看。', true); clearTimeout(askPoll); askPoll = setTimeout(pollAsk, 1500); clearTimeout(jobTimer); jobTimer = setTimeout(pollJobs, 1500); } } }
    catch(e) { sending = false; if (jobPanel && !currentJob) { jobPanel = false; drawIns(); } barSay(e.message, true); drop.hidden = false; hold(); }
    finally { sending = false; drawBar(); }
  };

  const find = (q, kinds) => { const W = q.toLowerCase().split(/\s+/).filter(Boolean); return N.filter(n => kinds.includes(n.k)).map(n => { let sc = 0; for (const x of W) { const t = n.t.toLowerCase(), p = t.startsWith(x) ? 5 : t.includes(x) ? 4 : n.i.toLowerCase().includes(x) ? 3 : (n.c || '').toLowerCase().includes(x) ? 1 : 0; if (!p) return null; sc += p; } return [sc + (n.k === 's' ? .5 : 0), n]; }).filter(Boolean).sort((a, b) => b[0] - a[0]).map(x => x[1]); };
  const drop7 = { l: 0, r: 0, tl: 0, tr: 0, run: 0 }, flow = (l, r) => { const s = drop7, th = $('.thumb').style, set = () => { th.width = Math.max(0, s.r - s.l) + 'px'; th.transform = 'translateX(' + s.l + 'px)'; }; s.tl = l; s.tr = r; if (calm || !s.r) { s.l = l; s.r = r; return set(); } if (s.run) return; const step = () => { const right = s.tl > s.l; s.l += (s.tl - s.l) * (right ? .13 : .27); s.r += (s.tr - s.r) * (right ? .27 : .13); set(); s.run = Math.abs(s.tl - s.l) + Math.abs(s.tr - s.r) > .4 ? requestAnimationFrame(step) : (s.l = s.tl, s.r = s.tr, set(), 0); }; s.run = requestAnimationFrame(step); };
  const drawBar = () => {
    $$('dialog .op').forEach(row => { const k = row.dataset.skill || row.dataset.quick, mark = row.querySelector('.operation-way'); if (mark) mark.textContent = canRun(k) ? '在首頁完成' : '到 AI 對話做'; });
    const u = D.ops[op], pickArt = op === 'brain-infographic', q = box.value.trim();
    $$('.modes button').forEach(b => { const on = b.dataset.s === scene; b.setAttribute('aria-pressed', String(on)); if (on) { $('.cmdbar').dataset.tone = b.dataset.s; flow(b.offsetLeft, b.offsetLeft + b.offsetWidth); } }); $('.lead').replaceChildren(ic(OPIC[op] === 'bolt' && scene === 'find' ? 'search' : OPIC[op])); $('.clear').hidden = !box.value && !$('.text-title input').value; root.classList.toggle('composing', !!box.value.trim() || ready());
    $('.ways').hidden = scn()[3].length < 2; $('.ways').replaceChildren(...[...scn()[3]].sort((a,b) => Number(!!D.ops[b].home) - Number(!!D.ops[a].home)).map(k => { const b = face(el('button', { type: 'button', className: 'gb', 'aria-pressed': String(k === op), onclick: () => { if (op !== k) $('.text-title input').value = ''; op = k; chosen = null; seen.hidden = true; drawBar(); box.focus(); } }), OPIC[k], D.ops[k].short, D.ops[k].purpose); b.append(el('code', { textContent: k }), el('small', {textContent:canRun(k) ? '在首頁完成' : '到 AI 對話做'}), ...(needsArticles.has(k) ? [el('small', {className:'needs-articles', textContent:'存入文章後才用得着', hidden:N.some(n => n.k === 's')})] : [])); return b; }));
    box.placeholder = stage() === 'first' && op === 'brain-url' ? (phone() ? '貼上一篇文章的網址' : '在這裏貼上一篇文章的網址') : scene === 'find' ? '輸入標題、作者或概念的幾個字' : u.label ? u.label + (u.ph && u.ph !== 'https://' ? '，' + u.ph : '') : '不用填寫，直接複製給 AI'; box.style.height = ''; if (q) box.style.height = Math.min(180, Math.max(40, box.scrollHeight)) + 'px';
    const hits = $('.hits'), show5 = scene === 'find' || pickArt; hits.hidden = !show5;
    if (show5) { const all = q ? find(q, pickArt ? ['s'] : ['s', 't', 'c']) : N.filter(n => n.k === 's').sort(recent), some = chosen ? [chosen] : all.slice(0, 6); hits.replaceChildren(...some.map(n => el('button', { type: 'button', className: 'hit', onclick: () => { if (pickArt) { chosen = n; drawBar(); } else { shut(); pick(n); } } }, el('i', { textContent: KIND[n.k] }), el('span', { textContent: n.t }), el('small', { textContent: n.d ? n.d + (n.k === 's' ? ' 存入' : ' 思考') : '' })))); if (!some.length) hits.append(el('p', { className: 'none', textContent: '沒有字眼相同的內容。按「' + ({ run:D.ops[op].home?.button, copy:'複製給 AI' })[mainWay()] + '」，請 AI 按意思再找。' })); }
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
    const go = $('.cmdbar .go'), way = mainWay();
    go.hidden = !!offline; go.disabled = sending || uploading; go.setAttribute('aria-disabled', String(!verdict().ok || sending || uploading)); if (uploading) face(go, 'image', '正在準備圖片');
    if (way === 'copy') { face(go, 'copy', '複製指令', '會複製：' + command()); go.setAttribute('aria-label', '複製指令'); }
    else if (way === 'run') { const label = sending ? '正在送出' : u.home.button; face(go, sending ? 'sync' : OPIC[op], label, label); go.setAttribute('aria-label', label); }
    $('.copy-secondary').hidden = way === 'copy';
    if (pressed && (pressed.op !== op || pressed.text !== box.value)) pressed = null;
    const v = pressed ? {ok:false, text:'正在查看這部電腦有哪個 AI 可用…查到便會自動開始。', tone:'info'} : verdict(), status = $('.input-verdict'); status.replaceChildren((way === 'copy' && !serviceNotice && stage() !== 'first' && unavailable() ? unavailable() + ' ' : '') + v.text + (!phone() && way === 'run' && v.ok ? (op === 'brain-text' ? ' Ctrl+Enter 送出' : ' Enter 送出') : ''), ...(op === 'brain-url' ? [el('span', {textContent:' 如果是影片，會讀字幕；片中提到的作品名稱不會上網核對，會標示「未核對」。'})] : [])); status.dataset.tone = v.tone; box.setAttribute('aria-describedby', 'input-verdict'); go.setAttribute('aria-describedby', 'input-verdict'); $('.text-title').hidden = op !== 'brain-text';
    show($('.preview'), command()); after.classList.remove('done'); after.textContent = serviceNotice || (barNotice?.command === command().slice(1) ? barNotice.text : way === 'copy' ? '到 AI 對話貼上，進度不會在這裏顯示。' : u.after); drawStage(); hold(); settle();
  };
  const openBar = (s, o, text, note) => { scene = s; const nextOp = o || D.scenes.find(x => x[0] === s)[3][0]; if (op !== nextOp) $('.text-title input').value = ''; op = nextOp; chosen = null; if (text != null) box.value = text; seen.hidden = !note; seen.textContent = note || ''; drop.hidden = false; $('.ins').classList.remove('open'); drawBar(); box.focus(); box.setSelectionRange(box.value.length, box.value.length); };
  const startNext = step => { openBar(step[0] === 'brain-ask' ? 'find' : 'think', step[0], step[1]); $('.cmdbar .go').click(); };
  const shut = () => { drop.hidden = true; };
  D.scenes.forEach(([k, , , list], i) => { const b = face(el('button', { type: 'button', onclick: () => openBar(k) }), MODE[k][0], MODE[k][1], D.scenes[i][1] + '：' + D.scenes[i][2] + '（按 ' + (i + 1) + '）。指令：' + D.scenes[i][3].join('、')); b.dataset.s = b.dataset.tone = k; $('.modes').append(b); });
  face($('.clear'), 'x', '', '清除').onclick = () => { box.value = ''; $('.text-title input').value = ''; chosen = null; drawBar(); box.focus(); };
  document.addEventListener('keydown', e => { const i = +e.key - 1; if (D.scenes[i] && !e.ctrlKey && !e.metaKey && !e.altKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '') && !dlg.open) { e.preventDefault(); openBar(D.scenes[i][0]); } });
  addEventListener('resize', () => drawBar());
  $('.text-title input').addEventListener('input', () => { hold(); drawBar(); });
  box.addEventListener('focus', () => { drop.hidden = false; });
  box.addEventListener('input', () => { const v = box.value.trim(); chosen = null; if (isUrl(v) && (scene === 'find' || (scene === 'save' && op !== 'brain-url' && op !== 'brain-grow' && op !== 'brain-image'))) return openBar('save', 'brain-url', null, '這是網址，已轉為保存文章。'); if (scene === 'save' && op === 'brain-url' && !isUrl(v) && (v.match(/https?:\/\//gi) || []).length < 2 && (v.length > 80 || v.includes('\n'))) return openBar('save', 'brain-text', null, '這是完整文字，已轉為「貼上全文」。'); seen.hidden = true; drop.hidden = false; drawBar(); });
  box.addEventListener('keydown', e => { if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229 || e.shiftKey || (op === 'brain-text' && !e.ctrlKey)) return; e.preventDefault(); $('.cmdbar .go').click(); });
  document.addEventListener('pointerdown', e => { if (!e.target.closest('.cmdbar')) shut(); if (!e.target.closest('.ai-list,.ai-choice')) closeAI(); }); root.addEventListener('keydown', e => { if (e.key === 'Escape') { closeAI(); shut(); $('.ins').classList.remove('open'); } });
  const barSay = (text, failed) => { barNotice = { command: command().slice(1), text, failed }; after.textContent = text; };
  const copyBar = () => { copyAction(op, command(), (ok, error) => { if (mainWay() === 'copy') flash($('.cmdbar .go'), ok, 'copy', '複製指令'); after.classList.add('done'); after.textContent = !ok ? error || '未能自動複製。請選取下面的文字自行複製。' : '已複製。到你平日用的 AI 對話貼上便可，它的進度不會在這裏顯示。'; }); };
  face($('.cmdbar .go'), 'copy', '複製指令').onclick = () => { drop.hidden = false; if (!verdict().ok && mainWay() === 'run') { drawBar(); $('.input-verdict').dataset.tone = 'error'; (op === 'brain-image' ? $('.pic-choose') : box).focus(); return; } if (mainWay() === 'run') { if (looking()) { pressed = {op, text:box.value}; drawBar(); detect(); return; } if (!selectedAI || !answers(selectedAI) || homeState.runner.name !== selectedAI) { askSelecting = true; showAI(); } else startWork(); } else copyBar(); };
  $('.copy-secondary').onclick = copyBar;
  $('.ai-choice').onclick = () => $('.ai-list').hidden ? showAI() : closeAI();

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
  face($('.all-open'), 'list', '全部操作', Object.keys(D.ops).length + ' 項操作').onclick = () => dlg.showModal();
  face(dlg.querySelector('.shut'), 'x', '', '關閉').onclick = () => dlg.close();
  dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
  dlg.querySelectorAll('.op').forEach(row => { const b = row.querySelector('.op-action'), s = row.dataset.scene, k = row.dataset.skill || row.dataset.quick; row.querySelector('.app').append(ic(row.dataset.icon)); if (D.ops[k]) { row.querySelector('b').append(el('small', {className:'operation-mark operation-way', textContent:canRun(k) ? '在首頁完成' : '到 AI 對話做'})); if (needsArticles.has(k)) row.querySelector('b').append(el('small', {className:'operation-mark needs-articles', textContent:'存入文章後才用得着', hidden:N.some(n => n.k === 's')})); } face(b, s ? 'right' : 'copy', s ? '使用' : '複製'); b.onclick = () => s ? (dlg.close(), openBar(s, k)) : copy(withPrefix(row.querySelector('textarea').value), ok => flash(b, ok, 'copy', '複製')); });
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
  drawBar(); drop.hidden = true; pick((restored && at.get(restored.item)) || top()[0] || N[0], true); aim(true); if (stage() === 'first' && !phone()) { box.focus({preventScroll:true}); drop.hidden = true; }
  if (HOME_SYNC) {
    let running = null, projectionNotice = '', drawn = '';
    const look = async () => {
      const turn = settingsTurn;   // an answer asked for before a change of the setting must not undo that change
      try {
        const r = await fetch('/api/home-state', { cache:'no-store', headers:{'X-Nebula-Token':HOME_SYNC.token}, signal:AbortSignal.timeout(5000) });
        if (r.status === 403) { homeState = null; serviceNotice = '閱讀服務已重開，請重新載入這頁。'; if (!typed()) { window.__home?.saveState?.(); location.reload(); return; } }
        else if (r.status === 404) { homeState = null; serviceNotice = '閱讀服務未更新，按鈕暫時只能複製。'; }
        else if (!r.ok) throw Error();
        else {
          const state = await r.json(), name = state.runner?.name ?? null, saved = savedChoice();
          const may = k => !!state.ais[k] && !!state.runner && state.ais[k].ready !== false, all = Object.keys(state.ais).filter(may);
          if (!settingsPending && turn === settingsTurn) {
            const kept = saved?.runner === name && !!state.ais[saved.name];   // retain the choice for copying if background work is unavailable
            if (saved && !kept) storeChoice(null);
            selectedAI = kept ? saved.name : may(name) ? name : all.length === 1 ? all[0] : null;
            
          }
          homeState = state; failures = 0; serviceNotice = ''; detect();
        }
      } catch { homeState = null; if (++failures >= 2) serviceNotice = disconnected; }
      readerNotice = serviceNotice || projectionNotice; $('.service-note').hidden = !serviceNotice; $('.service-note').textContent = serviceNotice; drawAI();
      const now = JSON.stringify([homeState?.ais, homeState?.runner, homeState && selectedAI, readerNotice]); if (now !== drawn) { drawn = now; const kept = ['.rows', '.ins .body'].map(q => [$(q), $(q).scrollTop]); drawBar(); drawQueue(); drawIns(); for (const [e, y] of kept) e.scrollTop = y; settle(); }   // a redraw would move the reader's place
      if (pressed && !looking()) { const same = pressed.op === op && pressed.text === box.value; pressed = null; drawBar(); if (same && mainWay() === 'run') $('.cmdbar .go').click(); }
      try { const r = await fetch('/api/ping', { cache:'no-store', signal:AbortSignal.timeout(5000) }); if (r.ok) { const s = await r.json(); projectionNotice = s.error_reason || (s.error ? '知識庫正在修改，暫時顯示上一版。' : s.home_reason || ''); const notice = serviceNotice || projectionNotice; if (notice !== readerNotice) { readerNotice = notice; drawQueue(); } } } catch {}
    };
    check = () => { if (document.hidden) return Promise.resolve(); const mine = (running || Promise.resolve()).then(look).finally(() => { if (running === mine) running = null; }); return running = mine; };   // one after another: a caller always gets a state newer than its own change
    check().then(detect); pollAsk(true); pollJobs(true); setInterval(() => { check().then(detect); if (!askBusy()) pollAsk(); }, 15000); document.addEventListener('visibilitychange', () => { if (!document.hidden) { check().then(detect); pollJobs(); pollAsk(); if (jobPanel && jobs.some(j => j.job_id === currentJob && j.status === 'done') || askPanel && askJob?.status === 'done') { hiddenDone = false; badge(); } } else { clearTimeout(askPoll); clearTimeout(jobTimer); if (jobs.some(inProgress)) jobTimer = setTimeout(pollJobs, 15000); if (askBusy()) askPoll = setTimeout(pollAsk, 15000); } });
  }
  root.dataset.ready = '1'; window.__home = { G, get focus() { return focus; }, get sel() { return sel; }, get hits() { return sky.hits; }, get gpu() { return sky.gpu; }, get fine() { return sky.fine; }, saveState() { try { sessionStorage.setItem('home-auto:' + location.pathname, JSON.stringify({ group: G[focus]?.id, item: sel?.i, gap, job: jobPanel ? currentJob : null, ask: askPanel })); } catch {} } };
});

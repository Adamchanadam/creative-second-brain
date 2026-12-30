  /* ── 中：主題地圖。著色程式、繪圖流程、星光大小、曲線、餘燼光全部取自知識星雲（建造時由模板剪入），這裏只決定「畫哪些星、鏡頭放哪裡」 ── */
  const sky = (() => {
    const space = $('.space'), canvas = $('#wd-sky'), catcher = $('.catch'), names = $('.names'), ring = $('.focus');
    const title = () => {
      $('.space h2').textContent = focus < 0 ? '主題地圖' : G[focus].title; $('.space>header p').textContent = !N.length ? '' : focus < 0 ? '每個星團是一個主題。按一個，全頁只看它。' : '每顆亮星是一篇文章。按一下看詳情。'; $('.back').hidden = focus < 0;
      $('.deep').href = sel ? star(sel) : focus >= 0 ? star(at.get(G[focus].id)) : OP + 'nebula.html';
      $('.key').replaceChildren(...[['', '未思考的文章'], ['used', '已思考'], ['split', '有分歧']].map(([c, t]) => el('li', {}, el('i', { className: 'mk ' + c }), t)));
    };
    if (!N.length) $('.space').append(el('div', { className: 'empty-map' }, el('p', { textContent: '存入後會在這裏顯示。' }), gb('save', '存入第一篇', '', () => openBar('save'))));
    const gl = new URLSearchParams(location.search).has('no-gpu') ? null : canvas.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'high-performance' });
    const none = () => { canvas.hidden = true; $('.nogl').hidden = false; $('.zoom').hidden = true; face($('.back'), 'back', '全部主題', '看回全部主題').onclick = () => setFocus(-1); face($('.deep'), 'star', '在知識星雲打開', '離開首頁，去知識星雲的同一位置'); aim = title; title(); return { hits: [], gpu: false }; };
    if (!gl) return none();
    const clamp = (x, a, b) => Math.max(a, Math.min(b, x)), lerp = (a, b, t) => a + (b - a) * t, ease = t => t * t * (3 - 2 * t);
    const FAR = 12.6, FOV = .9, VIOLET = { a: [.05, .42, .86], b: [.36, .16, .86], c: [.70, .12, .40], veil: [.022, .018, .060], base: [.002, .0025, .006] };   // 與星雲「紫藍星雲」色系相同
    const LINE = { tension: [1, .4, .3], limit: [.95, .51, .15], tradeoff: [.98, .78, .36], support: [.86, .9, .97], applies: [.62, .86, .92], origin: [1, .86, .55] }, ALPHA = { tension: .6, limit: .3, tradeoff: .45, support: .38, applies: .35, structural: .08, origin: .5 };
    const EMBER = [1, .52, .30], WARM = [1, .82, .5], GOLD = [1, .87, .64], ICE = [.46, .62, .98];
    const state = { reduced: calm, list: false, clock: 0, yaw: -.1, tyaw: -.1, pitch: .16, tpitch: .16, d: FAR, td: FAR, f: [0, 0, 0], tf: [0, 0, 0], mouse: [0, 0], ptr: [0, 0], att: 0, tint: [.4, .65, 1], vx: 0, vy: 0, energy: 0, near: 0 };
    /*NEBULA-CORE*/


    /* ── 玻璃：在同一渲染流程的最後一步，逐塊計算折射、色散、磨砂、邊緣反射及高光。只畫玻璃覆蓋的範圍 ── */
    const GVS = `attribute vec2 p;uniform vec4 q;uniform vec2 r;void main(){gl_Position=vec4((q.xy+(p*.5+.5)*q.zw)/r*2.-1.,0.,1.);}`;
    const GLS = `precision highp float;uniform sampler2D sharp,soft,deep;uniform vec2 r;uniform vec4 g,k,tint,l,m;
float sd(vec2 p){vec2 q=abs(p)-g.zw+k.x;return length(max(q,0.))+min(max(q.x,q.y),0.)-k.x;}
void main(){vec2 at=gl_FragCoord.xy,p=at-g.xy;float d=sd(p),s=m.w;
 if(d>.8){gl_FragColor=vec4(0.,0.,.012,.46*exp(-d/(11.*s))*l.w);return;}
 vec2 n=vec2(sd(p+vec2(1.,0.))-sd(p-vec2(1.,0.)),sd(p+vec2(0.,1.))-sd(p-vec2(0.,1.)));n/=max(length(n),1e-4);
 float t=clamp(-d/k.y,0.,1.),u=1.-t,bend=k.z*pow(u,1.75);
 /* 折射：邊緣像凸透鏡，把後面的景物拉彎；三原色彎曲程度不同，形成色散 */
 vec3 clear=vec3(texture2D(sharp,(at-n*bend*.84)/r).r,texture2D(sharp,(at-n*bend)/r).g,texture2D(sharp,(at-n*bend*1.2)/r).b);
 vec2 b=(at-n*bend)/r;vec3 mist=mix(texture2D(soft,b).rgb,texture2D(deep,b).rgb,k.w);
 vec3 c=mix(clear,mist,k.w*smoothstep(.05,.8,t));
 float y=dot(c,vec3(.3,.59,.11));c=max(vec3(0.),mix(vec3(y),c,1.45));
 c=mix(c,tint.rgb,tint.a);
 /* 厚度：受光邊之內有一條暗線 */
 c*=1.-.34*smoothstep(-7.*s,-3.2*s,d)*(1.-smoothstep(-3.2*s,-1.3*s,d));
 /* 反射：邊緣映出玻璃外面的氣體顏色 */
 c+=texture2D(deep,(at+n*(14.+34.*u)*s)/r).rgb*pow(u,3.)*(.22+.78*abs(dot(n,l.xy)))*1.05*l.z;
 /* 高光：向光一面最亮，對角亦有一道較弱的回光 */
 float face=dot(n,l.xy),rim=smoothstep(-1.55*s,-.5*s,d)*(1.-smoothstep(-.2*s,.8*s,d));
 c+=vec3(1.,.985,.96)*rim*(.055+1.45*pow(max(face,0.),4.6)+.8*pow(max(-face,0.),5.4))*l.z;
 c+=exp(d/(6.5*s))*(.015+.2*pow(max(face,0.),2.)+.07*pow(max(-face,0.),3.))*l.z;
 c+=vec3(.75,.88,1.)*m.z*.30*exp(-dot(at-m.xy,at-m.xy)/(2.*2600.*s*s));
 gl_FragColor=vec4(c,1.-smoothstep(-.6,.8,d));}`;
    const GRADE = `precision highp float;varying vec2 u;uniform sampler2D x;uniform vec2 r;uniform float seed;void main(){vec3 c=texture2D(x,u).rgb;float y=dot(c,vec3(.3,.59,.11));c=mix(vec3(y),c,.93);c=pow(c,vec3(1.52,1.56,1.44))*1.3;vec2 q=(u-.5)*vec2(1.05,1.15);c*=1.-.55*smoothstep(.22,.86,length(q));float n=fract(sin(dot(gl_FragCoord.xy+seed,vec2(12.9898,78.233)))*43758.5453);gl_FragColor=vec4(c+(n-.5)*.011,1.);}`;
    const gradeP = program(QVS, GRADE);
    /* 遠方銀河：一條極遠的星帶，只隨視角轉動，不隨鏡頭前後移動，與近星形成遠近視差 */
    const band = (() => { const o = []; for (let i = 0; i < 5200; i++) { const x = (seed(i * 3 + 1) - .5) * 25, g = (seed(i * 5 + 2) + seed(i * 7 + 3) + seed(i * 11 + 4) + seed(i * 23 + 9) - 2) * 1.0, knot = .75 + .55 * Math.sin(x * .55 + 1.2) + .3 * Math.sin(x * 1.7), warm = seed(i * 17 + 6), k = Math.pow(seed(i * 19 + 7), 5), y = g * (1.15 + .7 * Math.max(0, knot)) + Math.sin(x * .28) * .5, lane = Math.abs(y - .12 - .16 * Math.sin(x * 1.1)) < .14 ? .3 : 1, l = (.34 + .42 * Math.max(0, knot)) * lane * (.5 + .5 * warm); o.push(x, y, -11.5 + (seed(i * 29 + 8) - .5) * 1.5, l * (.84 + .16 * warm), l * (.86 + .04 * warm), l * (1.02 - .22 * warm), 15 + 62 * k); } return buffer(o); })();
    const veil7 = (() => { const o = []; for (let i = 0; i < 46; i++) { const x = (i / 45 - .5) * 25, knot = Math.max(0, .75 + .55 * Math.sin(x * .55 + 1.2)), c = seed(i * 31 + 4); o.push(x, Math.sin(x * .28) * .5 + (seed(i * 37 + 2) - .5) * .7, -11.6, .072 + .055 * c, .068 + .024 * c, .125 - .02 * c, 2300 + 1500 * knot); } return buffer(o); })();
    const glassP = program(GVS, GLS), solid = matchMedia('(prefers-reduced-transparency:reduce)').matches;
    /* 種類：[磨砂, 折射像素, 斜邊像素, 高光, 底色及濃度]。panel＝側欄；bar＝工具及導航；clear＝浮在星圖上的鈕；lens＝選中的水滴；mat＝內容層普通材質，沒有折射及高光 */
    const KIND7 = { mat: [1, 0, 1, .0, [.006, .007, .012], .72], panel: [.9, 52, 36, 1., [.007, .008, .014], .66], bar: [.34, 42, 22, 1.15, [.008, .009, .016], .42], field: [.7, 38, 20, 1., [.002, .003, .006], .66], clear: [.18, 44, 22, 1.25, [.006, .007, .013], .50], lens: [.06, 30, 19, 1.5, null, .44], tint: [.4, 30, 19, 1.35, null, .84] };
    const RANK = ['mat', 'panel', 'bar', 'field', 'clear', 'tint', 'lens']; let panes = [], toneAt = 0; const ink = document.createElement('canvas').getContext('2d', { willReadFrequently: true }), inks = new Map();
    const rgb = v => { v = v.trim() || '#fff'; if (!inks.has(v)) { ink.fillStyle = v; ink.fillRect(0, 0, 1, 1); inks.set(v, [...ink.getImageData(0, 0, 1, 1).data].slice(0, 3).map(x => x / 255)); } return inks.get(v); };
    const listPanes = () => { panes = [...document.querySelectorAll('[data-glass]')].map(e => ({ e, k: e.dataset.glass })).sort((a, b) => RANK.indexOf(a.k) - RANK.indexOf(b.k)); toneAt = 0; };
    const drawGlass = now => {
      if (state.reduced || now - toneAt > 160) { toneAt = now; for (const o of panes) { const c = getComputedStyle(o.e); o.show = c.visibility !== 'hidden' && !!o.e.getClientRects().length; o.rad = parseFloat(c.borderTopLeftRadius) || 0; o.tone = rgb(c.getPropertyValue('--t')); o.fill = +c.getPropertyValue('--fill') || 0; } }
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, canvas.width, canvas.height); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.useProgram(glassP); gl.bindBuffer(gl.ARRAY_BUFFER, quad); const a = attr(glassP, 'p'); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0); gl.enableVertexAttribArray(a);
      [['sharp', full], ['soft', fogA], ['deep', fogB]].forEach(([k, t], i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t.tex); gl.uniform1i(loc(glassP, k), i); }); gl.uniform2f(loc(glassP, 'r'), canvas.width, canvas.height);
      const R = canvas.getBoundingClientRect(), pt = state.point || [W * .3, -80];
      for (const o of panes) {
        if (!o.show) continue; const b = o.e.getBoundingClientRect(), w = b.width * DPR, h = b.height * DPR; if (w < 4 || h < 4) continue; const [frost, bend, bev, shine, base, dens] = KIND7[o.k], cx = (b.left - R.left + b.width / 2) * DPR, cy = canvas.height - (b.top - R.top + b.height / 2) * DPR, pad = 34 * DPR, hx = pt[0] - (b.left - R.left + b.width / 2), hy = -(pt[1] - (b.top - R.top + b.height / 2)), len = Math.hypot(hx, hy) || 1, near = pt[0] > b.left - R.left - 6 && pt[0] < b.right - R.left + 6 && pt[1] > b.top - R.top - 6 && pt[1] < b.bottom - R.top + 6;
        let lx = -.42 + .5 * hx / Math.max(420, len), ly = .86 + .3 * hy / Math.max(420, len); const ll = Math.hypot(lx, ly); lx /= ll; ly /= ll; o.hot = lerp(o.hot || 0, near && state.point ? 1 : 0, .16);
        const c = base || (o.k === 'lens' ? o.tone.map(x => .1 + x * .26) : o.tone), al = o.k === 'tint' ? (o.fill || dens) : dens, big = o.k === 'panel' || o.k === 'mat';
        gl.uniform4f(loc(glassP, 'q'), cx - w / 2 - pad, cy - h / 2 - pad, w + pad * 2, h + pad * 2); gl.uniform4f(loc(glassP, 'g'), cx, cy, w / 2, h / 2); gl.uniform4f(loc(glassP, 'k'), Math.min(o.rad * DPR, Math.min(w, h) / 2), Math.min(bev * DPR, Math.min(w, h) / 2), bend * DPR, frost); gl.uniform4f(loc(glassP, 'tint'), ...c, solid && !(o.k === 'tint' || o.k === 'lens') ? .95 : al); gl.uniform4f(loc(glassP, 'l'), lx, ly, shine, o.k === 'lens' ? .25 : big ? .8 : 1); gl.uniform4f(loc(glassP, 'm'), pt[0] * DPR, canvas.height - pt[1] * DPR, o.hot * (big ? .28 : 1), DPR);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      }
      gl.disable(gl.BLEND);
    };

    /* 尺寸：電腦版整頁一片星空，地圖中心對準中央窗口；手機版只在窗口內 */
    let W = 1, H = 1, DPR = 1, scene, extract, blurX, blurY, full, raw, half1, fogA, half2, fogB, gas, fine = 1, box = { x: 0, y: 0, w: 1, h: 1 }, fit = 1, wide = 1;
    const resize = () => {
      const r = space.getBoundingClientRect(), open = innerWidth > 1180; root.classList.toggle('open-sky', open); if (open !== (canvas.parentNode === root)) open ? root.prepend(canvas) : space.prepend(canvas);
      W = open ? innerWidth : r.width; H = open ? innerHeight : r.height; box = open ? { x: r.left, y: r.top, w: r.width, h: r.height } : { x: 0, y: 0, w: r.width, h: r.height };
      for (const t of [scene, extract, blurX, blurY, full, half1, fogA, half2, fogB, gas, raw]) if (t) { gl.deleteFramebuffer(t.f); gl.deleteTexture(t.tex); }
      DPR = Math.min(devicePixelRatio || 1, 1.5) * fine; canvas.width = Math.round(W * DPR); canvas.height = Math.round(H * DPR); scene = target(canvas.width, canvas.height); extract = target(Math.ceil(scene.w / 2), Math.ceil(scene.h / 2)); blurX = target(extract.w, extract.h); blurY = target(extract.w, extract.h); full = target(scene.w, scene.h); raw = target(scene.w, scene.h); gas = target(Math.ceil(scene.w / 2), Math.ceil(scene.h / 2)); const q = Math.ceil(scene.w / 4), v = Math.ceil(scene.h / 4); half1 = target(q, v); fogA = target(q, v); half2 = target(Math.ceil(q / 2), Math.ceil(v / 2)); fogB = target(half2.w, half2.h); toneAt = 0;
      const half = Math.tan(FOV / 2) * FAR; fit = Math.min((box.h / 2 - 48) / (H / 2) * half / 4.35, (box.w / 2 - 34) / (H / 2) * half / 5.5); wide = clamp((box.w / 2 - 74) / (H / 2) * half / fit / 4.75, 1, 1.7); spread();
    };
    const spread = () => { for (const g of G) g.p = [mid[0] + (g.p0[0] - mid[0]) * wide, g.p0[1], g.p0[2]]; for (const n of N) { const c = n.g >= 0 ? G[n.g].p0[0] : n.p[0]; n.o = [n.p[0] + (c - mid[0]) * (wide - 1), n.p[1], n.p[2]]; } };
    const matrix = () => { const p = perspective(FOV, W / H, .1, 100); p[0] *= fit; p[5] *= fit; p[8] = 1 - 2 * (box.x + box.w / 2) / W; p[9] = 2 * (box.y + box.h / 2 + 15) / H - 1; return mul(p, mul(translation(0, 0, -state.d), mul(rx(state.pitch + state.ptr[1] * .05), mul(ry(state.yaw + state.ptr[0] * .08), translation(...state.f.map(x => -x)))))); };
    const project = (p, m) => { const x = m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], y = m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15]; return { x: (x / w * .5 + .5) * W, y: (.5 - y / w * .5) * H, z: w }; };

    /* 主題：位置取自星雲；每個主題是一個會轉的星盤，粒子數隨文章數，金色部分是已用比例，餘燼光點是分歧數目 */
    const hash = (s, k) => { let h = 2166136261 ^ k; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 13; h = Math.imul(h, 1274126177); h ^= h >>> 16; return (h >>> 0) / 4294967296; };
    for (const g of G) {
      g.p = g.p0 = [0, 1, 2].map(i => g.all.reduce((s, n) => s + n.p[i], 0) / g.all.length); const far = g.all.map(n => Math.hypot(n.p[0] - g.p[0], n.p[1] - g.p[1], n.p[2] - g.p[2])).sort((a, b) => a - b); g.r = Math.max(.55, far[Math.floor(far.length * .85)] || .55);
      g.R = g.hub ? .42 + .14 * Math.sqrt(g.s.length) : .24; const inc = 1.02 + hash(g.id, 1) * .26, turn = (hash(g.id, 2) - .5) * 1.1, c = Math.cos(turn), s = Math.sin(turn); g.ux = [c, s, 0]; g.uy = [-s * Math.cos(inc), c * Math.cos(inc), Math.sin(inc)];
      const count = g.hub ? Math.min(420, 110 + g.s.length * 8) : 26; g.dust = Array.from({ length: count }, (_, i) => { const q = Math.pow(hash(g.id, i * 5 + 11), .62); return { a: hash(g.id, i * 5 + 7) * 6.2832, r: .3 + .7 * q, h: (hash(g.id, i * 5 + 13) - .5) * .13 * (1.25 - q), l: .4 + .6 * hash(g.id, i * 5 + 17), s: 4.2 + 7 * Math.pow(hash(g.id, i * 5 + 19), 3) }; });
      g.sparks = Array.from({ length: g.split }, (_, i) => ({ a: hash(g.id, i + 501) * 6.2832, r: .55 + .5 * hash(g.id, i + 601) }));
    }
    const mid = [0, 1, 2].map(i => { const v = G.length ? G.map(g => g.p0[i]) : N.map(n => n.p[i]); return v.length ? (Math.min(...v) + Math.max(...v)) / 2 : 0; });
    const onDisk = (g, r, a, h) => { const c = Math.cos(a) * r * g.R, s = Math.sin(a) * r * g.R; return [0, 1, 2].map(i => g.p[i] + g.ux[i] * c + g.uy[i] * s + (i === 1 ? h : i === 2 ? h * .4 : 0)); };
    const ways = []; for (const a of G) for (const b of G) if (b.g > a.g && links[a.g][b.g] >= 3) ways.push([a, b, links[a.g][b.g]]);
    const place = n => { if (state.reduced) return n.o; const t = state.clock * .001, h = n.k0; return [0, 1, 2].map(i => n.o[i] + .045 * (.6 * Math.sin(t * (.35 + .5 * seed(h * 7 + i)) + seed(h * 3 + i) * 6.28) + .4 * Math.sin(t * (.6 + .5 * seed(h * 11 + i)) + seed(h * 5 + i) * 6.28))); };
    const base = (() => { const type = {}, out = []; let cond = 0; for (const e of D.rel) { if (out.length >= 64) break; const f = e[2]; if (f === 'structural' || (type[e[3]] || 0) >= 20 || ((f === 'limit' || f === 'tension') && cond >= 8)) continue; type[e[3]] = (type[e[3]] || 0) + 1; if (f === 'limit' || f === 'tension') cond++; out.push(e); } return out; })();
    const shown = () => { if (sel) { const own = D.rel.filter(e => N[e[0]] === sel || N[e[1]] === sel).slice(0, 60); return focus < 0 ? base.concat(own) : D.rel.filter(e => N[e[0]].g === focus && N[e[1]].g === focus && e[2] !== 'structural').slice(0, 70).concat(own); } return focus < 0 ? base : D.rel.filter(e => N[e[0]].g === focus && N[e[1]].g === focus).slice(0, 96); };
    let edges = [];

    /* 名稱：與星雲同一款襯線主題名及星名；放不下便換位置，再放不下便不顯示 */
    const tags = new Map(), tag = (key, cls, kids, fn) => { let t = tags.get(key); if (!t) { t = el('button', { type: 'button', className: cls, tabIndex: -1, onclick: fn }, ...kids()); names.append(t); tags.set(key, t); t.w = 0; t.on = false; } return t; };
    let named = [], cores = [], keep = [], keepAt = 0; const put = (t, x, y, must) => { if (!t.w) { t.hidden = false; t.w = t.offsetWidth; t.h = t.offsetHeight; } const L = clamp(x, 6, Math.max(6, box.w - t.w - 6)), T = y, r = [L, T, L + t.w, T + t.h]; const clash = L2 => L2.some(o => r[0] < o[2] + 5 && r[2] > o[0] - 5 && r[1] < o[3] + 3 && r[3] > o[1] - 3); if (must === 2 && (clash(named) || T < 6 || T + t.h > box.h - 8)) return false; if (must === 1 && (clash(named) || clash(keep) || clash(cores) || T < 6 || T + t.h > box.h - 8)) return false; if (!must && (Math.abs(L - x) > 26 || T < 6 || T + t.h > box.h - 8 || taken.some(o => r[0] < o[2] + 5 && r[2] > o[0] - 5 && r[1] < o[3] + 3 && r[3] > o[1] - 3))) return false; taken.push(r); named.push(r); t.on = true; t.style.transform = 'translate(' + Math.round(L) + 'px,' + Math.round(T) + 'px)'; return true; };
    let taken = [], hits = [], hot = null, m = I(), zoomK = 1, rest = FAR, busy = 0;
    const lightOf = n => n.k === 't' || n.used && n.k === 's' ? GOLD : n.col;

    const build = () => {
      m = matrix(); hits = []; const core = [], halo = [], glow = [], disk = [], L = [], P = [], breath = i => 1 + Math.sin(state.clock * (.00038 + seed(i * 17) * .0008) + seed(i * 3) * 6.28) * .085, near = state.near, px = (v, z) => v * DPR * Math.max(1, z);
      const mates = sel ? sel.near : null;
      for (const g of G) {
        g.q = project(g.p, m); const q = g.q; if (q.z < .4) continue; const mine = focus === g.g, over = hot?.g0 === g.g, dim = focus < 0 ? 1 : mine ? 1 - .82 * near : 1 - .7 * near, k = dim * (over ? 1.5 : 1), unit = fit * H / 2 / Math.tan(FOV / 2) / q.z; g.px = g.R * unit;
        glow.push(...g.p, ...(g.hub ? [.30, .34, .92] : [.22, .36, .8]).map(x => x * k * (g.hub ? .17 : .09)), px(Math.min(280, g.px * 4.6), q.z));
        glow.push(...g.p, ...ICE.map(x => x * k * (g.hub ? .13 : .08)), px(Math.min(130, g.px * 1.7), q.z));
        const share = g.s.length ? g.used / g.s.length : 0, edge = -Math.PI / 2;
        for (const d of g.dust) { const a = d.a + (state.reduced ? 0 : state.clock * .00007 / Math.pow(d.r, 1.4)), turn = ((a - edge) / 6.2832 % 1 + 1) % 1, lit = turn < share, c = lit ? GOLD : ICE, b = k * d.l * (lit ? 1.25 : .62); disk.push(...onDisk(g, d.r, a, d.h), c[0] * b, c[1] * b, c[2] * b, px(d.s * (g.hub ? 1.15 : .8), q.z)); }
        for (const s of g.sparks) { const at = onDisk(g, s.r, s.a + (state.reduced ? 0 : state.clock * .00007), 0); disk.push(...at, 1.25 * k, .42 * k, .2 * k, px(15, q.z)); glow.push(...at, ...EMBER.map(x => x * .3 * k), px(26, q.z)); }
        core.push(...g.p, .95 * k, 1 * k, 1.15 * k, px(g.hub ? 13 + 1.7 * Math.sqrt(g.s.length) : 10, q.z)); halo.push(...g.p, ...ICE.map(x => x * k * .55), px(g.hub ? 38 + 5 * Math.sqrt(g.s.length) : 24, q.z));
        if (focus < 0 || !mine) hits.push({ x: q.x - box.x, y: q.y - box.y, r: focus < 0 ? Math.max(24, g.px * .95) : 24, g0: g.g });
      }
      const calm8 = focus >= 0 ? 1 - near * (1 - clamp(G[focus].all.length / 190, .34, 1)) : 1;
      for (const n of N) {
        const at = place(n), q = project(at, m); n.at = at; n.q2 = q; if (q.z < .4) continue; const on = n === sel, hov = hot?.n === n, mate = mates?.has(n), mine = focus < 0 || n.g === focus, art = n.k !== 'c';
        const lead = art || n.main && focus >= 0 || n.split && focus >= 0, strength = (on || hov ? 1.5 : mate ? 1 : focus < 0 ? (art ? .5 : .26) : mine ? (lead ? (sel ? .62 : .8) : .24) : .1) * breath(n.k0), c = lightOf(n), grow = 1 + .5 * Math.log1p(n.deg) / 4, size = (on ? 110 : hov ? 84 : n.k === 't' ? 64 : art ? 38 + 30 * near : lead || mate ? 54 * grow : 30), haloS = (on ? 380 : hov ? 245 : lead || mate ? (n.k === 't' ? 210 : art ? 92 + 62 * near : 150) : 0);
        core.push(...at, c[0] * strength, c[1] * strength, c[2] * strength, Math.min(size * DPR, px(24, q.z))); if (haloS) halo.push(...at, ...c.map(x => x * strength * calm8 * (on || hov ? 1 : .6)), Math.min(haloS * DPR, px(76, q.z)));
        if (n.split && (focus < 0 ? on || mate : mine || mate)) glow.push(...at, ...EMBER.map(x => x * calm8 * (on || hov ? .6 : .3)), Math.min(300 * DPR, px(80, q.z)));
        if (n.k === 't' || art && n.used && focus >= 0 && mine) glow.push(...at, ...WARM.map(x => x * calm8 * .24 * Math.min(1, strength)), Math.min(420 * DPR, px(84, q.z)));
        if (n.lone || focus >= 0 && mine && (art || n.split || n.main) || mate && sel && focus >= 0) hits.push({ x: q.x - box.x, y: q.y - box.y, r: 17, n });
      }
      /* 線：同一條立體曲線及顏色；限制是虛線 */
      const vein = (a, b, k, color, alpha, dash) => { let prev = curve(a, b, 0, k); for (let j = 1; j <= 24; j++) { const p = curve(a, b, j / 24, k), al = dash && j % 3 === 0 ? alpha * .1 : alpha; L.push(...prev, ...color, al, ...p, ...color, al); prev = p; } };
      const run = (a, b, k, color, t, size, gain) => { for (let j = 0; j < 6; j++) { const u = t - j * .011; if (u > 0 && u < 1) P.push(...curve(a, b, u, k), ...color.map(x => x * gain * (j ? .55 * (1 - j / 6) : 1)), (size - j * size * .08) * DPR); } };
      edges.forEach((e, k) => { const a = N[e[0]], b = N[e[1]], own = sel && (a === sel || b === sel), hov = hot?.n && (a === hot.n || b === hot.n), f = e[2], al = (ALPHA[f] ?? .08) * (own || hov ? 1.25 : focus < 0 ? .38 : sel ? .3 : .6); vein(a.at, b.at, k, LINE[f] || b.col, own && f === 'structural' ? .26 : Math.min(.85, al), f === 'limit'); if (!state.reduced && (own || k % 5 === 0)) run(a.at, b.at, k, LINE[f] || b.col, (state.clock * (.000035 + seed(k * 19) * .00009) + k * .127) % 1, 30, own ? .9 : .5); });
      if (near < 1) ways.forEach(([a, b, c], k) => { const lit = hot && (hot.g0 === a.g || hot.g0 === b.g), col = lit ? [1, .84, .52] : [.56, .70, 1], al = (1 - near) * (.09 + .34 * Math.min(1, c / 110)) * (lit ? 2.1 : 1); vein(a.p, b.p, k, col, al); if (c > 30) for (const o of [.016, -.016]) vein(a.p.map((v, i) => v + (i === 1 ? o : 0)), b.p.map((v, i) => v + (i === 1 ? o : 0)), k, col, al * .6); if (!state.reduced) for (let i = 0; i < Math.min(4, 1 + c / 50); i++) run(a.p, b.p, k, col, (state.clock * (.00005 + seed(k * 7 + i) * .00005) + seed(k + i * 9)) % 1, 34, (1 - near) * (lit ? 1.1 : .6)); });
      upload(nodeBuf, core.concat(disk)); upload(haloBuf, halo); upload(glowBuf, glow); upload(lineBuf, L); upload(pulseBuf, P); return [core.length / 7, disk.length / 7, halo.length / 7, glow.length / 7, L.length / 7, P.length / 7];
    };

    const label = () => {
      taken = []; named = []; cores = []; for (const t of tags.values()) t.on = false; const zone = q => [q.x - box.x, q.y - box.y], now7 = performance.now(); if (now7 - keepAt > 400) { keepAt = now7; const s = space.getBoundingClientRect(); keep = [...space.querySelectorAll('header h2,header p,.ctl .gb,.zoom,.key li')].filter(e => e.offsetParent).map(e => { const r = e.getBoundingClientRect(); return [r.left - s.left - 4, r.top - s.top - 2, r.right - s.left + 4, r.bottom - s.top + 2]; }); } taken.push(...keep);
      const slim = box.h < 460; const starTag = n => tag(n.i, 'star ' + (n.k === 't' ? 'thought' : n.k === 'c' ? 'idea' : ''), () => [el('small', { textContent: n.split ? '有分歧' : n.k === 'c' ? '概念' : n.k === 't' ? '思考紀錄' : n.used ? '文章，已思考' : '文章，未思考' }), el('span', { textContent: short(n.t, 26) })], () => pick(n));
      const byStar = (n, must) => { const t = starTag(n), [x, y] = zone(n.q2); t.classList.toggle('selected', n === sel); if (!t.w) { t.hidden = false; t.w = t.offsetWidth; t.h = t.offsetHeight; } return [[x + 15, y - t.h / 2], [x - 15 - t.w, y - t.h / 2], [x - t.w / 2, y + 16], [x - t.w / 2, y - 16 - t.h], [x + 12, y + 12], [x + 12, y - 12 - t.h]].some(p => put(t, p[0], p[1])) || must && put(t, x + 15, y - t.h / 2, true); };
      if (focus < 0) { for (const g of G) if (g.hub && g.q.z > .4) { const [x, y] = zone(g.q), r = g.px * .5; taken.push([x - g.px * .7, y - r, x + g.px * .7, y + r]); cores.push([x - 17, y - 13, x + 17, y + 13]); } if (sel?.q2) { const [x, y] = zone(sel.q2); taken.push([x - 16, y - 16, x + 16, y + 16]); } }
      for (const g of [...G].sort((a, b) => b.hub - a.hub || b.s.length - a.s.length)) {
        if (focus === g.g || g.q.z < .4) continue; const [x, y] = zone(g.q); if (x < 0 || x > box.w || y < 20 || y > box.h - 10 || focus >= 0 && !g.hub) continue;
        const t = tag('g' + g.g, 'gname ' + (g.hub ? 'main' : 'sub'), () => [el('span', { textContent: short(g.title, g.hub ? 18 : 13) }), ...(g.hub ? [el('small', {}, el('b', { textContent: g.s.length }), ' 篇', el('i', { className: 'mk used' }), '已思考 ' + g.used, el('i', { className: 'mk split' }), '分歧 ' + g.split)] : [])], () => setFocus(g.g)); t.classList.toggle('hot', hot?.g0 === g.g); if (g.hub && t.slim !== slim) { t.slim = slim; t.classList.toggle('slim', slim); t.w = 0; } t.style.opacity = focus < 0 ? 1 : .55 * state.near;
        if (!t.w) { t.hidden = false; t.w = t.offsetWidth; t.h = t.offsetHeight; } const d = focus < 0 ? g.px * (g.hub ? .56 : .3) + 8 : 6;
        [[x - t.w / 2, y + d], [x - t.w / 2, y - d - t.h], [x + g.px + 8, y - t.h / 2], [x - g.px - 8 - t.w, y - t.h / 2], [x - t.w * .15, y + d], [x - t.w * .85, y + d], [x - t.w * .15, y - d - t.h], [x - t.w * .85, y - d - t.h], ...[22, 44].flatMap(k => [[x - t.w / 2, y + d + k], [x - t.w / 2, y - d - t.h - k], [x - t.w * .85, y + d + k], [x - t.w * .15, y + d + k]])].some(p => put(t, p[0], p[1])) || g.hub && focus < 0 && ([0, 24, 48, 72, 96].flatMap(k => [0, -46, 46, -92, 92].flatMap(s => [[x - t.w / 2 + s, y + d + k], [x - t.w / 2 + s, y - d - t.h - k]])).some((p, i, all) => put(t, p[0], p[1], 1)) || [0, 24, 48, 72, 96, 120].flatMap(k => [0, -60, 60, -110, 110].flatMap(s => [[x - t.w / 2 + s, y + d + k], [x - t.w / 2 + s, y - d - t.h - k]])).some(p => put(t, p[0], p[1], 2)) || put(t, x - t.w / 2, y + d, true));
      }
      if (sel?.q2 && sel.q2.z > .4) { const [x, y] = zone(sel.q2); if (x > 0 && x < box.w && y > 0 && y < box.h) byStar(sel, focus >= 0); }
      if (hot?.n && hot.n !== sel) byStar(hot.n, true);
      if (focus >= 0 && state.near > .6) { const g = G[focus]; let c = 0; for (const n of g.names) { if (c >= (box.w < 500 ? 5 : 11)) break; if (n === sel || n === hot?.n || !n.q2 || n.q2.z < .4) continue; const [x, y] = zone(n.q2); if (x < 12 || x > box.w - 12 || y < 56 || y > box.h - 44) continue; if (byStar(n)) c++; } }
      for (const t of tags.values()) if (t.hidden === t.on) t.hidden = !t.on;
      const show = sel?.q2 && sel.q2.z > .4; ring.style.opacity = show ? .85 : 0; if (show) { const [x, y] = zone(sel.q2), d = clamp(620 / sel.q2.z, 44, 110); ring.style.width = ring.style.height = d + 'px'; ring.style.transform = 'translate(' + (x - d / 2) + 'px,' + (y - d / 2) + 'px)'; }
    };

    const render = () => {
      const [nc, nd, nh, ng, nl, np] = build(); updateMeteors(state.clock);
      const tex = (p, k, t, i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t.tex); gl.uniform1i(loc(p, k), i); };
      pass(nebula, gas, () => { const u = (k, ...v) => gl['uniform' + v.length + 'f'](loc(nebula, k), ...v); for (const k in VIOLET) gl.uniform3fv(loc(nebula, 'palette_' + k), VIOLET[k]); u('r', scene.w, scene.h); u('par', state.yaw * .36 + state.ptr[0] * .045, -state.pitch * .27 + state.ptr[1] * .045); u('t', state.clock * .001); u('depth', (state.d - FAR) / FAR); u('attention', state.att * .35); u('ambient', .1); u('seedOffset', SEED); u('approach', clamp((FAR / state.d - 1) / 3, 0, 1)); u('energy', state.energy * .45); gl.uniform3fv(loc(nebula, 'tint'), state.tint); });
      pass(blur, scene, () => { tex(blur, 'x', gas, 0); gl.uniform2f(loc(blur, 'd'), 0, 0); });
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE); drawPoints(stars, starData.length / 7, .40, m); { const far = mul(perspective(FOV, W / H, .1, 100), mul(translation(0, .9, 0), mul(rx(state.pitch * .3), mul(ry(state.yaw * .3), I())))); const z = I(), t = .36; z[0] = Math.cos(t); z[1] = Math.sin(t); z[4] = -Math.sin(t); z[5] = Math.cos(t); const mz = mul(far, z); if (W > 900) drawPoints(veil7, 46, 1, mz, glowProgram); drawPoints(band, 5200, .35, mz); } if (W > 600) for (const [a, b] of [[2.1, .5], [4.2, -.6]]) drawPoints(stars, starData.length / 7, .40, mul(m, mul(rx(b), ry(a)))); drawLines(meteorBuf, meteorCount, m); drawPoints(meteorHeads, headCount, 1.7, m); drawLines(lineBuf, nl, m); drawPoints(pulseBuf, np, 1.3, m); drawPoints(haloBuf, nh, 1.13, m); drawPoints(glowBuf, ng, 1, m, glowProgram); drawPoints(nodeBuf, nc + nd, .3, m); gl.disable(gl.BLEND);
      pass(bright, extract, () => { tex(bright, 'x', scene, 0); gl.uniform1f(loc(bright, 'cut'), .20); });
      for (const [to, from, x, y] of [[blurX, extract, 2.7 / extract.w, 0], [blurY, blurX, 0, 2.7 / extract.h]]) pass(blur, to, () => { tex(blur, 'x', from, 0); gl.uniform2f(loc(blur, 'd'), x, y); });
      pass(composite, raw, () => { tex(composite, 'scene', scene, 0); tex(composite, 'bloom', blurY, 1); gl.uniform1f(loc(composite, 'bloomStrength'), 1.6 + state.att * .15 + clamp((FAR / state.d - 1) / 3, 0, 1) * .35 + state.energy * .12); });
      pass(gradeP, full, () => { tex(gradeP, 'x', raw, 0); gl.uniform1f(loc(gradeP, 'seed'), state.reduced ? 0 : Math.floor(state.clock / 90) % 64); });
      const soften = (to, from, x, y) => pass(blur, to, () => { tex(blur, 'x', from, 0); gl.uniform2f(loc(blur, 'd'), x, y); });
      soften(half1, full, 1.1 / half1.w, 0); soften(fogA, half1, 0, 1.1 / half1.h); soften(half2, fogA, 1.7 / half2.w, 0); soften(fogB, half2, 0, 1.7 / half2.h); soften(half2, fogB, 2.6 / half2.w, 0); soften(fogB, half2, 0, 2.6 / half2.h); soften(null, full, 0, 0);
      drawGlass(performance.now()); label();
    };
    const SEED = +(new URLSearchParams(location.search).get('seed') || 151); let raf = 0, last = 0, on = true, slow = 16, count = 0;
    const step = dt => {
      const s = state.reduced ? 1 : 1 - Math.exp(-dt / 155), z = state.reduced ? 1 : 1 - Math.exp(-dt / 230); if (!state.reduced) { state.clock += dt; state.energy *= Math.exp(-dt / 700); if (!drag) { state.tyaw = clamp(state.tyaw + state.vx * dt, -1.2, 1.2); state.tpitch = clamp(state.tpitch + state.vy * dt, -.7, .9); state.vx *= Math.exp(-dt / 190); state.vy *= Math.exp(-dt / 190); } }
      const sway = state.reduced ? 0 : Math.sin(state.clock * .00011) * .07; state.yaw = lerp(state.yaw, state.tyaw + sway, s); state.pitch = lerp(state.pitch, state.tpitch, s); state.d = lerp(state.d, state.td, z); state.f = state.f.map((v, i) => lerp(v, state.tf[i], z)); state.ptr = state.ptr.map((v, i) => lerp(v, state.reduced ? 0 : state.mouse[i], s)); state.att = lerp(state.att, focus >= 0 ? 1 : 0, z); state.near = lerp(state.near, focus >= 0 ? 1 : 0, z); if (state.near > .995) state.near = 1; if (state.near < .005) state.near = 0;
      const c = sel ? sel.col : [.4, .65, 1]; state.tint = state.tint.map((v, i) => lerp(v, c[i], z));
    };
    const tick = t => { raf = 0; if (!on || document.hidden) return; raf = requestAnimationFrame(tick); if (t - last < 15) return; const gap = t - last, dt = Math.min(50, gap); last = t; slow = lerp(slow, Math.min(gap, 80), .06); if (++count > 70 && slow > 26 && fine > .5) { fine = Math.max(.5, fine * .82); count = 0; slow = 16; resize(); } step(dt); render(); };
    const kick = () => { if (state.reduced) { step(16); render(); } else if (!raf && on && !document.hidden) raf = requestAnimationFrame(tick); };
    for (const g of G) { const c = g.all.filter(n => n.k === 'c').sort((a, b) => b.w - a.w), main = c.slice(0, 8); main.forEach(n => { n.main = true; }); g.names = [...new Set([...g.all.filter(n => n.split).sort((a, b) => b.w - a.w).slice(0, 6), ...main, ...g.s.sort(recent).slice(0, 6)])]; }
    aim = jump => {
      title(); edges = shown(); if (focus < 0) { state.tf = G.length ? [mid[0], mid[1], 0] : [...mid]; rest = FAR; } else { const g = G[focus]; state.tf = [...g.p]; rest = clamp(g.r * 3.1, 2.6, 8.2); } state.td = clamp(rest * zoomK, 1.6, 17); state.energy = Math.min(1, state.energy + .5); if (jump) { resize(); state.f = [...state.tf]; state.d = state.td; } kick();
    };

    /* 操作：與星雲相同的拖動、慣性及縮放 */
    let drag = null; const spot = e => { const r = space.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }, seek = p => { let best = 1e9, h = null; for (const o of hits) { const d = Math.hypot(o.x - p[0], o.y - p[1]); if (d < o.r && d < best) { best = d; h = o; } } return h; };
    const point = h => { if ((h?.n || h?.g0) !== (hot?.n || hot?.g0) || !h !== !hot) { hot = h; if (state.reduced) kick(); } catcher.style.cursor = drag?.moved ? 'grabbing' : h ? 'pointer' : 'grab'; };
    catcher.addEventListener('pointerdown', e => { const p = spot(e); drag = { p, last: p, t: performance.now(), moved: false }; state.vx = state.vy = 0; if (e.pointerType === 'mouse') catcher.setPointerCapture(e.pointerId); });
    catcher.addEventListener('pointermove', e => { const p = spot(e); state.mouse = [p[0] / box.w * 2 - 1, p[1] / box.h * 2 - 1]; if (drag) { if (Math.hypot(p[0] - drag.p[0], p[1] - drag.p[1]) > 5) drag.moved = true; if (drag.moved) { const dx = p[0] - drag.last[0], dy = p[1] - drag.last[1], now = performance.now(), gap = Math.max(8, now - drag.t); state.tyaw = clamp(state.tyaw + dx * .0045, -1.2, 1.2); state.tpitch = clamp(state.tpitch + dy * .0035, -.7, .9); state.vx = clamp(dx * .0045 / gap, -.003, .003); state.vy = clamp(dy * .0035 / gap, -.002, .002); drag.last = p; drag.t = now; if (state.reduced) { state.vx = state.vy = 0; kick(); } } } point(drag?.moved ? null : seek(p)); });
    catcher.addEventListener('pointerup', e => { const moved = drag?.moved; drag = null; if (moved) return; const h = seek(spot(e)); if (!h) return; if (h.g0 != null) setFocus(h.g0); else pick(h.n); });
    for (const k of ['pointerleave', 'pointercancel']) catcher.addEventListener(k, () => { state.mouse = [0, 0]; drag = null; point(null); });
    names.addEventListener('pointerover', e => { const t = e.target.closest('.gname'); if (t) for (const [k, v] of tags) if (v === t) hot = { g0: +k.slice(1) }; }); names.addEventListener('pointerout', () => { hot = null; });
    const zoom = k => { zoomK = clamp(zoomK * k, .4, 1.5); state.td = clamp(rest * zoomK, 1.6, 17); state.energy = Math.min(1, state.energy + .25); kick(); };
    face($('.back'), 'back', '全部主題', '看回全部主題').onclick = () => setFocus(-1); face($('.deep'), 'star', '在知識星雲打開', '離開首頁，去知識星雲的同一位置');
    for (const [k, icon, tip, fn] of [['out', 'minus', '拉遠', () => zoom(1.25)], ['in', 'plus', '拉近', () => zoom(.8)], ['reset', 'target', '還原鏡頭', () => { zoomK = 1; state.tyaw = -.1; state.tpitch = .16; aim(); }]]) face($('[data-z=' + k + ']'), icon, '', tip).onclick = fn;
    space.addEventListener('wheel', e => { if (phone()) return; e.preventDefault(); zoom(Math.exp(e.deltaY * .0011)); }, { passive: false });
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); on = false; none(); });
    new ResizeObserver(() => { resize(); for (const t of tags.values()) t.w = 0; kick(); }).observe(space); addEventListener('resize', () => { resize(); kick(); }); new IntersectionObserver(es => { on = es[0].isIntersecting; kick(); }).observe(space); document.addEventListener('visibilitychange', kick);
    addEventListener('pointermove', e => { if (e.pointerType !== 'mouse') return; const r = canvas.getBoundingClientRect(); state.point = [e.clientX - r.left, e.clientY - r.top]; }, { passive: true }); document.addEventListener('pointerleave', () => { state.point = null; });
    listPanes(); resize();
    return { listPanes, kick, get fine() { return fine; }, get hits() { return hits; }, gpu: true, reset() { zoomK = 1; } };
  })();


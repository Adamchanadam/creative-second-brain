/* This script is part of every reading page. The article audit reads the whole page, so no placeholder text such as an empty pair of brackets may stand here. */
function searchNodes(nodes, query) {
 const q=query.trim().toLowerCase(), groups={s:Array(),t:Array(),c:Array()};
 if(!q){for(const k of ['s','t'])groups[k]=nodes.filter(n=>n.k===k&&n.d).sort((a,b)=>b.d.localeCompare(a.d)).slice(0,k==='s'?5:3);return groups;}
 for(const n of nodes){const title=(n.t||'').toLowerCase(),summary=(n.c||'').toLowerCase();
  if(!groups[n.k]||(!title.includes(q)&&!summary.includes(q)))continue;
  const score=(n.i||'').toLowerCase()===q?10:title.startsWith(q)?5:title.includes(q)?4:1;groups[n.k].push({n,score});}
 for(const k of Object.keys(groups))groups[k]=groups[k].sort((a,b)=>b.score-a.score||a.n.t.localeCompare(b.n.t)).map(x=>x.n);
 return groups;
}
function isSearchShortcut(e, active){return e.key==='/'&&!e.isComposing&&e.keyCode!==229&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!/^(INPUT|TEXTAREA|SELECT)$/.test(active?.tagName||'')&&!active?.isContentEditable;}
if(typeof module!=='undefined'&&module.exports)module.exports={searchNodes,isSearchShortcut};
if(typeof document!=='undefined')(()=>{
 const root=document.documentElement,ns='creative-brain-reader:',nebula=root.dataset.brainVisual==='nebula';
 const reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches||document.querySelector('#motion')?.getAttribute('aria-pressed')==='true';
 const read=k=>{try{return JSON.parse(sessionStorage.getItem(ns+k)||'null')}catch{return null}};
 const save=(k,v)=>{try{sessionStorage.setItem(ns+k,JSON.stringify(v))}catch{}};
 const palette=read('palette');if(['violet','aurora','rose','amber'].includes(palette))root.dataset.readerPalette=palette;
 const travel=read('travel');save('travel',null);if(travel&&travel.to===location.pathname+location.search&&Date.now()-travel.time<12000&&!reduced()){
  root.dataset.passageTone=travel.tone;root.classList.add('passage-in');
 }
 const ready=()=>{
  setTimeout(()=>root.classList.remove('passage-in'),240);
  const select=document.querySelector('#nebula-palette');
  if(select){if(palette&&select.value!==palette){select.value=palette;select.dispatchEvent(new Event('change',{bubbles:true}));}
   select.addEventListener('change',()=>{save('palette',select.value);root.dataset.readerPalette=select.value;});
  }
  const back=read('reader');
  if(nebula&&back){const u=new URL(back.path,location.href),dir=location.pathname.slice(0,location.pathname.lastIndexOf('/')+1);if(u.origin===location.origin&&u.pathname.startsWith(dir)&&u.pathname.endsWith('.html')){const a=document.querySelector('#catalog-link');if(a){a.href=u.href;a.hidden=false;}}}
  if(!nebula&&back&&back.path===location.pathname+location.search){requestAnimationFrame(()=>requestAnimationFrame(()=>scrollTo(0,back.y)));}
 };
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',ready,{once:true});else ready();
 let leaving=false;
 document.addEventListener('click',event=>{
  const a=event.target.closest('a[href]');if(!a||event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey||a.download||a.target==='_blank')return;
  const url=new URL(a.href,location.href);if(url.origin!==location.origin||url.hash||url.protocol!==location.protocol)return;
  const into=/\/nebula\.html$/.test(url.pathname);if(!into&&!nebula)return;
  if(!into&&(!url.pathname.startsWith(location.pathname.slice(0,location.pathname.lastIndexOf('/')+1))||!url.pathname.endsWith('.html')))return;
  if(into&&root.dataset.brainVisual==='reader')save('reader',{path:location.pathname+location.search,y:scrollY});
  if(into&&root.dataset.brainVisual!=='reader')save('reader',null);
  if(reduced())return;
  event.preventDefault();if(leaving)return;leaving=true;
  save('travel',{to:url.pathname+url.search,tone:'dark',time:Date.now()});root.dataset.passageTone='dark';root.classList.add('passage-out');
  setTimeout(()=>location.assign(url.href),150);
 });
 addEventListener('pageshow',()=>{leaving=false;root.classList.remove('passage-out');});
})();

if(typeof document!=='undefined')(()=>{
 const ready=()=>{
  const shell=document.querySelector('[data-brain-shell="site"]');if(!shell)return;
  const tools=shell.querySelector('.fs-tools'),make=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el;};
  const icon=(button,path,label)=>{const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'),shape=document.createElementNS('http://www.w3.org/2000/svg','path');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('fill','none');svg.setAttribute('stroke','currentColor');svg.setAttribute('stroke-width','1.7');svg.setAttribute('stroke-linecap','round');svg.setAttribute('stroke-linejoin','round');svg.setAttribute('aria-hidden','true');shape.setAttribute('d',path);svg.append(shape);button.append(svg,make('span','',label));button.setAttribute('aria-label',label);};
  const button=make('button','fs-ib fs-ib--search');icon(button,'M17 17l4 4 M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0','搜尋');button.append(make('kbd','','/'));button.type='button';button.setAttribute('aria-haspopup','dialog');tools.append(button);
  const main=document.querySelector('main'),heads=main?[...main.querySelectorAll('h2')].filter(h=>h.offsetParent!==null&&!h.closest('.result')):Array();
  if(heads.length>=3){const toc=make('button','fs-ib'),pop=make('div','fs-pop');icon(toc,'M4 6h2 M9 6h11 M4 12h2 M9 12h11 M4 18h2 M9 18h11','目錄');toc.type='button';toc.setAttribute('aria-expanded','false');pop.hidden=true;
   for(const h of heads){const a=make('a','',h.textContent.trim());a.href='#';a.addEventListener('click',e=>{e.preventDefault();h.scrollIntoView();pop.hidden=true;toc.setAttribute('aria-expanded','false');});pop.append(a);}
   toc.addEventListener('click',()=>{pop.hidden=!pop.hidden;toc.setAttribute('aria-expanded',String(!pop.hidden));});pop.addEventListener('keydown',e=>{if(e.key==='Escape'){pop.hidden=true;toc.setAttribute('aria-expanded','false');toc.focus();}});tools.prepend(toc);document.body.append(pop);
   const progress=make('div','fs-progress');document.body.append(progress);const update=()=>{const max=document.documentElement.scrollHeight-innerHeight;progress.style.transform='scaleX('+(max>0?Math.min(1,scrollY/max):0)+')';};addEventListener('scroll',update,{passive:true});update();}
  const dialog=make('div','brain-search-dialog');dialog.hidden=true;dialog.setAttribute('role','dialog');dialog.setAttribute('aria-modal','true');dialog.setAttribute('aria-label','搜尋全站');
  const box=make('div','brain-search-box'),input=make('input'),list=make('div','brain-search-list');input.type='search';input.placeholder='找文章、思考紀錄或概念';input.setAttribute('aria-label','搜尋全站');box.append(input,list);dialog.append(box);document.body.append(dialog);
  let loaded=false,loading=false,rows=Array(),selected=0,previous=null;
  const base=new URL('.',new URL(shell.dataset.search,location.href));
  const mark=(el,value,q)=>{const t=String(value||''),at=q?t.toLowerCase().indexOf(q):-1;if(at<0){el.textContent=t;return;}el.append(t.slice(0,at),make('mark','',t.slice(at,at+q.length)),t.slice(at+q.length));};
  const render=()=>{list.replaceChildren();rows=Array();if(!loaded){list.textContent='正在載入搜尋資料…';return;}if(!window.BRAIN_SEARCH?.nodes){const p=make('p','','搜尋資料未能讀取，請使用');const a=make('a','','知識成果目錄');a.href=shell.dataset.catalog;p.append(a,'。');list.append(p);return;}
   const q=input.value.trim().toLowerCase(),groups=searchNodes(window.BRAIN_SEARCH.nodes,q),names={s:'來源文章',t:'思考紀錄',c:'概念'};
   for(const k of ['s','t','c']){const entries=groups[k];if(!entries.length)continue;list.append(make('h2','',names[k]+' · '+entries.length));
    for(const n of entries.slice(0,20)){const wrap=make('div','brain-search-row'),a=make('a'),title=make('b'),summary=make('small');mark(title,n.t,q);mark(summary,n.c,q);a.href=k==='c'||!n.h?new URL(shell.dataset.nebula,location.href).href+'?star='+encodeURIComponent(n.i):new URL(n.h,base).href;a.append(title,summary);wrap.append(a);rows.push(a);
     if(k!=='c'){const star=make('a','brain-search-star','在知識星雲打開');star.href=new URL(shell.dataset.nebula,location.href).href+'?star='+encodeURIComponent(n.i);wrap.append(star);}list.append(wrap);}}
   if(!rows.length)list.append(make('p','','找不到符合的結果。'));selected=0;};
  const open=()=>{if(!dialog.hidden)return;previous=document.activeElement;dialog.hidden=false;input.focus();if(loaded){render();return;}if(loading)return;loading=true;render();const script=document.createElement('script');script.src=shell.dataset.search;script.onload=()=>{loaded=true;loading=false;render();};script.onerror=()=>{loaded=true;loading=false;render();};document.head.append(script);};
  const close=()=>{dialog.hidden=true;previous?.focus();};button.addEventListener('click',open);input.addEventListener('input',e=>{if(!e.isComposing)render();});input.addEventListener('compositionend',render);dialog.addEventListener('click',e=>{if(e.target===dialog)close();});
  dialog.addEventListener('keydown',e=>{if(e.isComposing||e.keyCode===229)return;if(e.key==='Escape'){e.preventDefault();close();}else if((e.key==='ArrowDown'||e.key==='ArrowUp')&&rows.length){e.preventDefault();selected=(selected+(e.key==='ArrowDown'?1:rows.length-1))%rows.length;rows[selected].focus();}else if(e.key==='Enter'&&document.activeElement===input&&rows[selected]){e.preventDefault();rows[selected].click();}else if(e.key==='Tab'){const f=[input,...list.querySelectorAll('a[href]')],i=f.indexOf(document.activeElement);if((e.shiftKey&&i<=0)||(!e.shiftKey&&i===f.length-1)){e.preventDefault();f[e.shiftKey?f.length-1:0].focus();}}});
  document.addEventListener('keydown',e=>{if(isSearchShortcut(e,document.activeElement)){e.preventDefault();open();}});
 };if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',ready,{once:true});else ready();
})();

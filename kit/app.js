// Director's Desk UI. State lives in files; this page only renders them and writes notes.
const $ = (s) => document.querySelector(s);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const tc = (s) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`;
const KIND = { note: '批注', edit: '改文字', render: '请求重渲' };

const S = { view:'review', films:[], notes:[], pps:14 };
const video = $('#video');
const fps = () => S.tl?.fps ?? 30;
const frameNow = () => Math.max(0,Math.min((S.tl?.duration||1)-1,Math.round(video.currentTime * fps())));
const paused = () => video.paused;
const togglePlay = () => video.paused ? video.play().catch(()=>{}) : video.pause();
const api = async (path,opt) => {
  const response = await fetch(path, opt);
  if (!response.ok) throw Error('无法读取本地记录');
  return response.json();
};
const setPlayIcon = (playing) => { $('#play').replaceChildren(icon(playing ? 'pause' : 'play')); };
function readHash() { const [f, c] = decodeURIComponent(location.hash.slice(1)).split('/'); return { f, c }; }
function go(filmId, comp) { location.hash = encodeURIComponent(filmId) + (comp ? '/' + encodeURIComponent(comp) : ''); }
window.addEventListener('hashchange', route);
const icon = (name) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); const u = document.createElementNS('http://www.w3.org/2000/svg', 'use'); u.setAttribute('href', '#i-' + name); s.append(u); return s; };
const closed = new Set(JSON.parse(localStore('desk.closed') ?? '[]'));
function localStore(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } }
function renderLib() {
  const q = $('#q').value.trim().toLowerCase();
  const nav = $('#films'); nav.textContent = '';
  const groups=[...new Set(S.films.map(f=>f.group))];
  for (const g of groups) {
    const films = S.films.filter((f) => f.group === g && (!q || (f.title + f.id).toLowerCase().includes(q)));
    if (!films.length) continue;
    const isClosed = closed.has(g) && !q;
    const head = el('div', 'row grp');
    head.append(icon('folder'), el('span', 't', g));
    head.onclick = () => { isClosed ? closed.delete(g) : closed.add(g); localStore('desk.closed', JSON.stringify([...closed])); renderLib(); };
    nav.append(head);
    if (isClosed) continue;
    for (const f of films) {
      const a = el('a', 'row film' + (f.id === S.film?.id ? ' on' : ''));
      a.append(icon('film'), el('span', 't', f.title));
      const open = S.notes.filter((n) => n.film === f.id && n.status !== 'done').length;
      if (open) a.append(el('span', 'badge', String(open)));
      a.href = '#' + encodeURIComponent(f.id);
      a.title = f.title;
      nav.append(a);
    }
  }
}
$('#q').addEventListener('input', renderLib);

function renderProgress() {
  const on = !!S.proj?.hasPipeline;
  $('#progress-box').style.display = on ? 'block' : 'none';
  if (!on) return;
  const box = $('#steps'); box.textContent = '';
  for (const st of S.proj.steps) {
    const d = el('div', 'step ' + st.state);
    const det = el('span', 'd', st.detail.includes('/') && !/^\d/.test(st.detail) ? st.detail.split('/').pop() : st.detail); det.title = st.detail;
    d.append(el('span', 'ic', st.state === 'done' ? '✓' : st.state === 'partial' ? '◐' : '○'), el('span', 'l', st.label), det);
    box.append(d);
  }
  const act = $('#activity'); act.textContent = '';
  if (!S.proj.activity.length) act.append(el('div', 'dim', '还没有动态'));
  for (const a of [...S.proj.activity].reverse()) {
    const d = el('div');
    d.append(el('time', null, new Date(a.ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })), document.createTextNode(a.text));
    act.append(d);
  }
}
function renderViews() {
  if(S.view==='review')pv.pause();
  const has = { review: true, media: !!S.proj?.media, takes: !!S.proj?.takes };
  if (!has[S.view]) S.view = 'review';
  document.querySelectorAll('#views button').forEach((b) => { b.style.display = has[b.dataset.view] ? '' : 'none'; b.classList.toggle('on', b.dataset.view === S.view); });
  $('#views').style.display = has.media || has.takes ? '' : 'none';
  document.querySelector('main').classList.toggle('pane', S.view !== 'review');
  if (S.view !== 'review') { video.pause();  renderPane(); }
}
document.querySelectorAll('#views button').forEach((b) => (b.onclick = () => { S.view = b.dataset.view; renderViews(); }));

const pv = $('#pv');
let segEnd = null;
const fileUrl = (p) => p.split('/').map(encodeURIComponent).join('/');
function playSeg(play, start = 0, end = null, cap = '') {
  const url = fileUrl(play);
  segEnd = end;
  const go = () => { pv.currentTime = start; pv.play().catch(() => {}); };
  if (pv.dataset.src !== url) { pv.dataset.src = url; pv.src = url; pv.addEventListener('loadedmetadata', go, { once: true }); } else go();
  $('#pv-cap').textContent = cap;
}
pv.addEventListener('timeupdate', () => { if (segEnd != null && pv.currentTime >= segEnd) { pv.pause(); segEnd = null; } });
const mmss = (s) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`;

const seekFrame = (f) => { f = Math.max(0, f); if (!S.cut?.render || !S.tl.duration) return; f=Math.min(S.tl.duration-1,f); video.currentTime = f / fps() + 0.001; tick(); };
$('#play').onclick = togglePlay;
$('#to-start').onclick = () => seekFrame(0);
const zoomBy = (d) => { const z = $('#zoom'); z.value = Math.min(+z.max, Math.max(+z.min, +z.value * d)); z.dispatchEvent(new Event('input')); };
$('#zoom-in').onclick = () => zoomBy(1.4);
$('#zoom-out').onclick = () => zoomBy(1 / 1.4);
for (const [btn, cls] of [['#toggle-lib', 'no-lib'], ['#toggle-side', 'no-side']]) {
  if (localStore('desk.' + cls) === '1') document.body.classList.add(cls);
  $(btn).onclick = () => { document.body.classList.toggle(cls); localStore('desk.' + cls, document.body.classList.contains(cls) ? '1' : '0'); };
}
$('#back').onclick = () => seekFrame(frameNow() - 1);
$('#fwd').onclick = () => seekFrame(frameNow() + 1);
$('#rate').onchange = () => (video.playbackRate = Number($('#rate').value));
video.addEventListener('play', () => setPlayIcon(true));
video.addEventListener('pause', () => setPlayIcon(false));
document.addEventListener('keydown', (e) => {
  if (e.target.closest('input, textarea, select') || !S.cut?.render || S.view!=='review') return;
  if (e.code === 'Space') { e.preventDefault(); $('#play').click(); }
  if (e.code === 'Home') { e.preventDefault(); seekFrame(0); }
  if (e.code === 'ArrowLeft') { e.preventDefault(); seekFrame(frameNow() - (e.shiftKey ? fps() : 1)); }
  if (e.code === 'ArrowRight') { e.preventDefault(); seekFrame(frameNow() + (e.shiftKey ? fps() : 1)); }
  if (e.key === 'n') { e.preventDefault(); $('#text').focus(); }
});

/* ───────── timeline ───────── */
const px = (f) => (f / fps()) * S.pps;

function renderTimeline() {
  const tr = $('#tracks'), lab = $('#labels');
  tr.querySelectorAll(':scope > :not(#playhead)').forEach((n) => n.remove());
  lab.textContent = '';
  if (S.tl.empty) { tr.style.width = ''; tr.append(el('div', 'tl-empty', S.tl.error ? `时间线读不出来：${S.tl.error}` : '还没有时间线。剪辑决策表或时间线生成后会出现在这里。')); return; }
  tr.style.width = px(S.tl.duration) + 40 + 'px';
  const ruler = el('div', 'ruler');
  const step = S.pps >= 60 ? 2 : S.pps >= 24 ? 5 : S.pps >= 11 ? 10 : 30;
  const stamp = (x) => `${String(Math.floor(x / 60)).padStart(2, '0')}:${String(x % 60).padStart(2, '0')}.00`;
  for (let x = 0; x <= S.tl.duration / fps(); x += step) { const m = el('span', null, stamp(x)); m.style.left = x * S.pps + 'px'; ruler.append(m); }
  const minor = step / 5;
  for (let x = minor; x <= S.tl.duration / fps(); x += minor) { if (Math.abs(x / step - Math.round(x / step)) < 1e-6) continue; const t = el('i'); t.style.left = x * S.pps + 'px'; ruler.append(t); }
  tr.append(ruler);
  for (const t of S.tl.tracks) {
    lab.append(el('div', null, t.label));
    const row = el('div', 'row');
    if (t.ticks) for (const f of t.ticks) { const k = el('div', 'tick'); k.style.left = px(f) + 'px'; row.append(k); }
    for (const it of t.items ?? []) {
      const d = el('div', `it ${t.id}`, it.text ? `${it.label} ${it.text}` : it.label);
      d.style.left = px(it.from) + 'px'; d.style.width = Math.max(2, px(it.to - it.from) - 1) + 'px';
      d.title = `${it.label} · ${tc(it.from / fps())}–${tc(it.to / fps())}${it.text ? '\n' + it.text : ''}`;
      d.dataset.key = t.id + ':' + it.id;
      d.onclick = (e) => { e.stopPropagation(); select(t, it); seekFrame(it.from); };
      row.append(d);
    }
    tr.append(row);
  }
  lab.append(el('div', null, '批注'));
  const pins = el('div', 'row'); pins.id = 'pins'; tr.append(pins);
  renderPins(); markSel(); tick();
}
$('#tracks').addEventListener('click', (e) => {
  const x = e.clientX - $('#tracks').getBoundingClientRect().left;
  seekFrame(Math.round((x / S.pps) * fps()));
});
$('#zoom').addEventListener('input', () => { const f = frameNow(); S.pps = Number($('#zoom').value); if (S.tl && !S.tl.error) renderTimeline(); seekFrame(f); });

function select(track, item) { S.sel = { track: track.id, item }; renderSel(); markSel(); }
function markSel() { document.querySelectorAll('.it.on').forEach((n) => n.classList.remove('on')); if (S.sel) document.querySelector(`[data-key="${CSS.escape(S.sel.track + ':' + S.sel.item.id)}"]`)?.classList.add('on'); }
function renderSel() {
  const box = $('#sel'); box.textContent = '';
  if (!S.sel) { box.textContent = '点时间线上的一句台词或一个段落'; return; }
  const it = S.sel.item;
  box.append(el('div', null, `${it.label} · ${tc(it.from / fps())} → ${tc(it.to / fps())} · 帧 ${it.from}–${it.to-1}`));
  if (it.text) box.append(el('div', 'txt', it.text));
  if (document.querySelector('input[name=kind]:checked').value === 'edit' && it.text && !$('#text').value) $('#text').value = it.text;
}

function tick() {
  const f = frameNow();
  const F = fps(), sec = Math.floor(f / F);
  $('#tc-main').textContent = `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}.${String(f % F).padStart(2, '0')}`;
  $('#tc-frame').textContent = f;
  const ph = $('#playhead'); if (ph) ph.style.left = px(f) + 'px';
  if (!paused()) { const sc = $('#scroll'); const x = px(f); if (x < sc.scrollLeft || x > sc.scrollLeft + sc.clientWidth - 40) sc.scrollLeft = x - 80; }
}
(function loop() { if (!video.paused) tick(); requestAnimationFrame(loop); })();
video.addEventListener('seeked', tick);

/* ───────── notes ───────── */
function lineAt(f) { return S.tl?.tracks?.find((t) => t.id === 'lines')?.items.find((l) => f >= l.from && f < l.to); }
function renderNotes() {
  const list = S.notes.filter((n) => n.film === S.film?.id).reverse();
  $('#ncount').textContent = list.length ? `${list.filter((n) => n.status !== 'done').length} 条待处理 / 共 ${list.length}` : '';
  const box = $('#notes'); box.textContent = '';
  if (!list.length) box.append(el('div', 'dim', '还没有批注'));
  for (const n of list) {
    const d = el('div', 'note' + (n.status === 'done' ? ' done' : ''));
    const h = el('div', 'h');
    h.append(el('span', 'k', KIND[n.kind] ?? n.kind));
    const at = el('a', null, `第${n.version}版 ${tc(n.time)}`); at.onclick = () => { if (n.comp !== S.cut.comp) { S.pending=n; go(n.film,n.comp); } else seekFrame(n.frame); };
    h.append(at);
    h.append(el('span', 'st', n.status === 'done' ? '✓ 已处理' : n.delivered ? '代理已读' : '待处理'));
    d.append(h);
    if (n.line) d.append(el('div', 'dim', `${n.line}「${n.lineText}」`));
    d.append(el('div', null, n.text));
    if (n.reply) d.append(el('div', 'reply', n.reply));
    const acts = el('div', 'acts');
    const b = el('button', null, n.status === 'done' ? '重新打开' : '撤回');
    b.onclick = async () => { await saveNote('notes/' + n.id, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ status: n.status === 'done' ? 'open' : 'withdrawn' }) }); };
    acts.append(b); d.append(acts);
    box.append(d);
  }
}
function renderPins() {
  const row = $('#pins'); if (!row) return; row.textContent = '';
  for (const n of S.notes.filter((x) => x.film === S.film?.id && x.comp === S.cut?.comp)) {
    const p = el('div', 'pin' + (n.status === 'done' ? ' done' : ''));
    p.style.left = px(n.frame) + 'px'; p.title = `${KIND[n.kind]}：${n.text}${n.reply ? '\n↳ ' + n.reply : ''}`;
    p.onclick = (e) => { e.stopPropagation(); seekFrame(n.frame); };
    row.append(p);
  }
}


// Adapter for the local SUVA Video Editor job journal.
const label = j => (j.kind==='export'?'导出 · ':'')+'第 '+j.version+' 版';
const phase = j => j.error?'中断 · '+j.stage:j.stage+(j.status==='running'?' '+j.progress+'%':'');
function library(data) {
  const groups=new Map();
  for(const j of data.jobs) {
    if(!groups.has(j.work)) groups.set(j.work,[]);
    const render=j.files?.length ? j.id+'/'+j.files[0] : null;
    groups.get(j.work).push({...j,render,label:label(j),comp:'t'+j.id});
  }
  S.films=Array.from(groups,([name,cuts])=>({
    title:name,id:'f'+cuts.at(-1).id,cuts,
    selected:data.works.find(w=>w.name===name).selected,
    group:['running','waiting'].includes(cuts[0].status)?'制作中':cuts[0].error?'需要关注':'作品'
  }));
  notes(data.notes);
}

function notes(rows) {
  S.notes=rows.map(n=>({...n,film:S.films.find(f=>f.title===n.work)?.id,comp:'t'+n.task,time:n.frame/30}));
}
function renderHeader(){
  const j=S.cut;
  $('#title').textContent=S.film.title;
  const tabs=$('#cuts'); tabs.replaceChildren();
  for(const c of S.film.cuts) {
    const b=el('button',c.comp===j.comp?'on':'',c.label);
    b.title=c.request+' · '+phase(c);
    b.onclick=()=>go(S.film.id,c.comp);
    tabs.append(b);
    if(c.comp===j.comp)tabs.scrollLeft=Math.max(0,b.offsetLeft-tabs.offsetLeft-50);
  }
  $('#phase').textContent=phase(j);
  $('#brief').textContent=j.request;
  $('#meter').replaceChildren();
  if(j.status==='running') {
    const bar=el('progress');bar.max=100;bar.value=j.progress;$('#meter').append(bar);
  }
  const meta=$('#meta');meta.replaceChildren();
  const kv=(k,v)=>meta.append(el('dt',null,k),el('dd',null,v));
  kv('版本',j.label+(j.version===S.film.selected?' · 当前选版':''));
  if(j.base && j.kind==='edit')kv('来源','第 '+j.base+' 版');
  if(j.render) {
    kv('文件','任务-'+String(j.id).padStart(4,'0')+'/'+j.files[0]);
    kv('规格',j.size.join(' × ')+' · 30 fps');
    kv('时长',Number(j.seconds.toFixed(3))+' 秒');
    if(j.models)kv('三维模型',j.models+' 枚戒指 · OBJ');
    if(j.score)kv('原创配乐',({pulse:'电子',velvet:'电钢琴',air:'氛围'})[j.score.style]+' · '+j.score.bpm+' BPM');
  } else kv('状态',j.error||j.stage);
  const links=$('#links');links.replaceChildren();
  for(const name of j.files||[]) {
    if(name==='timeline.json')continue;
    const a=el('a',null,{'preview.mp4':'保存预览','export.mp4':'保存成片','check.jpg':'关键画面','captions.srt':'字幕'}[name]);
    a.href=j.id+'/'+name;a.download=j.work+'-v'+j.version+'-'+name;
    links.append(a);
  }
  $('#qc-box').hidden=!j.render;
  $('#inspect').hidden=!j.render;
  $('#mode').textContent=j.render?(j.kind==='export'?'导出':'成片'):'制作';
  $('#empty').style.display=j.render?'none':'block';
  $('#empty').textContent=j.error||phase(j);
  for(const b of document.querySelectorAll('#transport button,#rate')) b.disabled=!j.render;
}
function renderQc(){
  const box=$('#qc');box.replaceChildren();
  for(const [value,text] of [['通过','完整解码'],[S.tl.duration,'视频帧数'],['H.264','编码'],[S.tl.audio?'AAC':'无音轨','声音']]){
    const d=el('div',text==='完整解码'?'m ok':'m',text);d.prepend(el('b',null,value));box.append(d);
  }
}

function renderPane(){
  const list=$('#pane-list');list.replaceChildren();
  const play=it=>playSeg(S.cut.render,it.from/30,it.to/30,it.text||it.label);
  if(S.view==='media'){
    list.append(el('div','list-head','点击一行回看成片中使用的片段。原件保留在本地。'));
    const table=el('table','media'),head=el('tr');
    for(const h of ['文件','原片起点','成片位置','时长','画面']) head.append(el('th',null,h));
    table.append(head);
    for(const it of S.proj.media){
      const row=el('tr');
      for(const v of [it.label,mmss(it.start),mmss(it.from/30),mmss((it.to-it.from)/30),it.fit==='cover'?'裁满':'适配'])row.append(el('td',null,v));
      row.onclick=()=>play(it);table.append(row);
    }
    list.append(table);
  }else{
    for(const [idx,it] of S.proj.takes.entries()){
      const d=el('div','sent'),chips=el('div','chips');
      d.append(el('div','sid',it.label),el('div','stext',it.text));
      const chip=el('button','chip pick',mmss(it.from/30)+' – '+mmss(it.to/30));
      chip.onclick=()=>play(it); chips.append(chip);
      for(const c of (S.proj.media||[]).filter(c=>c.from<it.to&&c.to>it.from)){
        const match=el('button','chip',c.label); match.onclick=()=>play(c); chips.append(match);
      }
      d.append(chips);list.append(d);
    }
  }
}

let navigation=0;
async function route(){
  const token=++navigation;
  const {f,c}=readHash();
  const film=S.films.find(x=>x.id===f)||S.films[0];
  if(!film){
    $('#empty').style.display='block';
    $('#side-body').hidden=true;
    $('#views').style.display='none';
    $('#cuts').hidden=true;
    return;
  }
  $('#side-body').hidden=false;$('#cuts').hidden=false;
  const cut=film.cuts.find(x=>x.comp===c)||film.cuts[0];
  const changed=S.cut?.id!==cut.id || S.cut?.render!==cut.render;
  if(changed){
    if(S.cut)drafts.set(S.cut.id,$('#text').value);
    $('#text').value=drafts.get(cut.id)||'';$('#err').textContent='';
    S.view='review';S.sel=null;
    video.pause();pv.pause();pv.removeAttribute('src');delete pv.dataset.src;pv.load();$('#pv-cap').textContent='选择下方一行预览';
    video.removeAttribute('src');video.load();
    S.tl={empty:true,tracks:[],duration:0};
    S.proj={};renderViews();renderSel();renderTimeline();$('#qc').replaceChildren();
    $('#scroll').scrollLeft=0;$('#side-body').scrollTop=0;
  }
  S.film=film;S.cut=cut;
  S.proj.hasPipeline=true;
  S.proj.activity=cut.events.map(([time,text])=>({ts:time*1000,text}));
  const step=cut.progress>=100?4:cut.progress>=91?3:cut.progress>=10?2:cut.progress>=1?1:0;
  S.proj.steps=['需求与编排','准备工程',cut.kind==='export'?'核对成片':'渲染','完整解码与抽帧'].map((label,i)=>({
    label,state:i<step?'done':i===step?'partial':'todo',detail:i<step?'已完成':i===step?(cut.error?'中断':phase(cut)):''
  }));
  renderLib();renderHeader();renderProgress();renderNotes();renderPins();
  if(cut.render && (changed||S.tl.empty)){
    const tl=await api('review/'+cut.id);
    if(token!==navigation)return;
    S.tl=tl;
    S.proj.media=tl.hasClips?tl.tracks[0].items:null;
    const lines=tl.tracks.flatMap(t=>t.items.filter(it=>it.text)).sort((a,b)=>a.from-b.from);
    S.proj.takes=lines.length?lines:null;
    S.pps=Math.max(4,Math.min(80,Math.floor(($('#scroll').clientWidth-40)*30/tl.duration)));
    $('#zoom').value=S.pps;
    renderTimeline();renderViews();renderQc();
    video.src=cut.render;video.playbackRate=Number($('#rate').value);
    if(S.pending?.task===cut.id){seekFrame(S.pending.frame);S.pending=null;}
  }
}
const drafts=new Map();
video.onerror=()=>{if(video.hasAttribute('src')){$('#empty').style.display='block';$('#empty').textContent='视频加载失败，请在对话中重新导出。'}};
$('#scroll').onscroll=()=>$('#labels').scrollTop=$('#scroll').scrollTop;
document.querySelectorAll('input[name=kind]').forEach(r=>r.onchange=()=>{
  $('#text').placeholder=r.value==='edit'?'输入替换后的文字':r.value==='render'?'要重渲什么？':'例如：字幕挡住了主体';
  if(r.value==='edit'&&!$('#text').value)$('#text').value=S.sel?.item?.text||lineAt(frameNow())?.text||'';
});
async function saveNote(url,opt){
  try{
    const rows=await api(url,opt);
    if(rows.error)throw Error(rows.error);
    notes(rows);renderNotes();renderPins();renderLib();
    return true;
  }catch(e){$('#err').textContent=e.message;return false}
}
$('#send').onclick=async()=>{
  const task=S.cut.id, text=$('#text').value.trim();
  const kind=document.querySelector('input[name=kind]:checked').value;
  if(!text){$('#err').textContent='先写点什么';return}
  $('#send').disabled=true;
  const saved=await saveNote('notes',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({task,frame:frameNow(),kind,text})});
  $('#send').disabled=false;
  if(saved&&S.cut.id===task){$('#err').textContent='';$('#text').value=''}
};
let last='', newest=0;
async function sync(){
  try{
    const data=await api('state'),key=JSON.stringify(data);
    if(key!==last){
      if(newest && data.jobs[0]?.id>newest)history.replaceState(null,'',location.pathname);
      newest=data.jobs[0]?.id||0;
      library(data);await route();last=key;
    }
    $('#conn').className='conn on';$('#conn').title='本机已连接';
  }catch(e){$('#conn').className='conn';$('#conn').title='正在重连，可在对话中说“打开导演台”';}
  setTimeout(sync,500);
}
sync();

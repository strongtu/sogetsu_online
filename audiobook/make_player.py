# -*- coding: utf-8 -*-
"""Build a self-contained player + per-chapter transcript reader page."""
import os, json, re

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(ROOT, "..", "site", "audiobook"))

chapters = json.load(open(os.path.join(ROOT, "work", "text", "chapters.json"), encoding="utf-8"))

# prefix is relative to site/audiobook/, where index.html lives.
VOICES = [
    {"id": "yunjian", "name": "云健", "desc": "男中音", "prefix": "云健/",
     "state": os.path.join(ROOT, "work", "yunjian", "state.json")},
    {"id": "xiaoxiao", "name": "晓晓", "desc": "女声", "prefix": "晓晓/",
     "state": os.path.join(ROOT, "work", "xiaoxiao", "state.json")},
]


def load_units(path):
    if not os.path.exists(path):
        return {}
    return json.load(open(path, encoding="utf-8")).get("units", {})


states = {v["id"]: load_units(v["state"]) for v in VOICES}

HEAD_RE = re.compile(r"^\s*(?:【[^】]+】|第[一二三四五六七八九十百]+[章节篇]|[一二三四五六七八九十]+[、·．.]|\d+[．.、])")
END_RE = re.compile(r"[。！？；：]")


def segments(text):
    out = []
    for raw in text.split("\n"):
        p = raw.strip()
        if not p:
            continue
        is_h = (bool(HEAD_RE.match(p)) and len(p) <= 60) or (len(p) <= 22 and not END_RE.search(p))
        out.append({"k": "h" if is_h else "p", "t": p})
    return out


tracks = []
for bi, (book, chs) in enumerate(chapters.items(), 1):
    for ch in chs:
        for u in ch["units"]:
            tracks.append({
                "bi": bi, "i": u["index"], "book": book,
                "file": "%s_有声版/%s" % (book, u["file"]),
                "chapter": u["chapter"], "part": u["part"], "total": u["parts_total"],
                "label": u["label"], "chars": u["chars"],
                "dur": {v["id"]: states[v["id"]].get(u["file"], {}).get("duration", 0) for v in VOICES},
                "segs": segments(u["text"]),
            })

voices_json = json.dumps(
    [{"id": v["id"], "name": v["name"], "desc": v["desc"], "prefix": v["prefix"]} for v in VOICES],
    ensure_ascii=False, separators=(",", ":"))
data_json = json.dumps(tracks, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>智慧读本 · 有声读物</title>
<style>
  :root{--bg:#f6f2e9;--card:#fffdf8;--ink:#2f2a24;--sub:#8a7d6b;--line:#e6ddcc;--accent:#8a5a3b;--accent-soft:#f0e4d6;--fs:17px}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);font-family:"PingFang SC","Microsoft YaHei",system-ui,sans-serif;padding-bottom:150px}
  .wrap{max-width:960px;margin:0 auto;padding:28px 20px 20px}
  .readingview{max-width:760px}
  h1{font-size:24px;font-weight:600;letter-spacing:.06em;margin:0 0 6px}
  .lead{color:var(--sub);font-size:13px;line-height:1.8;margin-bottom:22px}
  .tabs{display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap}
  .tab{padding:8px 18px;border:1px solid var(--line);background:var(--card);border-radius:20px;cursor:pointer;font-size:14px;color:var(--sub)}
  .tab.on{background:var(--accent);border-color:var(--accent);color:#fff}
  .list{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
  .row{display:flex;align-items:center;gap:14px;padding:11px 16px;border-bottom:1px solid var(--line);cursor:pointer;font-size:14px}
  .row:last-child{border-bottom:0}
  .row:hover{background:var(--accent-soft)}
  .row.on{background:var(--accent-soft);box-shadow:inset 3px 0 0 var(--accent)}
  .num{color:var(--sub);font-variant-numeric:tabular-nums;width:34px;flex:none;font-size:12px}
  .tt{flex:1;min-width:0}
  .tt b{font-weight:600}
  .tt span{display:block;color:var(--sub);font-size:12px;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .meta{color:var(--sub);font-size:12px;font-variant-numeric:tabular-nums;flex:none}
  .go{color:var(--accent);font-size:12px;flex:none;opacity:.75}
  .mini{border:1px solid var(--line);background:var(--card);border-radius:50%;width:28px;height:28px;padding:0;flex:none;font-size:11px;color:var(--accent)}
  /* --- transcript sub-page --- */
  .crumb{display:flex;align-items:center;gap:12px;font-size:13px;color:var(--sub);margin-bottom:20px}
  .crumb button{padding:5px 12px}
  .doc-head{border-bottom:1px solid var(--line);padding-bottom:18px;margin-bottom:26px}
  .doc-head h1{font-size:26px;line-height:1.45}
  .doc-head h1 small{font-size:14px;font-weight:400;color:var(--sub);margin-left:10px}
  .doc-meta{color:var(--sub);font-size:12px;line-height:1.9;margin-top:8px}
  .doc-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:16px}
  button{background:var(--accent-soft);border:1px solid var(--line);border-radius:8px;color:var(--ink);padding:7px 14px;cursor:pointer;font-size:13px;font-family:inherit}
  button:hover{border-color:var(--accent)}
  button.primary{background:var(--accent);color:#fff;border-color:var(--accent);min-width:74px}
  button.on{background:var(--accent);color:#fff;border-color:var(--accent)}
  article{font-size:var(--fs);line-height:2.05;letter-spacing:.02em}
  .seg{transition:background .3s,box-shadow .3s;border-radius:6px;padding:2px 10px;margin:2px -10px;cursor:pointer}
  .seg:hover{background:rgba(138,90,59,.06)}
  .seg.p{text-indent:2em;margin-bottom:.85em}
  .seg.h{text-indent:0;font-weight:600;color:var(--accent);margin:1.7em 0 .8em;text-align:center;letter-spacing:.08em}
  .seg.reading{background:#f3e3cd;box-shadow:inset 3px 0 0 var(--accent)}
  .partmark{text-align:center;color:var(--sub);font-size:13px;letter-spacing:.12em;margin:34px 0 18px;border-top:1px dashed var(--line);padding-top:18px}
  .doc-foot{margin-top:38px;padding-top:18px;border-top:1px solid var(--line);display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
  .hint{color:var(--sub);font-size:12px;line-height:1.8;margin-top:14px}
  /* --- bottom player --- */
  .bar{position:fixed;left:0;right:0;bottom:0;background:var(--card);border-top:1px solid var(--line);padding:12px 20px 14px;box-shadow:0 -6px 24px rgba(80,60,40,.08)}
  .barinner{max-width:960px;margin:0 auto}
  .now{display:flex;justify-content:space-between;font-size:13px;margin-bottom:8px;gap:12px}
  .now b{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .now span{color:var(--sub);flex:none}
  .ctl{display:flex;align-items:center;gap:12px}
  input[type=range]{flex:1;accent-color:var(--accent);min-width:80px}
  .time{font-size:12px;color:var(--sub);font-variant-numeric:tabular-nums;width:88px;text-align:right;flex:none}
  select{border:1px solid var(--line);background:var(--card);border-radius:8px;padding:6px;font-size:12px;color:var(--ink)}
  .tip{color:var(--sub);font-size:12px;margin-top:8px}
  #voicebar{padding:18px 20px 0}
  .voices{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
  .voices .lab{font-size:13px;color:var(--sub);margin-right:4px}
  @media (max-width:600px){.row .meta{display:none}.wrap{padding:18px 14px 20px}.doc-head h1{font-size:22px}}
</style>
</head>
<body>
<div class="wrap" id="voicebar">
  <div class="voices" id="voices"></div>
</div>
<div class="wrap" id="viewList">
  <h1>智慧读本 · 有声读物</h1>
  <div class="lead">可在上方切换音色：云健（男中音）或晓晓（女声）。<b>点击任意章节进入文字稿子页面</b>，可边听边看；点行尾 ▶ 则直接播放。播放页支持连播，长篇按小节分段。</div>
  <div class="tabs" id="tabs"></div>
  <div class="list" id="list"></div>
</div>

<div class="wrap readingview" id="viewDetail" hidden>
  <div class="crumb"><button id="back">← 返回目录</button><span id="crumb"></span></div>
  <div class="doc-head">
    <h1 id="docTitle"></h1>
    <div class="doc-meta" id="docMeta"></div>
    <div class="doc-actions">
      <button class="primary" id="playThis">▶ 播放本段</button>
      <button id="btnFollow" class="on">跟听高亮：开</button>
      <button id="btnWhole">整篇文字</button>
      <button id="fsDown" title="缩小字号">A−</button>
      <button id="fsUp" title="放大字号">A+</button>
    </div>
    <div class="hint">点击任意段落可跳到对应语音位置（按字数估算，误差数秒）；开启跟听后，朗读到哪段会自动高亮并滚动。</div>
  </div>
  <article id="doc"></article>
  <div class="doc-foot">
    <button id="prevDoc">← 上一段</button>
    <button id="nextDoc">下一段 →</button>
  </div>
</div>

<div class="bar">
  <div class="barinner">
    <div class="now"><b id="nowtitle">未选择</b><span id="nowbook"></span></div>
    <div class="ctl">
      <button id="prev">上一首</button>
      <button class="primary" id="play">播放</button>
      <button id="next">下一首</button>
      <span class="time" id="time">0:00 / 0:00</span>
    </div>
    <input type="range" id="seek" min="0" max="100" value="0" step="0.1" style="width:100%;margin-top:10px">
    <div class="tip">
      连播 <input type="checkbox" id="auto" checked> &nbsp;·&nbsp;
      倍速 <select id="rate"><option value="0.8">0.8×</option><option value="0.9">0.9×</option><option value="1" selected>1.0×</option><option value="1.1">1.1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option></select>
      &nbsp;·&nbsp; 空格播放/暂停，← → 切曲，Esc 返回目录
    </div>
  </div>
</div>
<audio id="audio" preload="none"></audio>
<script>
const voices = __VOICES__;
const tracks = __DATA__;
const books = [...new Set(tracks.map(t=>t.book))];
const $ = id => document.getElementById(id);
const audio = $('audio');
let voiceId = voices[0].id;
let tabBook = books[0], playBi = -1, playIdx = -1;
let detail = null, whole = false, follow = true, fs = 17;
let docSegs = [], lastHi = -1, userScrollUntil = 0;

const fmt = s => { s=Math.max(0,Math.floor(s||0)); return Math.floor(s/60)+':'+String(s%60).padStart(2,'0'); };
const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const of = bi => tracks.filter(t=>t.bi===bi);
const byI = (bi,i) => tracks.find(t=>t.bi===bi && t.i===i);
const idxOf = t => of(t.bi).findIndex(x=>x.i===t.i);
const curTrack = () => playBi<0 ? null : of(playBi)[playIdx];
const trackName = t => t.chapter + (t.total>1 ? ' · 第'+t.part+'段' : '');
const voiceMeta = () => voices.find(v=>v.id===voiceId) || voices[0];
const voiceLabel = () => voiceMeta().name;
const fileOf = t => (voiceMeta().prefix || '') + t.file;
const durOf = t => (t.dur && t.dur[voiceId]) || 0;
function timedSegs(u){
  const segs = u.segs.map(s=>({k:s.k,t:s.t}));
  const dur = durOf(u);
  const bodyChunks = Math.max(1, Math.ceil((u.chars||1)/1000));
  const start = 4.5;
  const spoken = Math.max(1, dur - start - 0.26 * Math.max(0, bodyChunks - 1));
  const total = segs.reduce((a,s)=>a+s.t.length,0) || 1;
  let acc = start;
  segs.forEach(s=>{
    s.st = Math.round(acc*100)/100;
    acc += spoken * s.t.length / total;
    s.en = Math.round(acc*100)/100;
  });
  return segs;
}
function renderVoices(){
  $('voices').innerHTML = '<span class="lab">音色</span>' + voices.map(v=>
    `<button type="button" data-v="${v.id}" class="${v.id===voiceId?'on':''}">${esc(v.name)} · ${esc(v.desc)}</button>`).join('');
  $('voices').querySelectorAll('button').forEach(b=>b.onclick=()=>setVoice(b.dataset.v));
}
function setVoice(id){
  if(id===voiceId || !voices.some(v=>v.id===id)) return;
  const wasPlaying = !audio.paused && !!audio.src;
  const ratio = (audio.duration && isFinite(audio.duration)) ? audio.currentTime / audio.duration : 0;
  const t = curTrack();
  voiceId = id;
  try{localStorage.setItem('audiobook_voice', id);}catch(e){}
  renderVoices();
  if(!$('viewList').hidden) renderList();
  if(detail) renderDetail();
  if(!t) return;
  $('nowbook').textContent = voiceLabel()+' · '+t.book+' · '+String(t.i).padStart(3,'0');
  if(!audio.src) return;
  let resumed = false;
  const go = ()=>{
    if(resumed) return;
    resumed = true;
    if(ratio && audio.duration) audio.currentTime = Math.min(ratio * audio.duration, Math.max(0, audio.duration - 0.2));
    if(wasPlaying) audio.play().catch(()=>{});
    updatePlayButtons();
  };
  audio.addEventListener('loadedmetadata', go, {once:true});
  audio.src = encodeURI(fileOf(t));
  // preload=none will not fetch until play() or load()
  if(wasPlaying) audio.play().catch(()=>{});
  else audio.load();
  if(audio.readyState >= 1) go();
}

/* ---------------- directory ---------------- */
function renderTabs(){
  $('tabs').innerHTML = books.map((b,i)=>`<div class="tab ${b===tabBook?'on':''}" data-bi="${i+1}">${esc(b)} <span style="opacity:.7;font-size:12px">(${of(i+1).length} 段)</span></div>`).join('');
  $('tabs').querySelectorAll('.tab').forEach(e=>e.onclick=()=>{tabBook=books[+e.dataset.bi-1];renderTabs();renderList();});
}
function renderList(){
  $('list').innerHTML = of(books.indexOf(tabBook)+1).map(t=>`<div class="row ${curTrack()&&curTrack().i===t.i&&curTrack().bi===t.bi?'on':''}" data-bi="${t.bi}" data-i="${t.i}">
      <div class="num">${String(t.i).padStart(3,'0')}</div>
      <div class="tt"><b>${esc(t.chapter)}${t.total>1?' · 第'+t.part+'段':''}</b><span>${esc(t.label||'')}</span></div>
      <div class="meta">${durOf(t)?fmt(durOf(t)):'—'} · ${t.chars} 字</div>
      <button class="mini" title="直接播放">▶</button><div class="go">文字 ›</div></div>`).join('');
  $('list').querySelectorAll('.row').forEach(e=>e.onclick=ev=>{
    if(ev.target.closest('.mini')){ ev.stopPropagation(); playAt(+e.dataset.bi, idxOf(byI(+e.dataset.bi,+e.dataset.i))); return; }
    location.hash = '#/b'+e.dataset.bi+'/'+e.dataset.i;
  });
}

/* ---------------- routing ---------------- */
function parseHash(){
  const m = /^#\\/b(\\d+)\\/(\\d+)$/.exec(location.hash);
  if(m){ const t=byI(+m[1],+m[2]); if(t) return t; }
  return null;
}
function route(){
  detail=parseHash(); whole=false; lastHi=-1;
  $('viewList').hidden = !!detail; $('viewDetail').hidden = !detail;
  if(detail) renderDetail(); else renderList();
  window.scrollTo(0,0);
}
window.addEventListener('hashchange',route);
$('back').onclick=()=>{location.hash='#/';};

/* ---------------- transcript sub-page ---------------- */
function renderDetail(){
  const t=detail, same=of(t.bi).filter(x=>x.chapter===t.chapter);
  const units=whole?same:[t];
  $('crumb').textContent = t.book+' · '+String(t.i).padStart(3,'0')+' · '+trackName(t);
  $('docTitle').innerHTML = esc(t.chapter)+(t.total>1?' <small>第'+t.part+'段 / 共'+t.total+'段</small>':'');
  $('docMeta').textContent = '音色：'+voiceLabel()+' · 起始小节：'+(t.label||'—')+' · '+t.chars+' 字 · '+(durOf(t)?fmt(durOf(t)):'—')
      +' · 音频：'+fileOf(t).split('/').pop();
  $('btnWhole').textContent = whole?'只看本段':'整篇文字（'+same.length+'段）';
  $('btnWhole').classList.toggle('on',whole);
  $('btnFollow').textContent = '跟听高亮：'+(follow?'开':'关');
  $('btnFollow').classList.toggle('on',follow);
  docSegs=[];
  let html='';
  units.forEach((u,ui)=>{
    if(whole && units.length>1) html += '<div class="partmark">— 第 '+u.part+' 段 —</div>';
    timedSegs(u).forEach(s=>{
      const si=docSegs.length; docSegs.push(Object.assign({},s,{bi:u.bi,i:u.i}));
      html += '<div class="seg '+s.k+'" data-si="'+si+'">'+esc(s.t)+'</div>';
    });
  });
  $('doc').innerHTML=html;
  $('prevDoc').disabled = idxOf(t)<=0;
  $('nextDoc').disabled = idxOf(t)>=of(t.bi).length-1;
  updatePlayButtons();
}
$('doc').onclick=e=>{
  const el=e.target.closest('.seg'); if(!el) return;
  jumpTo(docSegs[+el.dataset.si]);
};
$('doc').addEventListener('wheel',()=>{userScrollUntil=Date.now()+8000;},{passive:true});
$('doc').addEventListener('touchmove',()=>{userScrollUntil=Date.now()+8000;},{passive:true});
$('btnFollow').onclick=()=>{follow=!follow;renderDetail();};
$('btnWhole').onclick=()=>{whole=!whole;renderDetail();window.scrollTo(0,0);};
$('fsDown').onclick=()=>setFs(fs-1);
$('fsUp').onclick=()=>setFs(fs+1);
function setFs(v){
  fs=Math.max(14,Math.min(24,v));
  document.documentElement.style.setProperty('--fs',fs+'px');
  try{localStorage.setItem('audiobook_fs',fs);}catch(e){}
}
$('prevDoc').onclick=()=>{const k=idxOf(detail);if(k>0)location.hash='#/b'+detail.bi+'/'+of(detail.bi)[k-1].i;};
$('nextDoc').onclick=()=>{const k=idxOf(detail);if(k<of(detail.bi).length-1)location.hash='#/b'+detail.bi+'/'+of(detail.bi)[k+1].i;};

/* ---------------- playback ---------------- */
function updatePlayButtons(){
  const paused=audio.paused;
  $('play').textContent=paused?'播放':'暂停';
  if(detail){
    const isCur=curTrack()&&curTrack().i===detail.i&&curTrack().bi===detail.bi;
    $('playThis').textContent=isCur&&!paused?'❚❚ 暂停本段':'▶ 播放本段';
  }
}
function playAt(bi,k,autoplay=true){
  const t=of(bi)[k]; if(!t) return;
  playBi=bi; playIdx=k;
  audio.src=encodeURI(fileOf(t));
  audio.playbackRate=Number($('rate').value);
  if(autoplay) audio.play().catch(e=>{$('nowtitle').textContent='播放失败：'+e.message;});
  else audio.load();
  $('nowtitle').textContent=trackName(t);
  $('nowbook').textContent=voiceLabel()+' · '+t.book+' · '+String(t.i).padStart(3,'0');
  try{localStorage.setItem('audiobook_pos',JSON.stringify({bi:t.bi,i:t.i}));}catch(e){}
  if(!$('viewList').hidden) renderList();
  updatePlayButtons();
}
function togglePlay(){
  if(playBi<0){const t=detail||of(books.indexOf(tabBook)+1)[0];playAt(t.bi,idxOf(t));return;}
  if(!audio.src||audio.error){playAt(playBi,playIdx);return;}
  audio.paused?audio.play():audio.pause();
}
function jumpTo(s){
  if(!s) return;
  const t=byI(s.bi,s.i), cur=curTrack();
  if(!cur||cur.bi!==t.bi||cur.i!==t.i||!audio.src) playAt(t.bi,idxOf(t));
  const go=()=>{audio.currentTime=Math.max(0,Math.min(s.st+0.05,(audio.duration||99999)-0.2));if(audio.paused)audio.play();};
  if(audio.readyState>=1) go(); else audio.addEventListener('loadedmetadata',go,{once:true});
}
$('play').onclick=togglePlay;
$('playThis').onclick=()=>{
  const cur=curTrack();
  if(cur&&cur.bi===detail.bi&&cur.i===detail.i&&audio.src) togglePlay();
  else playAt(detail.bi,idxOf(detail));
};
$('prev').onclick=()=>{if(playBi>0&&playIdx>0)playAt(playBi,playIdx-1);else togglePlay();};
$('next').onclick=()=>{if(playBi>0&&playIdx<of(playBi).length-1)playAt(playBi,playIdx+1);};
audio.onplay=updatePlayButtons;
audio.onpause=updatePlayButtons;
audio.onended=()=>{
  if($('auto').checked&&playBi>0&&playIdx<of(playBi).length-1){
    playAt(playBi,playIdx+1);
    const nt=curTrack();
    if(detail&&!whole&&follow&&nt&&nt.bi===detail.bi) location.hash='#/b'+nt.bi+'/'+nt.i;
  } else updatePlayButtons();
};
audio.ontimeupdate=()=>{
  $('time').textContent=fmt(audio.currentTime)+' / '+fmt(audio.duration);
  $('seek').value=audio.duration?(audio.currentTime/audio.duration*100):0;
  if(detail&&!whole&&follow&&Date.now()>userScrollUntil){
    const cur=curTrack(); if(!cur||cur.bi!==detail.bi||cur.i!==detail.i) return;
    let hi=-1;
    for(let j=0;j<docSegs.length;j++){if(audio.currentTime>=docSegs[j].st&&audio.currentTime<docSegs[j].en){hi=j;break;}}
    if(hi>=0&&hi!==lastHi){
      lastHi=hi;
      const els=$('doc').querySelectorAll('.seg');
      els.forEach(e=>e.classList.remove('reading'));
      const el=els[hi]; if(el){el.classList.add('reading');el.scrollIntoView({behavior:'smooth',block:'center'});}
    }
  }
};
$('seek').oninput=()=>{if(audio.duration)audio.currentTime=audio.duration*$('seek').value/100;};
$('rate').onchange=()=>audio.playbackRate=Number($('rate').value);
document.onkeydown=e=>{
  if(e.key==='Escape'&&detail){location.hash='#/';return;}
  if(e.code==='Space'){e.preventDefault();togglePlay();}
  if(e.code==='ArrowLeft')$('prev').click();
  if(e.code==='ArrowRight')$('next').click();
};

/* ---------------- init ---------------- */
try{
  const f=+localStorage.getItem('audiobook_fs'); if(f>=14&&f<=24) setFs(f);
  const savedVoice=localStorage.getItem('audiobook_voice');
  if(voices.some(v=>v.id===savedVoice)) voiceId=savedVoice;
  const p=JSON.parse(localStorage.getItem('audiobook_pos')||'{}');
  if(p.bi&&p.i){const t=byI(p.bi,p.i);if(t){tabBook=t.book;playBi=t.bi;playIdx=idxOf(t);$('nowtitle').textContent=trackName(t);$('nowbook').textContent=voiceLabel()+' · '+t.book+' · '+String(t.i).padStart(3,'0');}}
}catch(e){}
renderVoices();
renderTabs();
route();
</script>
</body>
</html>
"""

html = html.replace("__VOICES__", voices_json).replace("__DATA__", data_json)
path = os.path.join(OUT, "index.html")
with open(path, "w", encoding="utf-8") as f:
    f.write(html)
hours = {v["id"]: sum((t["dur"].get(v["id"]) or 0) for t in tracks) / 3600 for v in VOICES}
print("wrote", path, "tracks =", len(tracks), "paragraphs =",
      sum(len(t["segs"]) for t in tracks),
      "size = %.2f MB" % (os.path.getsize(path) / 1e6),
      "hours =", " ".join("%s:%.2f" % (k, n) for k, n in hours.items()))

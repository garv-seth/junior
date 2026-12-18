// feature: browser. Live view of Jr's own Chrome + Take control. Backend: features/browser.py (/api/browser/*)
(function(){
'use strict';
const B={st:null,stTs:0,runBrowser:false,resume:'',compTimer:0};
const css=`
#pushbtn{display:none!important}
.jb-glass{background:rgba(255,255,255,.07);backdrop-filter:blur(26px) saturate(1.7);-webkit-backdrop-filter:blur(26px) saturate(1.7);border:1px solid rgba(255,255,255,.13);box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 8px 30px rgba(0,0,0,.35)}
.jb-card{border-radius:24px;padding:10px;margin:10px 0 6px;max-width:100%;animation:jbIn .35s cubic-bezier(.2,.8,.2,1)}
@keyframes jbIn{from{opacity:0;transform:translateY(8px) scale(.98)}to{opacity:1;transform:none}}
.jb-shot{position:relative;border-radius:16px;overflow:hidden;background:#141414;aspect-ratio:16/10;display:block;width:100%}
.jb-shot img{width:100%;height:100%;object-fit:cover;object-position:top left;display:block;transition:opacity .25s}
.jb-shot .jb-ph{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--mut);font-size:14px;text-align:center;padding:20px}
.jb-live{position:absolute;top:10px;right:10px;display:flex;align-items:center;gap:6px;font-size:11px;font-weight:700;letter-spacing:.08em;padding:5px 10px;border-radius:20px;background:rgba(0,0,0,.55);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);color:#fff}
.jb-live i{width:7px;height:7px;border-radius:50%;background:#ff5a4f;animation:jbBlink 1.4s infinite}
.jb-live.you i{background:var(--blue)}
@keyframes jbBlink{50%{opacity:.25}}
.jb-meta{display:flex;align-items:center;gap:10px;padding:10px 6px 4px}
.jb-fav{width:30px;height:30px;border-radius:9px;background:rgba(255,255,255,.1);display:flex;align-items:center;justify-content:center;font-weight:700;font-size:14px;flex:none;color:var(--tx)}
.jb-mt{flex:1;min-width:0}.jb-mt b{display:block;font-weight:600;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.jb-mt span{display:block;color:var(--mut);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.jb-using{display:flex;align-items:center;gap:8px;color:var(--acc);font-size:13px;font-weight:600;padding:2px 6px 6px}
.jb-using i{width:8px;height:8px;border-radius:50%;background:var(--acc);animation:jbRing 1.6s infinite}
@keyframes jbRing{0%{box-shadow:0 0 0 0 rgba(255,196,107,.55)}80%,100%{box-shadow:0 0 0 9px rgba(255,196,107,0)}}
.jb-btns{display:flex;gap:8px;padding:6px 2px 2px}
.jb-btn{flex:1;height:44px;border-radius:22px;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.08);color:var(--tx);font:inherit;font-size:15px;font-weight:500;display:flex;align-items:center;justify-content:center;gap:8px}
.jb-btn:active{transform:scale(.97)}.jb-btn svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.9}
.jb-btn.pri{background:#eeebff;color:#15122f;border-color:transparent}
.jb-hero{border-radius:28px;padding:12px;margin:4px 0 12px}
.jb-status{display:flex;align-items:center;gap:10px;padding:2px 4px 12px}
.jb-badge{display:flex;align-items:center;gap:7px;padding:7px 12px;border-radius:20px;background:rgba(255,255,255,.08);font-size:13px;font-weight:600}
.jb-badge i{width:8px;height:8px;border-radius:50%;background:var(--ok)}
.jb-badge.work i{background:var(--acc);animation:jbBlink 1.2s infinite}.jb-badge.paused i{background:#e0b354}.jb-badge.you i{background:var(--blue)}.jb-badge.off i{background:var(--bad)}
.jb-host{margin-left:auto;color:var(--mut);font-size:13px}
.jb-tabs{display:flex;gap:8px;overflow-x:auto;padding:10px 2px 2px;scrollbar-width:none}.jb-tabs::-webkit-scrollbar{display:none}
.jb-tab{display:flex;align-items:center;gap:8px;max-width:190px;flex:none;padding:6px 12px 6px 6px;border-radius:15px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08);font-size:13px;color:var(--mut)}
.jb-tab.on{background:rgba(255,255,255,.13);color:var(--tx);border-color:rgba(255,255,255,.18)}
.jb-tab .jb-fav{width:22px;height:22px;border-radius:7px;font-size:11px}
.jb-tab span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.jb-sec{color:var(--mut);font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;margin:20px 8px 8px}
.jb-list{border-radius:22px;overflow:hidden}
.jb-row{display:flex;align-items:center;gap:12px;padding:13px 16px;border-bottom:1px solid rgba(255,255,255,.06);font-size:15px}
.jb-row:last-child{border-bottom:0}.jb-row .jb-d{width:9px;height:9px;border-radius:50%;flex:none;margin:0 5px}
.jb-row .jb-r{margin-left:auto;color:var(--mut);font-size:14px}
.jb-row.tap:active{background:rgba(255,255,255,.05)}
.jb-row svg{width:19px;height:19px;stroke:currentColor;fill:none;stroke-width:1.8;flex:none;color:var(--mut)}
#jbv{position:absolute;inset:0;z-index:45;display:none;flex-direction:column;background:radial-gradient(90% 40% at 15% 0%,#2c2670 0,transparent 60%),#15122f}
#jbv.on{display:flex;animation:jbUp .3s cubic-bezier(.2,.8,.2,1)}
@keyframes jbUp{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}
.jbv-hd{display:flex;align-items:center;gap:10px;padding:calc(10px + env(safe-area-inset-top)) 12px 8px}
.jbv-ib{width:44px;height:44px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:var(--tx);flex:none;padding:0}
.jbv-ib svg{width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:2}
.jbv-ti{flex:1;min-width:0;text-align:center}.jbv-ti b{display:block;font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.jbv-ti span{font-size:12px;color:var(--mut);display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.jbv-stage{flex:1;overflow:auto;position:relative;padding:6px 10px 10px;-webkit-overflow-scrolling:touch;display:flex;flex-direction:column}.jbv-stage>.jbv-frame{margin-top:auto;flex:none}.jbv-stage>.jbv-hint{margin-bottom:auto}
.jbv-frame{position:relative;border-radius:14px;overflow:hidden;background:#151515;box-shadow:0 10px 40px rgba(0,0,0,.5),0 0 0 1px rgba(255,255,255,.08);touch-action:pan-x pinch-zoom;user-select:none;-webkit-user-select:none;transition:box-shadow .3s}
.jbv-frame.ctl{box-shadow:0 10px 40px rgba(0,0,0,.5),0 0 0 2px rgba(122,167,255,.6)}
.jbv-frame img{display:block;width:100%;height:auto;pointer-events:none}
.jbv-frame .jb-ph{position:relative;min-height:220px;display:flex;align-items:center;justify-content:center;color:var(--mut);font-size:14px;padding:30px;text-align:center}
.jbv-rip{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:2px solid var(--blue);background:rgba(122,167,255,.25);pointer-events:none;animation:jbRip .55s ease-out forwards}
@keyframes jbRip{from{transform:scale(.3);opacity:1}to{transform:scale(1.6);opacity:0}}
.jbv-hint{color:var(--mut);font-size:13px;text-align:center;padding:12px 20px 0}
.jbv-tabs{padding:0 10px 2px}
.jbv-bar{margin:0 10px calc(10px + env(safe-area-inset-bottom));border-radius:28px;padding:10px;display:flex;flex-direction:column;gap:8px}
.jbv-r{display:flex;gap:8px;align-items:center}
.jbv-in{flex:1;min-width:0;height:44px;border-radius:22px;border:1px solid rgba(255,255,255,.13);background:rgba(0,0,0,.25);color:var(--tx);font:inherit;font-size:16px;padding:0 16px;outline:0}
.jbv-in:focus{border-color:rgba(122,167,255,.6)}
.jbv-k{height:40px;min-width:40px;flex:1;border-radius:14px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.07);color:var(--tx);font:inherit;font-size:14px;display:flex;align-items:center;justify-content:center;padding:0 6px}
.jbv-k:active,.jbv-ib:active{background:rgba(255,255,255,.18)}.jbv-k svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:2}
.jbv-send{width:44px;height:44px;border-radius:50%;border:0;background:#eeebff;color:#15122f;display:flex;align-items:center;justify-content:center;flex:none}
.jbv-send svg{width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:2.2}
.jbv-hand{height:50px;border-radius:25px;border:0;background:var(--acc);color:var(--onacc);font:inherit;font-size:16px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:8px}
.jbv-hand svg{width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:2}
.jbv-hand:active{transform:scale(.98)}
.jb-btn:disabled{opacity:.38;pointer-events:none}
.jb-shot.off .jb-live,.jbv-frame.off .jb-live{display:none}
#jbban{display:flex;align-items:center;gap:10px;margin:0 12px 6px;padding:8px 8px 8px 14px;border-radius:22px;font-size:14px;position:relative;z-index:4;animation:jbIn .3s cubic-bezier(.2,.8,.2,1)}
#jbban[hidden]{display:none}
#jbban i{width:8px;height:8px;border-radius:50%;background:var(--blue);flex:none;animation:jbBlink 1.4s infinite}
#jbban span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:500}
#jbban button{height:34px;border-radius:17px;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.08);color:var(--tx);font:inherit;font-size:13px;font-weight:600;padding:0 12px;flex:none}
#jbban button.pri{background:var(--acc);border-color:transparent;color:var(--onacc)}
.jbv-ask{position:absolute;inset:0;z-index:5;display:flex;align-items:flex-end;background:rgba(0,0,0,.45);animation:jbFade .2s}
@keyframes jbFade{from{opacity:0}}
.jbv-ask>div{margin:0 10px calc(10px + env(safe-area-inset-bottom));width:100%;border-radius:28px;padding:18px 14px 14px;display:flex;flex-direction:column;gap:10px;animation:jbUp .25s cubic-bezier(.2,.8,.2,1)}
.jbv-ask h3{margin:0 6px;font-size:18px;font-weight:600}.jbv-ask p{margin:0 6px 4px;color:var(--mut);font-size:14px;line-height:1.4}
.jb-toast{position:absolute;left:50%;top:calc(70px + env(safe-area-inset-top));transform:translateX(-50%);z-index:60;padding:10px 16px;border-radius:20px;font-size:14px;background:rgba(30,30,30,.9);border:1px solid rgba(255,255,255,.12);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);color:var(--tx);animation:jbIn .25s;max-width:86%;text-align:center}
`;
const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);

const I={
  eye:'<svg viewBox="0 0 24 24"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
  hand:'<svg viewBox="0 0 24 24"><path d="M8 13V5.5a1.5 1.5 0 013 0V12m0-1V4.5a1.5 1.5 0 013 0V12m0-6.5a1.5 1.5 0 013 0V13m-9 0v-1.5a1.5 1.5 0 00-3 0V14a7 7 0 007 7h1a6 6 0 006-6v-4a1.5 1.5 0 00-3 0"/></svg>',
  x:'<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  back:'<svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>',
  rel:'<svg viewBox="0 0 24 24"><path d="M20 11a8 8 0 10-2.3 5.7M20 4v7h-7"/></svg>',
  up:'<svg viewBox="0 0 24 24"><path d="M12 19V5m-6 6l6-6 6 6"/></svg>',
  dn:'<svg viewBox="0 0 24 24"><path d="M12 5v14m-6-6l6 6 6-6"/></svg>',
  ent:'<svg viewBox="0 0 24 24"><path d="M19 6v6a3 3 0 01-3 3H6m4-4l-4 4 4 4"/></svg>',
  bs:'<svg viewBox="0 0 24 24"><path d="M9 6h11v12H9l-6-6z"/><path d="M12 10l4 4m0-4l-4 4"/></svg>',
  zoom:'<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5M11 8v6M8 11h6"/></svg>',
  unz:'<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5M8 11h6"/></svg>',
  ret:'<svg viewBox="0 0 24 24"><path d="M9 14l-5-5 5-5"/><path d="M4 9h10a6 6 0 010 12h-3"/></svg>',
  arrow:'<svg viewBox="0 0 24 24"><path d="M12 19V5m-6 6l6-6 6 6"/></svg>',
  hide:'<svg viewBox="0 0 24 24"><path d="M3 3l18 18M10.6 6.1A10 10 0 0112 6c6.5 0 10 6 10 6a17 17 0 01-3.2 3.9M6.6 6.6C3.7 8.4 2 12 2 12s3.5 7 10 7a9.7 9.7 0 005.4-1.6"/></svg>',
  bell:'<svg viewBox="0 0 24 24"><path d="M6 16V11a6 6 0 0112 0v5l2 2H4zM10 21h4"/></svg>',
  pause:'<svg viewBox="0 0 24 24"><path d="M8 5v14M16 5v14"/></svg>',
  play:'<svg viewBox="0 0 24 24"><path d="M7 5l12 7-12 7z"/></svg>'
};
const E=s=>esc(String(s==null?'':s)).replace(/"/g,'&quot;');
const dom=u=>{if(!u)return '';if(u.startsWith('chrome://newtab'))return 'New tab';try{const x=new URL(u);return x.protocol.startsWith('http')?x.hostname.replace(/^www\./,''):x.protocol.replace(':','')}catch(e){return ''}};
const fav=t=>{const d=dom(t&&t.url)||'';return E((d.replace(/^(jobs|careers|job-boards|boards|apply)\./,'')[0]||'·').toUpperCase())};
const ttl=t=>t?(t.url&&t.url.startsWith('chrome://newtab')?'New tab':(t.title||dom(t.url)||'Untitled')):'';
const safeId=id=>String(id||'').replace(/[^A-Za-z0-9_-]/g,'');
function toast(m){const d=document.createElement('div');d.className='jb-toast';d.textContent=m;const bn=$('#jbban');if(bn&&!bn.hidden&&!LV.open)d.style.top=(bn.getBoundingClientRect().bottom+8)+'px';$('#app').appendChild(d);setTimeout(()=>d.remove(),2600)}
const post=(p,b)=>fetch('/api/browser/'+p,{method:'POST',headers:{'X-Jr-Token':TOKEN,'Content-Type':'application/json'},body:JSON.stringify(b||{})}).then(async r=>{let j={};try{j=await r.json()}catch(e){}j._code=r.status;return j}).catch(()=>({_code:0,error:'Network error'}));

async function getState(force,live){
  if(!force&&B.st&&Date.now()-B.stTs<2000)return B.st;
  try{B.st=await api('browser/state'+(live?'?live=1':''));B.stTs=Date.now()}catch(e){B.st=B.st||{available:false,tabs:[]}}
  B.ctl=B.st.control;banner();
  return B.st;
}
const curTab=()=>{const s=B.st||{};return (s.tabs||[]).find(t=>t.id==s.active_tab)||(s.tabs||[])[0]};

// one screenshot into an <img>, swapped only once decoded (no flicker). Returns page-size headers.
async function loadShot(img,tab,w,q){
  const r=await fetch(`/api/browser/shot?w=${Math.round(w)}&q=${q||55}${tab?'&tab='+encodeURIComponent(tab):''}`,{headers:{'X-Jr-Token':TOKEN},cache:'no-store'});
  if(!r.ok){let j={};try{j=await r.json()}catch(e){}throw new Error(j.error||('HTTP '+r.status))}
  const info={w:+r.headers.get('X-Page-Width')||0,h:+r.headers.get('X-Page-Height')||0,tab:r.headers.get('X-Tab')};
  const u=URL.createObjectURL(await r.blob());
  await new Promise(res=>{const t=new Image();t.onload=t.onerror=res;t.src=u});
  const old=img.dataset.u;img.src=u;
  const sh=img.parentElement;if(sh&&sh.classList.contains('jb-shot')&&info.w&&info.h){const a=Math.max(1.3,Math.min(2.1,info.w/info.h)).toFixed(3);if(sh.dataset.a!=a){sh.dataset.a=a;sh.style.aspectRatio=a}}img.dataset.u=u;img.style.opacity=1;if(old)setTimeout(()=>URL.revokeObjectURL(old),500);
  return info;
}
const visible=el=>el&&el.isConnected&&document.visibilityState=='visible'&&el.offsetParent!==null;

// ---------------------------------------------------------------- (1) live card in chat
const BROWSER_RX=/Opening a page|Reading the page|Using the page|Taking a screenshot|Attaching a file|Browser/i;
let cardLoop=0;
function cardTick(){
  const steps=$('#steps');if(!steps)return;
  if(!busy){B.runBrowser=false;const c=$('#jbcard');if(c)c.remove();return}
  if(BROWSER_RX.test(steps.textContent||''))B.runBrowser=true;
  if(!B.runBrowser)return;
  let c=$('#jbcard');
  if(!c){
    c=document.createElement('div');c.id='jbcard';c.className='jb-card jb-glass';
    c.innerHTML=`<div class="jb-shot" onclick="jbOpenLive()"><img alt="" style="opacity:0"><div class="jb-ph">Connecting to Jr's browser…</div><div class="jb-live"><i></i>LIVE</div></div>
    <div class="jb-meta"><div class="jb-fav">·</div><div class="jb-mt"><b>Jr's browser</b><span></span></div></div>
    <div class="jb-using"><i></i><span>Jr is using its browser</span></div>
    <div class="jb-btns"><button class="jb-btn" onclick="jbOpenLive()">${I.eye}Watch</button><button class="jb-btn pri" onclick="jbTakeFromChat()">${I.hand}Take control</button></div>`;
    steps.after(c);
    if(!cardLoop)cardRefresh();
  }else if(c.previousElementSibling!==steps)steps.after(c);
}
async function cardRefresh(){
  cardLoop=1;
  const c=$('#jbcard');
  if(!c){cardLoop=0;return}
  if(visible(c)&&!$('#jbv.on')){
    const s=await getState();const t=curTab();
    c.querySelector('.jb-mt b').textContent=ttl(t)||"Jr's browser";
    c.querySelector('.jb-mt span').textContent=dom(t&&t.url);
    c.querySelector('.jb-fav').innerHTML=fav(t);
    const you=s.control=='you';c.querySelector('.jb-live').classList.toggle('you',you);
    c.querySelector('.jb-shot').classList.toggle('off',!s.available);c.querySelector('.jb-btn.pri').disabled=!s.available&&!you;
    c.querySelector('.jb-using span').textContent=you?"You're in control":'Jr is using its browser';
    const img=c.querySelector('img'),ph=c.querySelector('.jb-ph');
    try{await loadShot(img,null,Math.min(900,c.clientWidth*(devicePixelRatio||2)),50);ph.style.display='none'}
    catch(e){if(!img.dataset.u){ph.style.display='flex';ph.textContent=s.available?'Waiting for the page…':"Jr's browser isn't running"}}
  }
  setTimeout(cardRefresh,1200);
}
setInterval(()=>{cardTick();if(typeof ban!=='undefined')banner()},700);
window.jbTakeFromChat=async function(){
  // Jr stops the current step (so it is not fighting you) and continues in this chat when you hand back.
  if(busy){try{await api('stop',{method:'POST',body:JSON.stringify({thread})})}catch(e){}}
  jbOpenLive({take:true,resume:thread});
};

// ---------------------------------------------------------------- (2) Jr's computer screen
loadComp=async function(){
  const el=$('#comp');if(!el)return;
  if(!el.querySelector('.jb-hero')){
    el.innerHTML=`<div class="jb-hero jb-glass">
      <div class="jb-status"><div class="jb-badge" id="jbbadge"><i></i><span>Checking…</span></div><div class="jb-host">${E((typeof PUB!="undefined"&&PUB.device_label)||"My Mac")}</div></div>
      <div class="jb-shot" onclick="jbOpenLive()"><img alt="" style="opacity:0"><div class="jb-ph">Connecting…</div><div class="jb-live"><i></i>LIVE</div></div>
      <div class="jb-meta"><div class="jb-fav">·</div><div class="jb-mt"><b>Jr's browser</b><span></span></div></div>
      <div class="jb-tabs" id="jbtabs"></div>
      <div class="jb-btns" style="padding-top:10px"><button class="jb-btn" id="jbwatchbtn" onclick="jbOpenLive()">${I.eye}Watch</button><button class="jb-btn pri" id="jbtakebtn" onclick="jbOpenLive({take:true})">${I.hand}Take control</button></div>
    </div>
    <div class="jb-sec">Jr</div><div class="jb-list jb-glass" id="jbctl"></div>
    <div class="jb-sec">Services</div><div class="jb-list jb-glass" id="jbsvc"></div>
    <div class="jb-sec">This phone</div><div class="jb-list jb-glass"><div class="jb-row tap" onclick="enablePush()">${I.bell}<span>Notifications</span><span class="jb-r">${'Notification' in window&&Notification.permission=='granted'?'On':'Turn on'} &rsaquo;</span></div></div>`;
  }
  compRender();
  clearTimeout(B.compTimer);compLoop();
};
async function compRender(){
  const [h,s]=await Promise.all([api('health').catch(()=>({services:{}})),getState(true)]);
  if(view!='computer')return;
  const t=curTab(),you=s.control=='you';
  let cls='',txt='Idle';
  if(!s.available){cls='off';txt='Browser offline'}
  if(you){cls='you';txt="You're in control"}else if(h.paused){cls='paused';txt='Paused'}else if(s.jr_busy){cls='work';txt='Jr is working'}
  const b=$('#jbbadge');if(b){b.className='jb-badge '+cls;b.querySelector('span').textContent=txt}
  const hero=$('#comp .jb-hero');if(!hero)return;
  hero.querySelector('.jb-mt b').textContent=ttl(t)||"Jr's browser";
  hero.querySelector('.jb-mt span').textContent=t?dom(t.url):(s.available?'No tabs open':'Chrome is not reachable');
  hero.querySelector('.jb-fav').innerHTML=fav(t);
  hero.querySelector('.jb-live').classList.toggle('you',you);
  hero.querySelector('.jb-shot').classList.toggle('off',!s.available);
  $('#jbtakebtn').innerHTML=you?`${I.hand}Continue`:`${I.hand}Take control`;$('#jbtakebtn').disabled=!s.available&&!you;
  const wb=$('#jbwatchbtn');if(wb){wb.innerHTML=you?`${I.ret}Hand back`:`${I.eye}Watch`;wb.onclick=you?()=>jbRelease():()=>jbOpenLive()}
  $('#jbtabs').innerHTML=(s.tabs||[]).length<2?'':(s.tabs||[]).map(x=>`<div class="jb-tab ${x.id==s.active_tab?'on':''}" onclick="jbOpenLive({tab:'${safeId(x.id)}'})"><div class="jb-fav">${fav(x)}</div><span>${E(ttl(x))}</span></div>`).join('');
  $('#jbctl').innerHTML=`<div class="jb-row tap" onclick="jbPause(${h.paused?0:1})">${h.paused?I.play:I.pause}<span>${h.paused?'Resume Jr':'Pause Jr'}</span><span class="jb-r">${h.paused?'Paused':'Running'}</span></div>
    <div class="jb-row"><span class="jb-d" style="background:${h.blocks_today?'#e0b354':'#5a5390'}"></span><span>Guard blocks today</span><span class="jb-r">${E(h.blocks_today||0)}</span></div>`;
  const nm={};  // service names come straight from config.json "services"
  $('#jbsvc').innerHTML=Object.entries(h.services||{}).map(([k,v])=>`<div class="jb-row"><span class="jb-d" style="background:${v?'var(--ok)':'var(--bad)'}"></span><span>${E(k)}</span><span class="jb-r">${v?E(nm[k]||'Up'):'Down'}</span></div>`).join('');
}
async function compLoop(){
  if(view!='computer')return;
  const hero=$('#comp .jb-hero');
  if(hero&&visible(hero)&&!$('#jbv.on')){
    const img=hero.querySelector('img'),ph=hero.querySelector('.jb-ph');
    try{await loadShot(img,null,Math.min(1000,hero.clientWidth*(devicePixelRatio||2)),55);ph.style.display='none'}
    catch(e){if(!img.dataset.u){ph.style.display='flex';ph.textContent=(B.st&&B.st.available)?'Tab is in the background. Open it to view.':"Jr's browser isn't running"}}
    if(Date.now()-B.stTs>4000)compRender();
  }
  B.compTimer=setTimeout(compLoop,1500);
}
window.jbPause=async function(p){
  // Resume while you hold the browser = hand it back too, so Jr never runs while the UI says you're in control
  if(!p&&B.ctl=='you'){await post('release',{resume_thread:B.resume||''});B.resume=''}
  await api(p?'pause':'resume',{method:'POST'});toast(p?'Jr paused':'Jr resumed');await getState(true);compRender()};

// ---------------------------------------------------------------- (3) live view / take control
const v=document.createElement('div');v.id='jbv';$('#app').appendChild(v);
function liveShell(){
  v.innerHTML=`<div class="jbv-hd"><button class="jbv-ib jb-glass" onclick="jbCloseLive()" aria-label="close">${I.x}</button>
    <div class="jbv-ti"><b id="jbvt">Jr's browser</b><span id="jbvd"></span></div>
    <button class="jbv-ib jb-glass" id="jbvz" onclick="jbZoom()" aria-label="zoom">${I.zoom}</button></div>
    <div class="jbv-tabs"><div class="jb-tabs" id="jbvtabs" style="padding-top:2px"></div></div>
    <div class="jbv-stage" id="jbvs"><div class="jbv-frame" id="jbvf"><img alt="" id="jbvi" style="opacity:0"><div class="jb-ph" id="jbvp">Connecting to Jr's browser…</div></div><div class="jbv-hint" id="jbvh"></div></div>
    <div class="jbv-bar jb-glass" id="jbvb"></div>`;
  bindFrame();
}
function barHtml(you,avail){
  if(!you)return avail?`<div class="jbv-r" style="justify-content:center;color:var(--mut);font-size:13px;padding:2px 8px 0;text-align:center">You're watching live. Taking control pauses Jr until you hand back.</div>
    <button class="jbv-hand" style="background:#eeebff;color:#15122f" onclick="jbTake()">${I.hand}Take control</button>`
    :`<div class="jbv-r" style="justify-content:center;color:var(--mut);font-size:14px;padding:10px 8px;text-align:center">Jr's browser isn't running right now.</div>`;
  return `<div class="jbv-r"><button class="jbv-k" style="flex:none;width:40px" onclick="jbNav('back')" aria-label="back">${I.back}</button><button class="jbv-k" style="flex:none;width:40px" onclick="jbNav('reload')" aria-label="reload">${I.rel}</button>
      <input class="jbv-in" id="jbvu" inputmode="url" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="Address" onkeydown="if(event.key=='Enter')jbGo()" style="height:40px;font-size:14px"></div>
    <div class="jbv-r"><input class="jbv-in" id="jbvx" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="Type into the page" onkeydown="if(event.key=='Enter'){event.preventDefault();jbType(true)}">
      <button class="jbv-k" style="flex:none;width:44px;height:44px;border-radius:50%" onclick="jbMask()" id="jbvm" aria-label="hide what I type">${I.hide}</button>
      <button class="jbv-send" style="width:auto;padding:0 16px;border-radius:22px;font:inherit;font-size:15px;font-weight:600" onclick="jbType(false)">Type</button></div>
    <div class="jbv-r"><button class="jbv-k" onclick="jbKey('Enter')" aria-label="enter">${I.ent}</button><button class="jbv-k" onclick="jbKey('Backspace')" aria-label="backspace">${I.bs}</button><button class="jbv-k" onclick="jbKey('Tab')">Tab</button><button class="jbv-k" onclick="jbKey('Escape')">Esc</button><button class="jbv-k" onclick="jbScroll(-1)" aria-label="scroll up">${I.up}</button><button class="jbv-k" onclick="jbScroll(1)" aria-label="scroll down">${I.dn}</button></div>
    <button class="jbv-hand" onclick="jbRelease()">${I.ret}Hand back to Jr</button>`;
}
let LV={open:false};
window.jbOpenLive=async function(o){
  o=o||{};
  liveShell();v.classList.add('on');LV={open:true,tab:o.tab||null,you:false,info:null,zoom:1,timer:0,barYou:null};
  if(o.resume)B.resume=o.resume;
  if(o.take||o.url){await jbTake(o.url)}else{await liveState()}
  liveLoop();
};
// public: other modules (approvals) open take-control at a URL, e.g. a page needing a code the user types themselves
window.openTakeover=function(url,resumeThread){return jbOpenLive({take:true,url:url||'',resume:resumeThread||''})};
function closeNow(){LV.open=false;clearTimeout(LV.timer);v.classList.remove('on');const a=v.querySelector('.jbv-ask');if(a)a.remove();banner();if(view=='computer')loadComp()}
// closing while you hold the browser must not silently leave Jr paused: ask, and if you keep it, a banner stays up
window.jbCloseLive=function(){
  if(!LV.you)return closeNow();
  if(v.querySelector('.jbv-ask'))return;
  const a=document.createElement('div');a.className='jbv-ask';
  a.innerHTML=`<div class="jb-glass"><h3>Hand back to Jr?</h3><p>Jr is paused while you're in control. Hand back so it can continue, or keep control and come back later.</p>
    <button class="jbv-hand" onclick="jbRelease(true)">${I.ret}Hand back to Jr</button>
    <button class="jb-btn" style="flex:none;height:48px;border-radius:24px" onclick="jbKeep()">Keep control</button></div>`;
  a.addEventListener('click',e=>{if(e.target===a)a.remove()});v.appendChild(a);
};
window.jbKeep=function(){closeNow();toast('Still yours. Jr stays paused until you hand back.')};
async function liveState(){
  const s=await getState(true,LV.open&&LV.you);LV.you=s.control=='you';
  if(!LV.tab||!(s.tabs||[]).some(t=>t.id==LV.tab))LV.tab=s.active_tab;
  const t=(s.tabs||[]).find(x=>x.id==LV.tab);
  if(!LV.open)return s;
  $('#jbvt').textContent=ttl(t)||"Jr's browser";$('#jbvd').textContent=(LV.you?'You are in control · ':(s.jr_busy?'Jr is working · ':''))+(t?dom(t.url):'');
  $('#jbvf').classList.toggle('ctl',LV.you);
  const bk=LV.you+'/'+!!s.available;if(LV.barYou!==bk){$('#jbvb').innerHTML=barHtml(LV.you,s.available);LV.barYou=bk}
  const u=$('#jbvu');if(u&&document.activeElement!==u)u.value=t&&t.url.startsWith('http')?t.url:'';
  $('#jbvtabs').innerHTML=(s.tabs||[]).length>1?(s.tabs.map(x=>`<div class="jb-tab ${x.id==LV.tab?'on':''}" onclick="jbPickTab('${safeId(x.id)}')"><div class="jb-fav">${fav(x)}</div><span>${E(ttl(x))}</span></div>`).join('')):'';
  $('#jbvh').textContent=LV.you?'Tap to click · swipe up or down to scroll':'';
  return s;
}
async function liveLoop(){
  if(!LV.open)return;
  clearTimeout(LV.timer);
  if(document.visibilityState=='visible'){
    const img=$('#jbvi'),ph=$('#jbvp'),fr=$('#jbvf');
    try{
      LV.info=await loadShot(img,LV.tab,Math.min(1600,fr.clientWidth*(devicePixelRatio||2)),LV.you?60:55);ph.style.display='none';
    }catch(e){
      if(img.dataset.u){ph.style.display='none'}else{ph.style.display='flex';ph.textContent=/background/.test(e.message)?'This tab is in the background. Take control and tap it to bring it forward.':"Can't reach Jr's browser right now."}
    }
    if(Date.now()-B.stTs>2500)await liveState();
  }
  if(LV.open)LV.timer=setTimeout(liveLoop,LV.you?1000:1200);
}
const kick=()=>{clearTimeout(LV.timer);LV.timer=setTimeout(liveLoop,250)};
window.jbTake=async function(url){
  const r=await post('take',{url:url||'',tab:LV.tab||undefined,resume_thread:B.resume||''});
  if(r._code!=200){toast(r.error||'Could not take control');return}
  if(r.tab)LV.tab=r.tab;if(r.warning)toast(r.warning);
  await liveState();kick();
};
window.jbRelease=async function(close){
  const r=await post('release',{resume_thread:B.resume||''});B.resume='';
  if(r._code!=200){toast(r.error||'Could not hand back');return}
  toast(r.resumed_thread?'Handed back. Jr is continuing.':(r.paused?'Handed back. Jr is still paused.':'Handed back to Jr'));
  B.ctl='jr';banner();
  if(close||!LV.open){if(LV.open)closeNow();else if(view=='computer')compRender();return}
  await liveState();kick();
};
async function act(p,b){
  const r=await post(p,Object.assign({tab:LV.tab},b));
  if(r._code==409){toast('Jr has the browser. Take control first.');liveState();return false}
  if(r._code!=200){toast(r.error||'Something went wrong');return false}
  kick();return true;
}
window.jbType=async function(enter){const x=$('#jbvx');const t=x.value;if(!t){if(enter)jbKey('Enter');return}x.value='';await act('type',{text:t});if(enter)await act('key',{key:'Enter'})};
window.jbKey=k=>act('key',{key:k});
window.jbScroll=d=>act('scroll',{dy:d*Math.round((LV.info&&LV.info.h||700)*.7)});
window.jbNav=a=>act('nav',{action:a});
window.jbGo=function(){const u=$('#jbvu').value.trim();if(!u)return;$('#jbvu').blur();act('nav',{url:u})};
window.jbMask=function(){const x=$('#jbvx');const m=x.type!='password';x.type=m?'password':'text';$('#jbvm').innerHTML=m?I.eye:I.hide};
window.jbPickTab=async function(id){LV.tab=id;if(LV.you)await act('activate',{tab:id});await liveState();kick()};
window.jbZoom=function(){LV.zoom=LV.zoom==1?2:1;$('#jbvf').style.width=LV.zoom==1?'':'200%';$('#jbvz').innerHTML=LV.zoom==1?I.zoom:I.unz;kick()};
function bindFrame(){
  const f=$('#jbvf');let sx=0,sy=0,st=0,moved=false;
  const map=(cx,cy)=>{const r=$('#jbvi').getBoundingClientRect();if(!LV.info||!LV.info.w||!r.width)return null;
    const fx=(cx-r.left)/r.width,fy=(cy-r.top)/r.height;if(fx<0||fy<0||fx>1||fy>1)return null;
    const fr=f.getBoundingClientRect();return {x:fx*LV.info.w,y:fy*LV.info.h,px:cx-fr.left,py:cy-fr.top}};
  const tap=(cx,cy)=>{if(!LV.you){toast('Take control to click in the page');return}const m=map(cx,cy);if(!m)return;
    const d=document.createElement('div');d.className='jbv-rip';d.style.left=m.px+'px';d.style.top=m.py+'px';f.appendChild(d);setTimeout(()=>d.remove(),600);
    act('click',{x:Math.round(m.x),y:Math.round(m.y)})};
  f.addEventListener('touchstart',e=>{const t=e.touches[0];sx=t.clientX;sy=t.clientY;st=Date.now();moved=false},{passive:true});
  f.addEventListener('touchmove',e=>{const t=e.touches[0];if(Math.abs(t.clientY-sy)>12||Math.abs(t.clientX-sx)>12)moved=true;if(LV.you&&Math.abs(t.clientY-sy)>Math.abs(t.clientX-sx))e.preventDefault()},{passive:false});
  f.addEventListener('touchend',e=>{if(e.touches.length)return;const t=e.changedTouches[0],dy=t.clientY-sy,dx=t.clientX-sx;
    if(!moved&&Date.now()-st<600){e.preventDefault();return tap(t.clientX,t.clientY)}
    if(LV.you&&Math.abs(dy)>30&&Math.abs(dy)>Math.abs(dx)){e.preventDefault();const r=$('#jbvi').getBoundingClientRect();const k=LV.info&&r.height?LV.info.h/r.height:2;act('scroll',{dy:Math.round(-dy*k*1.4)})}},{passive:false});
  f.addEventListener('click',e=>tap(e.clientX,e.clientY));  // mouse only: touch taps preventDefault above
  f.addEventListener('wheel',e=>{if(!LV.you)return;e.preventDefault();act('scroll',{dy:Math.round(e.deltaY*2)})},{passive:false});
}
document.addEventListener('visibilitychange',()=>{if(document.visibilityState=='visible'){if(LV.open)kick();ctlPoll()}});

// ---------------------------------------------------------------- (4) "you're in control" banner + send guard
// Visible on every tab whenever the user holds Jr's browser and the live view is closed, so Jr is never left paused by accident.
const ban=document.createElement('div');ban.id='jbban';ban.className='jb-glass';ban.hidden=true;
ban.innerHTML=`<i></i><span>You have Jr's browser</span><button onclick="jbOpenLive()">Open</button><button class="pri" onclick="jbRelease()">Hand back</button>`;
{const top=$('#app .top');if(top)top.after(ban);else $('#app').prepend(ban)}
function banner(){const h=!(B.ctl=='you'&&!LV.open&&view!='computer');if(ban.hidden!==h)ban.hidden=h}  // Computer tab shows it in its hero
async function ctlPoll(){
  if(document.visibilityState=='visible'&&!LV.open){
    try{const s=await api('browser/state?lite=1');B.ctl=s.control;banner()}catch(e){}
  }
}
setInterval(ctlPoll,5000);ctlPoll();
// The core send() refuses while Jr is paused (and clears the box first). If the pause is ours, offer to hand back
// and then send, keeping the typed message intact.
if(typeof send==='function'){
  const prevSend=send;
  send=async function(){
    const t=($('#inp')&&$('#inp').value||'').trim();
    if(t&&B.ctl=='you'){
      sheet(`<h2>Hand back to Jr?</h2><p class="mut">You're in control of Jr's browser, so Jr is paused. Hand it back and send your message?</p>
        <button class="act pri" onclick="jbHandBackAndSend()">Hand back and send</button><button class="act" onclick="closeSheet();jbOpenLive()">Open the browser instead</button>`);
      return;
    }
    return prevSend.apply(this,arguments);
  };
  window.jbHandBackAndSend=async function(){closeSheet();const r=await post('release',{no_resume:true});B.resume='';B.ctl='jr';banner();if(r.paused){toast('Jr is still paused (you paused it earlier).');return}send()};
}
window.addEventListener('keydown',e=>{if(e.key=='Escape'&&LV.open&&document.activeElement.tagName!='INPUT')jbCloseLive()});
if(typeof view!=='undefined'&&view=='computer')loadComp();
})();

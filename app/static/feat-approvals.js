// feature: approvals -- "Needs you", approvals, review states, suggestions, autonomy rules.
(function(){
'use strict';
const css=`
.ap-h{display:flex;align-items:center;gap:10px;margin:18px 4px 8px;font-size:15px;font-weight:600;letter-spacing:.02em;color:var(--tx)}
.ap-h svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.8}
.ap-h em{font-style:normal;font-size:12px;font-weight:600;min-width:20px;height:20px;border-radius:10px;padding:0 6px;display:inline-flex;align-items:center;justify-content:center;background:rgba(229,118,107,.18);color:var(--bad)}
.ap-h.sug{color:#e9c46a}.ap-h.sug em{background:rgba(233,196,106,.15);color:#e9c46a}
.ap-h.tk{margin-top:22px}
.ap-card{position:relative;border-radius:24px;padding:16px 16px 14px;margin:10px 0;background:rgba(255,255,255,.065);backdrop-filter:blur(26px) saturate(1.7);-webkit-backdrop-filter:blur(26px) saturate(1.7);border:1px solid rgba(255,255,255,.12);box-shadow:inset 0 1px 0 rgba(255,255,255,.16),0 10px 30px rgba(0,0,0,.3);transition:opacity .35s,transform .35s;overflow:hidden}
.ap-card.ask{background:linear-gradient(160deg,rgba(255,196,107,.16),rgba(255,255,255,.05) 55%)}
.ap-card.blk{background:linear-gradient(160deg,rgba(229,118,107,.13),rgba(255,255,255,.045) 55%)}
.ap-card.sg{background:linear-gradient(160deg,rgba(233,196,106,.10),rgba(255,255,255,.045) 55%)}
.ap-card.gone{opacity:0;transform:scale(.97)}
.ap-meta{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--mut);margin-bottom:8px;padding-right:34px}
.ap-meta .av{width:22px;height:22px;border-radius:50%;background:var(--acc);flex:none;box-shadow:0 0 0 3px rgba(255,196,107,.18)}
.ap-meta .lg{width:24px;height:24px;border-radius:7px;background:rgba(255,255,255,.12);display:inline-flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:var(--tx);flex:none}
.ap-meta .tag{font-size:11px;font-weight:600;padding:2px 8px;border-radius:9px;background:rgba(229,118,107,.16);color:var(--bad);text-transform:uppercase;letter-spacing:.04em}
.ap-t{font-size:17px;font-weight:600;line-height:1.35}
.ap-b{color:#c9c3bc;font-size:15px;margin-top:5px;white-space:pre-wrap;word-wrap:break-word}
.ap-r{color:#e7a59d;font-size:14px;margin-top:6px}
.ap-x{position:absolute;top:4px;right:4px;width:44px;height:44px;border-radius:50%;border:0;background:transparent;color:var(--mut);font-size:20px;line-height:1}
.ap-o{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
.ap-o.col{flex-direction:column}
.ap-btn{flex:1;min-width:0;min-height:44px;border-radius:22px;border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.07);color:var(--tx);font-weight:500;font-size:15px;line-height:1.2;font-family:inherit;padding:10px 14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:transform .12s,background .2s}
.ap-btn:active{transform:scale(.97)}
.ap-btn.pri{background:#eeebff;color:#15122f;border-color:#eeebff}
.ap-btn.bad{color:#f0a49b}
.ap-btn.wide{flex:1.7}
.ap-btn[disabled]{opacity:.45}
.ap-o.col .ap-btn{flex:none;width:100%;text-align:left;padding-left:18px}
.ap-txt{display:flex;gap:8px;align-items:flex-end;margin-top:12px;background:rgba(0,0,0,.25);border:1px solid rgba(255,255,255,.12);border-radius:22px;padding:6px 6px 6px 14px}
.ap-txt textarea{flex:1;background:transparent;border:0;outline:0;color:var(--tx);font:inherit;font-size:16px;resize:none;padding:7px 0;max-height:120px}
.ap-txt button{width:38px;height:38px;border-radius:50%;border:0;background:#eeebff;color:#15122f;font-size:18px;flex:none}
.ap-done{margin-top:12px;color:var(--ok);font-size:15px;display:flex;align-items:center;gap:8px}
.ap-tl .row{cursor:pointer;border-bottom:1px solid rgba(255,255,255,.06);align-items:center}
.ap-tl .row>div:nth-child(2){flex:1;min-width:0}
.ap-tl .row .t,.ap-tl .row .s{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ap-tl .row .cv{color:#5a5390;font-size:20px;flex:none}
.ap-tl .ic{margin-top:0}
.ic.review{border-color:var(--ok);box-shadow:0 0 0 3px rgba(111,191,115,.16)}
.ic.done{border-color:var(--ok);background:var(--ok);position:relative}
.ic.done:after{content:'';position:absolute;left:5px;top:1px;width:5px;height:10px;border:solid #15122f;border-width:0 2px 2px 0;transform:rotate(45deg)}
.ic.needs{border-color:var(--bad);background:rgba(229,118,107,.25)}
.ic.closed{border-color:#5a5390;opacity:.6}
.ap-empty{padding:40px 10px;text-align:center;color:var(--mut)}
.ap-empty b{display:block;color:var(--tx);font-size:18px;font-weight:500;margin-bottom:4px}
.ap-sh .st{display:inline-flex;align-items:center;gap:8px;font-size:14px;color:var(--mut);padding:6px 12px 6px 8px;border-radius:16px;background:rgba(255,255,255,.07)}
.ap-sh .st .ic{width:16px;height:16px;margin:0;border-width:2px}
.ap-sh .st .ic.done:after{left:3px;top:0;width:4px;height:8px}
.ap-sh h2{margin:12px 0 6px;font-size:21px;line-height:1.3}
.ap-kv{display:flex;gap:10px;padding:10px 2px;border-bottom:1px solid rgba(255,255,255,.07);font-size:15px}.ap-kv span:first-child{color:var(--mut);width:74px;flex:none}.ap-kv span:last-child{min-width:0;word-wrap:break-word;white-space:pre-wrap}
.ap-kv a{color:var(--blue);text-decoration:none;word-break:break-all}
.ap-sh .ap-o{margin-top:18px}
.ap-hint{font-size:13px;color:var(--mut);margin-top:12px;text-align:center}
#ap-inline{position:absolute;left:12px;right:12px;z-index:7;display:none;border-radius:26px;padding:14px 14px 12px;background:rgba(36,26,22,.78);backdrop-filter:blur(26px) saturate(1.7);-webkit-backdrop-filter:blur(26px) saturate(1.7);border:1px solid rgba(255,196,107,.35);box-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 12px 40px rgba(0,0,0,.5);animation:apIn .3s ease}
#ap-inline.on{display:block}
#ap-inline .ap-card{all:unset;display:block}
#ap-inline .ap-meta{margin-bottom:4px}
#ap-inline .ap-t{font-size:16px}
#ap-inline .ap-b{font-size:14px;max-height:66px;overflow:auto}
#ap-inline .ap-o{margin-top:10px;flex-wrap:nowrap;overflow-x:auto}
#ap-inline .ap-btn{flex:1 0 auto;min-height:40px;padding:8px 16px}
@keyframes apIn{from{opacity:0;transform:translateY(10px)}}
.ap-toast{position:absolute;left:50%;top:calc(70px + env(safe-area-inset-top));transform:translateX(-50%);z-index:60;padding:10px 18px;border-radius:22px;font-size:15px;background:rgba(30,30,30,.88);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);border:1px solid rgba(255,255,255,.14);box-shadow:0 8px 30px rgba(0,0,0,.45);animation:apIn .25s ease;white-space:nowrap}
.ar-in{color:var(--mut);font-size:15px;margin:-4px 4px 14px}
.ar-leg{display:flex;gap:8px;margin:0 2px 6px;flex-wrap:wrap}.ar-leg span{font-size:12px;padding:4px 10px;border-radius:12px;background:rgba(255,255,255,.06);color:var(--mut)}.ar-leg b{font-weight:600}
.ar-g{font-size:13px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);margin:20px 6px 8px}
.ar-box{border-radius:22px;background:rgba(255,255,255,.055);border:1px solid rgba(255,255,255,.1);box-shadow:inset 0 1px 0 rgba(255,255,255,.1);overflow:hidden}
.ar-row{padding:14px;border-bottom:1px solid rgba(255,255,255,.07);display:flex;align-items:center;gap:12px}
.ar-row:last-child{border-bottom:0}
.ar-row .l{flex:1;min-width:0}.ar-row .l b{display:block;font-weight:500;font-size:16px;line-height:1.3}.ar-row .l div{font-size:13px;color:var(--mut);margin-top:2px}
.seg{display:flex;flex:none;background:rgba(0,0,0,.35);border:1px solid rgba(255,255,255,.1);border-radius:16px;padding:3px;gap:2px}
.seg button{border:0;background:transparent;color:var(--mut);font-weight:500;font-size:13px;line-height:1;font-family:inherit;padding:8px 9px;border-radius:13px;min-width:44px;transition:background .2s,color .2s}
.seg button.on.auto{background:rgba(111,191,115,.22);color:#9fe0a2}
.seg button.on.ask{background:rgba(255,196,107,.25);color:#f2b096}
.seg button.on.never{background:rgba(229,118,107,.22);color:#f3a69e}
.ar-row.lk .l b{color:#cfc9c2}
.ar-lock{display:inline-flex;align-items:center;gap:6px;flex:none;font-size:12px;color:var(--mut);padding:7px 10px;border-radius:13px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08)}
.ar-lock svg{width:14px;height:14px;stroke:currentColor;fill:none;stroke-width:2}
.ar-foot{font-size:13px;color:var(--mut);margin:16px 6px}
.ap-sk{height:84px;border-radius:24px;margin:10px 0;background:linear-gradient(100deg,rgba(255,255,255,.04) 30%,rgba(255,255,255,.09) 50%,rgba(255,255,255,.04) 70%);background-size:300% 100%;animation:apSk 1.3s linear infinite}
.ap-sk.s{height:56px;border-radius:16px}
@keyframes apSk{from{background-position:100% 0}to{background-position:-100% 0}}
.ap-err{padding:34px 10px;text-align:center;color:var(--mut)}.ap-err b{display:block;color:var(--tx);font-size:17px;font-weight:500;margin-bottom:4px}
.ap-err .ap-btn{flex:none;width:auto;margin-top:14px;padding:10px 22px}
.msg.u.ap-chip{background:transparent!important;border:0;padding:2px 0;margin:2px 0 2px auto;max-width:92%}
.ap-chip .ap-cp{display:inline-flex;align-items:center;gap:8px;padding:7px 12px 7px 9px;border-radius:16px;background:rgba(111,191,115,.1);border:1px solid rgba(111,191,115,.22);color:#cfe9d0;font-size:14px;line-height:1.3}
.ap-chip .ap-cp svg{flex:none;color:var(--ok)}
.ap-chip .ap-cq{display:block;color:var(--mut);font-size:12px;text-align:right;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
`;
const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);

const IC={
 bulb:'<svg viewBox="0 0 24 24"><path d="M9 18h6M10 21h4M12 3a6 6 0 00-3.6 10.8c.7.6 1.1 1.3 1.1 2.2h5c0-.9.4-1.6 1.1-2.2A6 6 0 0012 3z"/></svg>',
 bell:'<svg viewBox="0 0 24 24"><path d="M6 16V11a6 6 0 0112 0v5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 004 0"/></svg>',
 list:'<svg viewBox="0 0 24 24"><path d="M4 7l2 2 3-3M12 8h8M4 16l2 2 3-3M12 17h8"/></svg>',
 lock:'<svg viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/></svg>',
 shield:'<svg width="22" height="22" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" fill="none"><path d="M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/></svg>',
 check:'<svg width="16" height="16" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.4" fill="none"><path d="M5 12l5 5 9-10"/></svg>'
};
const NM={working:'Working',review:'Ready for review',needs:'Needs you',queued:'Queued',done:'Done',closed:'Closed'};
const ea=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const cap=s=>{s=String(s||'');return s?s[0].toUpperCase()+s.slice(1):s};
function ago(ts){if(!ts)return '';const d=Date.now()/1000-ts;if(d<60)return 'now';if(d<3600)return Math.floor(d/60)+'m ago';if(d<86400)return Math.floor(d/3600)+'h ago';return Math.floor(d/86400)+'d ago'}
function toast(t){document.querySelectorAll('.ap-toast').forEach(e=>e.remove());const d=document.createElement('div');d.className='ap-toast';d.textContent=t;$('#app').appendChild(d);setTimeout(()=>d.remove(),2200)}
const post=(p,b)=>api(p,{method:'POST',body:JSON.stringify(b)});
const CH={};async function chans(){try{(await api('channels')).forEach(c=>CH[c.id]=c.name)}catch(e){}}
const tname=t=>CH[t]||(t&&t.startsWith('sug-')?'Suggestion':t?'Chat':'');
const safeUrl=u=>{u=String(u||'').trim();return /^https?:\/\//i.test(u)?u:''};
const buzz=()=>{try{if(navigator.vibrate&&(!navigator.userActivation||navigator.userActivation.hasBeenActive))navigator.vibrate(8)}catch(e){}};
function openThread(t){if(!t)return;thread=t;localStorage.jrthread=t;since=0;seen=new Set();$('#msgs').innerHTML='';$('#steps').innerHTML='';closeSheet();closePage();show('chat');try{loadChannels()}catch(e){}apInline(true)}
window.apOpenThread=openThread;

// ---------- cards
function apCard(a,inline){
 const opts=a.options||[];let act='';
 if(a.kind=='text')act=`<div class="ap-txt"><textarea rows="1" placeholder="Type your answer" data-tx="${a.id}"></textarea><button data-act="atext" data-id="${a.id}" aria-label="send">&#8593;</button></div>`;
 else{const col=!inline&&(opts.length>2||opts.some(o=>o.length>16));act=`<div class="ap-o${col?' col':''}">`+opts.map((o,i)=>`<button class="ap-btn${i==0?' pri':''}" data-act="ans" data-id="${a.id}" data-v="${ea(o)}">${ea(o)}</button>`).join('')+'</div>'}
 const th=a.thread?' · '+ea(tname(a.thread)):'';
 return `<div class="ap-card ask" data-card="a${a.id}">${inline?'':`<button class="ap-x" data-act="aexp" data-id="${a.id}" aria-label="dismiss">&times;</button>`}<div class="ap-meta"><span class="av"></span><span>Jr asks${inline?'':th} · ${ago(a.created)}</span></div><div class="ap-t">${ea(a.title)}</div>${a.body?`<div class="ap-b">${ea(a.body)}</div>`:''}${act}</div>`}
function appCard(x){return `<div class="ap-card blk" data-card="p${x.id}"><div class="ap-meta"><span class="lg">${ea(cap(x.company)[0]||'?')}</span><span>Application</span><span class="tag">${x.status=='needs_you'?'Needs you':'Blocked'}</span></div><div class="ap-t">${ea(cap(x.company))} · ${ea(x.title)}</div>${x.reason?`<div class="ap-r">${ea(x.reason)}</div>`:''}<div class="ap-o"><button class="ap-btn pri wide" data-act="take" data-url="${ea(safeUrl(x.url))}"${safeUrl(x.url)?'':' disabled'}>Take control</button><button class="ap-btn" data-act="retry" data-id="${x.id}">Retry</button><button class="ap-btn bad" data-act="skip" data-id="${x.id}">Skip</button></div></div>`}
function runCard(r){return `<div class="ap-card blk" data-card="r${r.id}"><div class="ap-meta"><span class="av" style="background:var(--bad);box-shadow:0 0 0 3px rgba(229,118,107,.18)"></span><span>Run failed · ${ea(tname(r.thread))} · ${ago(r.ts)}</span></div><div class="ap-t">${ea(r.prompt||'(no prompt)')}</div><div class="ap-o"><button class="ap-btn pri" data-act="chat" data-th="${ea(r.thread)}">Open chat</button><button class="ap-btn" data-act="rdone" data-id="${r.id}">Dismiss</button></div></div>`}
function sugCard(s){return `<div class="ap-card sg" data-card="s${s.id}"><div class="ap-meta"><span style="color:#e9c46a;display:inline-flex">${IC.bulb.replace('<svg','<svg width="18" height="18" stroke="currentColor" fill="none" stroke-width="1.8"')}</span><span>Jr suggests · ${ago(s.created)}</span></div><div class="ap-t">${ea(s.title)}</div>${s.body?`<div class="ap-b">${ea(s.body)}</div>`:''}<div class="ap-o"><button class="ap-btn pri" data-act="sdo" data-id="${s.id}">Do it</button><button class="ap-btn" data-act="sdis" data-id="${s.id}">Dismiss</button></div></div>`}

// ---------- Tasks view (replaces loadTasks; Today/All tabs still drive the global `filter`)
const S={sig:'',lock:0,tasks:[]};
const SK='<div class="ap-sk"></div><div class="ap-sk"></div><div class="ap-sk s"></div><div class="ap-sk s"></div><div class="ap-sk s"></div>';
async function apLoadTasks(force){
 const el=$('#tasklist');if(!el)return;
 if(!S.sig&&!el.querySelector('.ap-sk,.ap-card,.ap-tl'))el.innerHTML=SK;
 const ae=document.activeElement;if(!force&&ae&&el.contains(ae)&&ae.tagName=='TEXTAREA'&&ae.value)return;
 if(!force&&Date.now()<S.lock)return;
 let n,s,t;
 try{[n,s,t]=await Promise.all([api('approvals/needs'),api('approvals/suggestions'),api('approvals/tasks').then(r=>Array.isArray(r)?r:api('tasks'))])}catch(e){n=null}
 if(!n||n.error||!Array.isArray(t)){if(!el.querySelector('.ap-card,.ap-tl')||el.querySelector('.ap-sk')){S.sig='';el.innerHTML='<div class="ap-err"><b>Can\'t reach Jr right now</b>The Mac may be restarting or you\'re offline.<div><button class="ap-btn" data-act="reload">Try again</button></div></div>'}return}
 if(!Object.keys(CH).length)await chans();
 const sig=JSON.stringify([n,s,t,filter,Math.floor(Date.now()/60000)]);if(!force&&sig==S.sig)return;S.sig=sig;
 const items=(n&&n.items)||[];s=Array.isArray(s)?s:[];S.tasks=Array.isArray(t)?t:[];
 const shown=new Set(items.filter(i=>i.type=='app').map(i=>'app'+i.id).concat(items.filter(i=>i.type=='run').map(i=>'run'+i.id)));
 const order=['needs','working','review','queued','done','closed'];
 let list=S.tasks.filter(x=>!shown.has(x.id));
 const now=Date.now()/1000;
 if(filter=='today')list=list.filter(x=>['needs','working','queued'].includes(x.state)||(x.state=='review'&&now-(x.ts||0)<48*3600));
 list.sort((a,b)=>order.indexOf(a.state)-order.indexOf(b.state)||(b.ts||0)-(a.ts||0));
 let h='';
 if(items.length)h+=`<div class="ap-h" style="color:#f0a49b">${IC.bell}<span>Needs you</span><em>${items.length}</em></div>`+items.map(i=>i.type=='approval'?apCard(i):i.type=='app'?appCard(i):runCard(i)).join('');
 if(s.length)h+=`<div class="ap-h sug">${IC.bulb}<span>Suggested</span><em>${s.length}</em></div>`+s.map(sugCard).join('');
 h+=`<div class="ap-h tk">${IC.list}<span>${filter=='today'?'In progress':'All tasks'}</span></div><div class="ap-tl">`+(list.map(x=>`<div class="row" data-act="task" data-id="${ea(x.id)}"><div class="ic ${x.state}"></div><div><div class="t">${ea(x.src=='apply'?cap(x.title):x.title)}</div><div class="s">${NM[x.state]||x.state}${x.who?' · '+ea(x.who):''}${x.thread?' · '+ea(tname(x.thread)):''}${x.ts?' · '+ago(x.ts):''}</div></div><span class="cv">&rsaquo;</span></div>`).join('')||(items.length||s.length?'<div class="ap-empty">Nothing else in progress.</div>':'<div class="ap-empty"><b>All clear</b>Nothing needs you right now.</div>'))+'</div>';
 el.innerHTML=h;
}
loadTasks=function(){return apLoadTasks(false)};
window.apLoadTasks=apLoadTasks;

function settle(card,html){if(!card)return;const o=card.querySelector('.ap-o,.ap-txt');const d=`<div class="ap-done">${IC.check}<span>${html}</span></div>`;if(o)o.outerHTML=d;else card.insertAdjacentHTML('beforeend',d);const x=card.querySelector('.ap-x');if(x)x.remove();S.lock=Date.now()+1500;setTimeout(()=>{card.classList.add('gone');setTimeout(()=>{S.sig='';if(view=='tasks')apLoadTasks(true);apInline(true)},380)},950)}
function fail(msg){toast(msg||'Something went wrong');S.lock=0;S.sig='';apLoadTasks(true);apInline(true)}
async function answer(id,v,card){settle(card,'Sent: '+ea(v));const r=await post('approvals/answer',{id:+id,answer:v}).catch(()=>({error:'offline'}));if(r.error)fail(r.error=='already answered'?'Already answered':r.error);else toast(r.delivery=='queued'?'Answer queued, Jr is busy':r.delivery=='none'?'Answer saved':'Answer sent to Jr')}

async function onAct(e){
 const b=e.target.closest('[data-act]');if(!b)return;const a=b.dataset.act,id=b.dataset.id,card=b.closest('.ap-card');
 if(a=='ans')return answer(id,b.dataset.v,card);
 if(a=='atext'){const ta=card.querySelector('textarea');const v=(ta.value||'').trim();if(!v){ta.focus();return}return answer(id,v,card)}
 if(a=='aexp'){settle(card,'Dismissed');const r=await post('approvals/expire',{id:+id});if(r.error)fail(r.error);return}
 if(a=='take'){const u=safeUrl(b.dataset.url);if(!u)return toast('No safe link for this one');if(typeof window.openTakeover=='function')window.openTakeover(u);else window.open(u,'_blank','noopener');return}
 if(a=='retry'||a=='skip'){settle(card,a=='retry'?'Queued again. Jr will retry it.':'Skipped');const r=await post('approvals/app_action',{app_id:+id,action:a});if(r.error)fail(r.error);return}
 if(a=='chat')return openThread(b.dataset.th);
 if(a=='rdone'){settle(card,'Dismissed');const r=await post('approvals/review',{task_id:'run'+id,state:'done'});if(r.error)fail(r.error);return}
 if(a=='sdis'){settle(card,'Dismissed');const r=await post('approvals/suggestions',{id:+id,action:'dismiss'});if(r.error)fail(r.error);return}
 if(a=='sdo'){b.disabled=true;b.textContent='Starting…';const r=await post('approvals/suggestions',{id:+id,action:'do'});if(r.error){b.disabled=false;b.textContent='Do it';return toast(r.error)}S.sig='';return openThread(r.thread)}
 if(a=='task')return taskSheet(id);
 if(a=='reload'){S.sig='';$('#tasklist').innerHTML=SK;return apLoadTasks(true)}
 if(a=='mark'){const r=await post('approvals/review',{task_id:id,state:b.dataset.s});if(r.error)return toast(r.error);closeSheet();toast(b.dataset.s=='done'?'Marked done':'Back in review');S.sig='';return apLoadTasks(true)}
}
document.addEventListener('click',e=>{if(e.target.closest('#tasklist,#ap-inline,#sheet'))onAct(e)});
document.addEventListener('keydown',e=>{if(e.key=='Enter'&&!e.shiftKey&&e.target.matches&&e.target.matches('[data-tx]')){e.preventDefault();const b=e.target.parentNode.querySelector('[data-act=atext]');b&&b.click()}});
document.addEventListener('input',e=>{if(e.target.matches&&e.target.matches('[data-tx]')){e.target.style.height='auto';e.target.style.height=Math.min(120,e.target.scrollHeight)+'px'}});

// ---------- task detail sheet
const kv=(k,v)=>v?`<div class="ap-kv"><span>${k}</span><span>${v}</span></div>`:'';
function taskSheet(id){
 const x=S.tasks.find(t=>t.id==id);if(!x)return;
 const isApp=x.src=='apply';let btn='';
 if(x.state=='review')btn+=`<button class="ap-btn pri" data-act="mark" data-id="${ea(x.id)}" data-s="done">Mark done</button>`;
 if(x.state=='needs'&&!isApp)btn+=`<button class="ap-btn" data-act="mark" data-id="${ea(x.id)}" data-s="done">Dismiss</button>`;
 if(x.marked)btn+=`<button class="ap-btn" data-act="mark" data-id="${ea(x.id)}" data-s="review">Back to review</button>`;
 if(x.thread)btn+=`<button class="ap-btn${btn?'':' pri'}" data-act="chat" data-th="${ea(x.thread)}">Open chat</button>`;
 const url=safeUrl(x.url);if(isApp&&url)btn+=`<button class="ap-btn${btn?'':' pri'}" data-act="take" data-url="${ea(url)}">${x.state=='needs'?'Take control':'Open posting'}</button>`;
 const note=x.note||x.detail||'';
 sheet(`<div class="ap-sh"><span class="st"><i class="ic ${x.state}"></i>${NM[x.state]||x.state}${x.marked?' · by you':''}</span><h2>${ea(x.src=='apply'?cap(x.title):x.title)}</h2>
 ${kv('Source',isApp?'Add-on':'Chat')}${kv('Thread',x.thread?ea(tname(x.thread))+(x.runs>1?` · ${x.runs} turns`:''):'')}
 ${kv('Started',(x.started||x.ts)?new Date((x.started||x.ts)*1000).toLocaleString([], {dateStyle:'medium',timeStyle:'short'}):'')}${kv('Updated',x.updated?ea(x.updated):'')}
 ${kv('Asked',x.prompt&&x.prompt!=x.title&&!AP_RE.test(x.prompt.trim())?ea(x.prompt):'')}${kv('Notes',note?ea(note):'')}
 ${kv('Link',url?`<a href="${ea(url)}" target="_blank" rel="noopener noreferrer">${ea(url.replace(/^https?:\/\//,''))}</a>`:'')}
 ${btn?`<div class="ap-o">${btn}</div>`:''}${x.state=='review'?'<div class="ap-hint">Only you mark work done. Jr hands it back for review.</div>':''}</div>`);
}
window.apTaskSheet=taskSheet;

// ---------- inline approval above the chat composer
const IL=document.createElement('div');IL.id='ap-inline';$('#app').appendChild(IL);
let ilSig='';
function placeIL(){const v=$('#v-chat');const c=$('#composer');if(!IL.classList.contains('on')||!c||c.style.display=='none'){v.style.removeProperty('padding-bottom');return}const top=c.getBoundingClientRect().top,ab=$('#app').getBoundingClientRect().bottom;IL.style.bottom=(ab-top+10)+'px';v.style.setProperty('padding-bottom',(IL.offsetHeight+230)+'px','important')}
async function apInline(force){
 if(view!='chat'||!TOKEN){IL.classList.remove('on');placeIL();return}
 const ae=document.activeElement;if(!force&&ae&&IL.contains(ae)&&ae.value)return;
 if(!force&&Date.now()<S.lock)return;
 let ps;try{ps=await api('approvals/list?status=pending&thread='+encodeURIComponent(thread))}catch(e){return}
 if(view!='chat')return;
 if(!Array.isArray(ps)||!ps.length){IL.classList.remove('on');ilSig='';placeIL();return}
 const a=ps[ps.length-1];const sig=JSON.stringify([a.id,ps.length,thread]);
 if(sig!=ilSig||!IL.classList.contains('on')){ilSig=sig;const wasOn=IL.classList.contains('on');IL.innerHTML=apCard(a,true).replace('Jr asks',ps.length>1?`Jr asks · 1 of ${ps.length}`:'Jr asks');IL.classList.add('on');placeIL();if(!wasOn)setTimeout(()=>{$('#v-chat').scrollTop=1e9},60)}
 placeIL();
}
window.apInline=apInline;
setInterval(()=>{if(!document.hidden)apInline(false)},3000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden){apInline(true);if(view=='tasks')apLoadTasks(false)}});
const _show=show;show=function(v){_show(v);if(v!='chat'){IL.classList.remove('on');placeIL()}else apInline(true)};
window.addEventListener('resize',placeIL);
$('#inp')&&$('#inp').addEventListener('input',()=>setTimeout(placeIL,0));

// ---------- answer deliveries render as a compact "You answered" chip, not a raw bracketed bubble
const AP_RE=/^\[[^\]"]{1,60} answered your question "([\s\S]*)": ([\s\S]*)\]$/;  // prefix: jrconfig.ANS_PREFIX
function chipify(n){if(!n.classList||!n.classList.contains('u')||n.classList.contains('ap-chip'))return;const m=AP_RE.exec((n.textContent||'').trim());if(!m)return;n.classList.add('ap-chip');n.innerHTML=`<span class="ap-cp">${IC.check}<span>You answered: <b>${ea(m[2])}</b></span></span><span class="ap-cq">${ea(m[1])}</span>`}
const msgsEl=$('#msgs');if(msgsEl){new MutationObserver(ms=>ms.forEach(m=>m.addedNodes.forEach(chipify))).observe(msgsEl,{childList:true});msgsEl.querySelectorAll('.msg.u').forEach(chipify)}

// ---------- autonomy rules page
async function openRules(){
 const RL=await api('approvals/rules').catch(()=>null);if(!Array.isArray(RL))return toast('Could not load rules');
 const seg=r=>`<div class="seg">${['auto','ask','never'].map(v=>`<button class="${v}${r.value==v?' on':''}" data-rk="${ea(r.key)}" data-rv="${v}">${cap(v)}</button>`).join('')}</div>`;
 const mine=RL.filter(r=>!r.locked),hard=RL.filter(r=>r.locked);
 openPage('Autonomy rules','',`<div class="ar-in">What Jr may do on its own. Jr reads these before it acts.</div>
 <div class="ar-leg"><span><b style="color:#9fe0a2">Auto</b> just do it</span><span><b style="color:#f2b096">Ask</b> ask you first</span><span><b style="color:#f3a69e">Never</b> don't</span></div>
 <div class="ar-g">Your rules</div><div class="ar-box">${mine.map(r=>`<div class="ar-row"><div class="l"><b>${ea(r.label)}</b>${r.note?`<div>${ea(r.note)}</div>`:''}</div>${seg(r)}</div>`).join('')}</div>
 <div class="ar-g">Hard rules</div><div class="ar-box">${hard.map(r=>`<div class="ar-row lk"><div class="l"><b>${ea(r.label)}</b><div>Hard rule. ${ea(r.note||'')}</div></div><span class="ar-lock" aria-disabled="true">${IC.lock}Never</span></div>`).join('')}</div>
 <div class="ar-foot">Hard rules are locked and can't be changed here. Anything not listed counts as Ask.</div>`);
}
window.openRules=openRules;
document.addEventListener('click',async e=>{const b=e.target.closest('#page [data-rk]');if(!b)return;const segEl=b.parentNode,prev=segEl.querySelector('.on');if(prev==b)return;segEl.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x==b));buzz();const r=await post('approvals/rules',{key:b.dataset.rk,value:b.dataset.rv}).catch(()=>({error:'offline'}));if(r.error){toast(r.error);segEl.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x==prev))}});

// ---------- account menu entry
const _who=$('#who').onclick;
$('#who').onclick=function(e){if(_who)_who.call(this,e);const sh=$('#sheet');if(sh&&!sh.querySelector('[data-ap-rules]'))sh.insertAdjacentHTML('beforeend',`<div class="lrow" data-ap-rules onclick="closeSheet();openRules()"><span style="display:inline-flex">${IC.shield}</span><span>Autonomy rules</span><span>&rsaquo;</span></div>`)};

// ---------- deep links from push (/#tasks, /#rules)
function route(){const h=location.hash;if(h!='#tasks'&&h!='#rules')return;try{history.replaceState(null,'',location.pathname+location.search)}catch(e){}if(h=='#tasks')show('tasks');else openRules()}
window.addEventListener('hashchange',route);route();
chans();
if(view=='tasks')apLoadTasks(true);
apInline(true);
})();

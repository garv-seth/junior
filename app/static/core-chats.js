// Core: stable phone layout, uniform buttons, chat list + channels drawer, channel feed, transcripts.
(function(){
const st=document.createElement('style');st.textContent=`
html,body{position:fixed;inset:0;overflow:hidden;overscroll-behavior:none;width:100%}
#app{position:fixed;left:0;right:0;top:0;height:var(--appH,100dvh)!important;overflow:clip!important}
.view{overscroll-behavior:contain;-webkit-overflow-scrolling:touch}
.top .pill,.top .orb{height:52px!important;min-width:52px;border-radius:999px!important}
.orb{width:52px!important}
.composer{border-radius:999px!important;padding:6px!important;gap:6px!important;align-items:center!important}
.composer .send,.composer .send.plus{width:46px!important;height:46px!important;border-radius:999px!important;flex:none;display:flex;align-items:center;justify-content:center;padding:0;font-size:22px}
.composer .send svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:2}
.nav{height:64px;align-items:stretch!important}
.navp{border-radius:999px!important;align-items:center;height:64px;padding:6px!important}
.navp button{height:52px;border-radius:999px!important;flex:1;justify-content:center}
.nav>button{width:64px!important;height:64px!important;border-radius:999px!important}
.chathd{position:sticky;top:-8px;z-index:3;display:flex;align-items:center;gap:8px;margin-top:-8px;padding:14px 2px 12px;background:rgba(21,18,47,.5);backdrop-filter:blur(16px) saturate(1.4);-webkit-backdrop-filter:blur(16px) saturate(1.4);-webkit-mask-image:linear-gradient(#000 80%,transparent);mask-image:linear-gradient(#000 80%,transparent)}
.chathd .cn{font-size:13px;color:var(--mut);padding:4px 10px;border-radius:999px;background:rgba(255,255,255,.08)}
.chathd .tt{font-weight:600;flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chathd button{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.12);color:var(--tx);border-radius:999px;width:38px;height:38px;font-size:20px;flex:none}
.drawer{display:flex;flex-direction:column;overflow:hidden}
.drawer .newc{display:flex;align-items:center;gap:10px;justify-content:center;background:#eeebff;color:#15122f;border:0;border-radius:999px;height:48px;font:inherit;font-weight:600;margin:4px 0 14px}
.drawer h4{margin:14px 4px 6px;color:var(--mut);font-weight:500;font-size:13px;text-transform:uppercase;letter-spacing:.06em}
.drawer .chl{display:flex;gap:8px;flex-wrap:wrap}
.drawer .chl span{padding:8px 14px;border-radius:999px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.1);font-size:14px}
.drawer .chl span.on{background:var(--acc);border-color:var(--acc);color:var(--onacc)}
.drawer .lst{flex:1;overflow-y:auto;margin:0 -6px;padding:0 6px 30px}
.drawer .ci{padding:11px 12px;border-radius:16px;margin:2px 0}.drawer .ci.on{background:rgba(255,255,255,.1)}
.drawer .ci b{display:block;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.drawer .ci div{color:var(--mut);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.feed{margin:4px 0 14px}.feed .fc{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border-radius:16px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08);margin:6px 0;font-size:14px}
.feed .fc i{width:10px;height:10px;border-radius:50%;margin-top:6px;flex:none}.feed .fc .m{flex:1;min-width:0}.feed .fc .m div{color:var(--mut);font-size:13px}
.feed .more{color:var(--mut);font-size:13px;padding:4px 6px}
.tr{padding:8px 4px}.tr.user{color:#f3d9cc}.tr.tool{color:var(--mut);font-size:13px}.tr.assistant{white-space:pre-wrap}
`;document.head.appendChild(st);

// stable height (Android URL bar / keyboard)
function fit(){const h=(window.visualViewport?visualViewport.height:innerHeight);document.documentElement.style.setProperty('--appH',h+'px');window.scrollTo(0,0)}
const app=$('#app');app.addEventListener('scroll',()=>{if(app.scrollTop)app.scrollTop=0});
fit();(window.visualViewport||window).addEventListener('resize',fit);addEventListener('orientationchange',()=>setTimeout(fit,300));
document.addEventListener('focusout',()=>setTimeout(fit,50));

// mic icon instead of emoji
const mic=$('#mic');if(mic){mic.innerHTML='<svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0014 0M12 18v3"/></svg>';}
const sb=$('#send');if(sb)sb.innerHTML='<svg viewBox="0 0 24 24" style="stroke:#111"><path d="M12 19V5M6 11l6-6 6 6"/></svg>';

let CH={everything:'Everything'};
window.CH=CH;
let CHATS=[],drawerCh=localStorage.jrdch||'all';
window.curChannel=()=>CH[thread]?thread:((CHATS.find(c=>c.id==thread)||{}).channel||'everything');
function rel(ts){if(!ts)return 'new';const s=Date.now()/1000-ts;if(s<60)return 'now';if(s<3600)return Math.floor(s/60)+'m';if(s<86400)return Math.floor(s/3600)+'h';return Math.floor(s/86400)+'d'}
window.openChat=function(id){thread=id;localStorage.jrthread=id;since=0;seen=new Set();$('#msgs').innerHTML='';$('#steps').innerHTML='';$('#drawer').classList.remove('on');$('#scrim').classList.remove('on');show('chat');header();feed();poll()};
async function refreshChats(){try{CHATS=await api('chats')}catch(e){}}
async function loadCH(){try{const items=await api('channels');if(Array.isArray(items)){items.forEach(c=>{if(c.id&&c.name&&c.sub!=='Session')CH[c.id]=c.name});header()}}catch(e){}}
function header(){let h=$('#chathd');if(!h){h=document.createElement('div');h.id='chathd';h.className='chathd';$('#v-chat').prepend(h)}
 const c=CHATS.find(x=>x.id==thread);const ch=curChannel();const nm=CH[thread]?'Main chat':((c&&c.name)||'New chat');
 h.innerHTML=`<span class="cn">${esc(CH[ch]||ch)}</span><span class="tt" id="chtitle">${esc(nm)}</span><button aria-label="new chat" id="hdnew">+</button>`;
 $('#hdnew').onclick=()=>newChat(ch);
 $('#chtitle').onclick=async()=>{if(CH[thread])return;const n=prompt('Rename chat',nm);if(n){await api('thread/rename',{method:'POST',body:JSON.stringify({id:thread,name:n})});await refreshChats();header()}}}
window.newChat=async function(ch){const r=await api('thread',{method:'POST',body:JSON.stringify({name:'',channel:ch||curChannel()})});await refreshChats();openChat(r.id);setTimeout(()=>$('#inp').focus(),100)};
newSession=async function(){closeSheet();await newChat(curChannel())};

loadChannels=async function(){await refreshChats();const list=CHATS.filter(c=>drawerCh=='all'||c.channel==drawerCh);
 $('#chs').innerHTML=`<button class="newc" id="dnew">+ New chat</button><h4>Channels</h4><div class="chl">${['all',...Object.keys(CH)].map(k=>`<span data-c="${k}" class="${k==drawerCh?'on':''}">${k=='all'?'All':CH[k]}</span>`).join('')}</div><h4>Chats</h4><div class="lst">${list.map(c=>`<div class="ci ${c.id==thread?'on':''}" data-id="${esc(c.id)}" ${c.pinned?'data-pin="1"':''}><b>${c.main?'&#9679; ':''}${esc(c.main?(CH[c.id]+' · main'):c.name)}</b><div>${rel(c.ts)} · ${esc(c.last||'No messages yet')}</div></div>`).join('')||'<div class="mut" style="padding:10px">No chats here yet. Start one.</div>'}</div>`;
 $('#dnew').onclick=()=>newChat(drawerCh=='all'?'everything':drawerCh);
 document.querySelectorAll('.chl span').forEach(e=>e.onclick=()=>{drawerCh=e.dataset.c;localStorage.jrdch=drawerCh;loadChannels()});
 document.querySelectorAll('.ci').forEach(e=>e.onclick=()=>openChat(e.dataset.id));
 header()};
$('#menu').onclick=()=>{loadChannels();$('#drawer').classList.add('on');$('#scrim').classList.add('on')};

// send: slash skills, attachments, keep text if Jr is paused/busy
send=async function(){const inp=$('#inp');let t=inp.value.trim();if(!t&&!(window.ATT&&ATT.length))return;const raw=inp.value;
 const m=t.match(/^\/([a-z0-9-]+)\s*(.*)$/s);if(m)t=`Use the ${m[1]} skill. ${m[2]}`.trim();
 if(typeof ATT!=='undefined'&&ATT.length){t+=`\n\n[Attached files saved on your Mac: ${ATT.map(a=>a.abs).join(', ')}]`}
 inp.value='';inp.style.height='auto';
 const r=await fetch('/api/send',{method:'POST',headers:{'X-Jr-Token':TOKEN,'Content-Type':'application/json'},body:JSON.stringify({thread,text:t})});
 if(r.status==409){inp.value=raw;sheet(`<h2>Jr is paused</h2><p class="mut">Your message is still in the box.</p><button class="act pri" onclick="api('resume',{method:'POST'}).then(()=>{closeSheet();send()})">Resume Jr and send</button><button class="act" onclick="closeSheet()">Keep paused</button>`);return}
 if(typeof ATT!=='undefined'){ATT.length=0;drawAtt&&drawAtt()}
 refreshChats().then(header);poll()};
$('#send').onclick=()=>send();
$('#inp').onkeydown=e=>{if(e.key=='Enter'&&!e.shiftKey&&matchMedia('(pointer:fine)').matches){e.preventDefault();send()}};

// channel activity feed: an add-on pack can register a feed for a channel on the server (CHANNEL_FEEDS).
// Items: {key, label, title, status, note, ts}. Core Junior registers none, so this stays hidden.
const SC={done:'#6fbf73',blocked:'#e5766b',needs_you:'#e5766b',skipped:'#777',working:'#7aa7ff'};
window.feedOpen=false;
window.feed=async function(){let f=$('#feed');const ch=thread;
 let items=[];try{items=await api('channel_feed?channel='+encodeURIComponent(ch))}catch(e){}
 if(!Array.isArray(items)||!items.length||thread!==ch){f&&f.remove();return}
 if(!f){f=document.createElement('div');f.id='feed';f.className='feed';$('#msgs').before(f)}
 const show=window.feedOpen?items:items.slice(0,4);
 f.innerHTML=`<div class="mut" style="padding:2px 4px">Activity</div>`+show.map(x=>`<div class="fc" data-k="${esc(x.key||'')}" data-t="${esc(x.title||'')}" onclick="openTranscript(this.dataset.k,this.dataset.t)"><i style="background:${SC[x.status]||'#777'}"></i><div class="m"><b>${esc(x.label||x.status||'')}</b> ${esc(x.title||'')}<div>${rel(x.ts)} ago · ${esc(String(x.note||'').split(' | ')[0])}</div></div></div>`).join('')+(items.length>4?`<div class="more" onclick="feedOpen=!feedOpen;feed()">${window.feedOpen?'Show less':'Show all '+items.length}</div>`:'')};
setInterval(()=>{if(view=='chat')feed()},30000);

window.openTranscript=async function(key,title){const r=await api('transcript?key='+encodeURIComponent(key));
 openPage(esc(title||key),'',(r.items&&r.items.length)?r.items.map(i=>`<div class="tr ${i.k}">${i.k=='tool'?'&#8627; ':''}${i.k=='user'?'<b>Task:</b> ':''}${md(i.t.slice(0,i.k=='user'?600:3000))}</div>`).join(''):'<div class="empty">No transcript for this run.</div>')};

refreshChats().then(()=>{header();feed()});
loadCH();
})();

// ---- chat management: search, pin, rename, move, delete (trash + restore), clear, compact, message copy/retry
(function(){
const st=document.createElement('style');st.textContent=`
.drawer .srch2{width:100%;height:42px;border-radius:999px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.06);color:var(--tx);font:inherit;padding:0 16px;margin:0 0 4px;outline:0}
.drawer .ci{display:flex;align-items:center;gap:6px}.drawer .ci .cx{flex:1;min-width:0}.drawer .ci .dots{background:transparent;border:0;color:var(--mut);font-size:20px;width:34px;height:34px;border-radius:999px;flex:none}
.drawer .trl{color:var(--mut);font-size:14px;padding:12px 6px;border-top:1px solid rgba(255,255,255,.08);margin-top:6px}
.msg.a,.msg.u{-webkit-user-select:text;user-select:text}
`;document.head.appendChild(st);
let q='',trashView=false;
const act=async(id,action,extra={})=>{const r=await api('thread/action',{method:'POST',body:JSON.stringify({id,action,...extra})});if(r.error)alert(r.error);return r};
function rel(ts){if(!ts)return 'new';const s=Date.now()/1000-ts;if(s<60)return 'now';if(s<3600)return Math.floor(s/60)+'m';if(s<86400)return Math.floor(s/3600)+'h';return Math.floor(s/86400)+'d'}
window.chatMenu=async function(id){const all=await api('chats');const c=all.find(x=>x.id==id)||{id,name:id,main:!!CH[id],channel:'everything'};const main=c.main;
 sheet(`<h2 style="margin-bottom:4px">${esc(main?CH[id]+' · main chat':c.name)}</h2><div class="mut" style="margin:0 4px 10px">${esc(CH[c.channel]||c.channel)} · ${c.n||0} messages</div>
 ${main?'':`<div class="lrow" onclick="chatRename(${ja(id)})"><span>&#9998;</span><span>Rename</span><span></span></div>`}
 <div class="lrow" onclick="act2(${ja(id)},'pin',{on:${!c.pinned}})"><span>&#128204;</span><span>${c.pinned?'Unpin':'Pin to top'}</span><span></span></div>
 ${main?'':`<div class="lrow" onclick="chatMove(${ja(id)})"><span>&#8644;</span><span>Move to channel</span><span>${esc(CH[c.channel]||'')}</span></div>`}
 <div class="lrow" onclick="act2(${ja(id)},'compact')"><span>&#128476;</span><span>Compact Jr's memory of this chat</span><span></span></div>
 ${main?`<div class="lrow" onclick="if(confirm('Clear this chat? Messages go to trash for 30 days and Jr starts fresh here.'))act2(${ja(id)},'clear')"><span>&#129529;</span><span style="color:var(--bad)">Clear chat</span><span></span></div>`:`<div class="lrow" onclick="act2(${ja(id)},'delete')"><span>&#128465;</span><span style="color:var(--bad)">Delete</span><span>to trash</span></div>`}`)};
window.act2=async function(id,a,extra){closeSheet();if(a=='compact'){sheet('<h2>Compacting…</h2><p class="mut">Jr is summarizing this chat to free context.</p>')}
 const r=await act(id,a,extra||{});if(a=='compact'){closeSheet();if(!r.error)alert(r.ok?'Compacted.':'Compaction did not run: '+(r.out||''))}
 if((a=='delete'&&!CH[id])&&thread==id)openChat('everything');else if(a=='clear'&&thread==id)openChat(id);
 refreshAll()};
window.chatRename=async function(id){closeSheet();const n=prompt('Rename chat');if(n!==null&&n.trim()){await act(id,'rename',{name:n.trim()});refreshAll()}};
window.chatMove=function(id){sheet(`<h2>Move to</h2>`+Object.keys(CH).map(k=>`<div class="lrow" onclick="closeSheet();act(${ja(id)},'move',{channel:${ja(k)}}).then(refreshAll)"><span></span><span>${esc(CH[k])}</span><span></span></div>`).join(''))};
window.act=act;
async function refreshAll(){if($('#drawer').classList.contains('on'))await loadChannels();else{try{await loadChannels()}catch(e){}}}
const prevLoad=loadChannels;
loadChannels=async function(){await prevLoad();const lst=$('#chs .lst');if(!lst)return;
 if(trashView){const t=await api('chats?trash=1');lst.innerHTML=`<div class="mut" style="padding:6px">Deleted chats stay here for 30 days.</div>`+(t.map(c=>`<div class="ci"><div class="cx"><b>${esc(c.name)}</b><div>${rel(c.ts)} · ${esc(c.last||'')}</div></div><button class="act" style="margin:0;padding:6px 12px" onclick="act(${ja(c.id)},'restore').then(loadChannels)">Restore</button><button class="act" style="margin:0;padding:6px 12px;color:var(--bad)" onclick="if(confirm('Delete forever? This removes it from the Mac and from Jr.'))act(${ja(c.id)},'purge').then(loadChannels)">Delete</button></div>`).join('')||'<div class="empty">Trash is empty</div>');}
 else{ // search + dots
  document.querySelectorAll('#chs .ci').forEach(e=>{const id=e.dataset.id;const b=document.createElement('button');b.className='dots';b.innerHTML='&#8943;';b.setAttribute('aria-label','chat options');b.onclick=ev=>{ev.stopPropagation();chatMenu(id)};
   const cx=document.createElement('div');cx.className='cx';while(e.firstChild)cx.appendChild(e.firstChild);e.appendChild(cx);e.appendChild(b);
   const c=(window.__chats||[]);let tm;e.addEventListener('touchstart',()=>{tm=setTimeout(()=>chatMenu(id),550)},{passive:true});e.addEventListener('touchend',()=>clearTimeout(tm));e.addEventListener('touchmove',()=>clearTimeout(tm),{passive:true});
   if(q&&!e.textContent.toLowerCase().includes(q))e.style.display='none';
   if(e.querySelector('b')&&e.dataset.pin)e.querySelector('b').insertAdjacentHTML('afterbegin','&#128204; ')});
 }
 const h=$('#chs h4:nth-of-type(2)');if(h&&!$('#csearch')){h.insertAdjacentHTML('afterend',`<input class="srch2" id="csearch" placeholder="Search chats" value="${esc(q)}">`);$('#csearch').oninput=e=>{q=e.target.value.toLowerCase();document.querySelectorAll('#chs .ci').forEach(x=>x.style.display=(!q||x.textContent.toLowerCase().includes(q))?'':'none')}}
 if(h)h.innerHTML=trashView?'Trash':'Chats';
 if(!$('#chs .trl')){$('#chs').insertAdjacentHTML('beforeend',`<div class="trl" id="trl">${trashView?'&larr; Back to chats':'&#128465; Trash'}</div>`);$('#trl').onclick=()=>{trashView=!trashView;loadChannels()}}
};
// mark pinned items from data
const prevRefresh=window.openChat;
// header title opens chat menu
const hdObs=new MutationObserver(()=>{const t=$('#chtitle');if(t&&!t.dataset.m){t.dataset.m=1;t.onclick=()=>chatMenu(thread)}});hdObs.observe($('#v-chat'),{childList:true,subtree:true});
// message long-press: copy / retry
$('#msgs').addEventListener('contextmenu',e=>{const m=e.target.closest('.msg');if(!m)return;e.preventDefault();msgMenu(m)});
let lp;$('#msgs').addEventListener('touchstart',e=>{const m=e.target.closest('.msg');if(!m)return;lp=setTimeout(()=>msgMenu(m),600)},{passive:true});
['touchend','touchmove'].forEach(ev=>$('#msgs').addEventListener(ev,()=>clearTimeout(lp),{passive:true}));
function msgMenu(m){const txt=m.innerText;const isU=m.classList.contains('u');window.__mt=txt;
 sheet(`<div class="lrow" onclick="navigator.clipboard.writeText(window.__mt).then(()=>closeSheet())"><span>&#128203;</span><span>Copy</span><span></span></div>${isU?`<div class="lrow" onclick="closeSheet();$('#inp').value=window.__mt;$('#inp').focus()"><span>&#9998;</span><span>Edit and resend</span><span></span></div><div class="lrow" onclick="closeSheet();$('#inp').value=window.__mt;send()"><span>&#8635;</span><span>Send again</span><span></span></div>`:`<div class="lrow" onclick="closeSheet();$('#inp').value='Try that again, differently.';send()"><span>&#8635;</span><span>Ask Jr to retry</span><span></span></div>`}`)}
})();

// deep link: #chat/<thread id> (used by push notifications)
function chatRoute(){const m=location.hash.match(/^#chat\/([A-Za-z0-9_:.-]{1,80})$/);if(!m)return;try{history.replaceState(null,'',location.pathname+location.search)}catch(e){}setTimeout(()=>window.openChat(m[1]),0)}
window.addEventListener('hashchange',chatRoute);setTimeout(chatRoute,300);

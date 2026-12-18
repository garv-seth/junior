// Voice: listen to Jr (local Kokoro voice, phone voice fallback), hands-free driving mode, voice picker.
(function(){
const st=document.createElement('style');st.textContent=`
.spk{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:999px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.06);color:var(--mut);margin:6px 0 0;vertical-align:middle}
.spk svg{width:17px;height:17px;stroke:currentColor;fill:none;stroke-width:2}.spk.on{color:var(--onacc);background:var(--acc);border-color:var(--acc)}
#drive.on{background:var(--acc)!important;border-color:var(--acc)!important;color:var(--onacc)}
.drvbar{position:absolute;left:12px;right:12px;top:calc(70px + env(safe-area-inset-top));z-index:8;display:none;align-items:center;gap:10px;padding:10px 14px;border-radius:999px;background:rgba(255,196,107,.18);border:1px solid rgba(255,196,107,.5);backdrop-filter:blur(20px);font-size:14px}
.drvbar.on{display:flex}.drvbar b{flex:1}.drvbar button{background:rgba(255,255,255,.12);border:0;color:var(--tx);border-radius:999px;padding:6px 12px;font:inherit}
`;document.head.appendChild(st);
const IC={spk:'<svg viewBox="0 0 24 24"><path d="M4 10v4h4l5 4V6L8 10z"/><path d="M16 9a4 4 0 010 6M18.5 6.5a8 8 0 010 11"/></svg>',stop:'<svg viewBox="0 0 24 24"><rect x="7" y="7" width="10" height="10" rx="1.5"/></svg>',car:'<svg viewBox="0 0 24 24" style="width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:2"><path d="M5 16l1.5-5h11L19 16M4 16h16v3H4zM7 19v1M17 19v1"/><circle cx="7.5" cy="16.5" r=".5"/><circle cx="16.5" cy="16.5" r=".5"/></svg>'};
const audio=new Audio();audio.preload='auto';let queue=[],playing=null,cur=null;
const VO=()=>localStorage.jrvoice||'af_heart',SP=()=>parseFloat(localStorage.jrspeed||'1.05');
function chunks(t){t=t.replace(/```[\s\S]*?```/g,' ').replace(/\s+/g,' ').trim();const s=t.match(/[^.!?]+[.!?]+["')]*|\S[^.!?]*$/g)||[t];const out=[];let b='';for(const x of s){if((b+x).length>260&&b){out.push(b.trim());b=''}b+=x+' '}if(b.trim())out.push(b.trim());return out.slice(0,40)}
async function fetchClip(text){const r=await fetch('/api/voice/tts',{method:'POST',headers:{'X-Jr-Token':TOKEN,'Content-Type':'application/json'},body:JSON.stringify({text,voice:VO(),speed:SP()})});if(!r.ok)throw new Error('tts');return URL.createObjectURL(await r.blob())}
function stopAll(){queue=[];audio.pause();try{speechSynthesis.cancel()}catch(e){}if(cur){cur.classList.remove('on');cur.innerHTML=IC.spk}cur=null;playing=null}
window.jrSpeak=async function(text,btn){stopAll();if(btn){cur=btn;btn.classList.add('on');btn.innerHTML=IC.stop}
 const parts=chunks(text);const token={};playing=token;
 const pre=parts.map((p,i)=>i<2?fetchClip(p):null);
 for(let i=0;i<parts.length;i++){if(playing!==token)return;
  let url;try{url=await (pre[i]||fetchClip(parts[i]));if(i+2<parts.length&&!pre[i+2])pre[i+2]=fetchClip(parts[i+2])}catch(e){url=null}
  if(playing!==token)return;
  if(url){audio.src=url;try{await audio.play()}catch(e){url=null}if(url)await new Promise(r=>{audio.onended=r;audio.onerror=r;audio.onpause=()=>{if(playing!==token)r()}})}
  if(!url){await new Promise(r=>{const u=new SpeechSynthesisUtterance(parts[i]);u.rate=SP();u.onend=r;u.onerror=r;speechSynthesis.speak(u)})}}
 if(playing===token){stopAll();if(drive&&window.__drvListen)window.__drvListen()}};
// speaker buttons on Jr replies
function deco(){document.querySelectorAll('#msgs .msg.a:not([data-spk])').forEach(m=>{m.dataset.spk=1;const b=document.createElement('button');b.className='spk';b.innerHTML=IC.spk;b.setAttribute('aria-label','Listen');
 b.onclick=e=>{e.stopPropagation();if(b.classList.contains('on'))stopAll();else jrSpeak(m.innerText,b)};m.appendChild(document.createElement('br'));m.appendChild(b)})}
new MutationObserver(()=>{deco();if(drive)autoRead()}).observe($('#msgs'),{childList:true});deco();
// driving mode: auto-read new replies, mic auto-sends
let drive=localStorage.jrdrive=='1',lastRead=null;
function autoRead(){const ms=document.querySelectorAll('#msgs .msg.a');const m=ms[ms.length-1];if(!m||m===lastRead)return;if(!lastRead){lastRead=m;return}lastRead=m;setTimeout(()=>jrSpeak(m.innerText,m.querySelector('.spk')),150)}
const bar=document.createElement('div');bar.className='drvbar';bar.innerHTML=`${IC.car}<b>Driving mode: replies are read aloud</b><button id="drvStop">Stop audio</button><button id="drvOff">Off</button>`;$('#app').appendChild(bar);
function setDrive(on){drive=on;localStorage.jrdrive=on?'1':'0';bar.classList.toggle('on',on&&view=='chat');const b=$('#drive');b&&b.classList.toggle('on',on);
 const ms=document.querySelectorAll('#msgs .msg.a');lastRead=ms[ms.length-1]||null;if(on){audio.src='data:audio/mp4;base64,';audio.play().catch(()=>{})}else stopAll()}
$('#drvStop').onclick=stopAll;$('#drvOff').onclick=()=>setDrive(false);
// header button
function addBtn(){const h=$('#chathd');if(!h||$('#drive'))return;const b=document.createElement('button');b.id='drive';b.setAttribute('aria-label','Driving mode');b.innerHTML=IC.car;b.onclick=()=>setDrive(!drive);h.insertBefore(b,$('#hdnew'));b.classList.toggle('on',drive)}
new MutationObserver(addBtn).observe($('#v-chat'),{childList:true,subtree:true});addBtn();
const _show=show;show=function(v){_show(v);bar.classList.toggle('on',drive&&v=='chat')};
// mic: in driving mode, send automatically when speech ends
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
if(SR){const mic=$('#mic');let rec=null;mic.onclick=()=>{if(rec){rec.stop();return}stopAll();rec=new SR();rec.lang='en-US';rec.interimResults=true;rec.continuous=false;let fin='';const base=$('#inp').value?$('#inp').value+' ':'';
  mic.style.background='var(--acc)';mic.style.color='#fff';
  rec.onresult=e=>{let t='';for(const r of e.results)t+=r[0].transcript;fin=t;$('#inp').value=base+t};
  rec.onend=()=>{mic.style.background='';mic.style.color='';rec=null;if(drive&&fin.trim())send()};rec.onerror=()=>{};rec.start()};
 window.__drvListen=null;}
// voice picker in the account menu
const _who=$('#who').onclick;$('#who').onclick=async e=>{_who&&_who(e);setTimeout(()=>{const s=$('#sheet');if(!s||$('#vrow'))return;s.insertAdjacentHTML('beforeend',`<div class="lrow" id="vrow"><span>&#128266;</span><span>Voice</span><span id="vname"></span></div>`);
 $('#vrow').onclick=async()=>{const vs=await api('voice/voices');sheet(`<h2>Jr's voice</h2><p class="mut">Runs on your Mac only when Jr speaks.</p>`+vs.map(v=>`<div class="lrow" data-v="${v.id}"><span>${v.id==VO()?'&#10003;':''}</span><span>${v.name}</span><span>&#9654;</span></div>`).join('')+`<div class="mut" style="margin:14px 4px 4px">Speed</div><div class="chips">${['0.9','1.05','1.2','1.35'].map(s=>`<span class="${s==String(SP())?'on':''}" data-s="${s}">${s}x</span>`).join('')}</div>`);
  document.querySelectorAll('#sheet [data-v]').forEach(r=>r.onclick=()=>{localStorage.jrvoice=r.dataset.v;jrSpeak("Hi"+((typeof PUB!="undefined"&&PUB.owner_name&&PUB.owner_name!="You")?" "+PUB.owner_name:"")+", this is how I sound.");$('#vrow')||0;document.querySelectorAll('#sheet [data-v] span:first-child').forEach(x=>x.innerHTML='');r.querySelector('span').innerHTML='&#10003;'});
  document.querySelectorAll('#sheet [data-s]').forEach(c=>c.onclick=()=>{localStorage.jrspeed=c.dataset.s;document.querySelectorAll('#sheet [data-s]').forEach(x=>x.classList.toggle('on',x==c));jrSpeak("This is my speaking speed.")})}},60)};
})();

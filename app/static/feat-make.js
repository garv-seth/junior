// Make: Jr creates real artifacts (docs, decks, sheets, dashboards, whiteboards, designs, web pages).
// Backend: features/make.py (/api/make2/*). Artifacts render in sandboxed iframes (no same-origin).
(function(){
{const s=document.createElement('style');s.textContent='.mk-th{width:100%;height:100%;object-fit:cover;object-position:top center;display:block;background:#201b45}.mk-thx{width:100%;height:100%;background:linear-gradient(135deg,#2a2456,#15122f)}';document.head.appendChild(s)}
const MT={
  whiteboard:{label:'Whiteboard',color:'#e8833a',icon:'<path d="M4 5h11l5 5v9H4z"/><path d="M15 5v5h5M8 14l2-2 2 2 3-3"/>',ex:['A launch plan map for my bike shop','Mind map for my capstone project ideas','Flow of how a support ticket gets handled']},
  design:{label:'Design',color:'#a77bf3',icon:'<path d="M12 3l7 7-7 11-7-11z"/><circle cx="12" cy="11" r="2"/>',ex:['A poster for a campus hackathon','An Instagram post announcing a bake sale','A phone mockup for a habit app']},
  data:{label:'Data',color:'#6c7cf0',icon:'<path d="M5 20V11M10 20V5M15 20v-8M20 20v-4"/>',ex:['A dashboard of my reading list this year','Coffee shop sales dashboard','My study hours by course']},
  sheets:{label:'Sheets',color:'#3fae6a',icon:'<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 10h16M4 15h16M10 4v16"/>',ex:['A monthly budget for a college student','Grocery list with prices and totals','Trip packing checklist']},
  presentation:{label:'Presentation',color:'#e3a535',icon:'<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M12 16v4M8 20h8"/>',ex:['A 5-slide pitch for a local bike shop','Quarterly update for a book club','Intro to transformers for my study group']},
  document:{label:'Document',color:'#4a90e2',icon:'<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',ex:['A one-page brief on community garden grants','Study guide for my algorithms midterm','A cover letter outline for a PM role']},
  video:{label:'Video',color:'#ffc46b',icon:'<rect x="3" y="5" width="14" height="14" rx="2"/><path d="M17 10l4-2v8l-4-2z"/>',ex:['A 45-second demo of a to-do app','A 30-second summary of a team offsite','A phone video: 3 tips for new-grad interviews']},
  image:{label:'Image',color:'#2fb5a5',icon:'<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M21 17l-5-5-9 8"/>',ex:['A cozy bike repair shop at golden hour, product photo','Minimal logo mark for a tea shop','Hero image of a laptop on a walnut desk']},
  web:{label:'Web page',color:'#7b6cf6',icon:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/>',ex:['A booking page for my bike shop','A landing page for a weekend workshop','A personal portfolio page']}
};
const ORDER=['video','image','whiteboard','design','data','sheets','presentation','document','web'];
const FL={'f:Document':'Files: documents','f:Image':'Files: images'};
const LABEL2KEY={};ORDER.forEach(k=>LABEL2KEY[MT[k].label]=k);
const S={items:[],files:[],sort:'recent',filter:'all',q:'',grid:localStorage.mkgrid==='1',type:MT[localStorage.mktype]?localStorage.mktype:'web',ex:0,ctx:null,viewer:null};
const E=s=>esc(String(s==null?'':s)).replace(/"/g,'&quot;');
const ic=(k,sz)=>`<svg viewBox="0 0 24 24" width="${sz||18}" height="${sz||18}" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${MT[k]?MT[k].icon:'<path d="M6 3h8l4 4v14H6z"/>'}</svg>`;
const SVG={dots:'<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><circle cx="12" cy="5" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="12" cy="19" r="1.8"/></svg>',
  up:'<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg>',
  back:'<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>',
  chev:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>',
  search:'<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4-4"/></svg>',
  grid:'<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/></svg>',
  list:'<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/></svg>',
  x:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  clip:'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11l-8.5 8.5a5 5 0 01-7-7L13 4a3.3 3.3 0 014.7 4.7l-8.5 8.5a1.7 1.7 0 01-2.4-2.4L14.5 7"/></svg>',
  stop:'<svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>'};

// ---------------------------------------------------------------- styles
const css=`
#v-make.mkv{padding:4px 14px 210px!important}
.mk-h{display:flex;align-items:baseline;justify-content:space-between;margin:2px 4px 12px}.mk-h h2{margin:0;font-size:30px;font-weight:600;letter-spacing:-.01em}
.mk-glass{background:rgba(255,255,255,.07);backdrop-filter:blur(26px) saturate(1.7);-webkit-backdrop-filter:blur(26px) saturate(1.7);border:1px solid rgba(255,255,255,.13);box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 8px 30px rgba(0,0,0,.35)}
.mk-hero{border-radius:30px;padding:14px;margin-bottom:22px;position:relative;overflow:hidden}
.mk-hero:before{content:"";position:absolute;right:-90px;top:-120px;width:300px;height:300px;border-radius:50%;background:radial-gradient(circle,var(--mkc,#ffc46b) 0,transparent 65%);opacity:.22;transition:background .4s;pointer-events:none}
.mk-ill{height:150px;position:relative;margin:2px 0 14px}
.mk-ill .pc{position:absolute;width:150px;height:118px;border-radius:14px;overflow:hidden;background:#fff;box-shadow:0 14px 34px rgba(0,0,0,.45),0 0 0 1px rgba(255,255,255,.12);transition:transform .45s cubic-bezier(.2,.8,.2,1)}
.mk-ill .pc iframe{width:390px;height:307px;border:0;transform:scale(.3846);transform-origin:0 0;pointer-events:none;background:#fff}
.mk-ill .p1{left:50%;top:12px;margin-left:-28px;transform:rotate(5deg);z-index:2;width:168px;height:132px}.mk-ill .p1 iframe{transform:scale(.4308)}
.mk-ill .p2{left:50%;top:22px;margin-left:-146px;transform:rotate(-6deg);opacity:.85}
.mk-ill .badge{position:absolute;z-index:3;left:50%;top:0;margin-left:118px;width:40px;height:40px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;box-shadow:0 6px 18px rgba(0,0,0,.4)}
.mk-pb{background:rgba(0,0,0,.3);border:1px solid rgba(255,255,255,.1);border-radius:24px;padding:6px 8px 8px}
.mk-pb textarea{display:block;width:100%;background:transparent;border:0;outline:0;color:var(--tx);font:16px/1.4 inherit;font-family:inherit;resize:none;padding:10px 8px 12px;max-height:120px}
.mk-pb textarea::placeholder{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mk-pbr{display:flex;align-items:center;justify-content:space-between;gap:8px}
.mk-pb textarea::placeholder,.mk-ask textarea::placeholder,.mk-sh textarea::placeholder{color:#9a94c8}
.mk-chip{display:inline-flex;align-items:center;gap:6px;height:38px;padding:0 11px 0 6px;border-radius:19px;border:0;font:600 14px inherit;font-family:inherit;color:#fff;white-space:nowrap;flex:none;cursor:pointer}
.mk-chip i{width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;background:rgba(0,0,0,.22)}
.mk-chip.sm{height:24px;font-size:12px;padding:0 9px 0 3px;gap:4px}.mk-chip.sm i{width:18px;height:18px}
.mk-send{width:40px;height:40px;border-radius:50%;border:0;background:#eeebff;color:#15122f;display:flex;align-items:center;justify-content:center;flex:none;transition:opacity .2s;cursor:pointer}
.mk-send:disabled{opacity:.35}
.mk-sec{display:flex;align-items:center;gap:8px;margin:0 4px 10px;font-size:15px;font-weight:600}.mk-sec span{color:var(--mut);font-weight:500}
.mk-scr{display:flex;gap:12px;overflow-x:auto;margin:0 -14px 24px;padding:2px 14px 6px;scrollbar-width:none;scroll-snap-type:x mandatory;scroll-padding:0 14px}.mk-scr::-webkit-scrollbar{display:none}
.mk-card{flex:none;width:150px;scroll-snap-align:start;cursor:pointer}
.mk-card .tb{width:150px;height:186px;border-radius:18px;overflow:hidden;position:relative;background:#201b45;border:1px solid rgba(255,255,255,.1)}
.mk-card .tb iframe{width:390px;height:484px;border:0;transform:scale(.3846);transform-origin:0 0;pointer-events:none;background:#fff}
.mk-card b{display:block;font-size:14px;font-weight:600;margin:8px 2px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.mk-card small{display:block;color:var(--mut);font-size:12.5px;margin:1px 2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mk-tb-ic{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;color:#fff;font:700 12px/1 inherit;letter-spacing:.08em;text-transform:uppercase}
.mk-tb-ic svg{width:34px;height:34px}
.mk-card .tb img,.mk-row .tb img{width:100%;height:100%;object-fit:cover;display:block}
.mk-gen{position:absolute;inset:0;background:linear-gradient(100deg,rgba(20,20,20,.55) 30%,rgba(60,60,60,.35) 50%,rgba(20,20,20,.55) 70%) 0 0/300% 100%;animation:mkshim 1.6s linear infinite;display:flex;align-items:flex-end;padding:10px;font-size:12.5px;font-weight:600;color:#eee}
.mk-gen.f{animation:none;background:rgba(40,16,14,.6);color:var(--bad)}
@keyframes mkshim{from{background-position:100% 0}to{background-position:-200% 0}}
.mk-tbar{display:flex;align-items:center;gap:2px;margin:0 -6px 6px}
.mk-dd{display:inline-flex;align-items:center;gap:5px;height:36px;padding:0 10px;border-radius:18px;border:0;background:transparent;color:var(--tx);font:600 14.5px inherit;font-family:inherit;cursor:pointer}
.mk-dd:active,.mk-ib:active{background:rgba(255,255,255,.08)}
.mk-ib{width:38px;height:38px;border-radius:50%;border:0;background:transparent;color:var(--tx);display:flex;align-items:center;justify-content:center;cursor:pointer;flex:none}
.mk-sp{flex:1}
.mk-search{display:none;margin:0 0 8px}.mk-search.on{display:block}
.mk-search input{width:100%;height:44px;border-radius:22px;border:1px solid rgba(255,255,255,.13);background:rgba(255,255,255,.07);color:var(--tx);font:16px inherit;font-family:inherit;padding:0 16px;outline:0}
.mk-row{display:flex;align-items:center;gap:13px;padding:10px 0;border-bottom:1px solid rgba(255,255,255,.06);cursor:pointer}
.mk-row .tb{width:54px;height:54px;border-radius:13px;overflow:hidden;flex:none;position:relative;background:#201b45;border:1px solid rgba(255,255,255,.1)}
.mk-row .tb iframe{width:390px;height:390px;border:0;transform:scale(.1385);transform-origin:0 0;pointer-events:none;background:#fff}
.mk-row .tb .mk-tb-ic svg{width:24px;height:24px}.mk-row .tb .mk-tb-ic span{display:none}
.mk-row .mid{flex:1;min-width:0}.mk-row .mid b{display:block;font-weight:600;font-size:15.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.mk-row .mid div{color:var(--mut);font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mk-row .st{color:var(--acc)}.mk-row .st.f,.mk-card .st.f{color:var(--bad)}
.mk-gridl{display:grid;grid-template-columns:1fr 1fr;gap:16px 12px}
.mk-gridl .mk-card,.mk-gridl .mk-card .tb{width:100%}.mk-gridl .mk-card .tb{height:auto;aspect-ratio:150/186}
.mk-gridl .mk-card .tb iframe{transform:scale(var(--k,.4))}
.mk-gridl .mk-card .cap{display:flex;align-items:flex-start;gap:2px}.mk-gridl .mk-card .cap>div{flex:1;min-width:0}
.mk-gridl .mk-card .mk-ib{width:30px;height:30px;margin-top:5px}
.mk-empty{color:var(--mut);text-align:center;padding:30px 10px;font-size:15px}
.mk-fab{position:absolute;right:18px;bottom:calc(100px + env(safe-area-inset-bottom));width:60px;height:60px;border-radius:50%;border:0;background:#ffc46b;color:#fff;z-index:12;display:none;align-items:center;justify-content:center;box-shadow:0 10px 30px rgba(255,196,107,.45),0 2px 8px rgba(0,0,0,.4);transition:transform .3s cubic-bezier(.2,.8,.2,1),background .2s,color .2s;cursor:pointer}
.mk-fab.on{display:flex}.mk-fab svg{transition:transform .3s cubic-bezier(.2,.8,.2,1)}.mk-fab.open{background:#eeebff;color:#15122f;z-index:36;box-shadow:0 10px 30px rgba(0,0,0,.5)}.mk-fab.open svg{transform:rotate(45deg)}
.mk-dim{position:absolute;inset:0;z-index:35;background:rgba(5,5,5,.66);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);opacity:0;pointer-events:none;transition:opacity .25s}
.mk-dim.on{opacity:1;pointer-events:auto}
.mk-dial{position:absolute;right:18px;bottom:calc(176px + env(safe-area-inset-bottom));z-index:36;display:flex;flex-direction:column;align-items:flex-end;gap:10px;pointer-events:none}
.mk-dial.on{pointer-events:auto}
.mk-dial button{display:flex;align-items:center;gap:12px;height:52px;padding:0 7px 0 20px;border-radius:26px;border:1px solid rgba(255,255,255,.12);background:rgba(40,40,40,.94);color:var(--tx);font:600 16px inherit;font-family:inherit;opacity:0;transform:translateY(18px) scale(.92);transition:opacity .22s,transform .3s cubic-bezier(.2,.8,.2,1);box-shadow:0 8px 24px rgba(0,0,0,.4);cursor:pointer}
.mk-dial.on button{opacity:1;transform:none}
.mk-dial button i{width:38px;height:38px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff}
.mk-pop{position:absolute;z-index:60;min-width:200px;border-radius:20px;padding:6px;background:rgba(36,36,36,.97);border:1px solid rgba(255,255,255,.12);box-shadow:0 16px 40px rgba(0,0,0,.55);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);animation:mkpop .16s ease-out;max-height:60vh;overflow:auto}
@keyframes mkpop{from{opacity:0;transform:scale(.96)}}
.mk-pop div{display:flex;align-items:center;gap:10px;padding:11px 12px;border-radius:14px;font-size:15px;cursor:pointer;white-space:nowrap}
.mk-pop div:active,.mk-pop div:hover{background:rgba(255,255,255,.08)}.mk-pop div.on:after{content:"\\2713";margin-left:auto;padding-left:14px;color:var(--acc)}
.mk-pop i{width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;color:#fff;flex:none}
.mk-pop-scrim{position:absolute;inset:0;z-index:59}
.mk-sh h3{margin:0 0 14px;font-size:21px;font-weight:600;display:flex;align-items:center;justify-content:space-between}
.mk-sh textarea{width:100%;min-height:110px;border-radius:18px;border:1px solid rgba(255,255,255,.13);background:rgba(255,255,255,.06);color:var(--tx);font:16px/1.45 inherit;font-family:inherit;padding:14px;outline:0;resize:none;margin:12px 0 10px;display:block}
.mk-sh textarea:focus{border-color:rgba(255,196,107,.6)}
.mk-ctx{display:flex;align-items:center;gap:10px;padding:12px 14px;border-radius:16px;background:rgba(255,255,255,.04);border:1px dashed rgba(255,255,255,.18);color:var(--mut);font-size:15px;cursor:pointer;min-height:50px}
.mk-ctx.on{border-style:solid;color:var(--tx);background:rgba(255,255,255,.07)}.mk-ctx span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mk-fl{max-height:220px;overflow:auto;margin-top:8px;border-radius:14px;background:rgba(0,0,0,.25)}
.mk-fl div{display:flex;align-items:baseline;gap:8px;padding:11px 14px;font-size:14.5px;border-bottom:1px solid rgba(255,255,255,.05);cursor:pointer}.mk-fl div span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.mk-fl div small{color:var(--mut);flex:none;font-size:12.5px}
.mk-go{width:100%;height:52px;border-radius:26px;border:0;background:#ffc46b;color:#fff;font:600 17px inherit;font-family:inherit;margin-top:14px;cursor:pointer}.mk-go:disabled{opacity:.45}
.mk-menu .it2{display:flex;align-items:center;gap:14px;padding:14px 6px;font-size:16.5px;border-bottom:1px solid rgba(255,255,255,.06);cursor:pointer}.mk-menu .it2:last-child{border:0}.mk-menu .it2.bad{color:var(--bad)}
.mk-menu .it2 svg{width:21px;height:21px;stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round;color:var(--mut);flex:none}.mk-menu .it2.bad svg{color:var(--bad)}
.mk-menu .mh{display:flex;align-items:center;gap:12px;padding:0 4px 14px;border-bottom:1px solid rgba(255,255,255,.08);margin-bottom:4px}.mk-menu .mh b{display:block;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.mk-menu .mh small{color:var(--mut);font-size:13.5px}
.mk-menu .mh .tb{width:48px;height:48px;border-radius:12px;overflow:hidden;flex:none;position:relative}.mk-menu .mh .tb svg{width:22px;height:22px}.mk-menu .mh .tb span{display:none}.mk-menu .mh .tb img{width:100%;height:100%;object-fit:cover}
/* viewer */
body.mk-vopen #sheet{z-index:50!important}body.mk-vopen #scrim2{z-index:49!important}
.mk-v{position:absolute;inset:0;z-index:45;background:#15122f;display:flex;flex-direction:column;transform:translateY(100%);transition:transform .32s cubic-bezier(.2,.8,.2,1);visibility:hidden}
.mk-v.on{transform:none;visibility:visible}
.mk-vh{display:flex;align-items:center;gap:6px;padding:calc(8px + env(safe-area-inset-top)) 8px 8px;background:#15122f;border-bottom:1px solid rgba(255,255,255,.06)}
.mk-vt{flex:1;min-width:0;padding-left:2px}.mk-vt b{display:block;font-size:16px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer}
.mk-vt div{display:flex;align-items:center;gap:6px;margin-top:3px}
.mk-ver{display:inline-flex;align-items:center;gap:3px;height:24px;padding:0 9px;border-radius:12px;border:1px solid rgba(255,255,255,.14);background:transparent;color:var(--mut);font:600 12px inherit;font-family:inherit;cursor:pointer}
.mk-vb{flex:1;position:relative;background:#15122f;overflow:hidden}
.mk-vid{position:absolute;left:0;right:0;top:0;z-index:2;background:#000}.mk-vid video{display:block;width:100%;max-height:56vh;background:#000}.mk-vidbar{display:flex;justify-content:space-between;gap:10px;padding:8px 14px;font-size:12px;color:#aaa;background:#111}.mk-vidbar a{color:#fff}.mk-vidwait{display:flex;flex-direction:column;align-items:center;gap:8px;padding:26px 20px;text-align:center;color:#bbb;font-size:13px}.mk-vidwait b{color:#fff;font-size:15px}.mk-vidwait .sp{width:28px;height:28px;border-radius:50%;border:3px solid rgba(255,255,255,.15);border-top-color:#ffc46b;animation:mksp 1s linear infinite}@keyframes mksp{to{transform:rotate(360deg)}}
.mk-vb iframe{position:absolute;inset:0;width:100%;height:100%;border:0;background:#fff;transition:opacity .3s,filter .3s}
.mk-vb.work iframe{opacity:.4;filter:saturate(.5) blur(1px)}
.mk-banner{position:absolute;left:12px;right:12px;top:10px;z-index:3;display:flex;align-items:center;gap:8px;padding:8px 8px 8px 16px;border-radius:18px;background:rgba(30,30,30,.94);border:1px solid rgba(255,255,255,.12);font-size:14px;box-shadow:0 8px 24px rgba(0,0,0,.4)}
.mk-banner span{flex:1}.mk-banner button{height:34px;border-radius:17px;border:0;padding:0 14px;font:600 14px inherit;font-family:inherit;background:#eeebff;color:#15122f;cursor:pointer}.mk-banner button.g{background:transparent;color:var(--mut);padding:0 8px}
.mk-skel{position:absolute;inset:0;padding:26px 22px;display:flex;flex-direction:column;gap:14px;background:#15122f;overflow:hidden}
.mk-skel .b{border-radius:12px;background:linear-gradient(100deg,#201b45 30%,#2a2456 50%,#201b45 70%) 0 0/300% 100%;animation:mkshim 1.5s linear infinite}
.mk-work{position:absolute;left:0;right:0;bottom:0;z-index:4;padding:0 12px 12px;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:8px;pointer-events:none}
.mk-work.mid{top:0;justify-content:center;background:radial-gradient(60% 40% at 50% 50%,rgba(21,18,47,.85),transparent)}
.mk-work .lbl{display:inline-flex;align-items:center;gap:10px;padding:8px 8px 8px 16px;border-radius:22px;background:rgba(32,27,69,.94);border:1px solid rgba(255,255,255,.12);font-size:14.5px;font-weight:600;pointer-events:auto;box-shadow:0 8px 24px rgba(0,0,0,.4)}
.mk-work .lbl em{font-style:normal;background:linear-gradient(90deg,#9a94c8 0,#eeebff 40%,#9a94c8 80%) 0 0/200% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:mkshim 2s linear infinite}
.mk-work .lbl button{border:0;background:rgba(255,255,255,.1);color:var(--tx);width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;cursor:pointer}
.mk-more{color:var(--mut);font-weight:500;font-size:.9em}
.mk-steps{display:flex;flex-direction:column;align-items:center;gap:6px;max-width:100%}
.mk-steps span{display:inline-flex;align-items:center;gap:8px;padding:8px 18px 8px 15px;border-radius:16px;background:rgba(32,27,69,.92);border:1px solid rgba(255,255,255,.1);color:var(--mut);font-size:13px;max-width:92%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;animation:mkpop .2s}
.mk-steps span.cur{color:var(--tx)}.mk-steps span.cur:before{content:"";width:7px;height:7px;border-radius:50%;background:var(--ok);flex:none;animation:pulse 1.2s infinite}
.mk-vf{padding:10px 12px calc(12px + env(safe-area-inset-bottom));background:#15122f}
.mk-ask{display:flex;align-items:flex-end;gap:8px;border-radius:28px;padding:6px 6px 6px 18px}
.mk-ask textarea{flex:1;background:transparent;border:0;outline:0;color:var(--tx);font:16px/1.4 inherit;font-family:inherit;resize:none;padding:9px 0;max-height:110px}
.mk-fail{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;padding:30px;text-align:center;background:#15122f;color:var(--mut);font-size:15px}
.mk-fail b{color:var(--tx);font-size:18px}
.mk-toast{position:absolute;left:50%;top:calc(70px + env(safe-area-inset-top));transform:translate(-50%,-10px);z-index:70;padding:10px 18px;border-radius:20px;background:#eeebff;color:#15122f;font-size:14px;font-weight:600;opacity:0;transition:.25s;pointer-events:none;white-space:nowrap}
.mk-toast.on{opacity:1;transform:translate(-50%,0)}
`;
const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);

// ---------------------------------------------------------------- helpers
const A=(p,body)=>api('make2/'+p,body?{method:'POST',body:JSON.stringify(body)}:{}).catch(()=>({error:'Network error'}));
function ago(ts){const s=Date.now()/1000-ts;if(s<60)return 'just now';if(s<3600)return Math.floor(s/60)+' min. ago';if(s<86400)return Math.floor(s/3600)+' hr. ago';if(s<172800)return 'Yesterday';if(s<7*86400)return Math.floor(s/86400)+' days ago';return new Date(ts*1000).toLocaleDateString(undefined,{month:'short',day:'numeric'})}
function viewUrl(id,extra){return '/api/make2/view/'+id+'?k='+mk()+(extra||'')}
function fileUrl(p){return '/api/file?path='+encodeURIComponent(p)+'&k='+mk()}
function toast(m){let t=document.querySelector('.mk-toast');if(!t){t=document.createElement('div');t.className='mk-toast';$('#app').appendChild(t)}t.textContent=m;t.classList.add('on');clearTimeout(t._t);t._t=setTimeout(()=>t.classList.remove('on'),1900)}
function tkey(it){return it.kind=='file'?null:(it.tkey||LABEL2KEY[it.type]||null)}
function colorOf(it){const k=tkey(it);if(k)return MT[k].color;if(it.type=='Image')return '#5f8f8a';if(it.ext=='pdf')return '#c9483b';if(it.ext=='md')return '#4a90e2';return '#6b6661'}
function chip(k,sm,extra){return `<button class="mk-chip${sm?' sm':''}" style="background:${MT[k].color}" ${extra||''}><i>${ic(k,sm?12:16)}</i>${MT[k].label}${sm?'':' '+SVG.chev}</button>`}
function iconTile(it,big){const k=tkey(it);if(k)return `<div class="mk-tb-ic" style="background:linear-gradient(160deg,${MT[k].color},#15122f)">${ic(k,big?34:24)}</div>`;
  return `<div class="mk-tb-ic" style="background:linear-gradient(160deg,${colorOf(it)},#15122f)">${it.ext=='md'||it.ext=='txt'?ic('document',34):'<svg viewBox="0 0 24 24" width="34" height="34" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/></svg>'}<span>${E(it.ext||'file')}</span></div>`}
function thumbHTML(it,mode){
  if(it.kind=='artifact'){
    const gen=it.status=='generating',fail=it.status=='failed'&&it.version==0;
    const fr=(it.version>0)?`<img class="mk-th" loading="lazy" alt="" src="/api/make2/thumb/${encodeURIComponent(it.id)}?k=${mk()}&r=${it.version}-${Math.round((it.updated||0))}" onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'mk-thx'}))">`:iconTile(it,mode=='card');
    return fr+(gen?`<div class="mk-gen">${mode=='card'?(it.version?'Updating…':'Making…'):''}</div>`:fail?`<div class="mk-gen f">${mode=='card'?'Failed':''}</div>`:'')}
  if(it.type=='Image')return `<img loading="lazy" src="${fileUrl(it.path)}" alt="">`;
  return iconTile(it,mode=='card')}
function sub(it){if(it.kind=='artifact'&&it.status=='generating')return `<span class="st">${it.version?'Updating…':'Making…'}</span>`;if(it.kind=='artifact'&&it.status=='failed')return `<span class="st f">Failed</span> · ${E(it.type)}`;return `${E(fileKind(it))} · ${ago(it.updated)}`}
function fileKind(it){return it.kind=='file'&&it.ext&&it.type!='Image'?it.ext.toUpperCase():it.type}

// ---------------------------------------------------------------- data
async function refresh(){const r=await A('list');if(!r||r.error)return;S.items=(r.artifacts||[]);S.files=(r.files||[])}
function all(){return S.items.concat(S.files)}
function visible(){let L=all();
  if(S.filter!='all'){const [fk,fv]=S.filter.split(':');L=L.filter(it=>fk=='a'?(it.kind=='artifact'&&tkey(it)==fv):(it.kind=='file'&&it.type==fv))}
  if(S.q){const q=S.q.toLowerCase();L=L.filter(it=>(it.title+' '+(it.prompt||'')+' '+it.type).toLowerCase().includes(q))}
  if(S.sort=='name')L.sort((a,b)=>a.title.localeCompare(b.title));else if(S.sort=='type')L.sort((a,b)=>a.type.localeCompare(b.type)||b.updated-a.updated);else L.sort((a,b)=>b.updated-a.updated);
  return L}

// ---------------------------------------------------------------- main view
let built=false,pollT=null,lastSig='';
function build(){const v=$('#v-make');v.classList.add('mkv');
  v.innerHTML=`<div class="mk-h"><h2>Make</h2></div>
  <div class="mk-hero mk-glass" id="mkHero"><div class="mk-ill" id="mkIll"></div>
   <div class="mk-pb"><textarea id="mkIn" rows="1" enterkeyhint="send"></textarea><div class="mk-pbr"><span id="mkChipW"></span><button class="mk-send" id="mkGo" aria-label="Make it" disabled>${SVG.up}</button></div></div></div>
  <div id="mkToday"></div>
  <div class="mk-tbar"><button class="mk-dd" id="mkSort"></button><button class="mk-dd" id="mkFilt"></button><span class="mk-sp"></span><button class="mk-ib" id="mkSrch" aria-label="Search">${SVG.search}</button><button class="mk-ib" id="mkView" aria-label="Grid or list"></button></div>
  <div class="mk-search" id="mkSB"><input id="mkQ" placeholder="Search your makes" autocomplete="off"></div>
  <div id="mkList"></div>`;
  const inp=$('#mkIn');inp.addEventListener('input',()=>{inp.style.height='auto';inp.style.height=Math.min(120,inp.scrollHeight)+'px';$('#mkGo').disabled=!inp.value.trim()});
  inp.addEventListener('keydown',e=>{if(e.key=='Enter'&&!e.shiftKey&&window.matchMedia('(pointer:fine)').matches){e.preventDefault();heroGo()}});
  $('#mkGo').onclick=heroGo;
  $('#mkSort').onclick=e=>pop(e.currentTarget,[['recent','Recent'],['name','Name'],['type','Type']].map(([k,l])=>({label:l,on:S.sort==k,fn:()=>{S.sort=k;drawList(true)}})));
  $('#mkFilt').onclick=e=>pop(e.currentTarget,[{label:'All types',on:S.filter=='all',fn:()=>{S.filter='all';drawList(true)}}].concat(ORDER.map(k=>({label:MT[k].label,icon:k,on:S.filter=='a:'+k,fn:()=>{S.filter='a:'+k;drawList(true)}}))).concat(Object.keys(FL).map(f=>({label:FL[f],on:S.filter==f,fn:()=>{S.filter=f;drawList(true)}}))));
  $('#mkSrch').onclick=()=>{const b=$('#mkSB');b.classList.toggle('on');if(b.classList.contains('on'))$('#mkQ').focus();else{S.q='';$('#mkQ').value='';drawList(true)}};
  $('#mkQ').oninput=e=>{S.q=e.target.value;drawList(true)};
  $('#mkView').onclick=()=>{S.grid=!S.grid;localStorage.mkgrid=S.grid?'1':'0';drawList(true)};
  built=true;drawHero()}
function drawHero(){const k=S.type,m=MT[k];$('#mkHero').style.setProperty('--mkc',m.color);
  $('#mkChipW').innerHTML=chip(k,false,'id="mkChip" aria-label="Change type"');$('#mkChip').onclick=e=>pop(e.currentTarget,ORDER.map(t=>({label:MT[t].label,icon:t,on:t==S.type,fn:()=>{S.type=t;localStorage.mktype=t;S.ex=0;drawHero()}})),true);
  $('#mkIn').placeholder=m.ex[S.ex%m.ex.length];
  const prev=ORDER[(ORDER.indexOf(k)+ORDER.length-1)%ORDER.length];
  $('#mkIll').innerHTML=`<div class="pc p2"><img class="mk-th" alt="" src="/api/make2/thumb/template-${prev}?k=${mk()}"></div><div class="pc p1"><img class="mk-th" alt="" src="/api/make2/thumb/template-${k}?k=${mk()}"></div><div class="badge" style="background:${m.color}">${ic(k,20)}</div>`}
setInterval(()=>{if(view!='make'||!built||document.activeElement==$('#mkIn'))return;S.ex++;const m=MT[S.type];const i=$('#mkIn');if(i&&!i.value)i.placeholder=m.ex[S.ex%m.ex.length]},4500);
async function heroGo(){const t=$('#mkIn').value.trim();if(!t)return;$('#mkGo').disabled=true;const r=await A('create',{type:S.type,prompt:t});if(r.error){toast(r.error);$('#mkGo').disabled=false;return}$('#mkIn').value='';$('#mkIn').style.height='auto';await refresh();drawList(true);openViewer(r.id)}
function cardHTML(it,grid){return `<div class="mk-card" data-id="${E(it.id)}"><div class="tb">${thumbHTML(it,'card')}</div>${grid?`<div class="cap"><div><b>${E(it.title)}</b><small>${sub(it)}</small></div><button class="mk-ib" data-menu="${E(it.id)}" aria-label="More">${SVG.dots}</button></div>`:`<b>${E(it.title)}</b><small>${it.kind=='artifact'&&it.status=='generating'?(it.version?'Updating…':'Making…'):(it.kind=='file'?E(fileKind(it))+' · ':'')+ago(it.updated)}</small>`}</div>`}
function drawList(force){if(!built)return;
  // avoid reloading every thumbnail iframe when nothing changed
  const sig=JSON.stringify([S.sort,S.filter,S.q,S.grid,all().map(x=>[x.id,x.status,x.version,x.title,x.updated])]);if(!force&&sig==lastSig)return;lastSig=sig;
  const sod=new Date();sod.setHours(0,0,0,0);const today=all().filter(it=>it.updated*1000>=sod.getTime()).sort((a,b)=>(a.kind=='artifact'?0:1)-(b.kind=='artifact'?0:1)||b.updated-a.updated);
  const tg=new Map();for(const it of today){const k=String(it.title||it.id).replace(/\.\w{2,5}$/,'').replace(/[ -]*\((?:Jr )?\d+\)$/,'').replace(/[-_ ](notes?|v\d+)$/i,'').replace(/^notes?[-_ ]/i,'').toLowerCase();const g=tg.get(k);if(g)g.n++;else tg.set(k,{it,n:0})}const tday=[...tg.values()];
  $('#mkToday').innerHTML=tday.length?`<div class="mk-sec">Changed today <span>${today.length}</span></div><div class="mk-scr">${tday.slice(0,16).map(g=>cardHTML(g.it,false).replace('</b>',g.n?` <span class="mk-more">+${g.n}</span></b>`:'</b>')).join('')}</div>`:'';
  $('#mkSort').innerHTML=({recent:'Recent',name:'Name',type:'Type'})[S.sort]+' '+SVG.chev;
  $('#mkFilt').innerHTML=E(S.filter=='all'?'All types':(FL[S.filter]||(MT[S.filter.slice(2)]||{}).label||'All types'))+' '+SVG.chev;
  $('#mkView').innerHTML=S.grid?SVG.list:SVG.grid;
  const L=visible();let n=0;
  $('#mkList').className=S.grid?'mk-gridl':'';
  $('#mkList').innerHTML=L.length?(S.grid?L.map(it=>cardHTML(it,true)).join(''):L.map(it=>`<div class="mk-row" data-id="${E(it.id)}"><div class="tb">${(it.kind=='artifact'&&n++>40)?iconTile(it):thumbHTML(it,'row')}</div><div class="mid"><b>${E(it.title)}</b><div>${sub(it)}</div></div><button class="mk-ib" data-menu="${E(it.id)}" aria-label="More">${SVG.dots}</button></div>`).join('')):`<div class="mk-empty">${S.q||S.filter!='all'?'Nothing matches.':'Nothing made yet. Tap + to make something.'}</div>`;
  if(S.grid)requestAnimationFrame(()=>{const c=document.querySelector('.mk-gridl .mk-card .tb');if(c)$('#mkList').style.setProperty('--k',(c.clientWidth/390).toFixed(4))});
  document.querySelectorAll('#v-make [data-id]').forEach(el=>el.onclick=e=>{if(e.target.closest('[data-menu]'))return;openItem(el.dataset.id)});
  document.querySelectorAll('#v-make [data-menu]').forEach(el=>el.onclick=e=>{e.stopPropagation();itemMenu(el.dataset.menu)})}
function find(id){return all().find(x=>x.id==id)}
function openItem(id){const it=find(id);if(!it)return;if(it.kind=='artifact')openViewer(id);else window.open(fileUrl(it.path),'_blank')}

// ---------------------------------------------------------------- popover
function pop(anchor,items,above){closePop();const app=$('#app'),r=anchor.getBoundingClientRect(),ar=app.getBoundingClientRect();
  const sc=document.createElement('div');sc.className='mk-pop-scrim';sc.onclick=closePop;const p=document.createElement('div');p.className='mk-pop';
  p.innerHTML=items.map((x,i)=>`<div data-i="${i}" class="${x.on?'on':''}">${x.icon?`<i style="background:${MT[x.icon].color}">${ic(x.icon,14)}</i>`:''}${E(x.label)}</div>`).join('');
  app.appendChild(sc);app.appendChild(p);const pw=p.offsetWidth,ph=p.offsetHeight;let left=Math.min(r.left-ar.left,ar.width-pw-10),top=r.bottom-ar.top+6;
  if(above||top+ph>ar.height-20)top=Math.max(10,r.top-ar.top-ph-6);p.style.left=Math.max(10,left)+'px';p.style.top=top+'px';
  p.querySelectorAll('[data-i]').forEach(d=>d.onclick=()=>{closePop();items[+d.dataset.i].fn()})}
function closePop(){document.querySelectorAll('.mk-pop,.mk-pop-scrim').forEach(e=>e.remove())}

// ---------------------------------------------------------------- FAB + speed dial
const fab=document.createElement('button');fab.className='mk-fab';fab.setAttribute('aria-label','Make something');fab.innerHTML='<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>';
const dim=document.createElement('div');dim.className='mk-dim';const dial=document.createElement('div');dial.className='mk-dial';
dial.innerHTML=ORDER.map((k,i)=>`<button data-k="${k}" style="transition-delay:${(ORDER.length-1-i)*22}ms">${MT[k].label}<i style="background:${MT[k].color}">${ic(k,19)}</i></button>`).join('');
$('#app').appendChild(dim);$('#app').appendChild(dial);$('#app').appendChild(fab);
function dialOpen(o){fab.classList.toggle('open',o);dim.classList.toggle('on',o);dial.classList.toggle('on',o)}
fab.onclick=()=>dialOpen(!fab.classList.contains('open'));dim.onclick=()=>dialOpen(false);
dial.querySelectorAll('button').forEach(b=>b.onclick=()=>{dialOpen(false);createSheet(b.dataset.k)});

// ---------------------------------------------------------------- create sheet
function createSheet(k,ctx){S.ctx=ctx||null;let ty=k;
  const draw=(keep)=>{const m=MT[ty];sheet(`<div class="mk-sh"><h3>What should Jr make?<button class="mk-ib" id="mkSX" aria-label="Close">${SVG.x}</button></h3>
   <div id="mkSC">${chip(ty,false,'id="mkSChip"')}</div>
   <textarea id="mkST" placeholder="${E(m.ex[S.ex%m.ex.length])}"></textarea>
   <div class="mk-ctx ${S.ctx?'on':''}" id="mkCtx">${SVG.clip}<span>${S.ctx?E(S.ctx.title):'Use a file as context'}</span>${S.ctx?`<button class="mk-ib" id="mkCtxX" style="width:28px;height:28px" aria-label="Remove">${SVG.x}</button>`:''}</div><div id="mkFL"></div>
   <button class="mk-go" id="mkSGo" disabled>Create ${E(m.label.toLowerCase())}</button></div>`);
   const ta=$('#mkST');if(keep)ta.value=keep;const goSync=()=>{$('#mkSGo').disabled=!ta.value.trim()};ta.addEventListener('input',goSync);setTimeout(goSync,0);$('#mkSX').onclick=closeSheet;if(!keep)setTimeout(()=>ta.focus(),280);
   $('#mkSChip').onclick=e=>{pop(e.currentTarget,ORDER.map(t=>({label:MT[t].label,icon:t,on:t==ty,fn:()=>{const kv=$('#mkST').value;ty=t;draw(kv||' ');if(!kv)$('#mkST').value=''}})))};
   $('#mkCtx').onclick=e=>{if(e.target.closest('#mkCtxX')){S.ctx=null;draw(ta.value||' ');if(!ta.value)$('#mkST').value='';return}const fl=$('#mkFL');if(fl.innerHTML){fl.innerHTML='';return}
     const fs=S.files.filter(f=>['pdf','md','txt','csv','json','html'].includes(f.ext)||f.type=='Image');fl.innerHTML=`<div class="mk-fl">${fs.map((f,i)=>`<div data-f="${i}"><span>${E(f.title)}</span><small>${E((f.ext||'').toUpperCase())} · ${ago(f.updated)}</small></div>`).join('')||'<div>No files yet</div>'}</div>`;
     fl.querySelectorAll('[data-f]').forEach(d=>d.onclick=()=>{S.ctx=fs[+d.dataset.f];const kv=ta.value;draw(kv||' ');if(!kv)$('#mkST').value=''})};
   $('#mkSGo').onclick=async()=>{const t=$('#mkST').value.trim();if(!t){ta.focus();return}const b=$('#mkSGo');b.disabled=true;b.textContent='Starting…';const r=await A('create',{type:ty,prompt:t,context_path:S.ctx?S.ctx.path:''});if(r.error){toast(r.error);b.disabled=false;b.textContent='Create '+MT[ty].label.toLowerCase();goSync();return}closeSheet();S.ctx=null;await refresh();drawList(true);openViewer(r.id)}};
  draw()}

// ---------------------------------------------------------------- item menu
const MI={open:'<svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5"/></svg>',ask:'<svg viewBox="0 0 24 24"><path d="M4 5h16v11H9l-5 4z"/><path d="M9 10h6"/></svg>',ren:'<svg viewBox="0 0 24 24"><path d="M4 20h4L19 9l-4-4L4 16z"/></svg>',dup:'<svg viewBox="0 0 24 24"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 00-1-1H5a1 1 0 00-1 1v10a1 1 0 001 1h3"/></svg>',dl:'<svg viewBox="0 0 24 24"><path d="M12 4v11m-5-5l5 5 5-5M5 20h14"/></svg>',del:'<svg viewBox="0 0 24 24"><path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"/></svg>',make:'<svg viewBox="0 0 24 24"><path d="M12 3l2.5 5.5L20 11l-5.5 2.5L12 19l-2.5-5.5L4 11l5.5-2.5z"/></svg>'};
function itemMenu(id){const it=find(id);if(!it)return;
  const head=`<div class="mh"><div class="tb">${it.type=='Image'?thumbHTML(it,'row'):iconTile(it)}</div><div style="min-width:0"><b>${E(it.title)}</b><small>${E(fileKind(it))} · ${ago(it.updated)}</small></div></div>`;
  const rows=it.kind=='artifact'?[['open','Open',()=>openViewer(id)],['ask','Ask Jr to change',()=>openViewer(id,true)],['ren','Rename',()=>rename(id)],['dup','Duplicate',()=>dup(id)],['dl','Export or open with…',()=>window.mkExport&&mkExport(id,tkey(it))],['dl','Download .html',()=>download(id)],['del','Delete',()=>del(id),1]]
    :[['open','Open',()=>window.open(fileUrl(it.path),'_blank')],['make','Make something from this',()=>createSheet(it.type=='Image'?'design':'document',it)],['dl','Download',()=>{const a=document.createElement('a');a.href=fileUrl(it.path);a.download=it.title;document.body.appendChild(a);a.click();a.remove()}]];
  sheet(`<div class="mk-menu">${head}${rows.map((r,i)=>`<div class="it2${r[3]?' bad':''}" data-i="${i}">${MI[r[0]]}${r[1]}</div>`).join('')}</div>`);
  document.querySelectorAll('.mk-menu [data-i]').forEach(d=>d.onclick=()=>{closeSheet();rows[+d.dataset.i][2]()})}
async function rename(id){const it=find(id)||(S.viewer&&S.viewer.id==id?S.viewer.row:{});const t=prompt('Rename',it.title||'');if(t==null||!t.trim())return;await A('rename',{id,title:t.trim()});await refresh();drawList(true);if(S.viewer&&S.viewer.id==id){S.viewer.row.title=t.trim();drawVHead()}}
async function dup(id){const r=await A('duplicate',{id});if(r.error)return toast(r.error);await refresh();drawList(true);toast('Duplicated')}
function download(id,v){const a=document.createElement('a');a.href='/api/make2/download/'+id+'?k='+mk()+(v?'&v='+v:'');a.download='';document.body.appendChild(a);a.click();a.remove()}
async function del(id){const it=find(id)||{};if(!confirm(`Delete "${it.title||'this'}"? It moves to the Make trash folder on your Mac.`))return;await A('delete',{id});if(S.viewer&&S.viewer.id==id)closeViewer();await refresh();drawList(true);toast('Deleted')}

// ---------------------------------------------------------------- viewer
const V=document.createElement('div');V.className='mk-v';$('#app').appendChild(V);
let vPoll=null;
async function openViewer(id,focusAsk){const r=await A('get?id='+encodeURIComponent(id));if(!r||!r.id){toast((r&&r.error)||'Not found');return}
  S.viewer={id,row:r,showV:null,steps:[]};
  V.innerHTML=`<div class="mk-vh"><button class="mk-ib" id="mkVBack" aria-label="Back">${SVG.back}</button><div class="mk-vt" id="mkVT"></div><button class="mk-ib" id="mkVM" aria-label="More">${SVG.dots}</button></div>
   <div class="mk-vb" id="mkVB"></div>
   <div class="mk-vf"><div class="mk-ask mk-glass"><textarea id="mkAsk" rows="1" placeholder="Ask Jr to change…" enterkeyhint="send"></textarea><button class="mk-send" id="mkAskGo" disabled aria-label="Send">${SVG.up}</button></div></div>`;
  V.classList.add('on');document.body.classList.add('mk-vopen');if(location.hash!='#make/'+id){if(location.hash!='#make')history.replaceState(null,'','#make');history.pushState({mk:id},'','#make/'+id)}
  $('#mkVBack').onclick=()=>history.state&&history.state.mk?history.back():closeViewer();
  $('#mkVM').onclick=viewerMenu;
  const ask=$('#mkAsk');ask.addEventListener('input',()=>{ask.style.height='auto';ask.style.height=Math.min(110,ask.scrollHeight)+'px';$('#mkAskGo').disabled=!ask.value.trim()});
  ask.addEventListener('keydown',e=>{if(e.key=='Enter'&&!e.shiftKey&&window.matchMedia('(pointer:fine)').matches){e.preventDefault();askGo()}});
  $('#mkAskGo').onclick=askGo;
  drawVHead();drawVBody(true);clearInterval(vPoll);vPoll=setInterval(vTick,1500);vTick();
  if(focusAsk)setTimeout(()=>ask.focus(),350)}
function closeViewer(){V.classList.remove('on');document.body.classList.remove('mk-vopen');if($('#sheet .mk-menu'))closeSheet();clearInterval(vPoll);S.viewer=null;if(/^#make\//.test(location.hash))history.replaceState(null,'','#make');setTimeout(()=>{if(!S.viewer)V.innerHTML=''},350);if(view=='make'){refresh().then(()=>drawList())}}
window.addEventListener('popstate',()=>{if(S.viewer&&!/^#make\//.test(location.hash))closeViewer()});
function drawVHead(){const v=S.viewer;if(!v)return;const r=v.row,k=r.type;const vs=r.versions||[];
  $('#mkVT').innerHTML=`<b id="mkVTitle">${E(r.title)}</b><div>${chip(k,true,'tabindex="-1" style="background:'+MT[k].color+';pointer-events:none"')}${r.version>0?`<button class="mk-ver" id="mkVer">v${v.showV||r.version}${vs.length>1?' '+SVG.chev:''}</button>`:''}</div>`;
  $('#mkVTitle').onclick=()=>rename(v.id);
  const vb=$('#mkVer');if(vb&&vs.length>1)vb.onclick=e=>pop(e.currentTarget,vs.slice().reverse().map(x=>({label:'Version '+x.v+(x.v==r.version?' (current)':'')+' · '+ago(x.ts),on:(v.showV||r.version)==x.v,fn:()=>{v.showV=x.v==r.version?null:x.v;drawVHead();drawVBody(true)}})))}
function skeleton(k){const b=(w,h,ex)=>`<div class="b" style="width:${w};height:${h}px;flex:none;${ex||''}"></div>`;
  if(k=='presentation')return b('100%',190,'border-radius:16px')+`<div style="display:flex;gap:8px">${b('25%',44)+b('25%',44)+b('25%',44)+b('25%',44)}</div>`;
  if(k=='sheets')return Array.from({length:10},()=>`<div style="display:flex;gap:6px">${b('31%',28)+b('22%',28)+b('22%',28)+b('22%',28)}</div>`).join('');
  if(k=='data')return `<div style="display:flex;gap:10px">${b('50%',74)+b('50%',74)}</div>`+b('100%',170)+b('100%',170);
  if(k=='whiteboard')return `<div style="position:relative;height:420px">${b('120px',96,'position:absolute;left:8%;top:10px')+b('120px',96,'position:absolute;right:8%;top:60px')+b('110px',110,'position:absolute;left:32%;top:190px;border-radius:50%')+b('120px',96,'position:absolute;right:10%;top:300px')}</div>`;
  if(k=='design')return b('82%',420,'margin:0 auto;border-radius:6px');
  if(k=='web')return b('100%',40)+b('80%',44)+b('60%',44)+b('45%',46,'border-radius:23px')+b('100%',180,'border-radius:20px')+b('100%',90);
  return b('30%',14)+b('90%',34)+b('70%',34)+b('100%',12)+b('100%',12)+b('85%',12)+b('100%',140)+b('100%',12)+b('92%',12)}
let vidT=null;
async function videoPanel(B,id,r){let p=B.querySelector('#mkVid');const fr=B.querySelector('iframe');
  if(!p){p=document.createElement('div');p.id='mkVid';p.className='mk-vid';B.prepend(p)}
  const st=await A('media_state?id='+id);if(!S.viewer||S.viewer.id!==id)return;
  const key=(st.state||'none')+':'+(st.version||0);if(p.dataset.k===key)return;p.dataset.k=key;clearTimeout(vidT);
  if(st.state=='ready'){p.innerHTML=`<video controls playsinline preload="metadata" src="/api/make2/media/${id}?k=${mk()}&v=${st.version}"></video><div class="mk-vidbar"><span>v${st.version} · rendered with Jr's local voice</span><a href="/api/make2/media/${id}?k=${mk()}&dl=1">Download MP4</a></div>`}
  else if(st.state=='rendering'){p.innerHTML=`<div class="mk-vidwait"><div class="sp"></div><b>Rendering the video…</b><span>Voice-over, animation and any images run on your Mac. Usually 1 to 3 minutes.</span></div>`;vidT=setTimeout(()=>{if(S.viewer&&S.viewer.id===id)videoPanel(B,id,r)},4000)}
  else if(st.state=='failed'){p.innerHTML=`<div class="mk-vidwait"><b>Render failed</b><span>${E(st.error||'')}</span><button class="mk-go" style="width:auto;padding:0 22px" id="mkRR">Render again</button></div>`;$('#mkRR').onclick=async()=>{await A('retry',{id});p.dataset.k='';videoPanel(B,id,r)}}
  else{p.innerHTML=`<div class="mk-vidwait"><span>${r.status=='generating'?'Jr is writing the storyboard…':'No render yet.'}</span></div>`;if(r.status=='generating')vidT=setTimeout(()=>{if(S.viewer&&S.viewer.id===id){p.dataset.k='';videoPanel(B,id,r)}},5000)}
  const fit=()=>{const f=B.querySelector('iframe');if(f)f.style.top=p.offsetHeight+'px'};fit();const vd=p.querySelector('video');if(vd)vd.addEventListener('loadedmetadata',fit);if(window.ResizeObserver&&!p._ro){p._ro=new ResizeObserver(fit);p._ro.observe(p)}}
function drawVBody(reload){const v=S.viewer;if(!v)return;const r=v.row,B=$('#mkVB');const gen=r.status=='generating';
  if(r.status=='failed'&&r.version==0){B.classList.remove('work');B.innerHTML=`<div class="mk-fail"><b>Jr couldn't make this one</b><div>${E(r.error||'Something went wrong.')}</div><button class="mk-go" style="width:auto;padding:0 28px" id="mkRetry">Try again</button></div>`;$('#mkRetry').onclick=async()=>{const x=await A('retry',{id:v.id});if(x.error)toast(x.error);vTick(true)};return}
  if(gen&&r.version==0){B.classList.remove('work');if(!B.querySelector('.mk-skel'))B.innerHTML=`<div class="mk-skel">${skeleton(r.type)}</div><div class="mk-work mid" id="mkWork"></div>`;drawWork();return}
  const src=v.showV?viewUrl(v.id,'&v='+v.showV):viewUrl(v.id,'&r='+r.version+'-'+Date.now());
  if(!B.querySelector('iframe')||reload){B.innerHTML=`<iframe id="mkFrame" sandbox="allow-scripts allow-downloads" allow="fullscreen" src="${src}" title="${E(r.title)}"></iframe><div class="mk-work" id="mkWork"></div>`}
  B.classList.toggle('work',gen);
  if(r.type=='video'&&!v.showV)videoPanel(B,v.id,r);
  const old=B.querySelector('.mk-banner');if(old)old.remove();
  if(v.showV){B.insertAdjacentHTML('afterbegin',`<div class="mk-banner"><span>Viewing version ${v.showV}</span><button class="g" id="mkBack2">Back</button><button id="mkRest">Restore</button></div>`);$('#mkBack2').onclick=()=>{v.showV=null;drawVHead();drawVBody(true)};$('#mkRest').onclick=async()=>{const x=await A('restore',{id:v.id,v:v.showV});if(x.error)return toast(x.error);v.showV=null;await vTick(true);toast('Restored as v'+x.version)}}
  else if(r.error&&!gen){B.insertAdjacentHTML('afterbegin',`<div class="mk-banner"><span>${E(r.error)}</span><button class="g" id="mkErrX" aria-label="Dismiss">${SVG.x}</button></div>`);$('#mkErrX').onclick=e=>e.target.closest('.mk-banner').remove()}
  drawWork()}
function drawWork(){const v=S.viewer,w=$('#mkWork');if(!v||!w)return;const r=v.row;if(r.status!='generating'){w.innerHTML='';return}
  const steps=v.steps.slice(-3);const lbl=r.version?'Updating…':'Making your '+MT[r.type].label.toLowerCase()+'…';
  w.innerHTML=`<div class="mk-steps">${(steps.length?steps:[{t:'Reading your request'}]).map((s,i,a)=>`<span class="${i==a.length-1?'cur':''}">${E(s.t)}</span>`).join('')}</div><div class="lbl"><em>${lbl}</em><button id="mkStop" aria-label="Stop">${SVG.stop}</button></div>`;
  $('#mkStop').onclick=async()=>{await A('stop',{id:v.id});toast('Stopping…')}}
async function vTick(force){const v=S.viewer;if(!v)return;const r=await A('get?id='+encodeURIComponent(v.id));if(!S.viewer||S.viewer.id!==v.id||!r||!r.id)return;
  const was=v.row.status,wasV=v.row.version;v.row=r;
  if(r.status=='generating'){try{const m=await api('messages?thread='+encodeURIComponent(r.thread)+'&since='+(r.run_started||0));if(m&&m.steps)v.steps=m.steps.filter(s=>s.k=='tool'||v.steps.length<1)}catch(e){}}
  if(force===true||was!=r.status||wasV!=r.version){drawVHead();drawVBody(true);if(was=='generating'&&r.status=='ready'&&r.version>wasV)toast(r.version==1?'Ready':'Updated to v'+r.version);else if(was=='generating'&&r.status=='ready'&&r.error)toast('Change did not apply')}
  else drawWork()}
async function askGo(){const v=S.viewer;const t=$('#mkAsk').value.trim();if(!t||!v)return;$('#mkAskGo').disabled=true;const r=await A('edit',{id:v.id,prompt:t});if(r.error){toast(r.error);$('#mkAskGo').disabled=false;return}$('#mkAsk').value='';$('#mkAsk').style.height='auto';$('#mkAsk').blur();v.showV=null;v.steps=[];await vTick(true)}
function viewerMenu(){const v=S.viewer;if(!v)return;const id=v.id;
  const rows=[['dl','Export or open with…',()=>window.mkExport&&mkExport(id,v.row.type)],['dl','Download .html',()=>download(id,v.showV)],['open','Open in a new tab',()=>window.open(viewUrl(id,v.showV?'&v='+v.showV:''),'_blank')],['ren','Rename',()=>rename(id)],['dup','Duplicate',()=>dup(id)],['ask','Open Jr\'s chat for this',()=>{const th=v.row.thread;closeViewer();if(window.openChat)return openChat(th);thread=th;localStorage.jrthread=thread;since=0;seen=new Set();$('#msgs').innerHTML='';show('chat')}],['del','Delete',()=>del(id),1]];
  sheet(`<div class="mk-menu">${rows.map((r,i)=>`<div class="it2${r[3]?' bad':''}" data-i="${i}">${MI[r[0]]}${r[1]}</div>`).join('')}</div>`);
  document.querySelectorAll('.mk-menu [data-i]').forEach(d=>d.onclick=()=>{closeSheet();rows[+d.dataset.i][2]()})}
// save from templates (sheets cells, whiteboard positions): only from the viewer's own iframe
window.addEventListener('message',async e=>{const v=S.viewer;const fr=document.getElementById('mkFrame');if(!v||!fr||e.source!==fr.contentWindow||!e.data||typeof e.data!='object'||!('jrSave' in e.data))return;
  if(v.showV){toast('Restore this version to edit it');return}
  const r=await A('save',{id:v.id,data:e.data.jrSave});try{fr.contentWindow.postMessage({jrSaved:!r.error},'*')}catch(x){}if(r.error)toast(r.error)});

// ---------------------------------------------------------------- wire into the app
loadMake=async function(){if(!built)build();drawList();await refresh();drawList();clearInterval(pollT);pollT=setInterval(async()=>{if(view!='make'){clearInterval(pollT);return}if(S.items.some(x=>x.status=='generating')){await refresh();drawList()}},4000)};
const _show=show;show=function(v){_show(v);fab.classList.toggle('on',v=='make');if(v!='make')dialOpen(false)};
function route(){const m=location.hash.match(/^#make(?:\/(m[a-z0-9]+))?$/);if(!m)return;if(view!='make')show('make');if(m[1]&&(!S.viewer||S.viewer.id!=m[1]))openViewer(m[1])}
window.addEventListener('hashchange',route);if(/^#make/.test(location.hash))setTimeout(route,50);
if(view=='make')show('make');
window.jrMake={open:openViewer,create:createSheet,dial:dialOpen,refresh:()=>refresh().then(()=>drawList(true))};
})();

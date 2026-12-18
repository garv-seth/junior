// OneDrive / Google Drive sign-in: the user signs in themselves in Jr's browser (take control); rclone keeps the token.
(function(){
const DRIVES={'gdrive':1,'onedrive-api':1};
const prev=window.plugSetup;
window.plugSetup=function(id){
  if(!DRIVES[id])return prev&&prev(id);
  const p=(typeof PL!="undefined"?PL:[]).find(x=>x.id==id)||{name:id};
  sheet(`<h2>${esc(p.name)}</h2><p>You sign in yourself in Jr's browser. Jr never sees your password; only a sign-in token is kept on this Mac.</p><p class="mut">After you approve, Jr can browse your files, download copies to edit and upload new copies. It never deletes, moves or overwrites your files.</p><button class="act pri" onclick="driveGo(${ja(id)},this)">Open sign-in</button><button class="act" onclick="closeSheet()">Not now</button>`);
};
window.driveGo=async function(id,b){
  b.textContent='Starting…';
  const r=await api('drive/connect',{method:'POST',body:JSON.stringify({id})});
  if(!r||!r.url){toast('Could not start sign-in'+(r&&r.error?': '+r.error:''));b.textContent='Open sign-in';return}
  closeSheet();
  toast('Sign in in the browser. Jr waits.');
  window.openTakeover&&openTakeover(r.url);
  const t0=Date.now();
  const poll=setInterval(async()=>{
    const s=await api('drive/status');const st=s&&s[id]&&s[id].state;
    if(st=='connected'){clearInterval(poll);toast('Connected. Jr can now use your files.');try{PL=await api("plugins");drawPL()}catch(e){}}
    else if(st=='failed'||Date.now()-t0>620000){clearInterval(poll);toast((s&&s[id]&&s[id].error)||'Sign-in did not finish.')}
  },3000);
};
})();

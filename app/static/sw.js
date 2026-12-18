const V='jr-v1';
self.addEventListener('install',e=>{self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(self.clients.claim())});
self.addEventListener('fetch',e=>{const u=new URL(e.request.url); if(u.pathname.startsWith('/api/'))return; e.respondWith(fetch(e.request).catch(()=>caches.match('/')))});
self.addEventListener('push',e=>{let d={};try{d=e.data.json()}catch(_){d={title:'Jr',body:e.data&&e.data.text()}};e.waitUntil(self.registration.showNotification(d.title||'Jr',{body:d.body||'',icon:'icon-192.png',badge:'icon-192.png',data:{url:d.url||'/'}}))});
self.addEventListener('notificationclick',e=>{e.notification.close();let u;try{u=new URL((e.notification.data&&e.notification.data.url)||'/',self.location.origin)}catch(_){u=new URL('/',self.location.origin)}if(u.origin!==self.location.origin)u=new URL('/',self.location.origin);e.waitUntil(clients.openWindow(u.href))});

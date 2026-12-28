self.addEventListener('push',event=>{
  event.waitUntil(self.registration.showNotification('Twinstagram',{body:event.data?.text()==='call'?'Incoming call · Open Inbox':'New activity',tag:'twinstagram'}))
})
self.addEventListener('notificationclick',event=>{
  event.notification.close()
  event.waitUntil(clients.openWindow('/#inbox'))
})

// Only the public editor shell is available offline. Never store API or account responses.
const cacheName='twin-pocket-25c'
const shell=['/pocket.html','/pocket.js','/appearance.js','/install.js','/style.css','/manifest.webmanifest','/icons/192.png','/icons/512.png']
self.addEventListener('install',e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(shell))))
self.addEventListener('activate',e=>e.waitUntil((async()=>{
  for(const name of await caches.keys()){
    if(name.startsWith('twin-pocket-')&&name!==cacheName)await caches.delete(name)
  }
  await self.clients.claim()
})()))
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url)
  if(e.request.method!=='GET'||u.origin!==location.origin)return
  if(shell.includes(u.pathname)||(u.pathname==='/'&&e.request.mode==='navigate')){
    e.respondWith(fetch(e.request).catch(async()=>{
      if(u.pathname==='/')return Response.redirect(new URL('/pocket.html',u).href,302)
      const cache=await caches.open(cacheName)
      return await cache.match(u.pathname)||Response.error()
    }))
  }
})

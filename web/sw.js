self.addEventListener('push',event=>{
  event.waitUntil(self.registration.showNotification('Twinstagram',{body:'New activity',tag:'twinstagram'}))
})
self.addEventListener('notificationclick',event=>{
  event.notification.close()
  event.waitUntil(clients.openWindow('/'))
})

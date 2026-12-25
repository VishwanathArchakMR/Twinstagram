if('serviceWorker' in navigator){
  navigator.serviceWorker.register('/sw.js').catch(()=>{
    const status=document.getElementById('offlineStatus')
    if(status)status.textContent='Offline launch unavailable. Keep this page open.'
  })
}

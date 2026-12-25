const el=id=>document.getElementById(id)
const key='twinstagram.pocket.v1'
const statusText=text=>el('result').textContent=text
let draft,remote,plan,local=false,busy=false
async function call(path,data,method='GET'){
  const r=await fetch('/api/'+path,{method,headers:{'X-Twin':'web','Content-Type':'application/json'},body:JSON.stringify(data)})
  if(!r.ok)throw Object.assign(new Error(({401:'Sign in again to sync.',402:'Increase your test cap before subscribing.',409:'Version changed. Refresh and retry.'})[r.status]||'Request failed. Try again.'),{code:r.status})
  return r.json()
}
function run(fn){
  return async()=>{
    if(busy)return
    busy=true
    el('note').readOnly=true
    try{await fn()}catch(e){statusText(e instanceof TypeError?'Offline. Reconnect to sync.':e.message)}
    finally{busy=false;el('note').readOnly=false}
  }
}
function save(){
  if(local){
    try{localStorage.setItem(key,JSON.stringify(draft))}
    catch{el('saved').textContent='Local save failed. Copy your text before leaving.';return}
  }
  el('saved').textContent=(local?'Saved on device':'No local copy')+' · '+(draft.dirty?'Unsynced edits':'Version '+draft.revision)
}
function show(d){
  draft=d
  el('note').disabled=false
  el('note').value=d.body
  el('who').textContent='@'+d.owner+' · Draft'
  el('conflict').hidden=true
  remote=null
  save()
}
function compare(d){
  if(draft&&draft.notebook!==d.notebook)throw Error('Different account. Remove the local copy or sign in as its owner.')
  if(draft?.dirty&&draft.revision!==d.revision&&draft.body!==d.body){
    remote=d
    el('other').value=d.body
    el('conflict').hidden=false
    statusText('Sync paused. Choose which version to save.')
  }else if(!draft?.dirty||draft.body===d.body)show(d)
}
async function send(version){
  try{
    const d=await call('notebook',{notebook:draft.notebook,body:draft.body,revision:version},'PUT')
    show(d)
    statusText('Synced privately.')
  }catch(e){
    if(e.code!==409)throw e
    compare(await call('notebook'))
  }
}
el('note').oninput=()=>{
  draft.body=el('note').value
  draft.dirty=true
  save()
}
el('sync').onclick=run(async()=>{
  statusText('')
  if(draft?.dirty)await send(draft.revision)
  else compare(await call('notebook'))
})
el('take').onclick=run(()=>{if(confirm('Discard your edits?')){show(remote);statusText('Server version loaded.')}})
el('keep').onclick=run(()=>send(remote.revision))
el('store').onclick=run(()=>{if(draft){local=true;save()}})
el('forget').onclick=run(()=>{
  if(confirm('Remove offline access to this draft on this device?')){
    localStorage.removeItem(key)
    local=false
    location.replace('/pocket.html')
  }
})
el('copy').onclick=run(async()=>{
  if(draft){await navigator.clipboard.writeText(draft.body);statusText('Copied. Paste into Canvas for review.')}
})
function billing(p){
  plan=p
  el('billing').hidden=false
  el('plan').textContent='@'+p.owner+' · '+(p.active?'Active':'Inactive')+' · ₹'+p.spent+' spent of ₹'+p.ceiling+' · Manual renewal every 30 days.'
  el('cap').value=p.ceiling
  el('subscribe').hidden=!!p.active
  el('subscribe').textContent='Subscribe for ₹'+p.price
  el('cancel').hidden=!p.active
  el('renew').hidden=!p.renewable
  el('receipts').replaceChildren(...p.history.map(item=>{
    const row=document.createElement('li')
    row.textContent=item.event+' · ₹'+item.amount+' · '+new Date(item.created*1000).toLocaleDateString()
    return row
  }))
}
for(const action of ['limit','subscribe','cancel','renew']){
  el(action).onclick=run(async()=>{
    const next=await call('trial')
    if(next.owner!==plan.owner||next.revision!==plan.revision){billing(next);throw Error('Plan changed. Review and retry.')}
    billing(await call('trial',{action,revision:plan.revision,ceiling:Number(el('cap').value)},'POST'))
    statusText('Test plan updated.')
  })
}
if(navigator.serviceWorker)navigator.serviceWorker.ready.then(()=>el('offlineStatus').textContent='Offline editor ready. Save a copy below to keep your text.')
window.addEventListener('online',()=>statusText('Back online. Sync when ready.'))
window.addEventListener('offline',()=>statusText('Offline. Save on this device before closing.'))
window.addEventListener('storage',e=>{
  if(e.key===key&&local){local=false;el('saved').textContent='Another tab changed storage. Local saving paused.'}
})
run(async()=>{
  const copy=localStorage.getItem(key)
  if(copy){local=true;show(JSON.parse(copy))}
  compare(await call('notebook'))
  billing(await call('trial'))
})()

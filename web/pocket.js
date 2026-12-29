const el=id=>document.getElementById(id)
const key=globalThis.twinPreview?'twinstagram.preview.pocket.v1':'twinstagram.pocket.v1'
const labels={
  "Back to Twinstagram": [
    "ಟ್ವಿನ್‌ಸ್ಟಾಗ್ರಾಮ್‌ಗೆ ಹಿಂತಿರುಗಿ",
    "Twinstagram पर लौटें"
  ],
  "Pocket · Private draft": [
    "ಪಾಕೆಟ್ · ಖಾಸಗಿ ಕರಡು",
    "पॉकेट · निजी ड्राफ़्ट"
  ],
  "Pick up where you left off": [
    "ಬಿಟ್ಟಲ್ಲಿಂದ ಮುಂದುವರಿಸಿ",
    "जहाँ छोड़ा था वहीं से शुरू करें"
  ],
  "Message": [
    "ಸಂದೇಶ",
    "संदेश"
  ],
  "Sync draft": [
    "ಕರಡು ಸಿಂಕ್ ಮಾಡಿ",
    "ड्राफ़्ट सिंक करें"
  ],
  "Copy for Canvas": [
    "ಕ್ಯಾನ್ವಾಸ್‌ಗೆ ನಕಲಿಸಿ",
    "कैनवस के लिए कॉपी करें"
  ],
  "Another device made changes": [
    "ಇನ್ನೊಂದು ಸಾಧನದಲ್ಲಿ ಬದಲಾವಣೆ ಆಗಿದೆ",
    "दूसरे डिवाइस पर बदलाव हुए हैं"
  ],
  "Compare both versions before choosing. You can edit your draft above to combine them.": [
    "ಆಯ್ಕೆಗೂ ಮುನ್ನ ಎರಡೂ ಪ್ರತಿಗಳನ್ನು ಹೋಲಿಸಿ. ಎರಡನ್ನೂ ಸೇರಿಸಲು ಮೇಲಿನ ಕರಡನ್ನು ತಿದ್ದಿ.",
    "चुनने से पहले दोनों प्रतियाँ देखें। उन्हें मिलाने के लिए ऊपर अपना ड्राफ़्ट बदलें।"
  ],
  "Server version": [
    "ಸರ್ವರ್ ಪ್ರತಿ",
    "सर्वर की प्रति"
  ],
  "Use server version": [
    "ಸರ್ವರ್ ಪ್ರತಿ ಬಳಸಿ",
    "सर्वर की प्रति लें"
  ],
  "Save my version instead": [
    "ನನ್ನ ಪ್ರತಿ ಉಳಿಸಿ",
    "मेरी प्रति सहेजें"
  ],
  "Offline access": [
    "ಆಫ್‌ಲೈನ್ ಬಳಕೆ",
    "ऑफ़लाइन सुविधा"
  ],
  "Save a copy only on a personal device. Anyone using this browser can reopen it after sign-out or account deletion. Remove the copy before sharing the device.": [
    "ವೈಯಕ್ತಿಕ ಸಾಧನದಲ್ಲಿ ಮಾತ್ರ ಉಳಿಸಿ. ಹೊರಬಂದರೂ ಖಾತೆ ಅಳಿಸಿದರೂ ಈ ಬ್ರೌಸರ್ ಬಳಸುವವರು ಪ್ರತಿಯನ್ನು ತೆರೆಯಬಹುದು. ಸಾಧನ ಹಂಚುವ ಮೊದಲು ಪ್ರತಿ ಅಳಿಸಿ.",
    "केवल निजी डिवाइस पर सहेजें। साइन आउट या खाता मिटाने के बाद भी इस ब्राउज़र का कोई भी उपयोगकर्ता इसे खोल सकता है। डिवाइस साझा करने से पहले प्रति मिटाएँ।"
  ],
  "Save on this device": [
    "ಈ ಸಾಧನದಲ್ಲಿ ಉಳಿಸಿ",
    "इस डिवाइस पर सहेजें"
  ],
  "Remove local copy": [
    "ಸ್ಥಳೀಯ ಪ್ರತಿ ಅಳಿಸಿ",
    "स्थानीय प्रति मिटाएँ"
  ],
  "Sync is manual. Copy a message into Canvas to preview and publish it.": [
    "ನೀವೇ ಸಿಂಕ್ ಮಾಡಬೇಕು. ಮುನ್ನೋಟ ಮತ್ತು ಪ್ರಕಟಣೆಗಾಗಿ ಸಂದೇಶವನ್ನು ಕ್ಯಾನ್ವಾಸ್‌ಗೆ ನಕಲಿಸಿ.",
    "खुद सिंक करें। देखने और प्रकाशित करने के लिए संदेश कैनवस में कॉपी करें।"
  ],
  "Draft": [
    "ಕರಡು",
    "ड्राफ़्ट"
  ],
  "Connect once to prepare offline access.": [
    "ಆಫ್‌ಲೈನ್ ಬಳಕೆಗಾಗಿ ಒಮ್ಮೆ ಸಂಪರ್ಕಿಸಿ.",
    "ऑफ़लाइन उपयोग के लिए एक बार कनेक्ट करें।"
  ],
  "Offline editor ready. Save a copy below to keep your text.": [
    "ಆಫ್‌ಲೈನ್ ಸಂಪಾದಕ ಸಿದ್ಧ. ಕೆಳಗೆ ಪ್ರತಿ ಉಳಿಸಿ.",
    "ऑफ़लाइन संपादक तैयार है। नीचे एक प्रति सहेजें।"
  ],
  "Offline. Reconnect to sync.": [
    "ಆಫ್‌ಲೈನ್. ಸಿಂಕ್ ಮಾಡಲು ಸಂಪರ್ಕಿಸಿ.",
    "ऑफ़लाइन। सिंक करने के लिए फिर जुड़ें।"
  ],
  "Offline. Save on this device before closing.": [
    "ಆಫ್‌ಲೈನ್. ಮುಚ್ಚುವ ಮೊದಲು ಈ ಸಾಧನದಲ್ಲಿ ಉಳಿಸಿ.",
    "ऑफ़लाइन। बंद करने से पहले इस डिवाइस पर सहेजें।"
  ],
  "Back online. Sync when ready.": [
    "ಸಂಪರ್ಕ ಮರಳಿದೆ. ಸಿದ್ಧವಾದಾಗ ಸಿಂಕ್ ಮಾಡಿ.",
    "फिर ऑनलाइन हैं। तैयार होने पर सिंक करें।"
  ],
  "Saved on device": [
    "ಸಾಧನದಲ್ಲಿ ಉಳಿಸಲಾಗಿದೆ",
    "डिवाइस पर सहेजा गया"
  ],
  "No local copy": [
    "ಸ್ಥಳೀಯ ಪ್ರತಿ ಇಲ್ಲ",
    "स्थानीय प्रति नहीं है"
  ],
  "Unsynced edits": [
    "ಸಿಂಕ್ ಆಗದ ಬದಲಾವಣೆಗಳು",
    "बदलाव सिंक नहीं हुए"
  ],
  "Version": [
    "ಆವೃತ್ತಿ",
    "संस्करण"
  ],
  "Sync paused. Choose which version to save.": [
    "ಸಿಂಕ್ ನಿಂತಿದೆ. ಉಳಿಸಬೇಕಾದ ಪ್ರತಿ ಆರಿಸಿ.",
    "सिंक रुका है। सहेजने के लिए प्रति चुनें।"
  ],
  "Discard your edits?": [
    "ನಿಮ್ಮ ಬದಲಾವಣೆ ಬಿಡಬೇಕೇ?",
    "अपने बदलाव हटाएँ?"
  ],
  "Remove offline access to this draft on this device?": [
    "ಈ ಸಾಧನದಿಂದ ಆಫ್‌ಲೈನ್ ಪ್ರತಿ ಅಳಿಸಬೇಕೇ?",
    "इस डिवाइस से ऑफ़लाइन प्रति मिटाएँ?"
  ],
  "Server version loaded.": [
    "ಸರ್ವರ್ ಪ್ರತಿ ತೆರೆಯಲಾಗಿದೆ.",
    "सर्वर की प्रति खुल गई।"
  ],
  "Synced privately.": [
    "ಖಾಸಗಿಯಾಗಿ ಸಿಂಕ್ ಆಗಿದೆ.",
    "निजी रूप से सिंक हो गया।"
  ],
  "Copied. Paste into Canvas for review.": [
    "ನಕಲಿಸಲಾಗಿದೆ. ಪರಿಶೀಲನೆಗೆ ಕ್ಯಾನ್ವಾಸ್‌ನಲ್ಲಿ ಅಂಟಿಸಿ.",
    "कॉपी हुआ। समीक्षा के लिए कैनवस में चिपकाएँ।"
  ],
  "Different account. Remove the local copy or sign in as its owner.": [
    "ಬೇರೆ ಖಾತೆ. ಸ್ಥಳೀಯ ಪ್ರತಿ ಅಳಿಸಿ ಅಥವಾ ಮಾಲೀಕರಾಗಿ ಲಾಗಿನ್ ಮಾಡಿ.",
    "अलग खाता। स्थानीय प्रति हटाएँ या उसके मालिक के खाते से जुड़ें।"
  ],
  "Sign in again to sync.": [
    "ಸಿಂಕ್ ಮಾಡಲು ಮತ್ತೆ ಲಾಗಿನ್ ಮಾಡಿ.",
    "सिंक करने के लिए फिर साइन इन करें।"
  ],
  "Local save failed. Copy your text before leaving.": [
    "ಉಳಿಸಲು ಆಗಿಲ್ಲ. ಹೊರಡುವ ಮೊದಲು ಪಠ್ಯ ನಕಲಿಸಿ.",
    "सहेजा नहीं गया। जाने से पहले टेक्स्ट कॉपी करें।"
  ],
  "Another tab changed storage. Local saving paused.": [
    "ಮತ್ತೊಂದು ಟ್ಯಾಬ್ ಬದಲಾವಣೆ ಮಾಡಿದೆ. ಉಳಿಸುವಿಕೆ ನಿಂತಿದೆ.",
    "दूसरे टैब ने बदलाव किया। स्थानीय सहेजना रुका है।"
  ]
}
let lang='en',message='',warning=''
const t=key=>labels[key]?.[{kn:0,hi:1}[lang]]||key
const statusText=text=>{message=text;el('result').textContent=t(text)}
const nodes=Array.from(document.querySelectorAll('[data-label]'),node=>[node,node.textContent])
const intro=el('offlineStatus')
let hint=intro.textContent
function describe(){
  el('who').textContent=(draft?'@'+draft.owner+' · ':'')+t('Draft')
  el('saved').textContent=warning?t(warning):!draft?'':t(local?'Saved on device':'No local copy')+' · '+
    (draft.dirty?t('Unsynced edits'):t('Version')+' '+draft.revision)
}
function language(value){
  lang=document.documentElement.lang=el('language').value=['kn','hi'].includes(value)?value:'en'
  for(const [node,key] of nodes)node.textContent=t(key)
  intro.textContent=t(hint)
  statusText(message)
  describe()
}
el('language').onchange=e=>{
  language(e.target.value)
  try{localStorage.setItem('lang',lang)}catch{}
}
let draft,remote,plan,local=false,busy=false
async function call(path,data,method='GET'){
  if(globalThis.twinPreview)return twinPreview.request(path,data,method)
  const r=await fetch('/api/'+path,{method,headers:{'X-Twin':'web','Content-Type':'application/json'},body:JSON.stringify(data)})
  if(!r.ok)throw Object.assign(new Error(({401:'Sign in again to sync.',402:'Increase your test cap before subscribing.',409:'Version changed. Refresh and retry.'})[r.status]||'Request failed. Try again.'),{code:r.status})
  return r.json()
}
function run(fn){
  return async()=>{
    if(busy)return
    const controls=document.querySelectorAll('#billing button, #cap, #sync, #take, #keep, #store, #forget, #copy')
    busy=true
    for(const control of controls)control.disabled=true
    el('note').readOnly=true
    try{await fn()}catch(e){statusText(e instanceof TypeError?'Offline. Reconnect to sync.':e.message)}
    finally{
      busy=false
      el('note').readOnly=false
      for(const control of controls)control.disabled=false
    }
  }
}
function save(){
  if(local){
    try{localStorage.setItem(key,JSON.stringify(draft));warning=''}
    catch{warning='Local save failed. Copy your text before leaving.'}
  }
  describe()
}
function show(d){
  draft=d
  el('note').disabled=false
  el('note').value=d.body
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
    statusText(globalThis.twinPreview?'Preview updated in this page only.':'Synced privately.')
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
el('take').onclick=run(()=>{if(confirm(t('Discard your edits?'))){show(remote);statusText('Server version loaded.')}})
el('keep').onclick=run(()=>send(remote.revision))
el('store').onclick=run(()=>{if(draft){local=true;save()}})
el('forget').onclick=run(()=>{
  if(confirm(t('Remove offline access to this draft on this device?'))){
    localStorage.removeItem(key)
    local=false
    location.replace('./pocket.html')
  }
})
el('copy').onclick=run(async()=>{
  if(draft){await navigator.clipboard.writeText(draft.body);statusText('Copied. Paste into Canvas for review.')}
})
function billing(p){
  plan=p
  el('billing').hidden=false
  el('plan').textContent='@'+p.owner+' · '+(p.active?'Active':'Inactive')+' · ₹'+p.spent+' spent of ₹'+p.ceiling+' · '+(p.automatic?'Automatic':'Manual')+' renewal every 30 days.'
  el('credits').textContent='Simulated credits on current posts · ₹'+p.credits
  el('automatic').hidden=p.automatic||!p.refundable
  el('manual').hidden=!p.automatic
  el('meter').hidden=p.metered
  el('unmeter').hidden=!p.metered
  el('cap').value=p.ceiling
  el('subscribe').hidden=!!p.active
  el('subscribe').textContent='Subscribe for ₹'+p.price
  el('plan').textContent+=' Model requests per minute · '+p.model_limit
  el('refund').hidden=!p.refundable
  el('cancel').hidden=!p.active
  el('renew').hidden=!p.renewable
  el('receipts').replaceChildren(...p.history.map(item=>{
    const row=document.createElement('li')
    row.textContent=item.event+' · ₹'+item.amount+' · '+new Date(item.created*1000).toLocaleDateString()
    return row
  }))
}
for(const action of ['limit','subscribe','cancel','renew','refund','automatic','manual','meter','unmeter']){
  el(action).onclick=run(async()=>{
    if(action==='automatic'&&!confirm('Simulate ₹99 every 30 days within your test cap?'))return
    if(action==='meter'&&!confirm('Count ₹1 per model reservation until disabled, even after cancellation?'))return
    if(action==='refund'&&!confirm('End Plus and reverse the current simulated payment?'))return
    const next=await call('trial')
    if(next.owner!==plan.owner||next.revision!==plan.revision){billing(next);throw Error('Plan changed. Review and retry.')}
    billing(await call('trial',{action,revision:plan.revision,ceiling:Number(el('cap').value)},'POST'))
    statusText('Test plan updated.')
  })
}
try{
  language(localStorage.getItem('lang'))
}catch{language('en')}
if(navigator.serviceWorker)navigator.serviceWorker.ready.then(()=>{
  hint='Offline editor ready. Save a copy below to keep your text.'
  intro.textContent=t(hint)
})
window.addEventListener('online',()=>statusText('Back online. Sync when ready.'))
window.addEventListener('offline',()=>statusText('Offline. Save on this device before closing.'))
window.addEventListener('storage',e=>{
  if((e.key===key||e.key===null)&&local){
    local=false
    warning='Another tab changed storage. Local saving paused.'
    describe()
  }
})
run(async()=>{
  let copy
  try{copy=localStorage.getItem(key)}catch{}
  if(copy){local=true;show(JSON.parse(copy))}
  compare(await call('notebook'))
  billing(await call('trial'))
})()

const el=id=>document.getElementById(id)
const encode=bytes=>btoa(Array.from(bytes,b=>String.fromCharCode(b)).join(''))
const decode=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
let active
const protect='protected.v1.'
function mount(room,me,initial,api){
  const log=el('thread'), box=el('conversation')
  let closed=false, socket, timer, delay=500, cursor=0, typing=0, read=0, pending, recording, clip, key
  let pc, media, invite, callId, timeout
  const signals=new Set(), nodes=[], path='chat/'+room
  const error=e=>{if(!closed)(el('chatError')||el('error')).textContent=e.message}
  function bind(id,fn){
    if(el(id))el(id).onclick=()=>Promise.resolve().then(fn).catch(error)
  }
  bind('pushOn',async()=>{
    if(!('PushManager' in window))throw Error('Push is unavailable in this browser.')
    const {key}=await api('push')
    if(!key)throw Error('Push delivery needs server configuration.')
    if(await Notification.requestPermission()!=='granted')throw Error('Notification permission was declined.')
    await navigator.serviceWorker.register('/sw.js')
    const sw=await navigator.serviceWorker.ready
    const sub=await sw.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key})
    await api('push',sub.toJSON(),'PUT')
    el('notice').textContent='Notifications enabled'
  })
  bind('pushOff',async()=>{
    await api('push',undefined,'DELETE')
    const sw=await navigator.serviceWorker?.getRegistration()
    const sub=await sw?.pushManager.getSubscription()
    await sub?.unsubscribe()
    el('notice').textContent='Notifications off'
  })
  if(!box)return {stop(){closed=true}}
  const input=el('message').elements.body
  const preference='protected:'+me+':'+room
  if(sessionStorage.getItem(preference)){
    el('privacy').textContent='Protected text locked. Enter your recovery key, or choose Lock to return to standard messages.'
  }
  const post=(action,value='')=>api(path+'/'+action,value,'POST')
  function receipt(){
    if(!closed && el('receipts').checked && !document.hidden && document.hasFocus() && cursor>read && log.scrollHeight-log.scrollTop-log.clientHeight<25){
      read=cursor
      post('seen',String(read)).catch(e=>{read=0;error(e)})
    }
  }
  log.onscroll=receipt
  window.addEventListener('focus',receipt)
  document.addEventListener('visibilitychange',receipt)
  el('receipts').onchange=e=>{
    if(e.target.checked)receipt()
    else{read=0;post('off').catch(error)}
  }
  input.oninput=()=>{
    if(Date.now()-typing>2200){
      typing=Date.now()
      post('typing').catch(error)
    }
  }
  const aad=(author,nonce)=>new TextEncoder().encode(JSON.stringify([room,author,nonce]))
  async function show({message:m,span}){
    if(!m.body.startsWith(protect)){span.textContent=m.body;return}
    span.textContent='🔒 Locked text'
    const current=key
    if(!current)return
    try{
      const [iv,data]=m.body.slice(protect.length).split('.')
      const raw=await crypto.subtle.decrypt({name:'AES-GCM',iv:decode(iv),additionalData:aad(m.author,m.nonce)},current,decode(data))
      if(key===current)span.textContent='🔒 '+new TextDecoder().decode(raw)
    }catch{span.textContent='Locked or invalid message'}
  }
  function append(m){
    if(closed)return
    if(m.seq && m.seq<=cursor)return
    cursor=Math.max(cursor,m.seq||0)
    const p=document.createElement('p'), name=document.createElement('b'), span=document.createElement('span')
    if(m.author===me)p.className='mine'
    name.textContent='@'+m.author+' '
    p.append(name,span)
    if(m.filename){
      const url='/api/'+path+'/files/'+m.seq
      const a=document.createElement('a')
      a.textContent=' ↓ '+m.filename
      a.href=url;a.download=m.filename;p.append(a)
      const type=m.mime.split('/')[0]
      if(['image','audio','video'].includes(type)){
        const view=document.createElement(type==='image'?'img':type)
        view.controls=true;view.preload='none';view.alt=m.filename;view.src=url
        p.append(view)
      }
    }
    log.append(p)
    const entry={message:m,span}
    nodes.push(entry);show(entry)
  }
  log.replaceChildren()
  initial.forEach(append)
  function connect(){
    if(closed)return
    const url=new URL('/api/live/'+room,location.href)
    url.protocol=location.protocol==='https:'?'wss:':'ws:'
    url.search=new URLSearchParams({after:cursor,account:me})
    socket=new WebSocket(url)
    socket.onmessage=({data})=>{
      if(closed)return
      delay=500
      el('connection').textContent='Live'
      const {messages,presence,signals:incoming}=JSON.parse(data)
      const bottom=log.scrollHeight-log.scrollTop-log.clientHeight<30
      messages.forEach(append)
      if(bottom)log.scrollTop=log.scrollHeight
      el('presence').textContent=presence.map(p=>p.typing?'@'+p.owner+' is typing…':p.seen>=cursor?'Seen by @'+p.owner:'').filter(Boolean).join(' · ')
      for(const s of incoming)if(!signals.has(s.id)){
        signals.add(s.id)
        receive(s.body).catch(error)
      }
      receipt()
    }
    socket.onclose=async e=>{
      if(closed)return
      end(false)
      el('connection').textContent='Reconnecting…'
      try{
        const res=await fetch('/api/'+path+'?after='+cursor)
        if(closed)return
        if([401,403,404].includes(res.status)||e.code===4403){
          stop();box.textContent='Conversation unavailable.';return
        }
        if(res.ok)(await res.json()).forEach(append)
      }catch{}
      timer=setTimeout(connect,delay)
      delay=Math.min(15000,delay*2)
    }
  }
  connect()
  function setKey(next,print=''){
    if(next)sessionStorage.setItem(preference,'yes')
    else sessionStorage.removeItem(preference)
    key=next
    el('secret').value=''
    el('fingerprint').textContent=print
    el('privacy').textContent=key?'Protected text only · verify the fingerprint before sending.':'Standard messages are readable by the server.'
    el('file').disabled=el('record').disabled=!!key
    nodes.forEach(show)
    el('summary').textContent=''
  }
  bind('generateKey',()=>{
    const raw=crypto.getRandomValues(new Uint8Array(32))
    prompt('Save this key privately and share separately. Paste it into Recovery key to unlock.',encode(raw))
  })
  bind('unlock',async()=>{
    if(clip||recording||el('file').files.length)throw Error('Clear attachments before unlocking.')
    const raw=decode(el('secret').value.trim())
    if(raw.length!==32)throw Error('Expected a 32-byte recovery key.')
    const k=await crypto.subtle.importKey('raw',raw,'AES-GCM',false,['encrypt','decrypt'])
    const print=encode(new Uint8Array(await crypto.subtle.digest('SHA-256',raw))).slice(0,22)
    if(!closed)setKey(k,'Fingerprint '+print)
  })
  bind('lock',()=>{if(confirm('Switch to standard messages readable by the server?'))setKey(null)})
  bind('record',async()=>{
    if(recording){recording.stop();return}
    const stream=await navigator.mediaDevices.getUserMedia({audio:true})
    if(closed||key||recording){stream.getTracks().forEach(t=>t.stop());return}
    try{recording=new MediaRecorder(stream)}catch(e){stream.getTracks().forEach(t=>t.stop());throw e}
    const rec=recording,parts=[]
    rec.ondataavailable=e=>parts.push(e.data)
    rec.onstop=()=>{
      stream.getTracks().forEach(t=>t.stop())
      if(closed)return
      const type=rec.mimeType.split(';')[0]
      clip=new File(parts,['voice.'+type.split('/')[1]],{type})
      el('recorded').textContent='Voice note ready'
      el('record').textContent='Record again'
      recording=null
    }
    rec.start()
    el('record').textContent='Stop recording'
    setTimeout(()=>{if(rec.state==='recording')rec.stop()},60000)
  })
  el('file').onchange=()=>{clip=null;el('recorded').textContent=''}
  async function send(){
    if(!key && sessionStorage.getItem(preference))throw Error('Unlock private text before sending.')
    if(recording)throw Error('Stop recording before sending.')
    const file=clip||el('file').files[0],text=input.value.trim(),current=key
    if(!text&&!file)throw Error('Write a message or attach a file.')
    if(file && (file.size>2097152 || current))throw Error('Use a file under 2 MiB in standard mode.')
    if(!pending||pending.text!==text||pending.file!==file||pending.key!==key){
      const nonce=crypto.randomUUID()
      let body=text
      if(current){
        const iv=crypto.getRandomValues(new Uint8Array(12))
        const encrypted=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:aad(me,nonce)},current,new TextEncoder().encode(text))
        body=protect+encode(iv)+'.'+encode(new Uint8Array(encrypted))
      }
      const data={body,nonce}
      if(file){
        const payload=await new Promise((resolve,reject)=>{
          const reader=new FileReader()
          reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=()=>reject(reader.error)
          reader.readAsDataURL(file)
        })
        Object.assign(data,{filename:file.name,mime:file.type,payload})
      }
      pending={data,file,text,key:current}
    }
    if(closed||current!==key)return
    await api(path,pending.data)
    if(closed)return
    if(input.value.trim()===text)input.value=''
    el('file').value='';el('recorded').textContent='';clip=pending=null
    el('chatError').textContent='';log.scrollTop=log.scrollHeight
  }
  const recent=()=>nodes.slice(-20).filter(n=>!n.message.body.startsWith(protect)||key)
  async function localModel(provider,task){
    if(!provider || await provider.availability()!=='available')return ''
    const session=await provider.create()
    try{return await task(session)}
    finally{session.destroy()}
  }
  bind('recap',async()=>{
    const list=recent()
    const source=list.map(n=>n.message.author+' '+n.span.textContent).join('\n').slice(-5000)
    const activeKey=key
    const result=source && await localModel(globalThis.Summarizer,m=>m.summarize(source)).catch(()=>'')
    if(closed||key!==activeKey)return
    if(result){el('summary').textContent=result;return}
    const important=list.filter(n=>/[?]|\b(meet|will|plan|tomorrow|today|deadline)\b/i.test(n.span.textContent))
    el('summary').textContent=(important.length?important:list).slice(-4).map(n=>'@'+n.message.author+' · '+n.span.textContent.slice(0,140)).join('\n')||'No text yet.'
  })
  bind('suggest',async()=>{
    const text=recent().reverse().find(n=>n.message.author!==me)?.span.textContent||''
    const activeKey=key
    const result=text && await localModel(globalThis.LanguageModel,m=>m.prompt(
      'Draft one brief reply for human review. Do not assume commitments. Incoming message '+JSON.stringify(text.slice(0,1200))
    )).catch(()=>'')
    if(closed||key!==activeKey)return
    const reply=result?result.slice(0,1200):/when|meet|time/i.test(text)?'What time works for you?':/\?/.test(text)?'Let me check and get back to you.':'Thanks for sharing!'
    if(!input.value)input.value=reply
    else el('summary').textContent=reply
  })
  function end(notify){
    clearTimeout(timeout)
    if(notify && callId)post('signal',JSON.stringify({id:callId,type:'end'})).catch(error)
    pc?.close()
    media?.getTracks().forEach(t=>t.stop())
    pc=media=invite=callId=null
    if(!closed && el('calling')){
      el('calling').textContent=''
      el('answer').hidden=el('hang').hidden=true
      for(const id of ['local','remote']){
        el(id).srcObject=null;el(id).hidden=true
      }
    }
  }
  async function call(video,offer=null){
    if(pc||closed)return
    if(!offer)callId=crypto.randomUUID()
    const id=callId, connection=pc=new RTCPeerConnection()
    try{
      const config=await api(path+'/ice')
      if(connection!==pc)return
      connection.setConfiguration(config)
    }catch(e){end(false);throw e}
    connection.onicecandidateerror=()=>{if(connection===pc)el('calling').textContent='Checking network…'}
    el('calling').textContent='Connecting…'
    el('hang').hidden=false
    el('answer').hidden=true
    clearTimeout(timeout)
    timeout=setTimeout(()=>{if(id===callId)end(true)},40000)
    try{
      const stream=await navigator.mediaDevices.getUserMedia({audio:true,video})
      if(closed||connection!==pc){stream.getTracks().forEach(t=>t.stop());return}
      media=stream
      stream.getTracks().forEach(t=>connection.addTrack(t,stream))
      el('local').srcObject=stream;el('local').hidden=!video
      connection.ontrack=e=>{
        if(pc!==connection)return
        el('remote').srcObject=e.streams[0];el('remote').hidden=false
        el('remote').play().catch(error)
      }
      connection.onconnectionstatechange=()=>{
        if(pc!==connection)return
        if(connection.connectionState==='connected'){
          clearTimeout(timeout);el('calling').textContent='Connected'
        }else if(connection.connectionState==='failed')end(true)
      }
      if(offer)await connection.setRemoteDescription(offer)
      await connection.setLocalDescription()
      if(connection.iceGatheringState!=='complete')await new Promise(resolve=>{
        connection.onicegatheringstatechange=()=>{if(connection.iceGatheringState==='complete')resolve()}
        setTimeout(resolve,5000)
      })
      if(pc===connection)await post('signal',JSON.stringify({id,video,type:connection.localDescription.type,sdp:connection.localDescription.sdp}))
    }catch(e){if(pc===connection)end(true);throw e}
  }
  async function receive(raw){
    const s=JSON.parse(raw)
    if(s.type==='end'&&s.id===callId)end(false)
    else if(s.type==='offer'&&!pc&&!invite&&typeof s.id==='string'){
      invite=s;callId=s.id
      el('calling').textContent=s.video?'Incoming video call':'Incoming audio call'
      el('answer').hidden=el('hang').hidden=false
      timeout=setTimeout(()=>end(false),40000)
    }else if(s.type==='answer'&&pc&&s.id===callId&&pc.signalingState==='have-local-offer'){
      await pc.setRemoteDescription({type:'answer',sdp:s.sdp})
    }
  }
  bind('voiceCall',()=>{if(!invite)return call(false)})
  bind('videoCall',()=>{if(!invite)return call(true)})
  bind('answer',()=>call(!!invite.video,{type:'offer',sdp:invite.sdp}))
  bind('hang',()=>end(true))
  function stop(){
    if(closed)return
    closed=true
    clearTimeout(timer)
    socket?.close()
    end(true)
    if(recording?.state==='recording')recording.stop()
    window.removeEventListener('focus',receipt)
    document.removeEventListener('visibilitychange',receipt)
    key=pending=clip=null
  }
  return {stop,send}
}
window.liveChat={
  stop(){active?.stop();active=null},
  open(...args){active=mount(...args)},
  send(){return active.send()}
}

import {conference} from './conference.js'
import {createStage} from './stage.js'

const $=id=>document.getElementById(id)
const position=n=>'ABCDE'[n%5]+(Math.floor(n/5)+1)
const notice=text=>$('message').textContent=text
let user,cid,data,stage,busy=false,beat=0,polling
let socket,missed=false
let audio
function stopAudio(){
  const current=audio
  current?.leave()
  current?.stop()
  audio=null
}
if(globalThis.twinPreview)$('voiceCall').disabled=true
$('voiceCall').onclick=async()=>{
  if(!data||audio)return
  audio=conference('g.'+cid,call,e=>notice(e.message),stream=>{
    if(!stream)audio=null
    $('muteMic').hidden=!stream
    $('muteMic').textContent='Mute'
    $('muteMic').onclick=()=>{
      const track=stream?.getAudioTracks()[0]
      if(track){track.enabled=!track.enabled;$('muteMic').textContent=track.enabled?'Mute':'Unmute'}
    }
  })
  await audio.join(false)
}
$('hang').onclick=stopAudio
window.addEventListener('pagehide',stopAudio)
function reset(){
  stopAudio()
  const active=socket
  socket=null
  active?.close()
  stage?.stop()
  data=null
  $('room').hidden=true
  $('welcome').hidden=$('join').hidden=$('circle').disabled=false
  $('leave').hidden=true
  $('file').value=$('secret').value=''
  $('keyBox').hidden=true
  for(const id of ['cards','people','links','polls'])$(id).replaceChildren()
  for(const id of ['add','propose'])$(id).reset()
}
async function call(path,body){
  if(globalThis.twinPreview)return twinPreview.request(path,body,body?'POST':'GET')
  const r=await fetch('/api/'+path,{method:body?'POST':'GET',headers:{'X-Twin':'web','Content-Type':'application/json'},body:JSON.stringify(body)})
  if(!r.ok){
    if(r.status===401||(r.status===404&&!body))reset()
    throw Error(({401:'Sign in from Twinstagram first.',403:'Only the creator can do that.',404:'Room or item unavailable.',409:'Check the current room, file status or voting quorum.',422:'Invalid input or signature.',429:'Limit reached. Try again later.'})[r.status]||'Request failed.')
  }
  return r.json()
}
const send=(action,extra={})=>call('orbit/'+cid,{action,...extra})
function run(fn){
  return async event=>{
    event?.preventDefault()
    if(polling)await polling
    if(busy)return
    busy=true
    try{await fn()}catch(e){notice(e.message)}
    finally{busy=false}
  }
}
function node(tag,text){
  const n=document.createElement(tag)
  n.textContent=text
  return n
}
function action(parent,label,handler){
  const b=node('button',label)
  b.onclick=run(handler)
  parent.append(b)
}
function group(parent){
  const controls=node('div','')
  controls.className='row'
  parent.append(controls)
  return controls
}
async function change(action,target,more={}){
  const r=await send(action,{target,...more})
  await refresh()
  notice('Updated.')
  return r
}
function avatar(cell){
  return {cell,color:$('color').value,gesture:$('gesture').value}
}
const me=()=>data.people.find(p=>p.current)
async function move(cell){
  await send('move',avatar(cell))
  await refresh()
}
for(let i=0;i<25;i++)action($('map'),position(i),()=>move(i))
for(const id of ['gesture','color'])$(id).onchange=run(()=>move(me().cell))
function map(){
  const people=data.people
  const own=me()
  for(const tile of $('participants').querySelectorAll('figure')){
    const remote=people.find(p=>p.owner===tile.dataset.owner)
    let label=tile.querySelector('small')
    if(!label){label=node('small','');tile.append(label)}
    label.textContent=remote?'Board position · '+position(remote.cell):'Circle participant outside board'
  }
  $('color').value=own.color
  $('gesture').value=own.gesture
  $('location').textContent=position(own.cell)
  $('people').replaceChildren(...people.map(p=>node('li','@'+p.owner+' · '+position(p.cell)+' · '+p.color+' · '+p.gesture)))
  Array.from($('map').children).forEach((b,i)=>{
    const count=data.cards.filter(c=>!c.archived&&c.cell===i).length
    const here=people.filter(p=>p.cell===i)
    b.textContent=position(i)+(count?' •'+count:'')+(here.length?' ('+here.length+')':'')
    b.setAttribute('aria-pressed',String(i===own.cell))
    b.setAttribute('aria-label','Move to '+position(i)+', '+count+' cards, '+here.length+' people')
  })
  try{stage?.draw(data)}catch{stage?.stop();stage=null;$('scene').hidden=true;notice('Using the 2D board.')}
}
function encode(bytes){
  return btoa(String.fromCharCode(...new Uint8Array(bytes))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'')
}
async function sign(c){
  const alg={name:'ECDSA',namedCurve:'P-256'}
  const pair=await crypto.subtle.generateKey(alg,false,['sign','verify'])
  const {crv,kty,x,y}=await crypto.subtle.exportKey('jwk',pair.publicKey)
  const utf=new TextEncoder()
  const did='did:jwk:'+encode(utf.encode(JSON.stringify({crv,kty,x,y})))
  const {id,circle,owner,cell,body}=c
  const format='twinstagram.card.v1'
  const msg=utf.encode(JSON.stringify([format,id,circle,owner,cell,body,did]))
  const signature=encode(await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},pair.privateKey,msg))
  await change('sign',id,{package:{format,id,circle,owner,cell,body,did,signature}})
  notice('Signed. Export your file before archiving.')
}
function download(c){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(c.proof)],{type:'application/json'}))
  a.download='orbit-'+c.id+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
async function verify(p){
  await send('verify',{target:p.id,package:p})
  notice('Verified signature and current record for @'+p.owner+' · '+position(p.cell))
}
function cards(){
  $('cards').replaceChildren(...data.cards.map(c=>{
    const a=node('article','')
    a.append(node('small',position(c.cell)+' · @'+c.owner),node('p',c.archived?'Archived receipt · '+c.id:c.body))
    const controls=group(a)
    const button=(name,fn)=>action(controls,name,fn)
    if(c.proof)button('Verify signature',()=>verify(c.proof))
    if(c.owner===user){
      if(c.proof){
        button('Export JSON',()=>download(c))
        button('Connect service',async()=>{
          const text=prompt('Service name · allow this service to read the full signed card for one hour?')
          if(!text)return
          const r=await change('connect',c.id,{text})
          $('keyBox').hidden=false
          $('secret').value=r.secret
          $('secret').focus()
          $('secret').select()
        })
        button('Archive',()=>confirm('Saved the JSON file? Only that file can restore the text. All access keys will stop working.')&&change('archive',c.id))
        button('Withdraw proof',()=>confirm('Invalidate this proof and all service keys?')&&change('retract',c.id))
      }else if(!c.archived)button('Sign card',()=>sign(c))
      button('Erase',()=>confirm('Permanently erase this card, receipt and service keys?')&&change('erase',c.id))
    }
    return a
  }))
}
function polls(){
  $('polls').replaceChildren(...data.polls.map(p=>{
    const a=node('section','')
    a.append(node('small','@'+p.owner+' · '+new Date(p.created*1000).toLocaleString()),node('p',p.question))
    if(p.closed){
      const verdict=p.yes_count>p.no_count?'Adopted':'No change'
      a.append(node('strong',verdict+' · '+p.yes_count+' yes / '+p.no_count+' no'),node('p','Closed '+new Date(p.closed*1000).toLocaleString()))
    }else{
      a.append(node('p',p.mine===null?'Open vote':'Your vote · '+(p.mine?'Yes':'No')))
      const buttons=group(a)
      for(const label of ['Yes','No'])action(buttons,label,()=>change(label.toLowerCase(),p.id))
      if(p.owner===user)action(buttons,'Close vote',()=>confirm('Freeze this result?')&&change('close',p.id))
    }
    return a
  }))
}
function hide(){
  $('secret').value=''
  $('keyBox').hidden=true
}
function links(){
  hide()
  $('links').replaceChildren(...data.links.map(l=>{
    const a=node('section',l.label+' · '+l.card+' · expires '+new Date(l.expires*1000).toLocaleTimeString())
    action(group(a),'Revoke '+l.label,()=>change('revoke',l.id))
    return a
  }))
}
async function refresh(){
  applyBoard(await call('orbit/'+cid))
}
function subscribe(){
  if(globalThis.twinPreview||!window.WebSocket||!data)return
  const url=new URL('/api/orbit/'+cid+'/live',location.origin)
  url.protocol=location.protocol==='https:'?'wss:':'ws:'
  url.searchParams.set('account',user)
  const connection=socket=new WebSocket(url)
  connection.onmessage=event=>{
    if(connection!==socket)return
    if(busy){missed=true;return}
    applyBoard(JSON.parse(event.data))
  }
  connection.onclose=event=>{
    if(socket!==connection)return
    socket=null
    if(event.code===4403){reset();notice('Room access ended.')}
  }
}
function applyBoard(next){
  if(!next.joined){reset();notice('Your session ended. Join again to continue.');return}
  const prev=data
  data=next
  if(next.conference)audio?.sync(next.conference)
  $('room').hidden=$('leave').hidden=false
  $('welcome').hidden=$('join').hidden=$('circle').disabled=true
  for(const [key,render] of Object.entries({cards,polls,links})){
    if(JSON.stringify(prev?.[key])!==JSON.stringify(data[key]))render()
  }
  map()
}
$('hide').onclick=hide
$('join').onclick=run(async()=>{
  cid=$('circle').value
  await send('join',avatar(12))
  beat=Date.now()
  await refresh()
  subscribe()
  notice('Joined. Board changes appear automatically.')
})
$('leave').onclick=run(async()=>{
  try{await send('leave');notice('Left room.')}finally{reset()}
})
for(const id of ['add','propose']){
  $(id).onsubmit=run(async()=>{
    const field=$(id).elements[0]
    const text=field.value
    await send(id,{text})
    if(field.value===text)field.value=''
    await refresh()
    notice(id==='add'?'Card pinned.':'Voting opened.')
  })
}
for(const id of ['verifyFile','restore']){
  $(id).onclick=run(async()=>{
    const file=$('file').files[0]
    if(!file||file.size>8192)throw Error('Choose a signed card file up to 8 KiB.')
    const p=JSON.parse(await file.text())
    if(id==='verifyFile')return verify(p)
    await change('restore',p.id,{package:p})
    notice('Card restored.')
  })
}
const update=run(async()=>{
  if(!data||document.hidden&&!audio&&!stage?.immersive())return
  if(Date.now()-beat>=16000){await send('ping').catch(async e=>{await refresh();throw e});beat=Date.now()}
  if(!socket||socket.readyState!==1||missed){
    missed=false
    await refresh()
    if(!socket)subscribe()
  }
})
setInterval(()=>{
  if(busy||polling||!data)return
  polling=update().finally(()=>{polling=null})
},4000)
window.addEventListener('pagehide',hide)
run(async()=>{
  const home=await call('home')
  user=home.name
  for(const c of home.circles)$('circle').add(new Option(c.title,c.id))
  if(!home.circles.length)return notice('Create or join a circle first.')
  $('join').disabled=false
  try{stage=createStage($,notice)}catch{notice('Using the 2D board on this device.')}
})()

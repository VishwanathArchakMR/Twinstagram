const $=id=>document.getElementById(id)
const element=(tag,text='')=>{
  const node=document.createElement(tag)
  node.textContent=text
  return node
}
async function call(path,data,method='GET'){
  if(globalThis.twinPreview)return twinPreview.request(path,data,method)
  const r=await fetch('/api/'+path,{method,headers:{'X-Twin':'web','Content-Type':'application/json'},body:JSON.stringify(data)})
  if(!r.ok)throw Error(({401:'Sign in to use support.',403:'Access denied.',404:'Unavailable. A different moderator must handle your own ticket.',409:'Registration mode or invitation status changed. Refresh to see the latest state.',429:'Limit reached. Try later.'})[r.status]||'Check the fields and try again.')
  return r.json()
}
function showError(e){$('status').textContent=e.message}
function bind(form,submit){
  form.onsubmit=async e=>{
    e.preventDefault()
    const button=form.querySelector('button')
    if(button.disabled)return
    button.disabled=true
    try{
      await submit(Object.fromEntries(new FormData(form)))
      form.reset()
      $('status').textContent='Saved.'
      await load()
    }catch(error){showError(error)}finally{button.disabled=false}
  }
}
function ticket(t,staff=false){
  const item=element(staff?'article':'section')
  item.append(element('small',t.category+' · '+t.state+' · '+new Date(t.created*1000).toLocaleString()),
    element('p','@'+t.owner+' · '+t.body))
  if(t.response)item.append(element('p','Support · '+t.response))
  if(staff){
    const form=element('form')
    const select=element('select')
    select.name='state'
    for(const state of ['Open','Investigating','Resolved'])select.add(new Option(state,state,false,t.state===state))
    const field=element('textarea')
    field.name='response'
    field.maxLength=500
    field.required=true
    field.value=t.response
    const status=element('label','Status'),reply=element('label','Reply visible to this member')
    status.append(select)
    reply.append(field)
    form.append(status,reply,element('button','Update ticket'))
    bind(form,data=>call('support/'+t.id,data,'PUT'))
    item.append(form)
  }
  return item
}
function flag([feature,n]){
  const form=element('form')
  form.className='inline'
  const label=element('label',feature+' (%)')
  const input=element('input')
  Object.assign(input,{type:'number',min:0,max:100,required:true,name:'percent',value:n})
  label.append(input)
  form.append(label,element('button','Update '+feature))
  bind(form,data=>call('rollout',{feature,percent:Number(data.percent)},'PUT'))
  return form
}
function hideCode(){
  $('code').value=''
  $('secret').hidden=true
}
$('clear').onclick=hideCode
window.addEventListener('pagehide',hideCode)
async function invitations(){
  const state=await call('admission')
  $('admission').textContent='Registration · '+state.mode+' · Account limit · '+(state.cap||'Unspecified')
  $('admission').textContent+=' · '+state.accounts+' accounts · '+state.pending+' pending'+(state.frozen?' · Paused by moderator':'')
  $('issue').disabled=state.frozen||state.mode==='open'
  const freeze=$('freeze')
  freeze.textContent=state.frozen?'Clear registration pause':'Pause registration'
  freeze.disabled=state.frozen&&state.mode==='open'
  freeze.onclick=async()=>{
    if(!confirm(state.frozen?'Restore the configured registration policy?':'Pause signups and revoke all unused invitations?'))return
    freeze.disabled=true
    hideCode()
    try{
      await call('admission/freeze',{frozen:!state.frozen,revision:state.revision},'POST')
      await invitations()
      $('status').textContent=state.frozen?'Moderator pause cleared.':'Registration paused. Unused invitations revoked.'
    }catch(e){showError(e);freeze.disabled=false}
  }
  $('invitations').replaceChildren(...state.invites.map(item=>{
    const row=element('p',item.id+' · @'+item.issuer+' · '+item.status+' · '+new Date(item.expires*1000).toLocaleString()+' ')
    if(item.status==='pending'){
      const revoke=element('button','Revoke')
      revoke.onclick=async()=>{
        revoke.disabled=true
        try{
          await call('admission/'+item.id,undefined,'DELETE')
          hideCode()
          await invitations()
        }catch(e){showError(e);revoke.disabled=false}
      }
      row.append(revoke)
    }
    return row
  }))
}
$('issue').onclick=async()=>{
  $('issue').disabled=true
  hideCode()
  try{
    const result=await call('admission',{},'POST')
    $('code').value=result.code
    $('secret').hidden=false
    $('code').select()
    $('status').textContent='Invitation created · '+result.id
    await invitations()
  }catch(e){showError(e);$('issue').disabled=false}
}
async function load(){
  $('admin').hidden=true
  const d=await call('operations')
  $('mine').replaceChildren(...d.mine.map(t=>ticket(t)))
  if(!d.mine.length)$('mine').textContent='Your updates will appear here.'
  if(!d.admin)return
  await invitations()
  $('metrics').replaceChildren(...Object.entries(d.metrics).map(([k,v])=>{
    const panel=element('div')
    panel.append(element('strong',String(v)),element('p',k))
    return panel
  }))
  $('queue').replaceChildren(...d.queue.map(t=>ticket(t,true)))
  $('switches').replaceChildren(...Object.entries(d.switches).map(flag))
  $('admin').hidden=false
}
bind($('ticket'),data=>call('support',data,'POST'))
window.addEventListener('pageshow',()=>load().catch(showError))
bind($('visibility'),data=>call('directory/'+data.handle+'/'+data.action,{},'PUT'))

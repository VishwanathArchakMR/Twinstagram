const $=id=>document.getElementById(id)
const element=(tag,text='')=>{
  const node=document.createElement(tag)
  node.textContent=text
  return node
}
async function call(path,data,method='GET'){
  const r=await fetch('/api/'+path,{method,headers:{'X-Twin':'web','Content-Type':'application/json'},body:JSON.stringify(data)})
  if(!r.ok)throw Error(({401:'Sign in to use support.',403:'Access denied.',404:'Unavailable. A different moderator must handle your own ticket.',429:'Hourly ticket limit reached.'})[r.status]||'Check the fields and try again.')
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
async function load(){
  $('admin').hidden=true
  const d=await call('operations')
  $('mine').replaceChildren(...d.mine.map(t=>ticket(t)))
  if(!d.mine.length)$('mine').textContent='Your updates will appear here.'
  if(!d.admin)return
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

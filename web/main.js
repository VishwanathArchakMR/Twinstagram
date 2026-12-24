const $ = id => document.getElementById(id)
const app = $('app'), dialog = $('review')
let providers=[], safety, journal, editing, twin, home, circle, posts = [], tab = 'Canvas', thread, messages, busy = false
const invite = new URLSearchParams(location.hash.slice(1)).get('invite')
let code = invite || ''
if (invite) history.replaceState(null,'',location.pathname)

function esc(value) {
  return String(value).replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  })[c])
}
async function api(path, data, method = data ? 'POST' : 'GET') {
  const response = await fetch('/api/' + path, {
    method, headers:{'Content-Type':'application/json','X-Twin':'web'},
    body:data ? JSON.stringify(data) : undefined
  })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) {
    if (response.status === 401) login()
    throw Error(typeof result.detail === 'string' ? result.detail : 'Check the fields and try again.')
  }
  return result
}
function button(action,title,id='',style='') {
  return `<button type="button" data-action="${action}" data-id="${esc(id)}" class="${style}">${esc(title)}</button>`
}
function login(register=false) {
  safety = journal = editing = twin = home = circle = thread = null
  posts = messages = []
  dialog.close()
  dialog.innerHTML=''
  $('user').replaceChildren()
  app.innerHTML = `<div class="grid">
    <div class="hero"><small>Twinstagram · Early access</small>
      <h1>Find your people.</h1>
      <p>Ask for a hand, share a skill, or start a project with someone in your circle.</p>
    </div>
    <article><h2>${register?'Create your account':'Welcome back'}</h2>
    ${code?'<p>A circle invitation is waiting.</p>':''}
    <form id="${register?'register':'login'}">
    <label>Handle<input name="name" required pattern="[a-z0-9_]{3,24}" autocomplete="username" placeholder="3–24 lowercase letters, digits or _"></label>
    <label>Password<input name="password" type="password" required minlength="12" maxlength="128" autocomplete="${register?'new':'current'}-password" placeholder="At least 12 characters"></label>
    ${register?'':'<label>Authenticator code if enabled<input name="code" autocomplete="one-time-code" inputmode="numeric"></label>'+providerButtons('login')+button('keyLogin','Use passkey')+button('recover','Account recovery')}
    <div class="row"><button class="primary">${register?'Create account':'Sign in'}</button>
    ${register?button('signin','Sign in instead'):button('signup','Create account')}</div></form></article></div>`
}
async function refresh() {
  home = await api('home')
  circle = home.circles.find(c => c.id === circle?.id) || home.circles[0]
  if ((code || !circle) && !['Memory','Safety'].includes(tab)) tab = 'Circles'
  if (tab==='Memory' || tab==='Canvas') journal = await api('memory')
  if(tab==='Memory' && editing && !journal.cards.some(c=>c.id===editing)) editing=null
  if(tab==='Safety') safety=await api('security')
  if (tab === 'Twin') twin = await api('twin')
  if (tab === 'Canvas') posts = await api('circles/'+circle.id)
  if (tab === 'Inbox' && thread) {
    if (home.intros.some(i => i.id===thread)) messages = await api('chat/'+thread)
    else thread = null
  }
  render()
}
function render() {
  $('user').innerHTML = '@'+esc(home.name)+button('logout','Sign out')
  const count = home.intros.filter(i=>i.author===home.name && i.state==='pending').length
  const options = home.circles.map(c=>`<option value="${c.id}" ${c.id===circle.id?'selected':''}>${esc(c.title)}</option>`).join('')
  const badges = {Inbox:count, Twin:home.unread}
  app.innerHTML = `<nav>${['Canvas','Twin','Memory','Circles','Inbox','Safety'].map(t=>button('tab',t+(badges[t]?' · '+badges[t]:''),t,t===tab?'active':'')).join('')}
    ${button('refresh','Refresh')}
    ${tab==='Canvas' && circle?`<select aria-label="Current circle" id="select">${options}</select>`:''}</nav>
    ${tab==='Canvas'?canvas():tab==='Circles'?circles():tab==='Twin'?twinView():tab==='Memory'?memoryView():tab==='Safety'?safetyView():inbox()}`
  if ($('thread')) $('thread').scrollTop = $('thread').scrollHeight
}
function safetyView(){
  const s=safety
  return `<div class="hero"><small>Account · @${esc(home.name)}</small><h1>Safety & privacy</h1>
    <p>Review access, manage blocks and control your data.</p></div>
    <div class="grid"><div><article><h2>Sign-in protection</h2>
    <p>Authenticator ${s.factors[0]?.active?'enabled':'off'}</p>
    <div class="row">${s.factors[0]?.active?button('remove-factor','Disable authenticator'):
    button('setup','Set up authenticator')+button('activate','Confirm code')}
    ${button('passkey','Add passkey')+providerButtons('link')}</div>
    ${s.logins.map(l=>button('unlink','Remove '+l.provider,l.id)).join('')}</article>
    <article><h2>Devices</h2>${s.devices.map(d=>`<p>${esc(d.label)}</p>${d.current?'Current session':button('revoke','Sign out device',d.id)}`).join('')}</article>
    <article><h2>Your data</h2><p>Export a JSON copy or permanently delete your account. Deletion removes posts and their chats. Shared circles transfer to the next member by handle.</p>
    ${button('export','Download data')}${button('deleteAccount','Delete account')}</article></div>
    <div><article><h2>Blocked accounts</h2>
    ${s.blocks.map(b=>button('unblock','Unblock @'+b.target,b.target)).join('')||'No blocked accounts'}</article>
    <article><h2>Moderation decisions</h2>
    ${s.decisions.map(d=>`<p>${esc(d.topic)} · ${esc(d.state)}</p>${d.state==='hidden'?button('appeal','Appeal',d.id):''}`).join('')||'No decisions'}</article>
    ${s.queue.map(r=>`<article><h2>Review · @${esc(r.author)}</h2><p>${esc(r.body)}</p><p>Report · ${esc(r.reason)}</p>
    ${r.state==='open'?button('hideReport','Hide post',r.id)+button('dismiss','Dismiss report',r.id):
    `<p>Appeal · ${esc(r.appeal)}</p>`+button('restoreReport','Restore post',r.id)+button('uphold','Uphold decision',r.id)}</article>`).join('')}
    <article><h2>Activity</h2>${s.events.map(e=>`<p>${esc(e.action)} · ${new Date(e.created*1000).toLocaleString()}</p>`).join('')}</article></div></div>`
}

function askSecret(label,autocomplete='current-password'){
  return new Promise(resolve=>{
    const modal=document.createElement('dialog')
    modal.innerHTML=`<form method="dialog"><label>${esc(label)}<input type="password" autocomplete="${autocomplete}" required></label><button>Continue</button></form>`
    modal.addEventListener('submit',e=>{
      e.preventDefault()
      e.stopPropagation()
      modal.close('ok')
    })
    modal.addEventListener('close',()=>{
      const value=modal.returnValue==='ok'?modal.querySelector('input').value:null
      modal.remove()
      resolve(value)
    })
    document.body.append(modal)
    modal.showModal()
  })
}
async function proof(){
  const password=await askSecret('Confirm your account password')
  if(!password)throw Error('Cancelled')
  return {password,code:prompt('Authenticator code if enabled, otherwise leave blank')||''}
}
async function passkey(link){
  if(!window.PublicKeyCredential || !PublicKeyCredential.parseRequestOptionsFromJSON)
    throw Error('This browser does not support passkey JSON options.')
  const base=link?'link/passkey/':'login/passkey/'
  const options=await api(base+'begin',link?await proof():{})
  const credential=link?
    await navigator.credentials.create({publicKey:PublicKeyCredential.parseCreationOptionsFromJSON(options)}):
    await navigator.credentials.get({publicKey:PublicKeyCredential.parseRequestOptionsFromJSON(options)})
  const result=credential.toJSON()
  if(!link)result.code=$('login').elements.code.value
  await api(base+'finish',result)
}

function circles() {
  return `<div class="grid"><div><div class="hero"><small>Invite only</small><h1>Your circles</h1>
    <p>Everyone who joins can read the circle’s existing posts.</p></div>
    ${home.circles.map(c=>`<article><h2>${esc(c.title)}</h2><p>${c.size} members · @${esc(c.owner)}</p>
      <div class="row">${button('open','View canvas',c.id,'primary')}
      ${c.invite?button('rotate','Replace link',c.id)+button('evict','Remove member',c.id):''}</div>
      ${c.invite?`<label>Invite link · Share privately<input readonly value="${esc(location.origin)}/#invite=${c.invite}"></label><small>On a local server this link works only on the same computer.</small>`:''}
      </article>`).join('')}</div><div>
    <article><h2>Join a circle</h2><form id="join"><label>Invite link or code<input name="code" required value="${esc(code)}"></label><button class="primary">Join circle</button></form></article>
    <article><h2>Start a circle</h2><form id="create"><label>Circle name<input name="title" required maxlength="42" placeholder="Weekend builders"></label><button class="primary">Create circle</button></form></article>
    </div></div>`
}
function memoryView() {
  const selected = journal.cards.find(c=>c.id===editing)
  const options = (values,active) => values.map(v=>
    `<option ${v===active?'selected':''}>${esc(v)}</option>`).join('')
  const circleName = id => home.circles.find(c=>c.id===id)?.title || 'All circles'
  return `<div class="hero"><small>Private memory · ${journal.paused?'Paused':'Available'} · ${journal.cards.length}/24</small>
    <h1>What should Twin remember?</h1>
    <p>Save what matters. Choose exactly which details to share in each post.</p></div>
    <div class="grid"><div>
    <article><h2>${selected?'Edit memory':'New memory'}</h2>
      <form id="card">
      <label>Category <select name="kind">${options(['Goal','Skill','Project'],selected?.kind)}</select></label>
      <label>Detail<textarea required name="detail" maxlength="180" rows="2" placeholder="Review Kannada captions for my prototype">${esc(selected?.detail || '')}</textarea></label>
      <label>Available for drafts in <select name="scope"><option value="">All circles</option>
      ${home.circles.map(c=>`<option value="${c.id}" ${selected?.scope===c.id?'selected':''}>${esc(c.title)}</option>`).join('')}</select></label>
      <label>Keep from today <select name="days">${[7,30,90].map(n=>`<option value="${n}" ${n===30?'selected':''}>${n} days</option>`).join('')}</select></label>
      <div class="row"><button class="primary">${selected?'Save changes':'Remember this'}</button>
      ${selected?button('cancelEdit','Cancel'):''}</div></form>
      <p class="body"><small>Editing or forgetting removes pending drafts using this memory. Published posts remain visible. Use sample data on this local server.</small></p>
    </article>
    <article><h2>Writing preferences</h2><form id="tone">
      <label>Assisted drafts <select name="tone">${options(['Neutral','Warm','Direct','Professional'],journal.tone)}</select></label>
      <label><input type="checkbox" name="paused" ${journal.paused?'checked':''}> Pause memory and tone</label>
      <p><small>Pausing removes pending drafts that include memory details. Discovery has its own controls.</small></p>
      <button>Save preferences</button></form></article>
    </div><div>
      <h2>Saved details</h2>
      ${journal.cards.map(c=>`<article><span class="tag">${esc(c.kind)} · ${esc(circleName(c.scope))}</span>
        <p class="body">${esc(c.detail)}</p>
        <p><small>Added by you · Expires ${new Date(c.expires*1000).toLocaleDateString()}</small></p>
        <div class="row">${button('editCard','Edit',c.id)}${button('forgetCard','Forget',c.id)}</div></article>`).join('') ||
        '<article>Start with one goal or skill. Twin only remembers what you save here.</article>'}
      <article><details><summary>Recent memory activity</summary>
        ${journal.events.map(e=>`<p>${esc(e.action)}<br><small>${new Date(e.created*1000).toLocaleString()}</small></p>`).join('') || 'No activity yet.'}
        </details><div class="row"><a href="/api/memory" download="twinstagram-memory.json">Export memory</a>
        ${button('clearCards','Clear memory')}</div></article>
    </div></div>`
}

function memoryOptions() {
  if(journal.paused) return '<small>Memory is paused.</small>'
  const cards=journal.cards.filter(c=>!c.scope || c.scope===circle.id)
  return `<details><summary>Include saved details · ${esc(journal.tone)} tone</summary>
    <small>Check Twin assistance above. Selected details appear word for word in the post. Choose up to three.</small>
    ${cards.map(c=>`<label><input type="checkbox" name="memory" value="${c.id}"> ${esc(c.kind)} · ${esc(c.detail)}</label>`).join('') ||
      '<p>Save a detail in Memory to use it here.</p>'}</details>`
}

function canvas() {
  return `<div class="hero"><small>Connection canvas · ${circle.size} members</small>
    <h1>${esc(circle.title)}</h1><p>What could you help someone with today?</p></div>
    <div class="grid"><div><article><h2>Twin studio</h2>
    <form id="compose"><label>Intent <select name="kind"><option>Request</option><option>Offer</option><option>Update</option></select></label>
    <label>Topic<input name="topic" required maxlength="42" placeholder="Kannada"></label>
    <label>Message<textarea required name="body" maxlength="1200" placeholder="I need someone to review captions for my prototype."></textarea></label>
    <label><input name="assist" type="checkbox"> Help me phrase it with Twin</label>
    ${memoryOptions()}
    <button class="primary">Preview for ${esc(circle.title)}</button></form></article>
    <small>Suggestions pair requests and offers with the same topic. Your posts stay in this circle.</small></div>
    <div>${posts.map(p=>`<article><div class="row"><span class="tag">${p.kind}</span>
      <strong>${esc(p.topic)}</strong></div>
      <p class="body">${esc(p.body)}</p><p><small>@${esc(p.author)} · ${p.engine}</small></p>
      ${p.matched?'<p class="tag match">Matches your topic and opposite intent</p>':''}
      <div class="row">${p.author===home.name?button('delete','Remove',p.id):
        p.state?'<small>Introduction '+p.state+'</small>':button('connect','Request introduction',p.id,'primary')}${p.author===home.name?'':button('block','Block',p.author)+button('report','Report',p.id)}</div></article>`).join('') ||
      '<article><h2>Start the conversation</h2>Post a request or an offer, then invite someone from Circles.</article>'}
      <small>Up to 20 recent posts · You’re caught up.</small></div></div>`
}
function twinView() {
  const {profile:p, matches, hidden, alerts=[]} = twin
  const recent = new Set(alerts.map(m=>m.id))
  const suggestions = matches.filter(m=>!recent.has(m.id))
  const status = !p ? 'Set up discovery' : p.expired ? 'Expired' : p.paused ? 'Paused' : 'Active'
  const options = home.circles.map(c =>
    `<option value="${c.id}" ${p?.scope===c.id?'selected':''}>${esc(c.title)}</option>`).join('')
  const empty = !p ? 'Add a topic to find a collaborator.' :
    p.expired ? 'Save your topics again to renew discovery.' :
    p.paused ? 'Resume when you want to see suggestions again.' :
    'No matching posts yet. Try a shorter topic or check back after someone posts.'
  return `<div class="hero"><small>Your Twin · ${status}</small>
    <h1>Find a collaborator</h1><p>See who can help and who could use your skills.</p></div>
    <div class="grid"><article><h2>Private topics</h2>
    <small>Only you see these settings. Enter up to eight topics per field, separated by commas.</small>
    <form id="preferences">
      <label>I’m looking for<input name="seeking" maxlength="350" value="${esc(p?.seeking.join(', ') || '')}" placeholder="Kannada, caption review"></label>
      <label>I can offer<input name="offering" maxlength="350" value="${esc(p?.offering.join(', ') || '')}" placeholder="Python, design"></label>
      <label>Look in <select name="scope"><option value="">All my circles, including future ones</option>${options}</select></label>
      <div class="row"><button class="primary">Save for 30 days</button>
        ${p && !p.expired?button(p.paused?'resume':'pause',p.paused?'Resume':'Pause'):''}</div>
    </form>
    <p class="body"><small>Saving renews discovery for 30 days and clears unread alerts. Paused settings stay paused. Topics remain saved after expiry until you forget them.</small></p>
    ${p?`<div class="row">${button('forget','Forget topics')}${hidden?button('restore','Restore hidden ('+hidden+')'):''}</div>`:''}
    ${p?`<hr><h2>Match alerts</h2>
      <p><small>Get a private badge for new matching posts while you’re away. Pausing stops new alerts. Turning alerts off clears the badge and unread list.</small></p>
      ${p.watching?button('stop','Turn off alerts'):p.expired?'Renew topics to enable alerts.':button('watch','Enable alerts','','primary')}`:''}
    </article><div>
    ${alerts.length?`<h2>New matches · ${home.unread}</h2>${alerts.map(matchCard).join('')}
    ${home.unread>5?'<p>Mark posts seen to reveal earlier alerts.</p>':''}`:''}
    ${twin.model_available?`<article><h2>Explore related topics</h2>
      <p><small>Compare saved topics with up to 64 recent post titles using the server’s Ollama model. Suggestions may be imperfect.</small></p>
      ${button('related','Find related topics','','primary')}
      <p role="status" id="searchStatus">${twin.model_error?'Model unavailable. Regular matches are still available.':
        twin.related?.length===0?'No additional suggestions found.':''}</p></article>
      ${(twin.related || []).map(matchCard).join('')}`:''}
    <h2>People to meet</h2>
      ${suggestions.map(matchCard).join('') || `<article>${alerts.length?'No additional suggestions.':empty}</article>`}
      <small>Up to five people from recent posts. Matches include keywords and common alternative names. Only a request you send will appear in someone else’s inbox.</small>
    </div></div>`
}

function matchCard(m) {
  return `<article>
        <span class="tag">${esc(m.kind)} · ${esc(m.title)}</span>
        <p class="body"><strong>@${esc(m.author)} · ${esc(m.topic)}</strong></p>
        <p class="body">${esc(m.body)}</p>
        ${m.semantic?'<p class="tag">Possible match · Model suggestion</p>':''}
        <p><small>${m.kind==='Offer'?'Matches what you need':'Matches what you offer'} · ${esc(m.reasons.join(', '))}</small></p>
        ${(m.aliases || []).map(a=>`<p><small>“${esc(a.found)}” is another name for “${esc(a.term)}”</small></p>`).join('')}
        <div class="row">${button('introduce','Request introduction',m.id,'primary')}${m.unread?button('seen','Mark seen',m.id):''}${button('hide','Hide post',m.id)}</div>
      </article>`
}

function inbox() {
  const partner = i=>esc(i.author===home.name?i.guest:i.author)
  const current = home.intros.find(i=>i.id===thread)
  return `<div class="grid"><div><h2>Introductions</h2>
    ${home.intros.map(i=>`<article><strong>@${partner(i)} · ${esc(i.topic)}</strong>
      <p><small>${esc(home.circles.find(c=>c.id===i.circle)?.title)}</small></p>
      <div class="row">${i.state==='accepted'?button('chat','Open chat',i.id,'primary'):
        i.author===home.name?button('accept','Accept',i.id,'primary')+button('decline','Decline',i.id):'Waiting for approval'}</div></article>`).join('') || '<p>No introductions yet. Request one from a circle post.</p>'}</div>
    ${current?`<article><h2>@${partner(current)}</h2><small>Stored on this server. Deleting the original post removes this chat.</small>
    <div id="thread">${messages.map(m=>`<p class="${m.author===home.name?'mine':''}"><b>@${esc(m.author)}</b> ${esc(m.body)}</p>`).join('')}</div>
    <form id="message"><label>Message<textarea name="body" required maxlength="1200"></textarea></label><button class="primary">Send</button></form>
    <small>Refresh for new replies · Last 100 messages</small></article>`:''}</div>`
}
async function submit(form) {
  const entries = [...new FormData(form)]
  const data = Object.fromEntries(entries)
  switch(form.id){
    case 'register': case 'login':
      await api('auth/'+form.id,data)
      tab='Canvas'
      break
    case 'join':
      data.code=data.code.trim().split('#invite=').pop()
      circle=await api('join',data)
      code=''; tab='Canvas'
      break
    case 'create':
      circle=await api('circles',data)
      code=''; tab='Canvas'
      break
    case 'preferences': {
      const split = raw => raw.split(',').map(x=>x.trim()).filter(Boolean)
      const seeking = split(data.seeking), offering = split(data.offering)
      if (!seeking.length && !offering.length) throw Error('Enter at least one topic.')
      if ([seeking, offering].some(xs=>xs.length>8 || xs.some(x=>x.length>42)))
        throw Error('Use up to eight topics per field, each up to 42 characters.')
      await api('twin',{seeking,offering,scope:data.scope || null},'PUT')
      break
    }
    case 'card':
      data.scope=data.scope || null
      data.days=Number(data.days)
      if(editing) await api('memory/'+editing,data,'PUT')
      else await api('memory',data)
      editing=null
      break
    case 'tone':
      await api('memory/settings',{tone:data.tone,paused:!!data.paused},'PUT')
      break
    case 'compose': {
      data.memory_ids=entries.filter(([k])=>k==='memory').map(([,v])=>v)
      delete data.memory
      if(data.memory_ids.length>3) throw Error('Choose up to three memories.')
      if(data.memory_ids.length && !data.assist) throw Error('Check Twin assistance to include selected memories.')
      const d=await api('circles/'+circle.id+'/drafts',{...data,assist:!!data.assist})
      dialog.innerHTML=`<h2 id="title">Review for ${esc(circle.title)}</h2>
        <small>${d.engine} · ${esc(data.topic)} · ${data.kind}</small>
        ${data.assist?`<p><small>Tone · ${esc(d.tone)}</small></p>`:''}
        ${d.sources.length?`<p class="alert">This post shares saved details · ${esc(d.sources.join(', '))}</p>`:''}
        <p class="body">${esc(d.body)}</p><p>Visible to current and future circle members after approval.</p>
        <div class="row">${button('approve','Approve & publish',d.id,'primary')}${button('discard','Discard & revise',d.id)}</div>
        <p id="dialogError" role="alert"></p>`
      dialog.showModal()
      return
    }
    case 'message': await api('chat/'+thread,data); form.reset(); break
  }
  await refresh()
}
async function act(action,id) {
  switch(action){
    case 'loginProvider':case 'linkProvider':
      return startProvider(action==='loginProvider'?'login':'link',id)
    case 'keyLogin':await passkey(false);tab='Canvas';break
    case 'passkey':await passkey(true);break
    case 'recover': {
      const name=prompt('Handle')
      const recovery=await askSecret('Single-use recovery code','off')
      const password=await askSecret('New password, at least 12 characters','new-password')
      if(!name||!recovery||!password)return
      await api('recover',{name,recovery,password})
      alert('Password reset. Sign in again and re-enroll your sign-in methods.')
      return login()
    }
    case 'revoke':await api('devices/'+id,undefined,'DELETE');break
    case 'unlink':await api('credentials/'+encodeURIComponent(id),undefined,'DELETE');break
    case 'evict': {
      const name=prompt('Handle to remove. Their posts and associated chats in this circle will be deleted.')
      if(!name||!confirm('Remove @'+name+' and rotate the invite?'))return
      await api('circles/'+id+'/members/'+encodeURIComponent(name),undefined,'DELETE')
      break
    }
    case 'block':case 'unblock':case 'report':case 'appeal':case 'hideReport':case 'restoreReport':case 'dismiss':case 'uphold':{
      if(action==='block'&&!confirm('Block @'+id+' and close all mutual chats?'))return
      const detail=['report','appeal'].includes(action)?prompt('Reason for review by a moderator'):''
      if(detail===null)return
      await api('safety/'+action.replace('Report','')+'/'+id,detail,'POST')
      if(action==='report')alert('Report submitted.')
      break
    }
    case 'setup':case 'activate':case 'export':case 'deleteAccount':case 'remove-factor':{
      if(action==='deleteAccount'&&prompt('Type your handle to permanently delete your account')!==home.name)return
      const data=await api('security/'+(action==='deleteAccount'?'delete':action),await proof())
      if(action==='deleteAccount')return login()
      if(data.secret)alert('Add this key to your authenticator, then choose Confirm code. '+data.secret)
      if(data.recovery)alert('Save this single-use recovery code offline. '+data.recovery)
      if(action==='export'){
        const link=document.createElement('a')
        link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
        link.download='twinstagram-account.json'
        link.click()
        setTimeout(()=>URL.revokeObjectURL(link.href),1000)
      }
      break
    }
    case 'signup':return login(true)
    case 'signin':return login()
    case 'logout':await api('logout',{}); code=''; return login()
    case 'open':circle={id};tab='Canvas';break
    case 'tab':tab=id;thread=null;editing=null;break
    case 'editCard':editing=id;render();$('card').scrollIntoView({block:'nearest'});return
    case 'cancelEdit':editing=null;render();return
    case 'forgetCard':
      if(!confirm('Forget this memory and remove pending drafts using it?')) return
      await api('memory/'+id,undefined,'DELETE');break
    case 'clearCards':
      if(!confirm('Clear all memories, tone, activity and linked pending drafts? Published posts will stay.'))return
      await api('memory',undefined,'DELETE');editing=null;break
    case 'chat':thread=id;break
    case 'rotate':
      if (!confirm('Invalidate the old invitation for this circle?')) return
      await api('circles/'+id+'/rotate',{});break
    case 'related': {
      const form = $('preferences')
      if (Array.from(form.elements).some(el=>el.tagName==='INPUT' && el.value!==el.defaultValue)
          || form.elements.scope.value!==(twin.profile.scope || '')) {
        throw Error('Save your edited topics before searching.')
      }
      $('searchStatus').textContent='Comparing topics…'
      try {
        twin=await api('twin/related/search',{})
        render()
      } finally {
        if ($('searchStatus')?.textContent==='Comparing topics…') $('searchStatus').textContent=''
      }
      return
    }
    case 'seen':await api('twin/seen/'+id,{});break
    case 'watch':case 'stop':
    case 'pause':case 'resume':case 'restore':await api('twin/'+action,{});break
    case 'forget':
      if(!confirm('Remove your private topics and hidden suggestions? Posts and introductions stay unchanged.'))return
      await api('twin',undefined,'DELETE');break
    case 'hide':await api('twin/hide/'+id,{});break
    case 'introduce':await api('posts/'+id+'/connect',{});thread=null;tab='Inbox';break
    case 'connect':await api('posts/'+id+'/connect',{});break
    case 'accept':case 'decline':await api('intros/'+id+'/'+action,{});break
    case 'approve':await api('posts/'+id+'/approve',{});dialog.close();break
    case 'discard':
      try {await api('posts/'+id,undefined,'DELETE')}
      finally {dialog.close();dialog.innerHTML=''}
      return
    case 'delete':
      if (!confirm('Delete the post and all conversations tied to it?')) return
      await api('posts/'+id,undefined,'DELETE');break
  }
  await refresh()
}
async function run(fn){
  if(busy)return
  busy=true
  $('error').textContent=''
  const buttons=document.querySelectorAll('button,#select')
  buttons.forEach(b=>b.disabled=true)
  try{await fn()}catch(e){
    const target=dialog.open?$('dialogError'):$('error')
    target.textContent=e.message
    target.scrollIntoView({block:'nearest'})
  }finally{busy=false;buttons.forEach(b=>b.disabled=false)}
}
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-action]')
  if(b)run(()=>act(b.dataset.action,b.dataset.id))
})
document.addEventListener('submit',e=>{e.preventDefault();run(()=>submit(e.target))})
document.addEventListener('change',e=>{if(e.target.id==='select')run(()=>act('open',e.target.value))})
dialog.addEventListener('cancel',e=>{e.preventDefault();dialog.querySelector('[data-action="discard"]').click()})
function providerButtons(mode){
  return providers.map(p=>button(mode+'Provider',(mode==='login'?'Sign in with ':'Link ')+(p==='google'?'Google':'Apple'),p)).join('')
}
async function startProvider(mode,provider){
  const base=mode+'/'+provider+'/'
  const {client,nonce}=await api(base+'begin',mode==='link'?await proof():{})
  const state=crypto.randomUUID()
  const verifier=crypto.randomUUID()+crypto.randomUUID()
  sessionStorage.setItem('oauth',JSON.stringify({state,verifier,mode,provider}))
  const params=new URLSearchParams({state,nonce,redirect_uri:location.origin+'/',response_type:'code',client_id:client})
  const google=provider==='google'
  if(google){
    const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier))
    params.set('code_challenge',btoa(String.fromCharCode(...new Uint8Array(hash))).replaceAll('+','-').replaceAll('/','_').replaceAll('=',''))
    params.set('code_challenge_method','S256')
    params.set('scope','openid')
  }
  const url=google?'https://accounts.google.com/o/oauth2/v2/auth':'https://appleid.apple.com/auth/authorize'
  location.assign(url+'?'+params)
}
run(async()=>{
  providers=await api('providers')
  const query=new URLSearchParams(location.search)
  if(query.has('state')){
    history.replaceState(null,'',location.pathname)
    const saved=JSON.parse(sessionStorage.getItem('oauth')||'null')
    sessionStorage.removeItem('oauth')
    login()
    if(!saved||saved.state!==query.get('state')||!query.get('code'))throw Error('Sign-in cancelled or expired.')
    const code=saved.mode==='login'?prompt('Authenticator code if enabled, otherwise leave blank')||'':''
    await api(saved.mode+'/'+saved.provider+'/finish',{authorization:query.get('code'),verifier:saved.verifier,code})
    tab=saved.mode==='link'?'Safety':'Canvas'
  }
  try{await refresh()}catch(e){if(e.message!=='Please sign in')throw e}
})

// Career and wellbeing have separate response shapes. No wellness fields enter career views.
globalThis.createGrowth=function growth({api,button,esc,when}){
  let career,well,account,section='Profile',resume=[],started=0,elapsed=0
  const $=id=>document.getElementById(id)
  const split=s=>s.split(',').map(v=>v.trim()).filter(Boolean)
  const tags=list=>list.map(x=>`<span class="tag">${esc(x)}</span>`).join(' ')
  const link=(url,label)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`
  const options=(values,current)=>values.map(v=>`<option ${v===current?'selected':''}>${esc(v)}</option>`).join('')
  const circleOptions=list=>list.map(c=>`<option value="${esc(c.id)}">${esc(c.title)}</option>`).join('')
  const btn=(label,id,style='')=>button('growth',label,id,style)
  const wrap=(title,body)=>`<article><h2>${title}</h2>${body}</article>`
  const sources=(list,edit=false)=>list.map(w=>`<section class="entry"><b>${esc(w.title)}</b><p>${esc(w.claim)}</p>
    <div class="row">${link(w.link,'Source') }${edit?btn('Remove','remove:work:'+w.id):''}</div></section>`).join('')
  function profile(){
    const p=career.profile
    return `<div class="grid"><article><h2>Professional profile</h2>
      <form data-growth="profile">
      <label>Headline<input required name="headline" maxlength="100" placeholder="Backend engineer and AI builder" value="${esc(p.headline)}"></label>
      <label>Skills you offer<input name="skills" placeholder="Python, FastAPI, SQL" value="${esc(p.skills.join(', '))}"></label>
      <label>Skills you need<input name="seeking" placeholder="Design, TypeScript" value="${esc(p.seeking.join(', '))}"></label>
      <label>Looking for<select name="goal">${options(['Team','Co-founder','Networking'],p.goal)}</select></label>
      <label><input type="checkbox" name="visible" ${p.visible?'checked':''}> Show my profile, interests and portfolio to members of all shared circles.</label>
      <small>Going private cancels pending project invitations. Accepted workspaces stay available.</small>
      <p><button class="primary">Save profile</button></p></form>
      </article><div>${wrap('Portfolio',p.headline?`${sources(career.portfolio,true)}
      <details><summary>Look up a public GitHub project</summary>
      <form data-growth="github"><label>Repository<input required name="repo" placeholder="owner/repository" maxlength="140"></label>
      <label><input name="consent" type="checkbox" required> Ask GitHub for this public repository. Fill the project and link fields for my review.</label>
      <button>Check repository</button></form><small>Describe your contribution yourself. A public link does not establish authorship.</small></details>
      <form data-growth="work"><label>Project name<input name="title" required maxlength="80"></label>
      <label>What you contributed<textarea name="claim" rows="2" required maxlength="300" placeholder="One specific, verifiable contribution"></textarea></label>
      <label>Evidence link<input type="url" name="link" required placeholder="https://…" maxlength="500"></label>
      <button>Add evidence</button></form>`:'Save a profile to attach your first project.')}
      ${p.headline?wrap('Resume draft',`<p>Built from your own profile, linked work and confirmed outcomes. Review every claim before sharing.</p>
        ${btn('Build resume','resume','primary')}`):''}</div></div>
      ${resume.length?`<article id="resumeView" tabindex="-1"><h2>Resume · @${esc(account.name)}</h2>
      ${resume.map((r,i)=>`<div class="entry"><p>${esc(r.text)}</p><small>[${i+1}] ${r.source.startsWith('https://')?link(r.source,r.source):esc(r.source)}</small></div>`).join('')}
      ${btn('Download with sources','download')+btn('Print or save PDF','print')}</article>`:''}`
  }
  function network(){
    return `<label>Filter by skill or collaboration goal<input id="skillFilter" type="search" placeholder="Co-founder, Python…"></label>
      <div class="directory">${career.people.map(p=>`<article data-search="${esc([p.owner,p.goal,...p.skills,...p.seeking].join(' ').toLowerCase())}">
      <small>@${esc(p.owner)} · ${esc(p.goal)}</small><h2>${esc(p.headline)}</h2><p>${tags(p.skills)}</p>
      ${p.offers.length?`<p>Offers what you need · ${esc(p.offers.join(', '))}</p>`:''}
      ${p.needs.length?`<p>Needs your skills · ${esc(p.needs.join(', '))}</p>`:''}
      ${p.common.length?`<p>Shared skills · ${esc(p.common.join(', '))}</p>`:''}
      ${p.work.length?`<details><summary>Portfolio</summary>${sources(p.work)}</details>`:''}
      ${career.profile.visible?`<details><summary>Invite to a project</summary>
        <form data-growth="invite"><input type="hidden" name="peer" value="${esc(p.owner)}">
        <label>Shared circle<select name="circle">${circleOptions(p.circles)}</select></label>
        <label>Project name<input name="title" required maxlength="80"></label>
        <label>Goal<textarea name="goal" required maxlength="300"></textarea></label>
        <button>Send project invite</button></form></details>`:'<small>Share your professional profile to invite a partner.</small>'}</article>`).join('')||
      '<article>No shared profiles yet. Members can opt in from Profile.</article>'}</div>`
  }
  function tracker(id){
    const item=career.applications.find(a=>a.role===id)
    return `<details><summary>${item?'Application · '+esc(item.status):'Track application'}</summary>
      <form data-growth="track" data-key="${id}">
      <label>Stage<select name="status">${options(['Interested','Applied','Interview','Offer','Closed','Remove'],item?.status)}</select></label>
      <label>Private notes<textarea maxlength="500" name="notes">${esc(item?.notes||'')}</textarea></label>
      <small>Visible only to you. Tracking does not send an application. Closing or removing the listing may delete these notes.</small>
      <button>Update tracker</button></form></details>`
  }
  function opportunities(){
    const w=career.watch
    return `<article><h2>Outside my circles</h2>
      <p>Search one public Greenhouse board for seven days. The server requests its public vacancies and filters titles and locations locally. All words must match across the title and location. No application is sent.</p>
      ${w?`<p>${esc(w.board)} · ${esc(w.keyword)}</p>
        <p>${w.checked?'Last successful check '+when(w.checked):w.state==='pending'?'Check pending':'No successful check'} · Ends ${when(w.expires)}</p>
        <div class="row">${btn('Check now','refreshWatch')}${btn('Stop and clear search','stopWatch')}</div>
        <small>Allow five minutes between checks. Refreshing keeps the same end date.</small>
        ${w.state==='unavailable'?`<p role="status">Board unavailable. ${w.results.length?'Showing previous matches. Listings may have closed.':'Check the board token or try again later.'}</p>`:''}
        ${w.results.some(r=>r.new)?btn('Mark openings seen','seenWatch'):''}
        ${w.results.map(r=>`<section class="entry">${r.new?'<small>New · </small>':''}${link(r.link,r.title)}<p>${esc(r.location)}</p></section>`).join('')||(w.state==='ready'?'<p>No matches yet.</p>':'')}`:`
      <form data-growth="watch"><label>Greenhouse board token<input name="board" required maxlength="80"></label>
      <label>Words in title or location<input placeholder="Python remote" name="keyword" minlength="2" maxlength="60" required></label>
      <label><input type="checkbox" name="consent" required> Search now and check hourly with the background worker.</label>
      <button>Start seven-day search</button></form>`}</article>`
  }
  function applications(){
    if(!career.applications.length)return 'Track an opening to start your list.'
    const stages=[...new Set(career.applications.map(a=>a.status))].sort()
    return `<label>Filter by stage<select id="applicationStage"><option value="">All stages</option>${options(stages)}</select></label>
      ${btn('Export applications','exportApplications')}
      <small id="applicationCount" role="status">${career.applications.length} tracked</small>
      ${career.applications.map(a=>`<section class="entry" data-stage="${esc(a.status)}">
        <b>${esc(a.title)}</b><p>${esc(a.company)} · ${esc(a.status)}</p>
        <small>Updated ${when(a.updated)}${a.expires*1000<=Date.now()?' · Expired':''}</small>
        ${career.roles.some(r=>r.id===a.role)?'':tracker(a.role)}</section>`).join('')}`
  }
  function roles(){
    return `<div class="grid"><section>
      <label>Filter openings<input type="search" id="skillFilter" placeholder="Internship, company, skill…"></label>
      ${career.roles.map(r=>`<article data-search="${esc([r.kind,r.company,r.title,...r.skills].join(' ').toLowerCase())}">
       <small>${esc(r.kind)} · ${esc(r.audience)} · @${esc(r.owner)}</small><h2>${esc(r.title)}</h2>
       <p>${esc(r.company)}</p><p>${tags(r.skills)}</p>
       <p>${r.match.length?'Matched skills · '+esc(r.match.join(', ')):'No skills matched yet'}</p>
       ${r.gaps.length?`<p>Explore · ${esc(r.gaps.join(', '))}</p>`:''}
       ${tracker(r.id)}<small>Listing expires ${when(r.expires)}</small>
       <div class="row">${link(r.link,'View opening') }${r.owner===account.name?btn('Close listing','remove:roles:'+r.id):''}</div></article>`).join('')||
       '<article>No active openings in your circles yet.</article>'}</section>
       <aside>${opportunities()}${wrap('My applications',applications())}
       ${wrap('Skills to explore',career.gaps.map(([skill,n])=>`<p>${esc(skill)} · ${n} listing${n===1?'':'s'}</p>`).join('')||'Missing skills from current openings will appear here.')}
       <article><h2>Share an opening</h2><small>Community listings are unverified. Check the employer and application details.</small>
       ${account.circles.length?`<form data-growth="role">
        <label>Circle<select name="circle">${circleOptions(account.circles)}</select></label>
        <label>Type<select name="kind"><option>Job</option><option>Internship</option></select></label>
        <label>Role<input name="title" required maxlength="80"></label>
        <label>Company<input name="company" required maxlength="80"></label>
        <label>Relevant skills<input name="skills" required placeholder="Python, SQL"></label>
        <label>Opening URL<input name="link" type="url" maxlength="500" required placeholder="https://…"></label>
        <label>Keep listed for days<input name="days" type="number" min="1" max="60" required value="14"></label>
        <button>Share listing</button></form>`:'<p>Join a circle first.</p>'}</article></aside></div>`
  }
  function project(p){
    const invited=p.state==='invited',active=p.state==='active'
    const action=(label,op)=>btn(label,'project:'+p.id+':'+op)
    return `<article><small>${esc(p.audience)} · @${esc(p.creator)} + @${esc(p.peer)}</small><h2>${esc(p.title)}</h2>
      <span class="tag">${esc(p.state)}</span><p>${esc(p.goal)}</p>
      ${invited&&account.name===p.peer?action('Accept project','accept'):''}
      ${p.tasks.map(t=>`<div class="entry"><small>@${esc(t.author)}</small>
      <p>${t.done?'✓ ':''}${esc(t.task)}</p>${active?action(t.done?'Reopen':'Mark done','toggle:'+t.id):''}</div>`).join('')}
      ${active?`<form data-growth="add" data-key="${p.id}"><label>New task<input name="value" maxlength="300" required></label><button>Add task</button></form>
      ${p.tasks.some(t=>t.done)?`<form data-growth="propose" data-key="${p.id}"><label>Useful outcome<textarea name="value" maxlength="300" required></textarea></label>
        <button>Propose outcome</button></form>`:'<p>Complete a task before proposing a shared outcome.</p>'}`:''}
      ${p.outcome?`<div class="entry"><strong>Outcome from @${esc(p.proposer)}</strong><p>${esc(p.outcome)}</p></div>`:''}
      ${p.state==='review'?`<div class="row">${p.proposer!==account.name?action('Confirm outcome','confirm'):'Waiting for your partner'}${action('Request revision','revise')}</div>`:''}
      ${p.state==='confirmed'?`<small>Both confirmed · ${esc(p.id)}</small>`:''}
      <div class="row">${action(invited?'Dismiss invitation':'Delete workspace','close')}</div></article>`
  }
  function view(){
    return `<section class="growth"><div class="hero careerHero"><small>Career · @${esc(account.name)}</small>
      <h1>${esc(career.profile.headline||'Find a collaborator')}</h1>
      <p>${career.people.length} people · ${career.roles.length} openings · ${career.projects.length} projects</p></div>
      <div class="row sections">${['Profile','Network','Jobs','Projects'].map(s=>btn(s,'section:'+s,s===section?'active':'')).join('')}</div>
      ${section==='Profile'?profile():section==='Network'?network():section==='Jobs'?roles():
        `<div class="directory">${career.projects.map(project).join('')||wrap('Your workspaces','Invite someone from Network to start collaborating.')}</div>`}</section>`
  }
  function wellness(){
    if(!well.enabled)return `<div class="grid"><div class="hero"><small>Optional · Wellbeing</small><h1>A moment to check in</h1>
      <p>Your career profile and matches work the same if you skip this.</p></div>
      ${wrap('Your choice',`<p>Save a daily mood privately, choose a calmer display and share encouragement. Check-ins stay on your account until you erase them. Step imports need separate permission.</p>
        <div class="row">${btn('Enable wellbeing','enable','primary')+button('tab','Skip to career','Career')}</div>`)}</div>`
    const moods=well.moods
    const current=moods.find(m=>m.day===well.today)?.feeling
    const minutes=Math.floor(elapsed/60)
    return `<section class="growth"><div class="hero restHero"><small>Wellbeing · private</small><h1>How are you today?</h1>
      <p>Choose a feeling if you like. You can change it anytime today.</p></div>
      <div class="stats"><div><b>${moods.length}</b>Check-ins · 30 days</div><div><b>${current||'—'}</b>Today · UTC</div><div><b id="focusTime">${minutes} min</b>Visible time this visit</div></div>
      <div class="grid"><section><article><h2>Daily check-in</h2>
      <div class="row">${['Low','Tired','Okay','Good','Great'].map(m=>btn(m,'mood:'+m,current===m?'active':'')).join('')}</div>
      <p id="breakTip">${minutes>=20?'You’ve been here a while. Consider a screen break.':current==='Tired'||current==='Low'?'You could close the feed and check in with someone you trust.':'Choose one thing you want to do here, then take a pause.'}</p>
      ${btn(well.calm?'Use standard display':'Use calm display','calm')}
      <h3>Your monthly check-ins</h3>
      ${well.months.map(m=>`<p>${esc(m.month)} · ${m.days} check-ins</p>
       <small>${Object.entries(m.feelings).map(([label,n])=>esc(label)+' '+n).join(' · ')}</small>`).join('')||'<p>No entries yet.</p>'}
      <details><summary>Last 30 days</summary>${moods.map(m=>`<p>${m.day} · ${esc(m.feeling)}</p>`).join('')||'No check-ins yet.'}</details></article>
      <article><h2>Help me respond</h2><p>Choose a starting point. Edit it privately here and copy it when ready.</p>
      <div class="row">${['Listen','Encourage','Offer help'].map((label,i)=>btn(label,'phrase:'+i)).join('')}</div>
      <label>Private draft<textarea id="kindDraft"></textarea></label>${btn('Copy draft','copy')}</article>
      <article><h2>Support circles</h2><p>Share one preset note per topic. Other opted-in users see totals for seven days without your handle. The server keeps your selection.</p>
      <form data-growth="support"><label>Topic<select name="topic">${options(well.topics)}</select></label>
      <label>Encouragement<select name="phrase">${options(well.phrases)}</select></label><button>Share encouragement</button></form>
      ${well.wall.map(w=>`<div class="entry"><small>${esc(w.topic)} · ${w.total}</small><p>${esc(w.phrase)}</p></div>`).join('')}</article></section>
      <aside><article><h2>Wearable data</h2><p>Import a daily step count from a JSON export. Only the date and step count are saved. Career matching never uses these records.</p>
      ${well.wearable?`<form data-growth="steps"><label>JSON file with day (YYYY-MM-DD) and steps<input type="file" required accept=".json,application/json" name="file"></label><button>Import steps</button></form>
      ${well.activity.map(a=>`<p>${a.day} · ${a.steps} steps</p>`).join('')}
      ${btn('Revoke and erase steps','stopSteps')}`:btn('Allow step imports','allowSteps')}</article>
      ${wrap('Privacy',`<p>Disable this area to erase check-ins, imported steps and encouragement.</p>${btn('Disable and erase wellbeing','disable')}`)}</aside></div></section>`
  }
  async function submit(form,data){
    const action=form.dataset.growth
    switch(action){
      case 'profile':
        await api('career/profile',{...data,skills:split(data.skills),seeking:split(data.seeking),visible:!!data.visible},'PUT')
        break
      case 'watch':await api('career/watch',{...data,consent:!!data.consent},'PUT');break
      case 'github':{
        const work=document.querySelector('[data-growth=work]')
        if((work.elements.title.value||work.elements.link.value)&&!confirm('Replace the project name and link?'))return 'stay'
        const meta=await api('career/github',{...data,consent:!!data.consent})
        work.elements.title.value=meta.title
        work.elements.link.value=meta.link
        work.elements.claim.focus()
        return 'stay'
      }
      case 'track':await api('applications/'+form.dataset.key,data,'PUT');break
      case 'work':await api('career/work',data);break
      case 'role':await api('career/roles',{...data,days:+data.days,skills:split(data.skills)});break
      case 'invite':await api('career/projects',data);section='Projects';break
      case 'add':case 'propose':
        await api('career/projects/'+form.dataset.key,{action,value:data.value});break
      case 'steps':{
        if(data.file.size>65536)throw Error('Use a JSON file smaller than 64 KiB.')
        let entry
        try{entry=JSON.parse(await data.file.text())}catch{throw Error('Use a valid JSON export.')}
        if(typeof entry?.day!=='string'||!Number.isInteger(entry.steps))throw Error('Include day and steps.')
        await api('wellbeing/activity',{day:entry.day,steps:entry.steps});break
      }
      case 'support':await api('wellbeing/support',data);break
    }
  }
  async function act(id){
    const [action,a,b,c]=id.split(':')
    switch(action){
      case 'seenWatch':await api('career/watch/seen',career.watch.results.map(r=>r.link));break
      case 'refreshWatch':await api('career/watch/refresh',{});break
      case 'stopWatch':await api('career/watch',undefined,'DELETE');break
      case 'section':section=a;break
      case 'resume':resume=await api('career/resume');return 'resume'
      case 'print':window.print();return 'stay'
      case 'exportApplications':{
        if(!confirm('Download all tracked applications and private notes as an unencrypted JSON file on this device?'))return 'stay'
        const latest=await api('career')
        const records=latest.applications.map(({company,title,status,notes,updated})=>({
          company,title,status,notes,updated:new Date(updated*1000).toISOString()
        }))
        const link=document.createElement('a')
        link.href=URL.createObjectURL(new Blob([JSON.stringify(records,null,2)],{type:'application/json'}))
        link.download='applications.json'
        link.click()
        setTimeout(()=>URL.revokeObjectURL(link.href),2000)
        return 'stay'
      }
      case 'download':{
        const doc=resume.map((line,i)=>line.text+' ['+(i+1)+']').join('\n\n')+'\n\nSources\n'+resume.map((line,i)=>'['+(i+1)+'] '+line.source).join('\n')
        const link=document.createElement('a')
        link.href=URL.createObjectURL(new Blob([doc],{type:'text/plain;charset=utf-8'}))
        link.download='resume-'+account.name+'.txt'
        link.click()
        setTimeout(()=>URL.revokeObjectURL(link.href),2000)
        return 'stay'
      }
      case 'remove':if(!confirm('Remove this entry?'))return 'stay'
        await api('career/'+a+'/'+b,undefined,'DELETE');break
      case 'project':{
        if(b==='close'&&!confirm('Remove the invitation or workspace and its records for both people?'))return 'stay'
        const item=career.projects.find(p=>p.id===a)
        const value=['confirm','revise'].includes(b)?item.outcome:c||''
        await api('career/projects/'+a,{action:b,value});break
      }
      case 'mood':await api('wellbeing/mood',{feeling:a});break
      case 'enable':case 'disable':case 'calm':
        if(action==='disable'&&!confirm('Erase all wellbeing records?'))return 'stay'
        await api('wellbeing',{consent:action!=='disable',calm:action==='calm'&&!well.calm},'PUT')
        break
      case 'allowSteps':case 'stopSteps':
        await api('wellbeing/wearable',{consent:action==='allowSteps'},'PUT');break
      case 'phrase':
        $('kindDraft').value=['I’m here to listen. Would you like to talk about it?',
          'That sounds like a lot to handle. I’m glad you told me.',
          'Would it help if I took something off your plate today?'][+a]
        $('kindDraft').focus()
        return 'stay'
      case 'copy':
        await navigator.clipboard.writeText($('kindDraft').value)
        $('notice').textContent='Draft copied'
        return 'stay'
    }
  }
  function reset(){
    career=account=well=null;section='Profile';resume=[];started=elapsed=0
    document.documentElement.classList.remove('calm')
  }
  async function load(tab,home){
    if(account?.name!==home.name)reset()
    account=home
    if(tab==='Career'){career=await api('career');resume=[]}
    if(tab==='Wellbeing'){
      well=await api('wellbeing')
      started=well.enabled?Date.now():0
      if(!started)elapsed=0
      document.documentElement.classList.toggle('calm',!!well.calm)
    }
  }
  setInterval(()=>{
    if(!started)return
    if(!document.hidden)elapsed+=Math.min(2,(Date.now()-started)/1000)
    started=Date.now()
    if($('focusTime'))$('focusTime').textContent=Math.floor(elapsed/60)+' min'
    if($('breakTip')&&elapsed>=1200)$('breakTip').textContent='You’ve been here a while. Consider a screen break.'
  },1000)
  document.addEventListener('input',e=>{
    if(e.target.id==='applicationStage'){
      let count=0
      document.querySelectorAll('[data-stage]').forEach(row=>{
        row.hidden=!!e.target.value&&e.target.value!==row.dataset.stage
        if(!row.hidden)count++
      })
      $('applicationCount').textContent=count+' tracked'
    }
    if(e.target.id==='skillFilter'){
      const q=e.target.value.trim().toLowerCase()
      document.querySelectorAll('[data-search]').forEach(card=>card.hidden=!card.dataset.search.includes(q))
    }
  })
  return {load,reset,submit,act,view,wellness}
}

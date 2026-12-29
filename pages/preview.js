// Loaded only by the static Pages entry points. No account, API or socket connection.
globalThis.twinPreview = (() => {
  const now = () => Math.floor(Date.now()/1000)
  const id = () => crypto.randomUUID()
  const day = 86400
  const drafts = new Map(), hidden = new Set()
  let db, memoryLink
  const ready = fetch('./pages/sample.json').then(async response => {
    if(!response.ok) throw Error('Could not load the preview. Please refresh.')
    const seed = await response.json()
    const shift = now() - seed.createdAt
    // Keep sample stories, events and memory lifetimes relative to opening the page.
    const dates = new Set(['created','published','updated','refreshed','expires','starts','due'])
    db = JSON.parse(JSON.stringify(seed), (k,v) =>
      dates.has(k) && typeof v==='number' && v>0 ? v+shift : v)
    const today=new Date().toISOString().slice(0,10)
    db.wellbeing.today=db.wellbeing.moods[0].day=today
    db.wellbeing.months[0].month=today.slice(0,7)
    db.providers=[]
    db.registration={paused:true}
    db.social.posts.forEach(p=>p.circle=db.home.circles[0].id)
  })
  function requiresServer(){
    throw Error('This action requires the Twinstagram server. Use “Run with server” above.')
  }
  function memoryUrl(){
    if(memoryLink) URL.revokeObjectURL(memoryLink)
    memoryLink=URL.createObjectURL(new Blob([JSON.stringify(db.memory,null,2)],{type:'application/json'}))
    return memoryLink
  }
  function feed(params){
    const {posts,people,preferences}=db.social
    const {mode,scope,q,folder,pid}=params
    const selected=posts.filter(p=>{
      if(pid)return p.id===pid
      if(scope && p.circle!==scope)return false
      const text=[p.topic,p.body,'@'+p.author].join(' ').toLowerCase()
      if(q && !text.includes(q.toLowerCase()))return false
      if(preferences.muted.some(word=>text.includes(word.toLowerCase())))return false
      if(mode==='following')return people.some(u=>u.name===p.author&&u.followed)
      if(mode==='events')return p.kind==='Event'
      if(mode==='attending')return p.going
      if(mode==='stories')return p.kind==='Story'
      if(mode==='reels')return p.kind==='Reel'
      if(mode==='saved')return p.folder && (!folder||folder===p.folder)
      if(mode==='reposts')return p.reposted
      return true
    })
    if(mode==='latest')selected.sort((a,b)=>b.published-a.published)
    if(mode==='personal')selected.sort((a,b)=>b.pinned-a.pinned)
    return {...db.social,posts:selected,matched:selected.length,
      folders:[...new Set(posts.map(p=>p.folder).filter(Boolean))]}
  }
  function discover(){
    const {profile}=db.twin
    const matches=[]
    if(profile&&!profile.paused){
      for(const c of db.home.circles){
        if(profile.scope&&c.id!==profile.scope)continue
        for(const p of db['circles/'+c.id]){
          if(p.author===db.home.name||p.state||hidden.has(p.id))continue
          const terms=p.kind==='Offer'?profile.seeking:profile.offering
          const reasons=terms.filter(s=>p.topic.toLowerCase().includes(s.toLowerCase()))
          if(reasons.length)matches.push({...p,title:c.title,reasons})
        }
      }
    }
    return {...db.twin,matches,hidden:hidden.size}
  }
  function read(path,params){
    if(path==='social')return feed(params)
    if(path==='twin')return discover()
    if(params.q && ['directory','explore'].includes(path)){
      const key=path==='directory'?'people':'items'
      const entries=db[path][key].filter(row=>Object.values(row).join(' ').toLowerCase().includes(params.q.toLowerCase()))
      return {...db[path],[key]:entries}
    }
    if(Object.hasOwn(db,path))return db[path]
    requiresServer()
  }
  function publish(post){
    const {circle,body,topic,kind,engine,starts}=post
    db.social.posts.unshift({id:post.id,body,topic,kind,engine,starts,circle,
      title:db.home.circles.find(c=>c.id===circle).title,author:db.home.name,
      display:db.social.profile.display,published:now(),expires:kind==='Story'?now()+day:null,
      comments:[],counts:{},comment_count:0,going:false,total:0,pinned:0,manager:1})
    if(!['Story','Event'].includes(kind))db['circles/'+circle].unshift({
      id:post.id,circle,body,topic,kind,engine,author:db.home.name,published:now()})
  }
  function interact(p,action,value){
    switch(action){
      case 'react':
        if(p.mine)p.counts[p.mine]--
        p.mine=value
        if(value)p.counts[value]=(p.counts[value]||0)+1
        break
      case 'comment':
        p.comments.unshift({post:p.id,id:id(),owner:db.home.name,body:value,created:now()})
        p.comment_count++
        break
      case 'save':p.folder=value;break
      case 'rsvp':p.going=value==='yes';p.total=p.going?1:0;break
      case 'pin':case 'unpin':p.pinned=Number(action==='pin');break
      case 'repost':case 'undo':p.reposted=action==='repost';break
      default:requiresServer()
    }
  }
  function write(path,data,method){
    const [area,key,action]=path.split('/')
    const {home,social,memory,twin}=db
    const owner=home.name
    const post=social.posts.find(p=>p.id===key)
    if(path==='circles'){
      const circle={id:id(),title:data.title,owner,size:1}
      home.circles.unshift(circle)
      db['circles/'+circle.id]=[]
      db['chat/g.'+circle.id]=[]
      return circle
    }
    if(area==='circles'&&action==='drafts'){
      const sources=memory.cards.filter(c=>data.memory_ids.includes(c.id)).map(c=>c.detail)
      const suffix={Request:'Could you help with this?',Offer:'Let me know if you’d like help.',Update:'What do you think?'}
      const draft={...data,id:id(),circle:key,sources,tone:memory.tone,engine:data.assist?'Template':'Original',
        body:[data.body,...sources,data.assist?suffix[data.kind]:''].filter(Boolean).join('\n\n')}
      drafts.set(draft.id,draft)
      return draft
    }
    if(area==='posts'){
      if(action==='approve'){publish(drafts.get(key));drafts.delete(key);return}
      if(method==='DELETE'){
        if(drafts.delete(key))return
        social.posts=social.posts.filter(p=>p.id!==key)
        for(const c of home.circles)db['circles/'+c.id]=db['circles/'+c.id].filter(p=>p.id!==key)
        return
      }
      if(action==='connect'){
        db['circles/'+post.circle].find(p=>p.id===key).state='pending'
        home.intros.unshift({id:id(),guest:owner,author:post.author,state:'pending',topic:post.topic,circle:post.circle})
        return
      }
    }
    if(area==='moments')return publish({...data,topic:data.title,circle:key,id:id(),engine:'Original'})
    if(path==='feed/preferences'){social.preferences=data;return}
    if(area==='social'||area==='feed')return interact(post,action,data)
    if(area==='comments'){
      for(const p of social.posts){
        p.comments=p.comments.filter(c=>c.id!==key)
        p.comment_count=p.comments.length
      }
      return
    }
    if(area==='network'){
      const user=social.people.find(p=>p.name===key)
      if(['follow','unfollow'].includes(action))user.followed=action==='follow'
      else user.relation={accept:'friends',request:'sent',remove:null}[action]
      return
    }
    if(path==='profile'){Object.assign(social.profile,data);return}
    if(path==='directory'){db.directory.listing={owner,...data};return}
    if(path==='explore'&&data.publish){
      db.explore.items.unshift({owner,id:id(),body:data.body,headline:db.directory.listing.headline,created:now(),matched:[]})
      return
    }
    if(area==='explore'&&method==='DELETE'){db.explore.items=db.explore.items.filter(n=>n.id!==key);return}
    if(area==='chat'){
      if(['typing','seen','off'].includes(action))return
      if(action||data.payload)requiresServer()
      const messages=db[path]
      const message={seq:(messages.at(-1)?.seq||0)+1,author:owner,created:now(),...data}
      messages.push(message)
      return message
    }
    if(area==='twin'){
      if(!key)twin.profile=method==='DELETE'?null:{...data,expires:now()+30*day}
      else if(key==='hide')hidden.add(action)
      else if(key==='restore')hidden.clear()
      else if(['pause','resume'].includes(key))twin.profile.paused=key==='pause'
      else requiresServer()
      return
    }
    if(area==='memory'){
      if(key==='settings'){Object.assign(memory,data);return}
      if(method==='DELETE'){
        memory.cards=memory.cards.filter(c=>key && c.id!==key)
        if(!key||db.brief.card===key)db.brief={}
        drafts.clear()
        return
      }
      const card={...data,id:key||id(),created:now(),expires:now()+data.days*day,pending:0}
      memory.cards=[card,...memory.cards.filter(c=>c.id!==key)]
      return card
    }
    if(area==='intelligence'&&['search','recall'].includes(key)&&!data.semantic){
      const words=data.query.toLowerCase().split(/\s+/).filter(w=>w.length>1)
      const matches=text=>words.some(w=>text.toLowerCase().includes(w))
      if(key==='search')return memory.paused?[]:memory.cards.filter(c=>(!c.scope||c.scope===action)&&matches(c.detail))
      return db['circles/'+action].filter(p=>p.author===owner&&matches(p.topic+' '+p.body))
    }
    if(path==='studio/plan'&&!data.ai){
      const lines=data.idea.trim().split(/\n+|(?<=[.!?।])\s+/)
      if(lines.length>5||lines.some(l=>l.length>160))throw Error('Try up to five short sentences.')
      return {lines,engine:'Preview · split by sentence'}
    }
    if(area==='career'&&key==='projects'&&action){
      const project=db.career.projects.find(p=>p.id===action)
      if(data.action==='toggle'){
        const task=project.tasks.find(t=>t.id===data.value)
        task.done=!task.done
      }else if(data.action==='add'){
        project.tasks.push({id:id(),project:action,author:owner,task:data.value,done:0,
          created:now(),assignee:data.assignee,deadline:data.deadline})
      }else requiresServer()
      return
    }
    if(area==='wellbeing'){
      const well=db.wellbeing
      if(!key){
        well.calm=data.calm
        well.enabled=data.consent
        if(!data.consent){well.moods=[];well.months=[]}
      }else if(key==='mood'){
        well.moods=method==='DELETE'?[]:[{day:well.today,...data}]
        well.months=well.moods.length?[{month:well.today.slice(0,7),days:1,feelings:{[data.feeling]:1}}]:[]
      }else requiresServer()
      return
    }
    if(area==='privacy'){
      db.security.restricted=db.security.restricted.filter(s=>s!==key)
      if(data.disabled)db.security.restricted.push(key)
      return
    }
    if(area==='orbit'){
      const board=db[path], me=board.people.find(p=>p.current)
      switch(data.action){
        case 'join':case 'move':Object.assign(me,{cell:data.cell,gesture:data.gesture,color:data.color});break
        case 'add':board.cards.unshift({id:id(),owner,circle:key,cell:me.cell,body:data.text});break
        case 'erase':board.cards=board.cards.filter(c=>c.id!==data.target);break
        case 'leave':case 'ping':break
        default:requiresServer()
      }
      return {}
    }
    if(path==='notebook')return db.notebook={...db.notebook,body:data.body,revision:db.notebook.revision+1}
    if(path==='support'){
      db.operations.mine.unshift({...data,owner,state:'Preview only · not sent',created:now()})
      return
    }
    requiresServer()
  }
  async function request(route,data,method){
    await ready
    const [path,query]=route.split('?')
    const result=method==='GET'?read(path,Object.fromEntries(new URLSearchParams(query))):write(path,data,method)
    return structuredClone(result??{})
  }
  return {request,requiresServer,memoryUrl,get media(){return db.media}}
})()

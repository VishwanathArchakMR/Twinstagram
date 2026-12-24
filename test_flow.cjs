// Run against a disposable server. Executes the actual UI handlers with DOM substitutes.
const assert = require('node:assert/strict')
const vm = require('node:vm')
const fs = require('node:fs')
const origin = process.env.TEST_ORIGIN || 'http://127.0.0.1:8123'
function client() {
  const nodes = new Map()
  function getElementById(id) {
    if (!nodes.has(id)) nodes.set(id, {
      innerHTML:'', showModal(){this.open=true},close(){this.open=false},
      replaceChildren(){},addEventListener(){},scrollIntoView(){}
    })
    return nodes.get(id)
  }
  let cookie = ''
  const ctx=vm.createContext({
    document:{getElementById,addEventListener(){},querySelectorAll(){return []}},
    FormData:class {constructor(form){return Object.entries(form.fields)}},
    location:{origin,hash:''},URLSearchParams,
    fetch:async(path,opts)=>{
      const res=await fetch(origin+path,{...opts,headers:{...opts.headers,cookie,origin}})
      if(res.headers.has('set-cookie')) cookie=res.headers.get('set-cookie').split(';')[0]
      return res
    }
  })
  const src=fs.readFileSync('web/main.js','utf8')
  const ready=vm.runInContext(src,ctx)
  return {ready,html:()=>getElementById('app').innerHTML || getElementById('error').textContent,
    submit:(id,fields)=>ctx.submit({id,fields,reset(){}}),
    act:ctx.act,read:expr=>vm.runInContext(expr,ctx)}
}
async function flow(){
  const a=client(),b=client()
  await Promise.all([a.ready,b.ready])
  assert.match(a.html(),/Welcome back/)
  await a.submit('register',{name:'artist',password:'local test password'})
  await a.submit('create',{title:'Design'})
  await b.submit('register',{name:'builder',password:'local test password'})
  await b.submit('join',{code:origin+'/#invite='+a.read('circle.invite')})
  await a.submit('compose',{kind:'Request',body:'<img> review',topic:'Design',assist:'on'})
  const id=a.read('dialog.innerHTML.match(/data-id="([^"]+)"/)[1]')
  await a.act('approve',id)
  await b.act('refresh')
  assert.match(b.html(),/&lt;img&gt; review/)
  assert.match(b.html(),/Template/)
  await b.act('tab','Twin')
  await b.submit('preferences',{seeking:'',offering:'Design, review',scope:''})
  assert.match(b.html(),/Matches what you offer · Design, review/)
  assert.match(b.html(),/&lt;img&gt; review/)
  await b.act('pause')
  assert.doesNotMatch(b.html(),/Request introduction/)
  await b.act('resume')
  await b.act('hide',id)
  assert.match(b.html(),/Restore hidden/)
  await b.act('restore')
  assert.match(b.html(),/Request introduction/)
  await b.act('introduce',id)
  assert.match(b.html(),/Waiting for approval/)
  await a.act('tab','Inbox')
  const iid=a.read('home.intros[0].id')
  await a.act('accept',iid)
  await a.act('chat',iid)
  await a.submit('message',{body:'Let’s build.'})
  await b.act('tab','Inbox')
  await b.act('chat',iid)
  assert.match(b.html(),/Let’s build/)
  await b.act('tab','Twin')
  await b.submit('preferences',{seeking:'',offering:'Machine learning',scope:''})
  await b.act('watch')
  await a.act('tab','Canvas')
  await a.submit('compose',{kind:'Request',topic:'ML',body:'Need a second opinion'})
  const newPost=a.read('dialog.innerHTML.match(/data-id="([^"]+)"/)[1]')
  await a.act('approve',newPost)
  await b.act('refresh')
  assert.match(b.html(),/Twin · 1/)
  assert.match(b.html(),/New matches · 1/)
  assert.match(b.html(),/Mark seen/)
  assert.match(b.html(),/another name for “Machine learning”/)
  await b.act('seen',newPost)
  assert.doesNotMatch(b.html(),/Mark seen/)
  assert.match(b.html(),/Need a second opinion/)
  await a.act('tab','Memory')
  await a.submit('card',{kind:'Skill',detail:'<b>Translation</b>',scope:a.read('circle.id'),days:'30'})
  assert.match(a.html(),/&lt;b&gt;Translation/)
  await a.submit('tone',{tone:'Direct'})
  await a.act('tab','Canvas')
  const memory=a.read('journal.cards[0].id')
  await a.submit('compose',{kind:'Offer',topic:'Caption review',body:'Available',assist:'on',memory})
  assert.match(a.read('dialog.innerHTML'),/This post shares saved details/)
  assert.match(a.read('dialog.innerHTML'),/Interested/)
  const preview=a.read('dialog.innerHTML.match(/data-id="([^"]+)"/)[1]')
  await a.act('approve',preview)
  await b.act('tab','Canvas')
  assert.match(b.html(),/&lt;b&gt;Translation/)
  await b.act('tab','Memory')
  assert.doesNotMatch(b.html(),/Translation/)
  await b.act("tab","Safety")
  assert.match(b.html(),/Sign-in protection/)
  assert.match(b.html(),/Current session/)
  console.log('Two-account UI handler flow passed')
}
flow().catch(e=>{console.error(e);process.exitCode=1})

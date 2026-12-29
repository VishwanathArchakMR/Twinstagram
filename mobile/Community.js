import React,{useState} from 'react'
import {View,Text,TextInput,Image,Pressable,StyleSheet,Alert} from 'react-native'
import {request} from './transport'
import * as Picker from 'expo-image-picker'

const sections=['Draft','Feed','Publish','Twin','Memory','Messages','Studio','Career']
const terms=s=>s.split(',').map(t=>t.trim()).filter(Boolean)
const path={Feed:'social?mode=latest&page=0',Publish:'home',Twin:'twin',Messages:'home',Studio:'studio',Career:'career'}

export default function Community({t,api,run,owner,busy,host,children}){
  const [section,setSection]=useState('Draft'),[data,setData]=useState(null)
  const [intent,setIntent]=useState('Update')
  const [expanded,setExpanded]=useState({})
  const [comments,setComments]=useState({})
  const [mode,setMode]=useState('latest'),[query,setQuery]=useState(''),[filter,setFilter]=useState('')
  async function loadFeed(next=mode,page=0,search=filter){
    const result=await api('social?mode='+next+'&page='+page+'&q='+encodeURIComponent(search))
    setMode(next);setFilter(search);setData(result)
  }
  const [kind,setKind]=useState('Goal')
  const [room,setRoom]=useState(''),[input,setInput]=useState(''),[title,setTitle]=useState('')
  const [circle,setCircle]=useState(null),[draft,setDraft]=useState(null),[photo,setPhoto]=useState(null)
  const [alt,setAlt]=useState(''),[reply,setReply]=useState('')
  function button(label,fn,key,tab=false){
    return <Pressable key={key??label} disabled={busy} accessibilityRole="button" accessibilityState={tab?{selected:section===label}:{}}
      style={[s.button,tab&&section===label&&{backgroundColor:'#145549'}]} onPress={run(fn)}>
      <Text style={[s.label,tab&&section===label&&{color:'white'}]}>{key===undefined?t(label):label}</Text></Pressable>
  }
  function field(label,value,onChangeText,maxLength=240){
    return <TextInput accessibilityLabel={t(label)} placeholder={t(label)} placeholderTextColor="#46605a" value={value}
      onChangeText={onChangeText} editable={!busy} style={s.field} multiline maxLength={maxLength}/>
  }
  async function open(next,approved=false){
    if(draft&&!approved)throw Error('Approve or discard the pending preview first.')
    let d=null
    if(next==='Memory'){
      const [memory,home,brief]=await Promise.all([api('memory'),api('home'),api('brief')])
      d={...memory,circles:home.circles,brief,embedding:home.embedding}
    }else if(next!=='Draft')d=await api(path[next])
    if(next==='Feed'){setQuery('');setFilter('');setMode('latest')}
    setRoom('');setReply('');setCircle(null);setDraft(null);setPhoto(null);setAlt('')
    setInput(next==='Twin'?d.profile?.seeking.join(', ')||'':'')
    setTitle(next==='Twin'?d.profile?.offering.join(', ')||'':'')
    setData(d);setSection(next)
  }
  async function updateBrief(action,body){
    await api('brief'+action,action?'POST':'DELETE',body)
    setData({...data,brief:await api('brief')})
  }
  async function pick(camera){
    if(camera&&!(await Picker.requestCameraPermissionsAsync()).granted)throw Error('Camera permission declined.')
    const result=await (camera?Picker.launchCameraAsync:Picker.launchImageLibraryAsync)({mediaTypes:['images'],quality:.65})
    if(!result.canceled)setPhoto(result.assets[0])
  }
  async function preview(){
    if(!circle||!title.trim()||!input.trim())throw Error('Select a circle and enter a topic and message.')
    const item={topic:title,body:input,kind:intent}
    if(photo){
      if(!alt.trim())throw Error('Add an image description.')
      const blob=await (await fetch(photo.uri)).blob()
      if(blob.size>2097152)throw Error('Choose an image smaller than 2 MiB.')
      const {response:r,payload}=await request(host+'/api/photos',{method:'POST',credentials:'include',
        headers:{'Content-Type':blob.type||photo.mimeType||'image/jpeg','X-Twin':'web'},body:blob})
      if(!r.ok)throw Error('Photo upload failed. Try a small JPEG or PNG.')
      item.photo=payload.id
      item.alt=alt
    }
    setDraft(await api('circles/'+circle.id+'/drafts','POST',item))
  }
  async function conversation(id){
    const messages=await api('chat/'+id)
    if(room!==id)setReply('')
    setRoom(id)
    setData({...data,messages})
  }
  const image=(uri,description)=><Image source={{uri:host+'/api/'+uri,cache:'reload'}} accessibilityLabel={description} style={s.photo}/>
  return <>
    <View style={s.row}>{sections.map(n=>button(n,()=>open(n),undefined,true))}</View>
    {section!=='Draft'&&<Text style={s.heading}>{t(section)}</Text>}
    {section==='Draft'&&children}
    {section==='Feed'&&<>
      <View style={s.row}>{['latest','personal','following','saved','events','attending'].map(k=>
        button((mode===k?'✓ ':'')+t(k),()=>loadFeed(k),k))}</View>
      {field('Search topics',query,setQuery,100)}
      {button('Search',()=>loadFeed(mode,0,query.trim()))}
      {data.posts.map(p=><View key={p.id} style={s.entry}>
        <Text>{p.title} · @{p.author}</Text><Text style={s.heading}>{p.topic}</Text>
        <Text>{p.body}</Text>
        {p.photo&&image('photos/post/'+p.id,p.photo)}
        {p.assets?.filter(a=>a.mime==='image/jpeg').map(a=><View key={a.slot}>{image('studio/'+a.post+'/asset/'+a.slot,a.alt)}</View>)}
        <Text>{p.comments.length} recent comments</Text>
        {p.comments.slice(0,expanded[p.id]?undefined:3).map(c=><View key={c.id}>
          <Text>{'@'+c.owner} · {c.body}</Text>
          {c.owner===owner&&button('Delete comment',()=>Alert.alert(t('Delete comment'),c.body,[
            {text:t('Cancel')},{text:t('Delete comment'),style:'destructive',onPress:run(async()=>{
              await api('comments/'+c.id,'DELETE')
              await loadFeed(mode,data.page)
            })}]))}
        </View>)}
        {p.comments.length>3&&!expanded[p.id]&&button('Show all comments',()=>setExpanded({...expanded,[p.id]:true}))}
        {!!expanded[p.id]&&p.comments.length<p.comment_count&&button('Older comments',async()=>{
          const last=p.comments[p.comments.length-1]
          const page=await api('social/'+p.id+'/comments?before='+last.created+'&anchor='+encodeURIComponent(last.id))
          const rows=p.comments.concat(page.items)
          setData({...data,posts:data.posts.map(item=>item.id!==p.id?item:{...p,comments:rows,comment_count:page.more?rows.length+1:rows.length})})
        })}
        {field('Add a comment',comments[p.id]||'',value=>setComments(old=>({...old,[p.id]:value})),500)}
        {!!comments[p.id]?.trim()&&button('Post comment',async()=>{
          await api('social/'+p.id+'/comment','POST',comments[p.id].trim())
          setComments(old=>({...old,[p.id]:''}))
          await loadFeed(mode,data.page)
        })}
        {!!p.starts&&<View>
          <Text>{new Date(p.starts*1000).toLocaleString()} · {p.total} {t('attending')}</Text>
          {p.starts*1000>Date.now()&&button(p.going?'Cancel RSVP':'Going',async()=>{
            await api('social/'+p.id+'/rsvp','POST',p.going?'no':'yes')
            await loadFeed(mode,data.page)
          })}
        </View>}
        {p.kind!=='Story'&&button(p.folder?'Remove bookmark':'Bookmark',async()=>{
          await api('social/'+p.id+'/save','POST',p.folder?'':'Favorites')
          await loadFeed(mode,data.page)
        })}
        {button(p.mine==='Support'?'Remove support':'Support',async()=>{
          await api('social/'+p.id+'/react','POST',p.mine==='Support'?'':'Support')
          await loadFeed(mode,data.page)
        })}
      </View>)}
      {!data.posts.length&&<Text>No visible posts yet.</Text>}
      {!!data.page&&button('Previous',()=>loadFeed(mode,data.page-1))}
      {data.more&&button('Next',()=>loadFeed(mode,data.page+1))}
    </>}
    {section==='Publish'&&<>
      {photo&&<Image source={{uri:photo.uri}} style={s.photo} accessibilityLabel={alt}/>}
      {draft?<>
        <Text>Review {intent} for {circle.title} · {title}</Text><Text>{draft.body}</Text>
        {button('Approve and publish',async()=>{await api('posts/'+draft.id+'/approve','POST',{});setDraft(null);await open('Feed',true)})}
        {button('Discard preview',async()=>{await api('posts/'+draft.id,'DELETE');setDraft(null)})}
      </>:<>
        <View style={s.row}>{['Update','Request','Offer'].map(k=>button((intent===k?'✓ ':'')+t(k),()=>setIntent(k),k))}</View>
        <Text>Visible to current and future circle members</Text>
        <View style={s.row}>{data.circles.map(c=>button((circle?.id===c.id?'✓ ':'')+c.title,()=>setCircle(c),c.id))}</View>
        {field('Topic',title,setTitle,42)}{field('Message',input,setInput,1200)}
        {data.photos&&<View style={s.row}>{button('Camera',()=>pick(true))}{button('Photo library',()=>pick(false))}</View>}
        {photo&&<>{field('Describe image',alt,setAlt)}{button('Remove photo',()=>setPhoto(null))}</>}
        {button('Preview privately',preview)}
      </>}
    </>}
    {section==='Memory'&&<>
      <Text>{data.paused?'Memory paused':'Private memory'} · {data.cards.length}/24</Text>
      {!!data.brief.card&&<View style={s.entry}>
        <Text style={s.heading}>{t('Daily brief')} · {data.brief.kind}</Text>
        <Text>{data.circles.find(r=>r.id===data.brief.circle)?.title} · {new Date(data.brief.expires*1000).toLocaleDateString()}</Text>
        {data.brief.items.map(p=><View key={p.id}>
          <Text>{p.topic} · {'@'+p.author}</Text><Text>{p.reason}</Text>
          <View style={s.row}>{[true,false].map(helpful=>helpful&&p.vote===1?null:button(t(helpful?'Helpful':'Hide suggestion'),
            ()=>updateBrief('/rate',{revision:data.brief.revision,post:p.id,helpful}),String(helpful)))}</View>
        </View>)}
        {button('Refresh locally',()=>updateBrief('/refresh',{revision:data.brief.revision}))}
        {data.embedding&&button('Rank by meaning',()=>Alert.alert('Use one model request?',
          'Compare this memory with eligible topic labels on the local model server. Future runs stay local without a model.',[
          {text:t('Cancel')},{text:'Continue',onPress:run(()=>updateBrief('/semantic',{revision:data.brief.revision,consent:true}))}]))}
        {button('Clear ratings',()=>Alert.alert('Reset suggestions?','Remove helpful and hidden votes and schedule a fresh ranking.',[
          {text:t('Cancel')},{text:'Reset',onPress:run(()=>updateBrief('/reset',{revision:data.brief.revision}))}]))}
        {button('Stop brief',()=>Alert.alert(t('Stop brief'),'Clear this brief and all its ratings?',[
          {text:t('Cancel')},{text:t('Stop brief'),style:'destructive',onPress:run(()=>updateBrief(''))}]))}
      </View>}
      {button(data.paused?'Resume memory':'Pause memory',()=>Alert.alert(t(data.paused?'Resume memory':'Pause memory'),
        data.paused?'Use saved details again?':'Stops daily briefs and removes pending drafts linked to memory.',[
        {text:t('Cancel')},{text:'Confirm',onPress:run(async()=>{
          await api('memory/settings','PUT',{paused:!data.paused,tone:data.tone})
          await open('Memory')
        })}]))}
      <View style={s.row}>{['Goal','Skill','Project'].map(k=>button((kind===k?'✓ ':'')+t(k),()=>setKind(k),k))}</View>
      {field('Private detail',input,setInput,180)}
      <Text>{t('Choose scope')}</Text>
      <View style={s.row}>{button((!circle?'✓ ':'')+t('All circles'),()=>setCircle(null),'global')}
        {data.circles.map(c=>button((circle?.id===c.id?'✓ ':'')+c.title,()=>setCircle(c),c.id))}</View>
      {button('Remember for 30 days',async()=>{
        if(!input.trim())throw Error('Enter a private detail.')
        await api('memory','POST',{kind,detail:input.trim(),scope:circle?.id||null,days:30})
        await open('Memory')
      })}
      {data.cards.map(c=><View style={s.entry} key={c.id}>
        <Text style={s.heading}>{c.kind}</Text>
        <Text selectable>{c.detail}</Text>
        <Text>{c.scope?data.circles.find(r=>r.id===c.scope)?.title||'Unavailable':'All circles'} · {new Date(c.expires*1000).toLocaleDateString()}</Text>
        {!data.paused&&!data.brief.card&&<View>
          <Text>{c.scope?'Match in this circle':'Select a circle above to match topics'}</Text>
          {!!(c.scope||circle)&&<View style={s.row}>{['Offer','Request'].map(type=>{
            const target=data.circles.find(r=>r.id===(c.scope||circle?.id))
            if(!target)return null
            return button(t(type==='Offer'?'Find offers':'Find requests'),()=>Alert.alert(t('Daily brief'),
              'Match this detail with '+type.toLowerCase()+'s in '+target.title+' for up to seven days? No messages are sent.',[
                {text:t('Cancel')},{text:'Start',onPress:run(async()=>{
                  await api('brief','POST',{card:c.id,circle:target.id,kind:type,consent:true})
                  setData({...data,brief:await api('brief')})
                })}]),type)
          })}</View>}
        </View>}
        {button('Forget',()=>Alert.alert('Forget this detail?', 'Linked pending drafts and daily briefs will be removed.',[
          {text:t('Cancel')},{text:t('Forget'),style:'destructive',onPress:run(async()=>{
            await api('memory/'+c.id,'DELETE')
            await open('Memory')
          })}]))}
      </View>)}
    </>}
    {section==='Twin'&&<>
      <View style={s.entry}>
        <Text style={s.heading}>{data.matches.length} {t('Matches')}</Text>
        <Text>{data.alerts?.length||0} {t('Alerts')}</Text>
        {data.profile&&!data.profile.expired&&button(data.profile.paused?'Resume discovery':'Pause discovery',()=>{
          const change=async()=>{
            await api(data.profile.paused?'twin/resume':'twin/pause','POST',{})
            await open('Twin')
          }
          if(data.profile.paused)return change()
          Alert.alert(t('Pause discovery'),'This stops daily briefs, automated messages and follow-ups.',[
            {text:t('Cancel')},{text:'Pause',onPress:run(change)}])
        })}
      </View>
      {field('Skills I need',input,setInput)}{field('Skills I offer',title,setTitle)}
      {button('Update my topics',()=>Alert.alert('Change matching topics?','This resets your previous matching preferences and sharing permission.',[
        {text:'Cancel'},{text:'Save',onPress:run(async()=>{
          await api('twin','PUT',{seeking:terms(input),offering:terms(title),scope:data.profile?.scope||null})
          await open('Twin')
        })}]))}
      {data.matches.map(m=><Text key={m.id}>@{m.author} · {m.topic}{'\n'}{m.body}</Text>)}
    </>}
    {section==='Messages'&&<>
      <View style={s.row}>{data.circles.map(c=>button(c.title,()=>conversation('g.'+c.id),c.id))}
      {data.intros.filter(i=>i.state==='accepted').map(i=>button('@'+(owner===i.author?i.guest:i.author)+' · '+i.topic,()=>conversation(i.id),i.id))}</View>
      {room!==''&&<>
        <Text>Standard chat · server-readable. Use the web client for protected messages.</Text>
        {button('Refresh conversation',()=>conversation(room))}
        {data.messages.map((m,i)=><Text key={m.seq+'-'+i}>@{m.author} · {m.body.startsWith('protected.v1.')?'Protected message':m.body||'Attachment'}</Text>)}
        {field('Message',reply,setReply,1200)}
        {button('Send standard message',async()=>{
          if(!reply.trim())return
          await api('chat/'+room,'POST',{body:reply})
          setReply('')
          await conversation(room)
        })}
      </>}
    </>}
    {section==='Career'&&<>
      <Text style={s.heading}>{data.profile.headline||'Your network'}</Text>
      <Text>{data.profile.skills.join(' · ')}</Text>
      {data.roles.map(r=><View key={r.id} style={s.entry}>
        <Text>{r.title} · {r.company} · {r.kind}</Text><Text>Skills matched · {r.match.join(', ')}</Text>
        <Text selectable>{r.link}</Text>
        {data.applications.find(a=>a.role===r.id)?<Text>{data.applications.find(a=>a.role===r.id).status}</Text>:
          button('Track privately',async()=>{await api('applications/'+r.id,'PUT',{status:'Interested'});await open('Career')})}
      </View>)}
      {data.projects.map(p=><Text key={p.id}>{p.title} · {p.state}</Text>)}
    </>}
    {section==='Studio'&&<>
      <Text>Review your projects. Use the web editor to create or publish.</Text>
      {data.projects.map(p=><View style={s.entry} key={p.id}><Text>{p.title} · {p.state}</Text>
        {p.assets.filter(a=>a.slot>=0&&a.mime==='image/jpeg').map(a=><View key={a.slot}>{image('studio/'+p.id+'/asset/'+a.slot,p.alt)}</View>)}
        {p.owner===owner&&p.state==='draft'&&button('Render preview',async()=>{
          await api('studio/'+p.id+'/render','POST',{})
          await open('Studio')
        })}
      </View>)}
    </>}
  </>
}
const s=StyleSheet.create({
 row:{flexDirection:'row',gap:6,flexWrap:'wrap'},label:{fontWeight:'600',color:'#144838'},
 button:{minHeight:46,justifyContent:'center',padding:12,borderRadius:12,backgroundColor:'#e0f2dc'},
 heading:{fontWeight:'700',fontSize:21,color:'#18352e'},
 entry:{backgroundColor:'#f5f8f6',borderRadius:16,paddingHorizontal:14,borderWidth:1,borderColor:'#d3e2d9',paddingVertical:14,gap:10},
 field:{borderWidth:1,borderColor:'#adc6b9',padding:12,borderRadius:10,color:'#18352e'},
 photo:{width:'100%',height:210,resizeMode:'contain'}
})

import React,{useState,useEffect,useRef} from 'react'
import {SafeAreaView,KeyboardAvoidingView,StatusBar,ScrollView,View,Text,TextInput,Pressable,Platform,Alert,StyleSheet} from 'react-native'
import {translate} from './locale'
import {request} from './transport'
import Community from './Community'
import * as SecureStore from 'expo-secure-store'
import Constants from 'expo-constants'
import * as Notifications from 'expo-notifications'

const {origin}=require('./origin')
const fixed=origin(process.env.EXPO_PUBLIC_TWIN_ORIGIN)
const preview=process.env.EXPO_PUBLIC_TWIN_PREVIEW==='1'
let host=fixed
Notifications.setNotificationHandler({handleNotification:async()=>({
  shouldShowBanner:true,shouldShowList:true,shouldPlaySound:false,shouldSetBadge:false
})})

async function api(path,method='GET',body){
  if(!/^https:\/\/[a-z0-9.-]+(:\d+)?$/i.test(host||''))throw Error('Configure the HTTPS server origin before building.')
  const {response,payload}=await request(host+'/api/'+path,{method,credentials:'include',
    headers:{'Content-Type':'application/json','X-Twin':'web'},body:JSON.stringify(body)})
  if(!response.ok)throw Object.assign(Error(({401:'Sign in again. Check your password and code.',403:'Permission denied. Review your access settings.',409:'Data changed. Refresh and try again.',429:'Too many requests. Wait before retrying.',
    503:'Push delivery needs server configuration.'})[response.status]||'Request failed. Try again.'),{status:response.status})
  return payload
}

async function enable(){
  const projectId=Constants.easConfig?.projectId||Constants.expoConfig?.extra?.eas?.projectId
  if(!projectId)throw Error('Configure the Expo project and platform push credentials.')
  if(Platform.OS==='android')await Notifications.setNotificationChannelAsync('default',{
    name:'Activity',importance:Notifications.AndroidImportance.DEFAULT
  })
  if(!(await Notifications.requestPermissionsAsync()).granted)throw Error('Notifications are off in device settings.')
  const {data}=await Notifications.getExpoPushTokenAsync({projectId})
  await api('native-push','PUT',{address:data})
}

export default function App(){
  const [server,setServer]=useState(host)
  const [target,setTarget]=useState('')
  function connect(){
    const url=origin(target)
    if(!url)throw Error('Use an HTTPS address without a path.')
    Alert.alert('Trust this preview server?',url+' will receive your test credentials and data. Only use an operator-approved server and synthetic accounts.',[
      {text:'Cancel'},{text:'Use server',onPress:()=>{host=url;setServer(url);setTarget('')}}
    ])
  }
  const [lang,setLang]=useState(null)
  const [local,setLocal]=useState(null),[scratch,setScratch]=useState('')
  const t=key=>translate(lang,key)
  useEffect(()=>{
    SecureStore.getItemAsync('ui.language').then(value=>setLang(value||'en'),()=>setLang('en'))
  },[])
  const localKey='pocket.offline.v1'
  async function offline(){
    const copy=await SecureStore.getItemAsync(localKey)||''
    setLocal(copy);setScratch(copy)
  }
  function close(){
    setScratch('');setLocal(null);setStatus('')
  }
  const [name,setName]=useState(''),[password,setPassword]=useState(''),[code,setCode]=useState('')
  const [note,setNote]=useState(null),[text,setText]=useState(''),[other,setOther]=useState(null)
  const [status,setStatus]=useState(''),[busy,setBusy]=useState(false),[signed,setSigned]=useState(false)
  const apply=d=>{setNote(d);setText(d.body);setOther(null)}
  const pending=useRef(false)
  const run=fn=>async()=>{
    if(pending.current)return
    pending.current=true
    setBusy(true);setStatus('')
    try{await fn()}catch(e){
      if(e.status===401){setSigned(false);setPassword('');setCode('');setOther(null)}
      setStatus(e.message)
    }finally{pending.current=false;setBusy(false)}
  }
  async function refresh(){
    const d=await api('notebook')
    if(note&&note.notebook!==d.notebook)throw Error('Sign in with the original account or discard your changes.')
    if(note&&text!==note.body&&text!==d.body){
      if(note.revision!==d.revision)setOther(d)
      setStatus('Your edits are still on screen.')
    }else apply(d)
  }
  async function login(){
    await api('auth/login','POST',{name:name.trim(),password,code})
    setPassword('');setCode('')
    await refresh()
    setSigned(true)
  }
  async function save(base){
    try{
      apply(await api('notebook','PUT',{notebook:base.notebook,revision:base.revision,body:text}))
      setStatus('Private draft saved.')
    }catch(e){if(e.status!==409)throw e;await refresh()}
  }
  const backupKey='draft.'+note?.notebook
  async function backup(){
    if(text.length>400)throw Error('Use up to 400 characters for this secure device copy.')
    await SecureStore.setItemAsync(backupKey,JSON.stringify({revision:note.revision,body:text}))
    setStatus('Saved to this device. Remove this copy before sharing the device.')
  }
  async function recover(){
    const saved=JSON.parse(await SecureStore.getItemAsync(backupKey)||'null')
    if(!saved)throw Error('No saved device copy.')
    Alert.alert('Replace current edits?',saved.body,[{text:'Cancel'},{text:'Load copy',onPress:()=>{
      setText(saved.body)
      if(saved.revision!==note.revision)setOther(note)
    }}])
  }
  async function logout(){
    const [remote,local]=await Promise.allSettled([
      api('logout','POST',{}),SecureStore.deleteItemAsync(backupKey)
    ])
    setSigned(false);setName('');setPassword('');setCode('');setNote(null);setText('');setOther(null)
    const warnings=[]
    if(remote.status==='rejected')warnings.push('Could not confirm remote sign-out. Revoke this device from Safety on another device.')
    if(local.status==='rejected')warnings.push('The secure draft copy may still be on this device.')
    setStatus(warnings.join(' '))
  }
  function button(label,fn,primary=false){
    return <Pressable accessibilityRole="button" disabled={busy} onPress={run(fn)} style={({pressed})=>[s.button,primary&&s.primary,{opacity:(pressed||busy) ? .65:1}]}>
      <Text style={[s.action,primary&&{color:'white'}]}>{t(label)}</Text></Pressable>
  }
  return <SafeAreaView style={s.base}>
    <StatusBar barStyle="light-content" backgroundColor="#103631"/>
    <KeyboardAvoidingView style={{flex:1}} behavior={Platform.OS==='ios'?'padding':undefined}>
    <ScrollView contentContainerStyle={s.pad} keyboardShouldPersistTaps="handled" keyboardDismissMode="on-drag">
    <Text style={s.brand}>∞  TWINSTAGRAM POCKET</Text>
    <View style={s.languages}>{Object.entries({en:'English',kn:'ಕನ್ನಡ',hi:'हिन्दी'}).map(([id,label])=>
      <Pressable accessibilityRole="button" accessibilityState={{selected:lang===id}} key={id}
        disabled={!lang||busy} style={[s.chip,id===lang&&s.selected]}
        onPress={run(async()=>{setLang(id);await SecureStore.setItemAsync('ui.language',id)})}>
        <Text style={{color:id===lang?'#103631':'white',fontWeight:'600'}}>{label}</Text>
      </Pressable>)}</View>
    <Text accessibilityRole="header" style={s.title}>{t(local!==null?'Offline notebook':signed?'My space':'Welcome back')}</Text>
    {(busy||!!status)&&<Text style={{color:'white'}} accessibilityLiveRegion="polite">{t(busy?'Working…':status)}</Text>}
    {local!==null?<View style={s.card}>
      <Text>{t('Anyone using this device can open this note. It stays here after sign-out and never syncs.')}</Text>
      <TextInput multiline textAlignVertical="top" style={[s.field,{minHeight:180}]} accessibilityLabel={t('Message')}
        editable={!busy} value={scratch} onChangeText={value=>{setStatus('');setScratch(value)}} maxLength={400}/>
      <Text>{scratch.length}/400 · {scratch!==local?t('Unsaved edits'):local?t('Saved on device'):t('Draft')}</Text>
      {button('Save on device',async()=>{
        await SecureStore.setItemAsync(localKey,scratch)
        setLocal(scratch);setStatus('Saved on device')
      },true)}
      {button('Erase note',()=>Alert.alert(t('Erase note?'),'',[
        {text:t('Cancel'),style:'cancel'},{text:t('Erase note'),style:'destructive',onPress:run(async()=>{
          await SecureStore.deleteItemAsync(localKey);close()
        })}]))}
      {button('Back',()=>scratch===local?close():Alert.alert(t('Discard unsaved changes?'),'',[
        {text:t('Keep editing'),style:'cancel'},{text:t('Back'),onPress:close}]))}
    </View>:signed?<View style={s.card}>
      <Community t={t} api={api} host={host} busy={busy} run={run} owner={note.owner}>
      <Text>@{note.owner} · {t('Version')} {note.revision} · {t(text===note.body?'Saved':'Unsaved edits')}</Text>
      <TextInput accessibilityLabel={t('Message')} multiline editable={!busy} style={[s.field,{minHeight:148}]} maxLength={1200} value={text} onChangeText={setText}/>
      <Text>{t('Keep this screen open until you save. Publishing stays in Canvas.')}</Text>
      {other?<View><Text style={{color:'#145549'}}>Another device saved</Text><Text selectable>{other.body||'(empty draft)'}</Text>
        {button('Use server version',()=>apply(other))}
        {button('Replace with my edits',()=>save(other))}
      </View>:button('Save privately',()=>save(note),true)}
      {button('Refresh draft',refresh)}
      {button('Save secure device copy',backup)}
      {button('Recover device copy',recover)}
      {button('Erase device copy',async()=>{await SecureStore.deleteItemAsync(backupKey);setStatus('Device copy erased.')})}
      </Community>
      {button('Enable notifications',async()=>{await enable();setStatus('Notifications enabled.')})}
      {button('Disable notifications',async()=>{await api('native-push','DELETE');setStatus('Notifications disabled.')})}
      {button('Sign out',()=>text===note.body?logout():Alert.alert(t('Discard unsaved changes?'),'',[
        {text:t('Keep editing'),style:'cancel'},{text:t('Discard and sign out'),onPress:run(logout)}]))}
    </View>:<View style={s.card}>
      {server?<><Text selectable>{server}</Text>
      <Text>{t('Use your existing Twinstagram account.')}</Text>
      <TextInput style={s.field} autoCapitalize="none" autoCorrect={false} editable={!busy} accessibilityLabel={t('Handle')} placeholderTextColor="#52695e" placeholder={t('Handle')} value={name} onChangeText={setName}/>
      <TextInput style={s.field} secureTextEntry editable={!busy} accessibilityLabel={t('Password')} placeholderTextColor="#52695e" placeholder={t('Password')} value={password} onChangeText={setPassword}/>
      <TextInput style={s.field} editable={!busy} accessibilityLabel={t('Authenticator code if enabled')} placeholderTextColor="#52695e" placeholder={t('Authenticator code if enabled')} keyboardType="number-pad" value={code} onChangeText={setCode}/>
      {button('Sign in',login,true)}
      </>:preview?<><Text>Preview server · use a test account only</Text>
        <TextInput accessibilityLabel="Preview server" keyboardType="url" autoCorrect={false} autoCapitalize="none"
          style={s.field} value={target} onChangeText={setTarget} placeholder="https://beta.example.org"/>
        {button('Review server',connect,true)}
      </>:<Text>Online sign-in requires a configured server build.</Text>}
      {button('Offline notebook',offline)}
      {note&&button('Discard local edits',()=>{setNote(null);setText('');setOther(null)})}
    </View>}
  </ScrollView></KeyboardAvoidingView></SafeAreaView>
}

const s=StyleSheet.create({
  base:{flex:1,backgroundColor:'#103631'},pad:{padding:16,paddingTop:24+(Platform.OS==='android'?StatusBar.currentHeight||0:0),gap:16,width:'100%',maxWidth:760,alignSelf:'center'},
  languages:{flexDirection:'row',flexWrap:'wrap',gap:6},chip:{paddingHorizontal:16,minHeight:46,justifyContent:'center',borderRadius:24,backgroundColor:'#21534b'},
  selected:{backgroundColor:'#d8f598'},
  brand:{color:'#d8f598',fontWeight:'800',letterSpacing:1.5},title:{fontSize:34,fontWeight:'700',color:'white'},
  card:{backgroundColor:'white',padding:16,borderRadius:24,gap:10},
  field:{borderWidth:1,borderColor:'#b7cdc2',borderRadius:12,padding:12,fontSize:17,color:'#18352e'},
  primary:{backgroundColor:'#145549'},button:{backgroundColor:'#e5f2eb',borderRadius:14,padding:15,marginVertical:4},
  action:{color:'#145549',textAlign:'center',fontWeight:'600',fontSize:16}
})

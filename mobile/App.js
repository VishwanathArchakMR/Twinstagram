import React,{useState} from 'react'
import {SafeAreaView,ScrollView,View,Text,TextInput,Pressable,Platform,Alert,StyleSheet} from 'react-native'
import Constants from 'expo-constants'
import * as Notifications from 'expo-notifications'

const host=process.env.EXPO_PUBLIC_TWIN_ORIGIN
Notifications.setNotificationHandler({handleNotification:async()=>({
  shouldShowBanner:true,shouldShowList:true,shouldPlaySound:false,shouldSetBadge:false
})})

async function api(path,method='GET',body){
  if(!/^https:\/\/[a-z0-9.-]+(:\d+)?$/i.test(host||''))throw Error('Configure the HTTPS server origin before building.')
  const response=await fetch(host+'/api/'+path,{method,credentials:'include',
    headers:{'Content-Type':'application/json','X-Twin':'web'},body:JSON.stringify(body)})
  if(!response.ok)throw Object.assign(Error(({401:'Sign in again. Check your password and code.',409:'Draft changed on another device.',
    503:'Push delivery needs server configuration.'})[response.status]||'Request failed. Try again.'),{status:response.status})
  return response.json()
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
  const [name,setName]=useState(''),[password,setPassword]=useState(''),[code,setCode]=useState('')
  const [note,setNote]=useState(null),[text,setText]=useState(''),[other,setOther]=useState(null)
  const [status,setStatus]=useState(''),[busy,setBusy]=useState(false),[signed,setSigned]=useState(false)
  const apply=d=>{setNote(d);setText(d.body);setOther(null)}
  const run=fn=>async()=>{
    setBusy(true);setStatus('')
    try{await fn()}catch(e){
      if(e.status===401)setSigned(false)
      setStatus(e.message)
    }finally{setBusy(false)}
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
  async function logout(){
    await api('logout','POST',{})
    setSigned(false);setName('');setNote(null);setText('');setOther(null)
  }
  function button(label,fn){
    return <Pressable accessibilityRole="button" disabled={busy} onPress={run(fn)} style={s.button}>
      <Text style={s.action}>{label}</Text></Pressable>
  }
  return <SafeAreaView style={s.base}><ScrollView contentContainerStyle={s.pad} keyboardShouldPersistTaps="handled">
    <Text style={s.brand}>∞  TWINSTAGRAM POCKET</Text>
    <Text style={s.title}>{signed?'Private draft':'Welcome back'}</Text>
    <Text accessibilityLiveRegion="polite">{busy?'Working…':status}</Text>
    {signed?<View style={s.card}>
      <Text>@{note.owner} · Version {note.revision} · {text===note.body?'Saved':'Unsaved edits'}</Text>
      <TextInput accessibilityLabel="Message" multiline editable={!busy} style={[s.field,{minHeight:148}]} maxLength={1200} value={text} onChangeText={setText}/>
      <Text>Keep this screen open until you save. Publishing stays in Canvas.</Text>
      {other?<View><Text style={s.brand}>Another device saved</Text><Text selectable>{other.body||'(empty draft)'}</Text>
        {button('Use server version',()=>apply(other))}
        {button('Replace with my edits',()=>save(other))}
      </View>:button('Save privately',()=>save(note))}
      {button('Refresh draft',refresh)}
      {button('Enable notifications',async()=>{await enable();setStatus('Notifications enabled.')})}
      {button('Disable notifications',async()=>{await api('native-push','DELETE');setStatus('Notifications disabled.')})}
      {button('Sign out',()=>text===note.body?logout():Alert.alert('Discard unsaved changes?','',[
        {text:'Keep editing',style:'cancel'},{text:'Discard and sign out',onPress:run(logout)}]))}
    </View>:<View style={s.card}>
      <Text>Use your existing Twinstagram account.</Text>
      <TextInput style={s.field} autoCapitalize="none" autoCorrect={false} placeholder="Handle" value={name} onChangeText={setName}/>
      <TextInput style={s.field} secureTextEntry placeholder="Password" value={password} onChangeText={setPassword}/>
      <TextInput style={s.field} placeholder="Authenticator code if enabled" keyboardType="number-pad" value={code} onChangeText={setCode}/>
      {button('Sign in',login)}
      {note&&button('Discard local edits',()=>{setNote(null);setText('');setOther(null)})}
    </View>}
  </ScrollView></SafeAreaView>
}

const s=StyleSheet.create({
  base:{flex:1,backgroundColor:'#f5f6ef'},pad:{padding:22,paddingTop:50,gap:16},
  brand:{color:'#145549',fontWeight:'800',letterSpacing:1.5},title:{fontSize:34,fontWeight:'700',color:'#18352e'},
  card:{backgroundColor:'white',padding:20,borderRadius:20,gap:14},
  field:{borderWidth:1,borderColor:'#b7cdc2',borderRadius:12,padding:12,fontSize:17,color:'#18352e'},
  button:{backgroundColor:'#145549',borderRadius:14,padding:15,marginVertical:4},
  action:{color:'white',textAlign:'center',fontWeight:'600',fontSize:16}
})

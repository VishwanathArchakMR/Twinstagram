// Keep release and runtime validation identical, including in React Native.
function origin(value){
  const match=/^https:\/\/([a-z0-9.-]+)(?::([0-9]{1,5}))?\/?$/i.exec(String(value||'').trim())
  if(!match)return ''
  const domain=match[1].toLowerCase()
  const names=domain.split('.')
  if(domain.length>253||names.length<2||names.some(n=>!/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(n)))return ''
  if(!/^[a-z]{2,63}$/.test(names[names.length-1]))return ''
  const port=Number(match[2]||443)
  if(!port||port>65535)return ''
  return 'https://'+domain+(port===443?'':':'+port)
}
module.exports={origin}

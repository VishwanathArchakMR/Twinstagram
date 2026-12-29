const {origin}=require('./origin')
module.exports=({config})=>{
  const server=process.env.EXPO_PUBLIC_TWIN_ORIGIN
  if((server||process.env.TWIN_STORE_BUILD==='1')&&!origin(server)){
    throw new Error('Set EXPO_PUBLIC_TWIN_ORIGIN to a complete HTTPS origin with no path.')
  }
  if(process.env.EXPO_PUBLIC_TWIN_PREVIEW==='1'){
    if(process.env.TWIN_STORE_BUILD==='1')throw new Error('Disable preview mode for store builds.')
    return {...config,name:'Twinstagram Preview',
      android:{...config.android,package:config.android.package+'.preview'},
      ios:{...config.ios,bundleIdentifier:config.ios.bundleIdentifier+'.preview'}}
  }
  return config
}

const {origin}=require('./origin')
module.exports=({config})=>{
  const server=process.env.EXPO_PUBLIC_TWIN_ORIGIN
  if((server||process.env.TWIN_STORE_BUILD==='1')&&!origin(server)){
    throw new Error('Set EXPO_PUBLIC_TWIN_ORIGIN to a complete HTTPS origin with no path.')
  }
  return config
}

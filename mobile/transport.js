export async function request(url,options={},timeout=25000){
  const controller=new AbortController()
  const timer=setTimeout(()=>controller.abort(),timeout)
  try{
    const response=await fetch(url,{...options,signal:controller.signal})
    const payload=await response.json().catch(()=>null)
    if(controller.signal.aborted)throw Error('Timeout')
    if(response.ok&&payload===null)throw Error('Unexpected server response.')
    return {response,payload}
  }catch(error){
    if(controller.signal.aborted||error instanceof TypeError){
      if((options.method||'GET')!=='GET')throw Error('Connection interrupted. Refresh to check the result before trying again.')
      throw Error('Could not reach the server. Check your connection.')
    }
    throw error
  }finally{clearTimeout(timer)}
}

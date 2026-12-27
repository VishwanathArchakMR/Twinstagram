// One peer connection per other seat. The lower seat ID always makes the offer.
export function conference(room,api,error,controls){
  const el=id=>document.getElementById(id)
  const post=data=>api('conference/'+room.slice(2),data)
  const peers=new Map()
  let seat,media,config,heartbeat,joining=false,closed=false,observed=false,generation=0
  function drop(id){
    const peer=peers.get(id)
    peers.delete(id)
    peer.pc.close()
    peer.tile.remove()
  }
  function leave(){
    generation++
    clearInterval(heartbeat)
    if(seat)post({action:'leave',seat}).catch(()=>{})
    seat=null
    observed=joining=false
    for(const id of peers.keys())drop(id)
    media?.getTracks().forEach(track=>track.stop())
    media=null
    if(!closed){
      controls(null)
      el('local').srcObject=null
      el('local').hidden=el('hang').hidden=true
      el('voiceCall').disabled=el('videoCall').disabled=false
      el('calling').textContent=''
    }
  }
  async function join(video){
    if(joining||seat||closed)return
    const ticket=++generation
    joining=true
    el('voiceCall').disabled=el('videoCall').disabled=true
    el('hang').hidden=false
    el('calling').textContent='Joining circle call…'
    try{
      config=await api('chat/'+room+'/ice')
      if(ticket!==generation)return
      const stream=await navigator.mediaDevices.getUserMedia({audio:true,video})
      if(ticket!==generation){stream.getTracks().forEach(t=>t.stop());return}
      media=stream
      const result=await post({action:'join',video})
      if(ticket!==generation){await post({action:'leave',seat:result.seat});return}
      seat=result.seat
      joining=false
      el('local').srcObject=media
      el('local').hidden=!video
      controls(media)
      el('calling').textContent='In call · waiting for others'
      heartbeat=setInterval(()=>{
        const current=seat
        post({action:'heartbeat',seat}).catch(()=>{
          if(current===seat){leave();error(Error('Call ended. Rejoin to reconnect.'))}
        })
      },9000)
    }catch(e){
      if(ticket===generation){leave();error(Error('Cannot join. Check device permissions, other tabs and available seats.'))}
    }
  }
  function create(remote){
    const pc=new RTCPeerConnection(config)
    const tile=document.createElement('figure'),video=document.createElement('video')
    tile.dataset.owner=remote.owner
    const caption=document.createElement('figcaption')
    video.autoplay=video.playsInline=true
    video.controls=true
    caption.textContent='@'+remote.owner+' · connecting'
    tile.append(video,caption)
    el('participants').append(tile)
    const peer={pc,tile}
    peers.set(remote.id,peer)
    pc.ontrack=e=>{
      video.srcObject=e.streams[0]
      video.play().catch(()=>{video.controls=true})
    }
    pc.onconnectionstatechange=()=>{
      caption.textContent='@'+remote.owner+' · '+pc.connectionState
    }
    for(const track of media.getTracks())pc.addTrack(track,media)
    if(seat<remote.id&&remote.video&&!media.getVideoTracks().length)pc.addTransceiver('video',{direction:'recvonly'})
    return peer
  }
  async function exchange(remote,link){
    const target=remote.id,initiator=seat<target
    let peer=peers.get(target)
    if(!peer&&!initiator&&!link)return
    if(!peer)peer=create(remote)
    const {pc}=peer
    if(link&&!peer.received){
      peer.received=true
      await pc.setRemoteDescription({type:link.kind,sdp:link.sdp})
    }
    if(peer.sent||(!initiator&&!link))return
    peer.sent=true
    await pc.setLocalDescription()
    if(pc.iceGatheringState!=='complete')await new Promise(resolve=>{
      pc.onicegatheringstatechange=()=>{if(pc.iceGatheringState==='complete')resolve()}
      setTimeout(resolve,5000)
    })
    if(peers.get(target)===peer)await post({seat,target,action:pc.localDescription.type,sdp:pc.localDescription.sdp})
  }
  function sync({seats,links}){
    if(closed||joining)return
    if(!seat){
      el('calling').textContent=seats.length?'Circle call · '+seats.map(s=>'@'+s.owner).join(', '):''
      return
    }
    if(!seats.some(s=>s.id===seat)){
      if(observed)leave()
      return
    }
    observed=true
    el('calling').textContent='In call · '+seats.length+' / 4'
    for(const id of peers.keys())if(!seats.some(s=>s.id===id))drop(id)
    for(const remote of seats){
      if(remote.id===seat)continue
      exchange(remote,links.find(l=>l.sender===remote.id)).catch(()=>{
        if(peers.has(remote.id))error(Error('Connection failed. Leave and rejoin the call.'))
      })
    }
  }
  return {join,sync,leave,stop(){closed=true;leave()}}
}

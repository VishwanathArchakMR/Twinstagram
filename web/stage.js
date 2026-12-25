// A single colored triangle buffer feeds both the desktop camera and WebXR eyes.
const palette={Mint:[.41,.94,.72],Coral:[1,.5,.39],Sky:[.41,.77,1],Amber:[1,.8,.29]}
const dark=[.04,.15,.2],white=[.94,1,.98]
const point=i=>[i%5-2,Math.floor(i/5)-2]
function geometry(data){
  const out=[]
  function box(x,y,z,w,h,d,color,angle=0){
    const c=Math.cos(angle),s=Math.sin(angle)
    const v=Array.from({length:8},(_,i)=>{
      const a=(i&1?w:-w)/2,b=(i&2?h:-h)/2
      return [x+a*c-b*s,y+a*s+b*c,z+(i&4?d:-d)/2]
    })
    for(const [a,b,e,f,light] of [[4,5,7,6,.94],[0,1,3,2,.65],[2,3,7,6,1],[0,1,5,4,.55],[1,3,7,5,.74],[0,2,6,4,.82]]){
      const rgb=color.map(t=>t*light)
      for(const idx of [a,b,e,a,e,f])out.push(...v[idx],...rgb)
    }
  }
  box(0,-.15,0,5.2,.18,5.2,[.1,.36,.37])
  for(let i=0;i<25;i++){
    const [x,z]=point(i)
    const own=data.people.some(p=>p.current&&p.cell===i)
    box(x,-.03,z,.96,.08,.96,own?[.52,.86,.67]:i%2?[.23,.49,.49]:[.19,.43,.44])
    if(data.cards.some(c=>!c.archived&&c.cell===i)){
      box(x-.32,.18,z-.28,.04,.36,.04,white)
      box(x-.21,.35,z-.28,.26,.17,.04,palette.Amber)
    }
  }
  const slots=new Map()
  for(const p of data.people){
    const n=slots.get(p.cell)||0
    slots.set(p.cell,n+1)
    if(n>=4)continue
    const [u,v]=point(p.cell)
    const x=u+(n%2?.23:-.12),z=v+(n>1?-.25:.22)
    const color=palette[p.color],think=p.gesture==='Thinking'
    for(const side of [-1,1]){
      box(x+.08*side,.09,z,.12,.16,.17,dark)
      const raised=p.gesture==='Celebrate'||(p.gesture==='Wave'&&side===1)
      box(x+.205*side,raised?.43:.245,z,.085,.26,.11,color,side*(raised?-.6:.33))
    }
    box(x,.26,z,.29,.25,.23,color)
    box(x,.28,z+.121,.1,.045,.02,white)
    box(x,.53,z,.43,.31,.33,color,think?-.21:0)
    box(x,.53,z+.163,.35,.18,.04,dark)
    for(const side of [-1,1])box(x+side*.08,.54,z+.19,.044,think?.015:.062,.02,white)
    box(x,.72,z,.035,.11,.035,white)
    box(x,.79,z,.085,.085,.085,palette.Amber)
  }
  return new Float32Array(out)
}
function multiply(a,b){
  const out=new Float32Array(16)
  for(let col=0;col<4;col++)for(let row=0;row<4;row++)for(let k=0;k<4;k++){
    out[col*4+row]+=a[k*4+row]*b[col*4+k]
  }
  return out
}
export function createStage($,notice){
  const canvas=$('scene')
  const gl=canvas.getContext('webgl',{alpha:true,antialias:true})
  if(!gl)return null
  const program=gl.createProgram()
  function shader(type,source){
    const s=gl.createShader(type)
    gl.shaderSource(s,source)
    gl.compileShader(s)
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error('Shader unavailable')
    gl.attachShader(program,s)
  }
  shader(gl.VERTEX_SHADER,'attribute vec3 pos,col; uniform mat4 matrix; varying vec3 rgb; void main(){rgb=col;gl_Position=matrix*vec4(pos,1.);}')
  shader(gl.FRAGMENT_SHADER,'precision mediump float; varying vec3 rgb; void main(){gl_FragColor=vec4(rgb,1.);}')
  gl.linkProgram(program)
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))return null
  gl.useProgram(program)
  gl.enable(gl.DEPTH_TEST)
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer())
  for(const [name,offset] of [['pos',0],['col',12]]){
    const a=gl.getAttribLocation(program,name)
    gl.enableVertexAttribArray(a)
    gl.vertexAttribPointer(a,3,gl.FLOAT,false,24,offset)
  }
  const matrix=gl.getUniformLocation(program,'matrix')
  let angle=-.52,count=0,session=null
  function render(m){
    gl.uniformMatrix4fv(matrix,false,m)
    gl.drawArrays(gl.TRIANGLES,0,count)
  }
  function desktop(){
    if(session||canvas.hidden)return
    gl.bindFramebuffer(gl.FRAMEBUFFER,null)
    gl.viewport(0,0,canvas.width,canvas.height)
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
    const c=Math.cos(angle),s=Math.sin(angle)
    render(new Float32Array([.26*c,.215*s,.08*s,0, 0,.26,-.08,0, .26*s,-.215*c,-.08*c,0, 0,-.08,0,1]))
  }
  function draw(data){
    const vertices=geometry(data)
    count=vertices.length/6
    gl.bufferData(gl.ARRAY_BUFFER,vertices,gl.DYNAMIC_DRAW)
    desktop()
  }
  $('mode').hidden=false
  $('mode').onclick=()=>{
    canvas.hidden=$('camera').hidden=!canvas.hidden
    $('mode').textContent=canvas.hidden?'Show 3D':'Hide 3D'
    desktop()
  }
  $('left').onclick=()=>{angle-=.4;desktop()}
  $('right').onclick=()=>{angle+=.4;desktop()}
  async function enter(mode){
    if(session)return
    const xr=await navigator.xr.requestSession(mode)
    session=xr
    xr.addEventListener('end',()=>{session=null;desktop()})
    try{
      await gl.makeXRCompatible()
      const layer=new XRWebGLLayer(xr,gl)
      xr.updateRenderState({baseLayer:layer})
      const space=await xr.requestReferenceSpace('local')
      const model=new Float32Array([.24,0,0,0,0,.24,0,0,0,0,.24,0,0,-.42,-1.35,1])
      const frame=(_,f)=>{
        if(session!==xr)return
        xr.requestAnimationFrame(frame)
        const pose=f.getViewerPose(space)
        if(!pose)return
        gl.bindFramebuffer(gl.FRAMEBUFFER,layer.framebuffer)
        gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
        for(const eye of pose.views){
          const v=layer.getViewport(eye)
          gl.viewport(v.x,v.y,v.width,v.height)
          render(multiply(eye.projectionMatrix,multiply(eye.transform.inverse.matrix,model)))
        }
      }
      xr.requestAnimationFrame(frame)
    }catch(e){await xr.end();throw e}
  }
  if(navigator.xr)for(const id of ['ar','vr']){
    const mode='immersive-'+id
    navigator.xr.isSessionSupported(mode).then(ok=>{
      $(id).hidden=!ok
      $(id).onclick=()=>enter(mode).catch(()=>notice('Immersive view unavailable. Use the board below.'))
    }).catch(()=>{})
  }
  return {draw,immersive:()=>!!session,stop:()=>{session?.end();gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)}}
}

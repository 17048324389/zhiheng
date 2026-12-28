// 学衡 · 所有部件在本机生成。头部、眼睑、眉、下颌与衣领独立运动。
import * as T from './vendor/three.module.min.js'

export function mount(host){
 if(!host)return ()=>{}
 const canvas=document.createElement('canvas')
 let renderer
 try{
  renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:!matchMedia('(pointer: coarse)').matches,powerPreference:'low-power'})
 }catch{
  host.dataset.ready='unavailable'
  host.textContent='当前设备暂不支持 3D，可继续文字对话。'
  return ()=>{}
 }
 const scene=new T.Scene(),camera=new T.OrthographicCamera(-2,2,1.45,-1.95,.1,30)
 camera.position.set(0,0,7)
 const {PI,sin,cos}=Math, V=T.Vector3
 const skin=0xffbd91, hair=0x2a2132, navy=0x172645, white=0xfffafd, sea=0x08bfc8, blue=0x2454e8
 const materials=new Map(),sphere=new T.SphereGeometry(1,36,24)
 function group(parent,x=0,y=0,z=0){
  const g=new T.Group();g.position.set(x,y,z);parent.add(g);return g
 }
 function mesh(parent,geo,c,x=0,y=0,z=0){
  if(!materials.has(c))materials.set(c,new T.MeshStandardMaterial({color:c,roughness:c===hair?.46:.68}))
  const m=new T.Mesh(geo,materials.get(c));m.position.set(x,y,z);parent.add(m);return m
 }
 function oval(g,c,x,y,z,w,h,d,tilt=0){
  const m=mesh(g,sphere,c,x,y,z);m.scale.set(w,h,d);m.rotation.z=tilt;return m
 }
 function curve(g,c,points,r){
  const path=new T.CatmullRomCurve3(points.map(p=>new V(...p)))
  return mesh(g,new T.TubeGeometry(path,22,r,8,false),c)
 }
 function rim(g,c,x,y,z,r,t){
  return mesh(g,new T.TorusGeometry(r,t,10,52),c,x,y,z)
 }
 function light(c,str,x,y,z){
  const l=new T.DirectionalLight(c,str);l.position.set(x,y,z);scene.add(l)
 }
 scene.add(new T.HemisphereLight(0xfff8ff,0xffcabd,1.65))
 light(0xfff2de,1.85,-3,5,4)
 light(0xb1deff,1.1,4,1,2)
 light(0x9ffaff,3.4,2,3,-4)
 const body=group(scene),head=group(body),eyes=[],brows=[]
 // 运动外套、海蓝色连帽衫、双层耳机。
 oval(body,blue,0,-1.91,-.14,1.08,.77,.57)
 oval(body,skin,0,-1,0,.31,.5,.32)
 oval(body,0xd18468,0,-.87,.035,.32,.25,.32)
 oval(body,navy,0,-1.63,.34,.48,.49,.21)
 for(const s of [-1,1]){
  oval(body,white,s*.69,-1.94,.14,.48,.73,.43,s*.46)
  oval(body,0x1546b8,s*.38,-1.3,-.08,.56,.28,.48,s*.45)
  oval(body,blue,s*.36,-1.43,.31,.49,.22,.24,s*.65)
  curve(body,white,[[s*.34,-1.44,.56],[s*.33,-1.64,.63],[s*.36,-1.89,.6]],.022)
  oval(body,sea,s*.36,-1.86,.61,.038,.082,.034)
 }
 rim(body,0xffbf39,.73,-1.73,.58,.115,.023)
 curve(body,blue,[[.66,-1.77,.59],[.74,-1.63,.59],[.74,-1.77,.59],[.81,-1.77,.59]],.014)
 oval(head,hair,0,.16,-.22,1.01,1.1,.87)
 const face=new T.SphereGeometry(1,56,48),pos=face.attributes.position
 for(let i=0;i<pos.count;i++){
  const y=pos.getY(i)
  pos.setX(i,pos.getX(i)*(.942+.083*y-.19*Math.max(0,-y-.43)))
  pos.setZ(i,pos.getZ(i)*.865+.095*Math.max(0,-y))
 }
 face.computeVertexNormals()
 mesh(head,face,skin)
 curve(head,navy,[[-1,.02,0],[-.93,.76,-.09],[-.51,1.14,-.14],[0,1.24,-.14],[.57,1.1,-.13],[.95,.76,-.1],[1,.02,0]],.087)
 for(const s of [-1,1]){
  oval(head,0xf19a7d,s*.91,-.18,.07,.17,.24,.2)
  oval(head,navy,s*.969,-.1,.008,.17,.346,.345)
  oval(head,sea,s*1.05,-.085,.042,.142,.298,.3)
  oval(head,white,s*1.126,-.068,.065,.09,.222,.22)
  oval(head,hair,s*.806,.32,.23,.154,.52,.31,s*.16)
  // 柔和的腮红和雀斑沿脸的曲面排列。
  const blush=oval(head,0xf38f7d,s*.563,-.32,.662,.145,.069,.024)
  blush.rotation.y=s*.68;blush.rotation.x=.26
  for(const [x,y] of [[.48,-.266],[.544,-.242],[.603,-.258]]){
   const z=.865*Math.sqrt(1-y*y-(x/(.942+.083*y))**2)-.095*y
   oval(head,0xb75f4b,s*x,y,z+.005,.015,.014,.016)
  }
  const eye=group(head,s*.37,-.089,.81)
  eye.rotation.y=s*.31
  oval(eye,white,0,0,0,.157,.181,.064)
  const iris=group(eye,-s*.01,0,.049)
  oval(iris,0x39293a,0,0,0,.115,.156,.047)
  oval(iris,0xa05732,0,-.056,.017,.087,.087,.038)
  oval(iris,0x191628,0,.016,.047,.081,.113,.032)
  oval(iris,0xffffff,-.036,.072,.081,.037,.037,.012)
  oval(iris,0xffeecc,.046,-.054,.082,.014,.014,.008)
  curve(eye,hair,[[-.145,.057,.028],[-.096,.145,.043],[.01,.174,.046],[.113,.127,.038],[.153,.052,.022]],.017)
  eyes.push({eye,iris,s})
  const brow=group(head,s*.37,.196,.822)
  oval(brow,hair,0,0,0,.156,.035,.028,-s*.1)
  brows.push({brow,s})
  const ring=rim(head,navy,s*.378,-.082,.958,.285,.023)
  ring.scale.y=.94
  curve(head,navy,[[s*.662,-.04,.952],[s*.78,-.021,.73],[s*.961,.017,.22]],.022)
  oval(head,0xffcf69,s*.673,-.052,.956,.038,.029,.027)
 }
 curve(head,navy,[[-.11,-.07,.957],[0,-.039,1],[.11,-.07,.957]],.022)
 oval(head,0xf09a72,0,-.278,.864,.081,.055,.065)
 // 独立的下颌开合、唇角和舌面。
 const mouth=group(head,0,-.523,.805)
 const lips=curve(mouth,0x762f38,[[-.164,.043,-.024],[-.079,-.012,-.008],[0,-.021,0],[.079,-.012,-.008],[.164,.043,-.024]],.017)
 const jaw=group(mouth,0,-.017,0)
 oval(jaw,0x692837,0,-.036,.004,.131,.089,.021)
 oval(jaw,0xff8880,0,-.082,.021,.092,.031,.01)
 oval(jaw,white,0,.013,.021,.102,.021,.009)
 // 头发由独立的弧形发束构成，耳罩后方保留头带。
 oval(head,hair,0,.777,.25,.94,.46,.72)
 for(const [x,y,z,w,h,d,a] of [
  [-.69,.61,.55,.315,.389,.33,-.61],[-.35,.84,.756,.468,.285,.34,.13],
  [.428,.814,.642,.522,.376,.325,-.45],[.734,.615,.485,.289,.387,.279,.54],
  [-.232,.632,.79,.557,.219,.246,.44],[.244,.582,.807,.315,.179,.193,-.63],
  [-.5,.989,.361,.396,.227,.347,.24],[-.074,1.043,.415,.406,.267,.309,-.24],
  [.379,1.001,.478,.351,.211,.32,-.28]
 ])oval(head,hair,x,y,z,w,h,d,a)
 curve(head,hair,[[-.11,1.08,.44],[-.19,1.275,.418],[-.36,1.33,.37]],.037)
 oval(head,hair,-.36,1.33,.37,.037,.037,.037)
 curve(head,0x453044,[[-.57,.57,.98],[-.33,.651,1.028],[-.09,.788,1.046]],.014)
 curve(head,navy,[[.995,-.25,.224],[.924,-.5,.473],[.743,-.574,.745],[.505,-.579,.89]],.023)
 oval(head,navy,.47,-.578,.91,.112,.058,.067)
 oval(head,sea,.444,-.567,.972,.032,.013,.009)

 canvas.setAttribute('aria-label','学衡三维助教，左右拖动可转头，轻点打招呼')
 host.replaceChildren(canvas)
 const reduce=matchMedia('(prefers-reduced-motion: reduce)')
 const maxPixelRatio=()=>(window.innerWidth<500||(navigator.hardwareConcurrency||4)<=4)?1.5:2
 // 预留口型时间轴挂钩：后续后端返回 visemes 时可直接驱动下颌开合权重（0..1）
 let extViseme=null
 host.__setViseme=w=>{extViseme=(w===null||w===undefined)?null:T.MathUtils.clamp(Number(w)||0,0,1)}
 let x=0,y=0,last=0,greet=-5,visible=true,drag=false,disposed=false,frame,down=0
 const resize=()=>{
  const w=host.clientWidth,h=host.clientHeight
  if(!w||!h)return
  try{
   const mobile=matchMedia('(pointer: coarse)').matches
   renderer.setPixelRatio(Math.min(devicePixelRatio||1,maxPixelRatio(),mobile?Math.sqrt(150000/(w*h)):2))
   renderer.setSize(w,h,false)
   const half=Math.max(1.36,1.7*w/h)
   camera.left=-half;camera.right=half
   camera.top=half*h/w-.25;camera.bottom=-half*h/w-.25
   camera.updateProjectionMatrix()
  }catch{}
 }
 const ro=new ResizeObserver(resize);ro.observe(host);resize()
 const io=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting});io.observe(host)
 // 以人物为视线原点，近处灵敏，远处仍保留转头余量。
 function gazeAxis(delta,size,center,viewport){
  if(drag)return T.MathUtils.clamp(2*delta/size,-1,1)
  const edge=Math.max(size/2,delta<0?center:viewport-center)
  const scale=Math.max(size/2,edge*.24)
  return Math.atan(delta/scale)/Math.atan(edge/scale)
 }
 function look(e){
  if(disposed||document.hidden||host.closest('.folded'))return
  if(drag?e.target!==canvas:e.pointerType!=='mouse')return
  const b=canvas.getBoundingClientRect()
  if(!b.width||!b.height)return
  const cx=b.left+b.width/2,cy=b.top+b.height/2
  x=gazeAxis(e.clientX-cx,b.width,cx,innerWidth)
  y=gazeAxis(e.clientY-cy,b.height,cy,innerHeight)
 }
 function rest(){drag=false;x=y=0}
 function leave(e){if(!drag&&e.pointerType==='mouse')rest()}
 document.addEventListener('pointermove',look,{capture:true,passive:true})
 document.addEventListener('pointerleave',leave)
 window.addEventListener('blur',rest)
 canvas.onpointerdown=e=>{drag=true;down=e.clientX;try{canvas.setPointerCapture(e.pointerId)}catch{};look(e)}
 canvas.onpointerup=e=>{
  if(drag&&Math.abs(e.clientX-down)<6)greet=performance.now()/1000
  rest();if(e.pointerType==='mouse')look(e)
 }
 canvas.onpointercancel=rest
 function render(ms){
  if(disposed)return
  if(!canvas.isConnected){destroy();return}
  frame=requestAnimationFrame(render)
  if(document.hidden||!visible||!host.clientWidth||!host.clientHeight||host.closest('.folded'))return
  if(ms-last<(reduce.matches?110:host.closest('.voice-mode')?67:32))return
  last=ms
  const t=ms*.001,think=host.classList.contains('actor-thinking'),talk=host.classList.contains('talk')
  const wave=Math.max(0,1-(t-greet)/1.35),idle=reduce.matches?0:1
  const beat=t%4.9,blink=Math.max(.04,Math.min(1,Math.abs(beat-3.05)*10,Math.abs(beat-3.36)*12))
  body.position.y=idle*.016*sin(t*1.85)
  head.rotation.y+=(x*.58+(think?.22:.044*idle*sin(t*1.32))-.04-head.rotation.y)*.14
  head.rotation.x+=(y*.27+(think?-.13:.016*idle*cos(t*1.12))+.12*wave*sin((t-greet)*9.5)+(talk?.028*sin(t*4.8):0)-head.rotation.x)*.16
  head.rotation.z+=((think?-.095:.024*idle*cos(t*.92))-.034*x+wave*.1-head.rotation.z)*.12
  for(const {eye,iris,s} of eyes){
   eye.scale.y=blink*(1-.19*wave)
   iris.position.x=-s*.01+x*.026+(think?.02:0)
   iris.position.y=-y*.018+(think?.018:0)
  }
  for(const {brow,s} of brows){
   brow.position.y=.188+(think?s*.05:0)+wave*.055+(talk?.014*sin(t*8.5):0)
   brow.rotation.z=think?s*.17:-s*.032
  }
  const procTalk=talk?.24+.68*Math.abs(sin(13.5*t)*cos(5.4*t)):0
  const targetJaw=extViseme!==null?extViseme:Math.max(.01,procTalk,wave*.62)
  jaw.scale.y+=(targetJaw-jaw.scale.y)*.32
  jaw.visible=jaw.scale.y>.055
  lips.scale.x=think?.66:1+wave*.11
  lips.scale.y=think?.22:1+wave*.22
  renderer.render(scene,camera)
  if(!host.dataset.ready)host.dataset.ready='3d'
 }
 function destroy(){
  if(disposed)return
  disposed=true;cancelAnimationFrame(frame);ro.disconnect();io.disconnect()
  document.removeEventListener('pointermove',look,true)
  document.removeEventListener('pointerleave',leave)
  window.removeEventListener('blur',rest)
  delete host.__setViseme
  const geometries=new Set()
  scene.traverse(o=>{if(o.geometry)geometries.add(o.geometry)})
  geometries.forEach(g=>g.dispose());materials.forEach(m=>m.dispose())
  renderer.dispose()
 }
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();destroy();host.dataset.ready='unavailable';host.textContent='3D 暂不可用，可继续文字对话。'})
 frame=requestAnimationFrame(render)
 return destroy
}

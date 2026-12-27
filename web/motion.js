// 由浏览器按深度绘制考场，桌面和座位使用同一组投影坐标命中。
function classroom(){
 const canvas=$('room')
 if(!canvas)return
 const ctx=canvas.getContext('2d')
 if(!ctx)return
 const mq=window.matchMedia?matchMedia('(prefers-reduced-motion: reduce)'):{matches:false}
 let reduce=!!mq.matches
 let angle=-.54,pitch=.55,press=null,velocity=0,spots=[],selected=-1,last=0,phase=0,raf=0
 canvas.width=1200;canvas.height=880
 canvas.style.touchAction='none'
 const schedule=()=>{if(!raf&&canvas.isConnected)raf=requestAnimationFrame(draw)}
 if(mq.addEventListener)mq.addEventListener('change',e=>{reduce=e.matches;if(reduce){phase=0;velocity=0}schedule()})
 canvas.onpointerdown=e=>{
  if(e.pointerType==='mouse'&&e.button!==0)return
  try{canvas.setPointerCapture(e.pointerId)}catch{}
  press={id:e.pointerId,x:e.clientX,y:e.clientY,delta:0};velocity=0;schedule()
 }
 canvas.onpointermove=e=>{
  if(!press||press.id!==e.pointerId)return
  let dx=e.clientX-press.x,dy=e.clientY-press.y
  velocity=dx*.009;angle+=velocity;pitch=Math.min(.92,Math.max(.28,pitch+dy*.005))
  press.delta+=Math.abs(dx)+Math.abs(dy);press.x=e.clientX;press.y=e.clientY
  schedule()
 }
 const endPress=e=>{
  if(!press||press.id!==e.pointerId)return
  try{if(canvas.hasPointerCapture?.(e.pointerId))canvas.releasePointerCapture(e.pointerId)}catch{}
  if(e.type==='pointerup'&&press.delta<8){
   const r=canvas.getBoundingClientRect()
   if(r.width>0&&r.height>0){
    let x=(e.clientX-r.left)/r.width*600,y=(e.clientY-r.top)/r.height*440
    let near=spots.map(([a,b],i)=>[Math.hypot(a-x,b-y),i]).sort((a,b)=>a[0]-b[0])[0]
    if(near&&near[0]<42){
     selected=near[1]
     const seat=$('seat')
     if(seat)seat.textContent='已选 '+(Math.floor(selected/3)+1)+' 排 '+(selected%3+1)+' 座 · 祝你考试顺利'
    }
   }
  }
  press=null;schedule()
 }
 canvas.onpointerup=endPress
 canvas.onpointercancel=endPress
 function draw(t){
  raf=0
  if(!canvas.isConnected)return
  const moving=!!press||Math.abs(velocity)>0.0005
  if(!reduce||moving){
   if(t-last<(press?14:32)){schedule();return}
  }
  last=t
  if(!press){
   angle+=velocity
   velocity=reduce?0:velocity*.87
   if(!reduce)phase=t*.001
  }
  let a=reduce?angle:angle+.035*Math.sin(phase),c=Math.cos(a),s=Math.sin(a),v=Math.sin(pitch),h=Math.cos(pitch)
  let bob=reduce?0:Math.sin(phase*1.5)*3
  ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,600,440)
  let scale=.93
  const pt=(x,y,z)=>[300+(x*c-y*s)*scale,260+((x*s+y*c)*v-z*h)*scale+bob,(x*s+y*c)*h+z*v]
  function poly(points,color,line){
   ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fillStyle=color;ctx.fill()
   if(line){ctx.strokeStyle=line;ctx.lineWidth=1;ctx.stroke()}
  }
  function box(x,y,z,w,d,height,colors){
   const [top,left,right]=colors
   const bottom=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([i,j])=>pt(x+i*w/2,y+j*d/2,z))
   const up=bottom.map(([x,y])=>[x,y-height*h*scale])
   const side=(i,j,col)=>poly([bottom[i],bottom[j],up[j],up[i]],col)
   c>0?side(2,3,left):side(0,1,left)
   s>0?side(1,2,right):side(3,0,right)
   poly(up,top)
  }
  const white=['#ffffff','#ccddf7','#adc6f4'],wood=['#ffdc99','#f7ad5a','#dd833f'],blue=['#6394ff','#345ed9','#2843a8'],leg=['#89a9db','#6884bd','#465a98']
  ctx.save();ctx.shadowColor='#284aac44';ctx.shadowBlur=50;ctx.shadowOffsetY=27
  box(0,0,-23,404,329,18,blue);ctx.restore()
  box(0,0,-5,402,327,6,white)
  for(let i=-4;i<4;i++)for(let j=-3;j<3;j++)box(i*49+24.5,j*53+26.5,0,48,52,2,['#eaf2ff','#bdcdf4','#bdcdf4'])
  if(c>0){
   box(0,-158,0,402,10,144,['#fff','#c4dcff','#92afe7'])
   box(0,-149,40,251,10,94,white)
   box(0,-143,45,241,5,84,['#1d8689','#146368','#115356'])
   box(0,-138,39,251,16,5,wood)
   let [bx,by]=pt(-74,-139,87),[mx,my]=pt(-73,-139,87)
   ctx.save();ctx.transform(mx-bx,my-by,0,h*scale,bx,by);ctx.fillStyle='#e9fffa';ctx.font='bold 25px sans-serif';ctx.fillText('知 衡   /   考 场',0,0);ctx.restore()
   for(let i=0;i<3;i++)box(-69+i*12,-134,44,9,3,3,white)
   for(let i=0;i<12;i++){
    let j=i*Math.PI/6;box(159+Math.cos(j)*20,-148,98+Math.sin(j)*20,5,3,5,blue)
   }
   box(159,-147,100,3,3,14,leg);box(164,-147,99,12,3,3,leg)
  }
  if(s<0){
   box(-198,0,0,8,323,145,white)
   for(let i=-1;i<2;i++){
    box(-191,i*98,49,6,87,83,['white','white','#81cfff'])
    box(-187,i*98,49,4,5,83,white);box(-187,i*98,86,4,88,4,white)
    box(-185,i*98,44,15,93,6,white)
   }
  }
  spots=[]
  const desks=[]
  for(let j=0;j<3;j++)for(let i=0;i<3;i++){
   let x=(i-1)*112,y=j*83-67,id=j*3+i
   spots.push(pt(x,y,46))
   desks.push({depth:pt(x,y,0)[2],show:()=>{
    let lift=id==selected?(reduce?7:7+Math.sin(phase*3)*3):0
    for(let dx of [-27,27])for(let dy of [-14,14])box(x+dx,y+dy,2,5,5,39+lift,leg)
    box(x,y,34+lift,65,33,9,wood);box(x,y,43+lift,77,43,6,id==selected?['#4bf5ca','#0eae9a','#038f80']:wood)
    box(x-5,y,49+lift,22,29,1,white)
    for(let k=-1;k<2;k++)box(x-6,y+k*5,50+lift,14,1,1,leg)
    box(x+15,y,50+lift,3,21,2,blue)
   }})
   desks.push({depth:pt(x,y+32,0)[2],show:()=>{
    for(let dx of [-14,14])box(x+dx,y+35,2,5,6,29,leg)
    box(x,y+31,26,39,26,6,blue);box(x,y+44,28,39,5,24,blue)
   }})
  }
  desks.sort((a,b)=>a.depth-b.depth).forEach(d=>d.show())
  if(!reduce||press||Math.abs(velocity)>0.0005)schedule()
 }
 schedule()
}

// 按账号与知识点集合持久化图谱坐标：返回成绩复盘时直接还原已保存位置，避免漂移跳动
function readGraphPos(storageKey){
 if(!storageKey)return null
 try{
  const raw=localStorage.getItem(storageKey)
  if(!raw)return null
  const parsed=JSON.parse(raw)
  return parsed&&typeof parsed==='object'&&!Array.isArray(parsed)?parsed:null
 }catch{return null}
}
function writeGraphPos(storageKey,points){
 if(!storageKey)return
 try{
  const data={}
  points.forEach(p=>{data[p.key]=[Math.round(p.x*100)/100,Math.round(p.y*100)/100]})
  localStorage.setItem(storageKey,JSON.stringify(data))
 }catch{}
}
function clearGraphPos(storageKey){
 if(!storageKey)return
 try{localStorage.removeItem(storageKey)}catch{}
}

// 按视觉宽度（中文=2，ASCII=1）将节点名称限制在两行内，避免长词折行截断或溢出圆球
function charW(ch){return /[\u2e80-\u9fff\uf900-\ufaff\ufe30-\ufe4f\uff00-\uffef]/.test(ch)?2:1}
function visualLen(s){let w=0;for(const ch of s)w+=charW(ch);return w}
function clipVisual(s,maxW){
 let w=0,out=''
 for(const ch of s){
  const cw=charW(ch)
  if(w+cw>maxW)return out.trimEnd()+'…'
  out+=ch;w+=cw
 }
 return out
}
function formatGraphLabel(raw){
 const s=String(raw||'').replace(/\s+/g,' ').trim()
 if(!s)return ''
 const maxLine=8
 if(visualLen(s)<=maxLine)return s
 const tokens=s.split(/[ ·\-/、：:]+/).filter(Boolean)
 if(tokens.length>=2){
  let first=tokens[0],rest=tokens.slice(1).join(' ')
  if(visualLen(first)>maxLine){
   const camel=first.match(/^[A-Z]?[a-z]+(?=[A-Z])/)
   if(camel&&camel[0].length>=3&&camel[0].length<=maxLine){
    const l1=camel[0],l2=clipVisual(first.slice(l1.length)+' '+rest,maxLine)
    return l1+'\n'+l2
   }
   first=clipVisual(first,maxLine-1)
  }
  const l2=clipVisual(rest,maxLine)
  return l2?first+'\n'+l2:first
 }
 const clipped=visualLen(s)>maxLine*2?clipVisual(s,maxLine*2-2):s
 const target=Math.ceil(visualLen(clipped)/2)
 let w=0,cut=0
 for(const ch of clipped){
  const cw=charW(ch)
  if(w+cw>target&&cut>0)break
  w+=cw;cut+=ch.length
 }
 return clipped.slice(0,cut)+'\n'+clipped.slice(cut)
}

// 球形节点使用指针捕获，支持鼠标与触屏拖动、防误触、避碰排版与位置记忆。
function graph(center,labels,select,current,links=[],opts={}){
 const box=$('graph')
 if(!box)return
 const n=labels.length,storageKey=opts.storageKey||''
 const saved=readGraphPos(storageKey)
 const bw=box.clientWidth||360,bh=box.clientHeight||320
 const nodePx=Math.max(72,Math.min(94,Math.round(Math.min(bw*0.21,94))))
 const padX=Math.min(24,Math.max(12,50*nodePx/bw+3))
 const padY=Math.min(24,Math.max(13,50*nodePx/bh+3))
 const clampX=x=>Math.max(padX,Math.min(100-padX,x))
 const clampY=y=>Math.max(padY,Math.min(100-padY,y))
 const maxRx=Math.max(16,50-padX-1),maxRy=Math.max(18,50-padY-1)
 const rx=Math.min(35,maxRx),ry=Math.min(35,maxRy)

 const points=labels.map((label,i)=>{
  const angle=(n?2*Math.PI*i/n:0)-Math.PI/2
  const ringOffset=n>4?(i%2===0?1:0.92):1
  let x=50+rx*ringOffset*Math.cos(angle)
  let y=50+ry*ringOffset*Math.sin(angle)
  return {label,key:String(label),x:clampX(x),y:clampY(y),isSaved:false}
 })

 if(n>1){
  const minNodeDist=Math.min(29,Math.max(22,(nodePx/Math.min(bw,bh))*106))
  const minHubDist=Math.min(30,Math.max(23,(nodePx/Math.min(bw,bh))*108))
  for(let iter=0;iter<24;iter++){
   for(let i=0;i<n;i++){
    const a=points[i]
    let hdx=a.x-50,hdy=a.y-50,hd=Math.hypot(hdx,hdy)||0.01
    if(hd<minHubDist){
     const push=(minHubDist-hd)*0.45
     a.x+=hdx/hd*push;a.y+=hdy/hd*push
    }
    for(let j=i+1;j<n;j++){
     const b=points[j]
     let dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy)||0.01
     if(d<minNodeDist){
      const push=(minNodeDist-d)*0.35
      a.x-=dx/d*push;a.y-=dy/d*push
      b.x+=dx/d*push;b.y+=dy/d*push
     }
    }
    a.x=clampX(a.x);a.y=clampY(a.y)
   }
  }
 }

 // 已有记忆坐标时直接还原并限幅，跳过初始排斥计算以保证返回页面位置零漂移
 if(saved){
  points.forEach(p=>{
   const val=saved[p.key]
   if(Array.isArray(val)&&val.length===2&&Number.isFinite(val[0])&&Number.isFinite(val[1])){
    p.x=clampX(val[0]);p.y=clampY(val[1]);p.isSaved=true
   }
  })
 }

 points.push({label:center,key:'__hub__',x:50,y:50})
 box.style.touchAction='none'
 box.innerHTML=`<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">${labels.map(()=>'<path/>').join('')+links.map(()=>'<path class="related"/>').join('')}</svg>`
 const edges=box.querySelectorAll('path')
 function update(){
  const origin=points[n]
  links.forEach(([i,j],k)=>{
   const a=points[i],b=points[j]
   if(!a||!b||!edges[n+k])return
   edges[n+k].setAttribute('d',`M${a.x},${a.y} Q${(a.x+b.x)-50},${(a.y+b.y)-50} ${b.x},${b.y}`)
  })
  points.forEach((p,i)=>{
   p.el.style.left=p.x+'%';p.el.style.top=p.y+'%'
   if(i<n&&edges[i])edges[i].setAttribute('d',`M${origin.x},${origin.y} Q${(origin.x+p.x)/2+4},${(origin.y+p.y)/2-4} ${p.x},${p.y}`)
  })
 }

 points.forEach((p,i)=>{
  const b=document.createElement('button')
  b.type='button'
  b.className=i==n?'hub':'node'+(i==current?' picked':'')
  b.style.setProperty('--color',[212,166,265,192,34,331][i%6])
  b.style.touchAction='none'
  b.textContent=formatGraphLabel(p.label)
  b.title=String(p.label)
  b.setAttribute('aria-label',String(p.label))
  box.appendChild(b);p.el=b

  let drag=null,moved=false,suppressClick=false,suppressUntil=0
  const nodeBounds=()=>{
   const w=box.clientWidth||bw,h=box.clientHeight||bh
   const px=Math.max(padX,50*b.offsetWidth/w+2)
   const py=Math.max(padY,50*b.offsetHeight/h+2)
   return [px,py,w,h]
  }
  b.onpointerdown=e=>{
   if(e.pointerType==='mouse'&&e.button!==0)return
   try{b.setPointerCapture(e.pointerId)}catch{}
   moved=false;suppressClick=false;suppressUntil=0
   drag={id:e.pointerId,x:e.clientX,y:e.clientY,ox:p.x,oy:p.y}
  }
  b.onpointermove=e=>{
   if(!drag||drag.id!==e.pointerId)return
   const dx=e.clientX-drag.x,dy=e.clientY-drag.y
   if(!moved&&Math.hypot(dx,dy)>5)moved=true
   if(moved){
    const [px,py,w,h]=nodeBounds()
    p.x=Math.max(px,Math.min(100-px,drag.ox+dx*100/w))
    p.y=Math.max(py,Math.min(100-py,drag.oy+dy*100/h))
    update()
   }
  }
  // 拖拽结束后开启短暂防误触窗口，拦截紧随 pointerup 触发的合成 click（含触屏与 mouse detail=0）
  const endDrag=e=>{
   if(!drag||drag.id!==e.pointerId)return
   try{if(b.hasPointerCapture?.(e.pointerId))b.releasePointerCapture(e.pointerId)}catch{}
   const didMove=moved
   drag=null
   if(didMove){
    suppressClick=true
    suppressUntil=Date.now()+450
    if(storageKey&&i<n)writeGraphPos(storageKey,points.slice(0,n))
   }
  }
  b.onpointerup=endDrag
  b.onpointercancel=endDrag
  b.onkeydown=e=>{
   if(e.key==='Enter'||e.key===' '){suppressClick=false;suppressUntil=0}
  }
  b.onclick=e=>{
   if(suppressClick||Date.now()<suppressUntil){
    suppressClick=false;suppressUntil=0
    e.preventDefault();e.stopPropagation()
    return
   }
   if(i==n){toast(center);return}
   points.forEach(item=>item.el.classList.remove('picked'))
   b.classList.add('picked')
   select(i)
  }
 })
 update()
}

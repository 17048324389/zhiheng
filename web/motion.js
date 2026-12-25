// 由浏览器按深度绘制考场，桌面和座位使用同一组投影坐标命中。
function classroom(){
 const canvas=$('room'),ctx=canvas.getContext('2d'),reduce=matchMedia('(prefers-reduced-motion: reduce)').matches
 let angle=-.54,pitch=.55,press,velocity=0,spots=[],selected=-1,last=0,phase=0
 canvas.width=1200;canvas.height=880
 canvas.onpointerdown=e=>{
   canvas.setPointerCapture(e.pointerId);press={x:e.clientX,y:e.clientY,delta:0};velocity=0
 }
 canvas.onpointermove=e=>{
   if(!press)return
   let dx=e.clientX-press.x,dy=e.clientY-press.y
   velocity=dx*.009;angle+=velocity;pitch=Math.min(.92,Math.max(.28,pitch+dy*.005))
   press.delta+=Math.abs(dx)+Math.abs(dy);press.x=e.clientX;press.y=e.clientY
 }
 canvas.onpointerup=e=>{
   if(press?.delta<8){
    const r=canvas.getBoundingClientRect()
    let x=(e.clientX-r.left)/r.width*600,y=(e.clientY-r.top)/r.height*440
    let near=spots.map(([a,b],i)=>[Math.hypot(a-x,b-y),i]).sort((a,b)=>a[0]-b[0])[0]
    if(near&&near[0]<42){selected=near[1];$('seat').textContent='已选 '+(Math.floor(selected/3)+1)+' 排 '+(selected%3+1)+' 座 · 祝你考试顺利'}
   }
   press=null
 }
 canvas.onpointercancel=()=>{press=null}
 function draw(t){
 if(!canvas.isConnected)return
 requestAnimationFrame(draw)
 if(t-last<(press?14:32))return
 last=t
 if(!press){angle+=velocity;velocity*=.87;if(!reduce)phase=t*.001}
 let a=angle+.035*Math.sin(phase),c=Math.cos(a),s=Math.sin(a),v=Math.sin(pitch),h=Math.cos(pitch)
 ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,600,440)
 let scale=.93
 const pt=(x,y,z)=>[300+(x*c-y*s)*scale,260+((x*s+y*c)*v-z*h)*scale+Math.sin(phase*1.5)*3,(x*s+y*c)*h+z*v]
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
 let lift=id==selected?7+Math.sin(phase*3)*3:0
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
 }
 requestAnimationFrame(draw)
}

// 球形节点使用指针捕获，鼠标和触屏共享拖动逻辑。
function graph(center,labels,select,current,links=[]){
 const box=$('graph'),n=labels.length
 let points=labels.map((label,i)=>{
 let a=2*Math.PI*i/n-Math.PI/2
 return {label,x:50+34*Math.cos(a),y:50+34*Math.sin(a)}
 })
 points.push({label:center,x:50,y:50})
 box.innerHTML=`<svg viewBox="0 0 100 100" preserveAspectRatio="none">${labels.map(()=>'<path/>').join('')+links.map(()=>'<path class="related"/>').join('')}</svg>`
 const edges=box.querySelectorAll('path')
 function update(){
 const origin=points[n]
 links.forEach(([i,j],k)=>{
 const a=points[i],b=points[j]
 edges[n+k].setAttribute('d',`M${a.x},${a.y} Q${(a.x+b.x)-50},${(a.y+b.y)-50} ${b.x},${b.y}`)
 })
 points.forEach((p,i)=>{
 p.el.style.left=p.x+'%';p.el.style.top=p.y+'%'
 if(i<n)edges[i].setAttribute('d',`M${origin.x},${origin.y} Q${(origin.x+p.x)/2+4},${(origin.y+p.y)/2-4} ${p.x},${p.y}`)
 })
 }
 points.forEach((p,i)=>{
 const b=document.createElement('button')
 b.className=i==n?'hub':'node'+(i==current?' picked':'')
 b.style.setProperty('--color',[212,166,265,192,34,331][i%6])
 b.textContent=p.label.length>16?p.label.slice(0,15)+'…':p.label;b.title=p.label;if(/^[a-zA-Z]+ [^ ]+$/.test(p.label))b.textContent=b.textContent.replace(' ','\n')
 box.appendChild(b);p.el=b
 let drag,moved=false
 b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);moved=false;drag=[e.clientX,e.clientY,p.x,p.y]}
 b.onpointermove=e=>{
 if(!drag)return
 let dx=e.clientX-drag[0],dy=e.clientY-drag[1]
 if(Math.abs(dx)+Math.abs(dy)>5)moved=true
 if(moved){
 let x=50*b.offsetWidth/box.clientWidth,y=50*b.offsetHeight/box.clientHeight
 p.x=Math.max(x,Math.min(100-x,drag[2]+dx*100/box.clientWidth))
 p.y=Math.max(y,Math.min(100-y,drag[3]+dy*100/box.clientHeight))
 update()
 }
 }
 b.onpointerup=b.onpointercancel=()=>{drag=null}
 b.onclick=e=>{
 if(moved&&e.detail)return
 if(i==n){toast(center);return}
 points.forEach(p=>p.el.classList.remove('picked'));b.classList.add('picked');select(i)
 }
 })
 update()
}

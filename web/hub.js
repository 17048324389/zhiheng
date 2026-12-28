// 学衡只调用本地白名单操作，模型返回的文本不能执行代码或控制页面。
async function askAboutPaper(id){
 const origin=root.firstElementChild
 try{await Promise.all([refresh(),loadStudy()])}catch(e){return toast(e.message)}
 if(!origin?.isConnected)return
 const p=S.papers.find(p=>p.id===id&&p.result)
 if(!p)return toast('未找到已交的试卷')
 ensureActiveSession()
 let item=chatSessions.find(x=>x.paper===id)
 if(!item){
  item=makeTutorSession()
  item.title=p.title.slice(0,30);item.paper=id
  chatSessions.unshift(item)
 }
 item.updatedAt=Date.now();activeSessionId=item.id;chatTurns=item.turns
 chatDrawerOpen=false;saveTutorStore();assistantPage(false)
}
function commandTarget(text){
 const msg=text.replace(/[，。！、\s,.!]/g,'')
 if(!/^(?:你好)?(?:学衡)?(?:请|麻烦|你|帮我|给我|能不能|可以|带我|我要|我想)*(?:前往|跳转|打开|去|进入|切换|返回|回到|查看|带我到|导航)/.test(msg))return
 const pages=[
  ['考试时间安排',/时间安排|考试日程|考试安排/,schedule],
  ['回音壁',/回音壁|反馈/,wall],
  ['消息中心',/消息|通知/,showInbox],
  ['个性化',/个性化|主题|外观/,customize],
  ['学习空间',/学习空间|讲义|讲解视频/,()=>go(3)],
  ['成绩复盘',/复盘|成绩|图谱|错题/,()=>go(1)],
  ['考试大厅',/首页|主页|考试大厅|考试列表/,()=>go(0)],
  ['我的',/个人中心|个人信息|我的/,()=>go(4)]]
 return pages.find(([,re])=>re.test(msg))?.filter((_,i)=>i!==1)
}
function drillButton(i){
 const drill=getActiveSession()?.drills?.[i]
 return drill?btn('开始练习 · '+esc(drill.count)+' 题','runDrill('+i+',this)','primary drill'):''
}
function runDrill(i,el){
 const drill=getActiveSession()?.drills?.[i]
 if(!drill)return
 return busy(el,async()=>{
  const r=await api('remix',{paper:drill.paper,tag:drill.tag})
  if(el.isConnected)begin(r.qs,r.title)
 }).catch(e=>toast(e.message))
}
let micSession=null
// The Android activity transfers a private port only to its own main document.
let speechPort=null, voiceSeq=0, nativeRead=0
window.addEventListener('message',e=>{
 if(e.data!=='voice-1'||!e.ports?.[0]||window.top!==window||
    location.hostname!=='127.0.0.1'||e.source)return
 speechPort=e.ports[0]
 speechPort.onmessage=event=>{
  const {id,type,value}=JSON.parse(event.data)
  if(id===nativeRead){
   if(type==='speaking')setSpeechUI(true,'正在朗读…')
   else{nativeRead=0;setSpeechUI(false,value||'')}
   return
  }
  const r=micSession
  if(!r||r.id!==id)return
  if(type==='listening')setSpeechUI(false,'正在听，请说话。再点麦克风结束。')
  if(type==='error'){cancelMic();setSpeechUI(false,value);toast(value)}
  if(type==='partial'||type==='result'){
   const result=[{transcript:value.replace(/^(你好)?学[很横恒衡]/,'$1学衡')}]
   result.isFinal=type==='result'
   r.onresult({results:[result]})
  }
 }
})
function voicePost(id,op,text=''){speechPort.postMessage(JSON.stringify({id,op,text}))}
class PhoneRecognizer{
 constructor(){this.id=++voiceSeq}
 start(){setSpeechUI(false,'正在准备中文识别…');voicePost(this.id,'listen')}
 abort(){voicePost(this.id,'cancel')}
 stop(){voicePost(this.id,'finish');setSpeechUI(false,'正在识别…')}
}
function cancelMic(){
 const rec=micSession;micSession=null
 if(rec)try{rec.abort()}catch{}
 $('mic')?.classList.remove('listening')
}
function listenNow(){
 if(askPending)return toast('请先停止当前回答')
 if(micSession){micSession.stop();return}
 stopSpeech()
 const Recognizer=speechPort?PhoneRecognizer:(window.SpeechRecognition||window.webkitSpeechRecognition)
 if(!Recognizer){setSpeechUI(false,'浏览器不支持语音识别，请使用键盘听写。');return toast('可以使用键盘上的麦克风听写')}
 const epoch=chatEpoch,field=$('prompt')
 try{
  const rec=micSession=new Recognizer()
  rec.lang='zh-CN';rec.continuous=false;rec.interimResults=true
  const current=()=>rec===micSession&&epoch===chatEpoch&&field?.isConnected
  const prefix=field.value
  rec.onresult=e=>{
   if(!current())return
   field.value=(prefix+Array.from(e.results,r=>r[0].transcript).join('')).slice(0,500)
   autoSizePrompt(field)
   if(e.results[e.results.length-1].isFinal){
    cancelMic()
    if(/<unk>/i.test(field.value)){
     field.value=field.value.replace(/<unk>/gi,'').trim()
     autoSizePrompt(field)
     setSpeechUI(false,'有一段语音未识别，请检查文字后发送。')
    }else if(field.value.trim())ask($('askBtn'))
   }
  }
  rec.onerror=e=>{
   if(!current())return
   cancelMic()
   const msg=e.error==='not-allowed'?'请允许麦克风权限，或使用键盘听写。':'没有识别成功，请再试或使用键盘听写。'
   setSpeechUI(false,msg);toast(msg)
  }
  rec.onend=()=>{if(current()){cancelMic();setSpeechUI(false,'')}}
  $('mic').classList.add('listening');setSpeechUI(false,'正在听，请说话…');rec.start()
 }catch{cancelMic();toast('麦克风不可用，请使用键盘听写')}
}
function voiceMode(){
 const shell=$('tutorShell')
 if(!shell)return
 if(chatFolded)togglePortrait(shell.querySelector('.fold-portrait'))
 const on=shell.classList.toggle('voice-mode',!shell.classList.contains('voice-mode'))
 $('enlarge').textContent=on?'退出大屏':'放大对话'
 if(on){
  autoRead=true;document.querySelector('.speech-tools input').checked=true
  toggleTutorDrawer(false)
 }else{cancelMic();stopSpeech();setSpeechUI(false)}
 scrollChat(true)
}
async function enterVoice(){
 if(!$('tutorShell'))await go(2)
 if(!$('tutorShell')?.classList.contains('voice-mode'))voiceMode()
}
document.addEventListener('visibilitychange',()=>{if(document.hidden){cancelMic();stopSpeech();setSpeechUI(false)}})
function hubIcon(kind){
 const d={
  mic:'M9 5a3 3 0 016 0v6a3 3 0 01-6 0z M5 10v1a7 7 0 0014 0v-1M12 18v4M9 22h6',
  bell:'M5 10a7 7 0 0114 0c0 5 2 5 2 7H3c0-2 2-2 2-7M10 20a2.5 2.5 0 004 0',
  sliders:'M3 7h4m6 0h8M3 17h9m6 0h3M7 7a3 3 0 106 0a3 3 0 10-6 0M12 17a3 3 0 106 0a3 3 0 10-6 0'
 }[kind]
 return `<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`
}
function hubButtons(){
 return `<button id="customize" class="hub-btn" aria-label="个性化" title="个性化" onclick="customize()">${hubIcon('sliders')}</button><button class="hub-btn" id="inbox" aria-label="消息中心" title="消息中心" onclick="showInbox()">${hubIcon('bell')}<i id="unread" hidden></i></button>`
}
const palettes=[
 ['航海蓝','#2454e8','#08a99a','#f2f6fd'],
 ['松石绿','#00796b','#28a983','#eff8f5'],
 ['暮光紫','#7040be','#ad64c9','#f7f4fc'],
 ['陶土橙','#ac421c','#dc8950','#fff7f1']]
const accountKey=name=>'zh-'+name+':'+S.demo+':'+S.user
let pref={},inboxTimer,lastInbox=null
function navSlots(){
 const slots=Array.from(document.querySelectorAll('#root>nav button'),(_,i)=>i)
 if(Array.isArray(pref.slots)&&slots.length===pref.slots.length&&slots.every(i=>pref.slots.includes(i)))return pref.slots.slice()
 return slots
}
function swapSlot(pos,dir){
 const slots=navSlots()
 if(pos+dir<0||pos+dir>=slots.length)return
 const other=slots[pos+dir];slots[pos+dir]=slots[pos];slots[pos]=other
 changeLook('slots',slots)
}
function navEditor(){
 const buttons=document.querySelectorAll('#root>nav button'),slots=navSlots()
 return '<fieldset><legend>底栏顺序 · 点箭头移动</legend><div class="sort-nav">'+slots.map((id,pos)=>{
  const label=esc(buttons[id].textContent)
  return '<div><b>'+label+'</b><div>'+[-1,1].map(dir=>{
   const side=dir<0?'左':'右'
   return '<button aria-label="'+label+'向'+side+'移动" '+(slots[pos+dir]===undefined?'disabled':'')+' onclick="swapSlot('+pos+','+dir+')">'+(dir<0?'‹':'›')+'</button>'
  }).join('')+'</div></div>'
 }).join('')+'</div></fieldset>'
}
function applyTheme(){
 const [,base,accent,bg]=palettes[pref.color]||palettes[0]
 const style=document.body.style
 for(const [key,val] of Object.entries({'--b':base,'--teal':accent,'--bg':bg,'--b-soft':bg,'--b-hover':'color-mix(in srgb,'+base+' 84%,black)'}))style.setProperty(key,val)
 document.body.dataset.side=pref.left?'left':'right'
 document.body.dataset.high=pref.high?'yes':'no'
 const slots=navSlots()
 document.querySelectorAll('#root>nav button').forEach((el,i)=>el.style.order=slots.indexOf(i))
 document.querySelector('meta[name=theme-color]').content=base
}
function changeLook(key,value){
 pref[key]=value;writeStore(accountKey('theme'),JSON.stringify(pref));applyTheme();customize()
}
function dismissHub(){
 $('hubDialog')?.remove();$('tour')?.remove();$('faceDock')?.remove()
}
function resetHub(){
 clearInterval(inboxTimer);dismissHub();lastInbox=null;pref={};applyTheme()
}
function mountHub(hide){
 clearInterval(inboxTimer)
 if(!S?.user)return
 try{pref=JSON.parse(readStore(accountKey('theme')))||{}}catch{pref={}}
 applyTheme()
 if(hide||inPaper)return
 if(role==='student'&&!$('tutorShell')){
  root.insertAdjacentHTML('beforeend',`<button id="faceDock" aria-label="与学衡语音对话" title="与学衡语音对话" onclick="enterVoice()"><img alt="" src="/face.png"><span>${hubIcon('mic')}</span></button>`)
 }
 drawBadge()
 if(!lastInbox||Date.now()-lastInbox.time>15000)updateInbox()
 inboxTimer=setInterval(()=>{if(!document.hidden)updateInbox()},30000)
 if(!demo&&active===0&&!readStore(accountKey('guided'))&&document.querySelector('nav'))tourStep(0)
}
function panel(title,html){
 let d=$('hubDialog')
 if(!d){
  d=document.createElement('dialog');d.id='hubDialog';document.body.append(d)
  d.onclick=e=>{if(e.target===d)d.close()}
 }
 d.innerHTML=`<section><div class="between"><h2>${title}</h2><button aria-label="关闭" class="link" onclick="$('hubDialog').close()">✕</button></div>${html}</section>`
 if(!d.open)d.showModal()
}
function customize(){
 const toggle=(key,name,options)=>`<fieldset><legend>${name}</legend><div class="hub-choice">${options.map((v,i)=>`<button aria-pressed="${!!pref[key]===!!i}" onclick="changeLook('${key}',${i})">${v}</button>`).join('')}</div></fieldset>`
 panel('个性化',`<p>更改会即时保存在当前浏览器。</p>
 <fieldset><legend>主题颜色</legend><div class="hub-choice">${palettes.map(([name,base],i)=>`<button aria-pressed="${(pref.color||0)===i}" onclick="changeLook('color',${i})"><i style="background:${base}"></i>${name}</button>`).join('')}</div></fieldset>
 ${role==='student'?toggle('left','学衡悬浮入口',['右侧','左侧'])+toggle('high','悬浮位置',['靠下','靠上']):''}
 ${navEditor()}
 <div class="between"><button class="link" onclick="pref={};changeLook('color',0)">恢复默认</button><button class="primary" onclick="$('hubDialog').close();tourStep(0)">重看使用引导</button></div>`)
}
function drawBadge(){
 const b=$('unread');if(!b)return
 b.hidden=!lastInbox?.unread;b.textContent=Math.min(99,lastInbox?.unread||0)
}
async function updateInbox(){
 const user=S?.user
 try{
  const r=await api('inbox')
  if(user!==S?.user)return
  lastInbox={...r,time:Date.now()};drawBadge();return r
 }catch{return null}
}
async function showInbox(){
 panel('消息中心','<p>正在获取消息…</p>')
 const d=$('hubDialog'),r=await updateInbox()
 if(!d?.open||!d.textContent.includes('消息中心'))return
 if(!r)return panel('消息中心',btn('重新加载','showInbox()'))
 panel('消息中心',`<div class="between"><small>最近消息 · ${r.unread} 条未读</small>${btn('全部已读','readNotices()','link')}</div>
 ${r.items.map(n=>`<article class="notice ${n.seen?'':'fresh'}"><b>${esc(n.kind)}</b><small>${esc(n.stamp)}</small><p>${esc(n.body)}</p>
 ${n.kind==='回音壁有新回复'?btn('查看回音壁','wall()','link'):n.kind==='视频已生成'?btn('去学习空间','go(3)','link'):n.kind==='安全提醒'?btn('退出其他会话','endOtherSessions()','link'):''}</article>`).join('')||'<p>暂时没有消息</p>'}`)
}
async function readNotices(){
 try{await api('read-inbox',{until:lastInbox?.items[0]?.id||0});await showInbox()}catch(e){toast(e.message)}
}
async function endOtherSessions(){
 if(!confirm('退出此账号在其他浏览器或设备上的登录会话？'))return
 try{await api('end-others');$('hubDialog')?.close();toast('已退出其他会话')}catch(e){toast(e.message)}
}
function finishTour(){
 writeStore(accountKey('guided'),'yes');$('tour')?.remove()
}
function tourStep(i){
 $('tour')?.remove()
 const navHelp={
  student:['从这里查看待考安排、继续作答，或从最近成绩向学衡提问。','查看成绩和错题图谱，选择薄弱知识点重新练习。','输入“总结最近的错题，重组一套卷子”，再点开始练习。','按知识点查看讲义、思维导图和讲解视频。','管理个人资料、考试日程和回音壁。'],
  teacher:['查看已发布试卷和定时考试。','编辑或导入题目，选班级发布考试。','查看各班成绩与通过情况。','编辑资料或前往回音壁。'],
  admin:['了解平台运行情况。','维护账号和班级。','阅读并回复反馈。','管理个人资料。']
 }
 const steps=Array.from(document.querySelectorAll('#root > nav button'),(el,j)=>[el,el.textContent,navHelp[role][j]])
 if($('faceDock'))steps.push([$('faceDock'),'语音学衡','点头像放大数字人，再点麦克风开始说话。'])
 steps.push([$('customize'),'个性化','可以换颜色、调整按钮位置，也可以随时重看引导。'],[$('inbox'),'消息中心','查看登录提醒、回音壁回复和视频生成进度。'])
 if(!steps[i]?.[0])return finishTour()
 const [el,title,text]=steps[i]
 const layer=document.createElement('div');layer.id='tour'
 layer.innerHTML=`<div class="focus-ring"></div><section role="dialog" aria-label="使用引导"><small>认识知衡　${i+1} / ${steps.length}</small><h2>${esc(title)}</h2><p>${text}</p><div class="between">${btn('跳过','finishTour()','link')}${i?btn('上一步','tourStep('+(i-1)+')','link'):''}${btn(i===steps.length-1?'开始使用':'下一步','tourStep('+(i+1)+')')}</div></section>`
 document.body.append(layer)
 const rect=el.getBoundingClientRect(),box=layer.querySelector('section')
 Object.assign(layer.firstChild.style,{left:rect.left-3+'px',top:rect.top-3+'px',width:rect.width+6+'px',height:rect.height+6+'px'})
 const above=rect.top>innerHeight/2
 box.classList.toggle('above',above)
 const x=rect.left+rect.width/2,left=Math.max(10,Math.min(innerWidth-box.offsetWidth-10,x-box.offsetWidth/2))
 box.style.left=left+'px';box.style.setProperty('--tip',Math.min(box.offsetWidth-18,Math.max(18,x-left))+'px')
 box.style[above?'bottom':'top']=(above?innerHeight-rect.top:rect.bottom)+18+'px'
 box.querySelector('button').focus({preventScroll:true})
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'){if($('tour'))finishTour();else if($('tutorShell')?.classList.contains('voice-mode'))voiceMode()}})

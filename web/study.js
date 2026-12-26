const key=()=>'exam-'+S.demo+'-'+S.user+'-'+pid+'-'+JSON.stringify(Q.map(q=>q.title))
const recapMapKey=subset=>`zh-graph-v1:${S.demo}:${S.user}:recap:${subset.map(g=>g.tag).join('|')}`
const mindMapKey=tag=>`zh-graph-v1:${S.demo}:${S.user}:mindmap:${tag}`
const isSafeHttps=u=>typeof u==='string'&&u.startsWith('https://')
const VIDEO_STATUS={
 submitted:['已提交','badge-info'],
 queued:['排队中','badge-info'],
 running:['生成中','badge-warn'],
 unavailable:['暂无可播放地址，请稍后查询原任务','badge-warn'],
 succeeded:['已完成','badge-ok'],
 failed:['失败，可重试','badge-err'],
 expired:['已过期，可重新生成','badge-err'],
 cancelled:['已取消，可重新生成','badge-warn'],
 canceled:['已取消，可重新生成','badge-warn']
}
const botMarkup=`<div class="orbit"></div><div class="bot"><i></i><div class="visor"><b></b><b></b><em></em></div></div>`

function readStore(k){try{return localStorage.getItem(k)}catch{return null}}
function writeStore(k,v){try{localStorage.setItem(k,v)}catch{}}
function removeStore(k){try{localStorage.removeItem(k)}catch{}}
function statusCard(kind,title,detail='',actionHtml=''){
 const icon=kind==='loading'?'<span class="spinner" aria-hidden="true"></span>':''
 return `<div class="status-card status-${kind}" role="${kind==='error'?'alert':'status'}">${icon}<div><b>${esc(title)}</b>${detail?`<p class="muted">${esc(detail)}</p>`:''}${actionHtml?`<div class="retry-row">${actionHtml}</div>`:''}</div></div>`
}
function stopSpeech(){
 try{if(window.speechSynthesis&&(speechSynthesis.speaking||speechSynthesis.pending))speechSynthesis.cancel()}catch{}
}

let restoredDraft=false,submitting=false,studyError=null,lessonReqId=0,lessonError=null,materialBusy=false,movieBusy=false,videoState=null,videoError=null,askPending=false,lastAsked=''
function back(){go(training?1:0)}
function paperHeading(){return `<div class="exam-header">${btn('← 返回','back()','link')}<b>${training?esc(training):esc(S.papers.find(p=>p.id==pid)?.title||'试卷')}</b></div>`}

async function openPaper(id,direct=false){
 training=null;submitting=false;restoredDraft=false
 if(native&&!direct){location.href='examapp://paper/'+id;return}
 pid=id
 frame(`<div class="narrow stack">${paperHeading()}${statusCard('loading','正在加载试卷…','请稍候，正在读取题目与答题状态。')}</div>`,active,true)
 const view=root.firstElementChild
 try{
  const data=await api('paper',{id})
  if(pid!==id||training!==null||!view?.isConnected)return
  R=data;Q=R.qs
  if(R.answers||role!='student')return review()
  let saved=null
  try{
   const parsed=JSON.parse(readStore(key())||'null')
   if(Array.isArray(parsed)&&parsed.length===Q.length&&parsed.every(v=>v===null||(Number.isInteger(v)&&v>=0&&v<4)))saved=parsed
  }catch{}
  A=saved||Q.map(()=>null)
  restoredDraft=!!saved&&A.some(v=>v!==null)
  index=Math.max(0,A.indexOf(null))
  question()
 }catch(e){
  if(pid!==id||!view?.isConnected)return
  frame(`<div class="narrow stack">${paperHeading()}${statusCard('error','试卷加载失败',e.message||'请检查网络或服务状态后重试。',btn('重试','openPaper('+id+',true)','primary')+btn('返回','back()',''))}</div>`,active,true)
 }
}
function question(errMsg=''){
 const q=Q[index],num=A.filter(a=>a!==null).length,left=Q.length-num,pct=Q.length?Math.round(num*100/Q.length):0
 const actionBtns=index<Q.length-1
  ?btn('下一题 →','index++;question()','primary')
  :`<button id="submitExamBtn" class="primary" ${submitting?'disabled':''} onclick="submitExam(this)">${submitting?'正在提交…':training?'提交练习':'提交试卷'}</button>`
 frame(`<div class="narrow stack">${paperHeading()}
 ${!training&&restoredDraft?`<div class="draft-banner" role="status">已恢复本机答题草稿（已答 ${num} / ${Q.length} 题），交卷后自动清除。</div>`:''}
 ${errMsg?statusCard('error','提交失败',errMsg,'请检查网络后再次点击提交，当前作答已保留。'):''}
 <div class="card">
  <div class="between wrap"><span class="pill">单选题　${index+1} / ${Q.length}</span><small>${training?'已练习':'本机已保存'} ${num} / ${Q.length} 题</small></div>
  <progress max="${Q.length}" value="${num}"></progress>
  <div class="exam-progress-meta"><span>已答 ${num} 题</span><span>剩余 ${left} 题 · 完成度 ${pct}%</span></div>
  <h2>${esc(q.title)}</h2>
  ${q.options.map((o,i)=>btn('<b>'+letters[i]+'</b><span>'+esc(o)+'</span>','choose('+i+')','choice '+(A[index]===i?'sel':''))).join('')}
  <div class="exam-actions">${index?btn('上一题','index--;question()',''):'<span></span>'}${actionBtns}</div>
 </div>
 <div class="card"><h3>答题卡</h3><div class="answer-grid">${Q.map((_,i)=>`<button type="button" class="answer-btn${A[i]!==null?' done':''}${index==i?' curr':''}" aria-label="第 ${i+1} 题${A[i]!==null?'，已答':'，未答'}" onclick="index=${i};question()">${i+1}</button>`).join('')}</div></div></div>`,active,true)
}
function choose(i){
 if(submitting)return
 A[index]=i
 if(!training)writeStore(key(),JSON.stringify(A))
 question()
}
async function submitExam(el){
 if(submitting)return
 if(A.includes(null)){index=A.indexOf(null);question();return toast('请先完成剩余题目')}
 if(!training&&!confirm('确认交卷？提交后无法修改。'))return
 submitting=true
 const btnEl=el||$('submitExamBtn'),old=btnEl?btnEl.innerHTML:''
 if(btnEl){btnEl.disabled=true;btnEl.textContent='正在提交…'}
 try{
  if(training){
   const items=Q.map((q,i)=>({tag:q.tag,correct:q.answer===A[i]}))
   await api('record',{items})
   const wrong=items.filter(x=>!x.correct).length
   R={answers:A,wrong,score:Math.round(100*(Q.length-wrong)/Q.length)}
   submitting=false
   return review()
  }
  await api('submit',{id:pid,answers:A})
  removeStore(key());restoredDraft=false;submitting=false
  await openPaper(pid,true)
 }catch(e){
  submitting=false
  if(btnEl&&btnEl.isConnected){btnEl.disabled=false;btnEl.innerHTML=old}
  toast(e.message||'提交失败，请重试')
  question(e.message||'提交失败，请稍后重试')
 }
}
function review(){
 const complete=!!R.answers
 let html=Q.map((q,i)=>{
  const ans=complete?R.answers[i]:null
  return `<div class="card"><span class="pill">${esc(q.tag)}</span><h3>${i+1}. ${esc(q.title)}</h3>
  ${q.options.map((o,j)=>`<p class="${j==q.answer?'good':ans==j?'bad':''}">${letters[j]}. ${esc(o)}</p>`).join('')}
  <div class="note">${complete?'学生答案 '+(letters[ans]||'-')+'　':''}正确答案 ${letters[q.answer]}<br>${esc(q.why)}</div></div>`
 }).join('')
 if(complete&&role=='student'){
  html=stats([['成绩',R.score+' 分'],['正确',Q.length-R.wrong+' 题'],['错题',R.wrong+' 题']])+`<div class="row wrap">${R.wrong?btn('重做本次错题','redoThis()'):''}${btn('知识图谱','go(1)','')+btn('学习空间','go(3)','')}</div>`+html
 }
 if(complete)html+=btn(native?'复制复习笔记':'下载复习笔记','notes()','wide')
 frame(`<div class="narrow stack">${paperHeading()}${training?'<small>练习记录独立保存，不改变考试分数。</small>':''}${html}</div>`,role=='student'?1:0,inPaper)
}
async function notes(){
 const title=training||S.papers.find(p=>p.id==pid)?.title||'试卷'
 const text=[title+' · '+R.score+' 分','复习重点',...Q.map(q=>q.tag),'逐题对照',...Q.map((q,i)=>
  (i+1)+'. '+q.title+'\n我的选择：'+(q.options[R.answers[i]]||'')+'\n正确答案：'+q.options[q.answer]+'\n'+q.why),
  $('coach')?.textContent||''].join('\n\n')
 if(native){
  const node=document.createElement('textarea');node.value=text;root.append(node);node.select()
  if(document.execCommand('copy')){node.remove();toast('已复制到剪贴板')}else{node.scrollIntoView();toast('请长按复制')}
  return
 }
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob(['\uFEFF',text],{type:'text/plain;charset=utf-8'}))
 a.download=title+'-复习笔记.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}

async function loadStudy(){
 try{
  const data=await api('study')
  groups=data.groups||[];records=data.history||{};studyError=null
  if(focusTopic>=groups.length)focusTopic=0
 }catch(e){
  studyError=e.message||'学习数据加载失败，请重试。'
 }
}
async function retryLoadStudy(tab){
 frame(`<div class="narrow stack">${statusCard('loading','正在重新加载学习数据…')}</div>`,tab)
 const view=root.firstElementChild
 await loadStudy()
 if(!view?.isConnected)return
 ;[null,recap,assistantPage,space][tab]?.()
}
function begin(qs,label){
 if(!qs.length)return toast('没有需要重做的题')
 submitting=false;restoredDraft=false
 training=label;Q=qs;index=0;A=qs.map(()=>null);question()
}
function redoThis(){begin(Q.filter((q,i)=>R.answers[i]!=q.answer),'本次错题重做')}
function retry(i=-1){
 if(!groups.length)return toast('没有需要重做的题')
 begin((i<0?groups:[groups[i]]).flatMap(g=>g.items.map(a=>a.q)).slice(0,300),'错题重做')
}
async function variant(el,i=-1){
 if(S.models.chat&&!confirm('发送错题及练习情况给文本模型生成新题，可能产生费用。继续吗？'))return
 await busy(el,async()=>{
  const r=await api('practice',{tag:groups[i]?.tag||'',ai:S.models.chat})
  if(!el.isConnected)return
  if(!r.qs?.length)return toast('暂未生成可用练习题，请重试')
  begin(r.qs,S.models.chat?'AI 专项重练':'本地巩固练习')
 },'正在组题…')
}
const variantLabel=()=>S.models.chat?'AI 出题重练':'本地巩固练习'
function getRecapSubset(){
 const start=Math.floor(focusTopic/6)*6
 return {start,subset:groups.slice(start,start+6)}
}
function recap(){
 if(studyError)return frame(`<div class="narrow stack"><h1>成绩复盘</h1>${statusCard('error','复盘数据加载失败',studyError,btn('重试','retryLoadStudy(1)','primary'))}</div>`,1)
 const done=S.papers.filter(p=>p.result)
 const n=groups.reduce((s,g)=>s+g.items.length,0)
 const totalPages=Math.max(1,Math.ceil(groups.length/6)),currPage=Math.floor(focusTopic/6)+1
 frame(`<div class="narrow stack"><h1>成绩复盘</h1>
 ${stats([['已完成',done.length],['历史错题',n],['知识点',groups.length]])}
 ${n?`<div class="row wrap">${btn('错题重做','retry()')+btn(variantLabel(),'variant(this)','')}</div>
 <div class="graph-toolbar"><h2>错题知识图谱</h2><div class="row">${totalPages>1?`<span class="graph-meta">第 ${currPage} / ${totalPages} 组</span>`:''}${btn('重置位置','resetMap()','link')}</div></div>
 <div class="mapbox graph-stage"><div id="graph"></div><div class="graphhint">拖动或点选小球 · 青线表示同卷错题 · 位置自动保存</div></div>
 <div id="focus"></div>
 <div class="row wrap" id="topics">${groups.map((g,i)=>btn(esc(g.tag),'selectTopic('+i+')','chip')).join('')}</div>
 <small>${S.models.chat?'AI 按重练正确率与错题数优先覆盖薄弱知识点。':'当前为本地练习，配置文本模型后可按薄弱点生成 AI 变式题。'}</small>`:empty(done.length?'暂无错题，继续保持！':'交卷后会在这里生成你的知识图谱。')}
 <h2>考试记录</h2><div class="grid">${done.map(paperTile).join('')}</div></div>`,1)
 if(n)renderMap()
}
function renderMap(){
 const {start,subset}=getRecapSubset(),links=[]
 subset.forEach((g,i)=>subset.slice(i+1).forEach((h,k)=>{
  if(g.items.some(x=>h.items.some(y=>x.paper==y.paper)))links.push([i,i+1+k])
 }))
 graph('错题图谱',subset.map(g=>g.tag),i=>selectTopic(i+start),focusTopic-start,links,{storageKey:recapMapKey(subset)})
 updateFocus()
}
function resetMap(){
 const {subset}=getRecapSubset()
 clearGraphPos(recapMapKey(subset))
 renderMap()
 toast('已重置图谱位置')
}
function selectTopic(i){
 const page=Math.floor(focusTopic/6)
 focusTopic=i
 if(Math.floor(i/6)!=page)return renderMap()
 document.querySelectorAll('#graph .node').forEach((n,j)=>n.classList.toggle('picked',i%6==j))
 updateFocus()
}
function updateFocus(){
 const g=groups[focusTopic]
 if(!g)return
 const r=records[g.tag]
 $('focus').innerHTML=`<div class="card"><div class="between wrap"><h3>${esc(g.tag)}</h3><span class="pill">${g.items.length} 道错题</span></div>
 <p>${esc(g.items[0].q.why)}</p><small>重练答对 ${r?.correct||0} / ${r?.attempts||0} 题</small>
 <div class="row wrap">${btn('学习此知识点','detail('+focusTopic+')','link')+btn('重做','retry('+focusTopic+')','link')}</div></div>`
 document.querySelectorAll('.chip').forEach((b,i)=>b.classList.toggle('sel',focusTopic==i))
}

function space(){
 if(studyError)return frame(`<div class="narrow stack"><h1>学习空间</h1>${statusCard('error','学习空间加载失败',studyError,btn('重试','retryLoadStudy(3)','primary'))}</div>`,3)
 frame(`<div class="narrow stack"><h1>学习空间</h1><p class="muted">按历史错题归类，选择一个知识点开始复习。</p>
 ${groups.map((g,i)=>`<button class="topicCard" onclick="detail(${i})"><span class="ico">${String(i+1).padStart(2,'0')}</span><div><h3>${esc(g.tag)}</h3><small>${g.items.length} 道错题 · 讲义 / 讲解视频 / 思维导图</small></div><b>›</b></button>`).join('')||empty('还没有错题。完成考试后，错题会自动归入学习空间。')}</div>`,3)
}

let resource=null,topicTab=0
async function detail(i,ai=false){
 if(!groups[i])return space()
 focusTopic=i
 const tag=groups[i].tag,reqId=++lessonReqId
 if(!ai){
  lessonError=null;videoState=null;videoError=null;materialBusy=false;movieBusy=false;resource=null
  frame(`<div class="narrow stack">${btn('← 学习空间','space()','link')}<h1>${esc(tag)}</h1>${statusCard('loading','正在加载学习资料…','正在读取讲义、分镜脚本与思维导图。')}</div>`,3)
  const view=root.firstElementChild
  try{
   const data=await api('lesson',{tag,ai:false})
   if(reqId!==lessonReqId||!view?.isConnected)return
   resource=data;material(0)
  }catch(e){
   if(reqId!==lessonReqId||!view?.isConnected)return
   lessonError=e.message||'学习资料加载失败，请重试。'
   frame(`<div class="narrow stack">${btn('← 学习空间','space()','link')}<h1>${esc(tag)}</h1>${statusCard('error','学习资料加载失败',lessonError,btn('重试','detail('+i+',false)','primary')+btn('返回学习空间','space()',''))}</div>`,3)
  }
  return
 }
 materialBusy=true;lessonError=null
 if(resource)material(0)
 const view=root.firstElementChild
 try{
  const data=await api('lesson',{tag,ai:true})
  if(reqId!==lessonReqId||!view?.isConnected)return
  materialBusy=false;resource=data;lessonError=null
  material(0)
  toast('已更新 AI 学习资料')
 }catch(e){
  if(reqId!==lessonReqId||!view?.isConnected)return
  materialBusy=false
  lessonError=e.message||'AI 资料生成失败，已保留原有内容。'
  if(resource)material(0)
  else frame(`<div class="narrow stack">${btn('← 学习空间','space()','link')}<h1>${esc(tag)}</h1>${statusCard('error','AI 资料生成失败',lessonError,btn('重试','detail('+i+',true)','primary')+btn('加载本地讲义','detail('+i+',false)',''))}</div>`,3)
 }
}
function renderVideoBlock(){
 const parts=[]
 if(movieBusy)parts.push(statusCard('loading',resource.hasTask?'正在查询视频进度…':'正在提交视频生成任务…'))
 if(videoError)parts.push(statusCard('error','视频请求失败',videoError,btn('重试','movie()','primary')))
 if(videoState){
  const [label,cls]=VIDEO_STATUS[videoState.status]||[String(videoState.status||'未知状态'),'badge-info']
  parts.push(`<div class="row wrap"><small>任务状态</small><span class="pill ${cls}">${esc(label)}</span></div>`)
  if(videoState.status==='succeeded'){
   if(isSafeHttps(videoState.url)){
    parts.push(`<div id="moviePlayer"></div>`)
   }else{
    parts.push(statusCard('error','视频地址异常','返回的播放地址不是有效的 HTTPS 链接，已阻止加载。'))
   }
  }
 }
 return parts.join('')
}
function material(t){
 if(!resource)return
 topicTab=t
 const g=groups[focusTopic],l=resource.lesson
 const src=String(l.source||'本地整理'),srcCls=/AI/i.test(src)?'badge-info':'badge-ok'
 const branches=Array.isArray(l.branches)?l.branches:[]
 const html=[
  `<div class="card stack">
   <div class="between wrap"><h3>复习讲义</h3><span class="pill ${srcCls}">${esc(src)}</span></div>
   ${materialBusy?statusCard('loading','正在协作生成 AI 学习资料…','完成后将自动更新讲义、导图与分镜，请勿重复点击。'):''}
   ${lessonError?statusCard('error','AI 生成未完成（已保留现有讲义）',lessonError,btn('重试','detail('+focusTopic+',true)','primary')):''}
   ${l.diagnosis?'<div class="note">'+esc(l.diagnosis)+'</div>':''}
   <div class="pre">${esc(l.lecture||'')}</div>
   ${S.models.chat?`<button class="primary wide" ${materialBusy?'disabled':''} onclick="buildMaterials(this)">${materialBusy?'分析错因并生成资料…':'AI 协作生成学习资料'}</button>`:'<small>配置文本模型后可协作生成错因诊断、讲义、导图与分镜。</small>'}
  </div>`,
  `<div class="card stack">
   <div class="between wrap"><h3>讲解视频</h3>${resource.hasTask?'<span class="pill badge-info">已有任务</span>':''}</div>
   <div id="movie" class="stack">${renderVideoBlock()}</div>
   <p class="pre">${esc(l.script||'')}</p>
   ${S.models.video?`<button id="movieBtn" class="primary" ${movieBusy?'disabled':''} onclick="movie(this)">${movieBusy?'处理中…':resource.hasTask?'查询视频进度':'使用 Seedance 生成视频'}</button>`:'<div class="note">当前为分镜脚本。配置 Seedance 后可生成讲解视频。</div>'}
  </div>`,
  branches.length
   ?`<div class="graph-toolbar"><span class="graph-meta">知识点思维导图</span>${btn('重置位置','resetMindmap()','link')}</div>
     <div class="mapbox graph-stage"><div id="graph"></div><div class="graphhint">拖动分支 · 轻触展开 · 位置自动保存</div></div>
     <div class="card" id="branch"></div>`
   :statusCard('empty','暂无导图分支','当前讲义未包含思维导图分支，可尝试点击「AI 协作生成学习资料」重新整理。')
 ][t]
 frame(`<div class="narrow stack">${btn('← 学习空间','space()','link')}<h1>${esc(g.tag)}</h1>
 ${tabs(['讲义','讲解视频','思维导图'],t,'material')}${html}
 <div class="row wrap">${btn('重做错题','retry('+focusTopic+')')+btn(variantLabel(),'variant(this,'+focusTopic+')','')+btn('问学衡','assistantPage()','link')}</div>
 <h2>关联错题</h2>${g.items.map(item=>`<details class="card"><summary>${esc(item.exam)} · 第 ${item.number} 题</summary><h3>${esc(item.q.title)}</h3><p class="bad">误选　${esc(item.q.options[item.choice])}</p><p class="good">正确　${esc(item.q.options[item.q.answer])}</p><p class="note">${esc(item.q.why)}</p></details>`).join('')}</div>`,3)
 if(t==1&&videoState?.status==='succeeded'&&isSafeHttps(videoState.url)){
  const mount=$('moviePlayer')
  if(mount){
   const v=document.createElement('video')
   v.controls=true;v.playsInline=true;v.src=videoState.url;v.style.width='100%'
   v.onerror=()=>{mount.innerHTML=statusCard('error','视频播放失败','视频暂无法加载，请稍后重试。')}
   mount.appendChild(v)
  }
 }
 if(t==2&&branches.length){
  const pick=i=>{
   const b=branches[i]
   if(!b||!$('branch'))return
   $('branch').innerHTML=`<h3>${esc(b.label)}</h3><p>${esc(b.detail)}</p>`
  }
  graph(g.tag,branches.map(b=>b.label),pick,0,[],{storageKey:mindMapKey(g.tag)})
  pick(0)
 }
}
function resetMindmap(){
 const g=groups[focusTopic]
 if(!g)return
 clearGraphPos(mindMapKey(g.tag))
 material(2)
 toast('已重置图谱位置')
}
function buildMaterials(){
 if(materialBusy)return
 if(confirm('将本知识点的错题和误选发送给文本模型，分两步生成学习资料。可能产生费用，是否继续？'))
  return detail(focusTopic,true)
}
async function movie(el){
 if(movieBusy||!resource)return
 const hasTask=!!resource.hasTask
 if(!hasTask&&!confirm('将当前分镜发送到火山方舟，可能产生视频生成费用。继续吗？'))return
 const tag=groups[focusTopic].tag,reqId=lessonReqId
 movieBusy=true;videoError=null
 material(1)
 const mount=$('movie')
 try{
  const r=await api('video',{tag,confirmed:!hasTask})
  if(reqId!==lessonReqId||!mount?.isConnected)return
  movieBusy=false;videoState=r;videoError=null
  resource.hasTask=!['failed','expired','cancelled','canceled'].includes(r.status)
  if(topicTab==1)material(1)
 }catch(e){
  if(reqId!==lessonReqId||!mount?.isConnected)return
  movieBusy=false;videoError=e.message||'视频服务请求失败，请重试。'
  if(topicTab==1)material(1)
 }
}

function setAskDisabled(flag){
 const prompt=$('prompt'),send=$('askBtn'),chips=$('askChips')
 if(prompt)prompt.disabled=flag
 if(send){send.disabled=flag;send.textContent=flag?'思考中…':'发送'}
 if(chips)chips.querySelectorAll('button').forEach(b=>{b.disabled=flag})
}
function setSpeechUI(activeTalk,msg=''){
 const actor=$('actor'),speakBtn=$('speakBtn'),st=$('speechStatus')
 if(actor)actor.classList.toggle('talk',activeTalk)
 if(speakBtn)speakBtn.textContent=activeTalk?'停止朗读':'朗读 / 停止'
 if(st)st.textContent=msg
}
function assistantPage(){
 stopSpeech()
 if(studyError)return frame(`<div class="narrow stack"><h1>学衡</h1>${statusCard('error','学习上下文加载失败',studyError,btn('重试','retryLoadStudy(2)','primary'))}</div>`,2)
 const tag=groups[focusTopic]?.tag||''
 frame(`<div class="narrow stack"><section class="stage">
  <div class="between"><h1>学衡</h1><span class="pill">${S.models.avatar?'数字人接口':S.models.chat?'AI 辅导':'本地演示'}</span></div>
  <div id="actor">${botMarkup}</div>
  <p>${tag?'一起复习「'+esc(tag)+'」':'你好，我是你的学习助手'}</p></section>
  ${groups.length?`<label>当前知识点<select onchange="focusTopic=+this.value;assistantPage()">${groups.map((g,i)=>`<option value="${i}" ${i==focusTopic?'selected':''}>${esc(g.tag)}</option>`).join('')}</select></label>`:''}
  <div class="card stack">
   <div id="response" class="pre">${S.models.avatar||S.models.chat?'输入问题，会发送问题和当前知识点资料给已配置的服务。':'本地模式支持错因回顾、复习计划和练习提示。接入模型后可自由提问。'}</div>
   <div id="askChips" class="row wrap">${['讲讲错因','复习计划','给我练习'].map((v,i)=>btn(v,'ask(this,'+i+')','chip')).join('')}</div>
   <div class="row"><input id="prompt" maxlength="500" placeholder="向学衡提问…" onkeydown="if(event.key==='Enter'&&!event.isComposing)ask($('askBtn'))"><button id="askBtn" onclick="ask(this)" class="primary">发送</button></div>
   <div class="speech-bar"><button id="speakBtn" type="button" class="link" onclick="speak()">朗读 / 停止</button><span id="speechStatus" class="speech-status" aria-live="polite"></span></div>
   <div class="row wrap">${tag?btn('重做错题','retry('+focusTopic+')','link')+btn('看讲义','detail('+focusTopic+')','link'):btn('去考试大厅','go(0)','link')}</div>
  </div></div>`,2)
}
function retryLastAsk(){
 if(lastAsked)ask($('askBtn'),undefined,lastAsked)
}
async function ask(el,i,overrideMsg){
 if(askPending)return
 const message=overrideMsg!==undefined?overrideMsg:(i===undefined?($('prompt')?.value.trim()||''):['请讲讲错因','制定复习计划','给我练习'][i])
 if(!message)return toast('请输入问题')
 const box=$('response'),actor=$('actor')
 if(!box)return
 stopSpeech();setSpeechUI(false,'')
 askPending=true;lastAsked=message
 if(actor)actor.classList.add('actor-thinking')
 setAskDisabled(true)
 box.className=''
 box.innerHTML=statusCard('loading','学衡正在思考…','正在结合当前知识点整理回答。')
 try{
  const r=await api('tutor',{tag:groups[focusTopic]?.tag||'',message})
  if(!box.isConnected)return
  box.className='pre';box.textContent=r.text||''
  if(i===undefined&&overrideMsg===undefined&&$('prompt'))$('prompt').value=''
  if(r.video&&actor){
   if(isSafeHttps(r.video)){
    const video=document.createElement('video')
    video.playsInline=true;video.src=r.video;video.controls=true
    video.onerror=()=>{
     if(!actor.isConnected)return
     actor.innerHTML=botMarkup
     setSpeechUI(false,'讲解视频加载失败，已切换回动画形象。')
    }
    actor.replaceChildren(video)
   }else{
    setSpeechUI(false,'视频地址非 HTTPS，已保留文字回复。')
   }
  }
 }catch(e){
  if(!box.isConnected)return
  box.className=''
  box.innerHTML=statusCard('error','提问失败',e.message||'服务暂时不可用，请重试。',btn('重试','retryLastAsk()','primary'))
 }finally{
  askPending=false
  if(actor)actor.classList.remove('actor-thinking')
  setAskDisabled(false)
 }
}
function speak(){
 if(askPending)return toast('请等待学衡回复完成后再朗读')
 if(!('speechSynthesis'in window)||!window.speechSynthesis){
  setSpeechUI(false,'当前浏览器不支持语音朗读，请直接阅读文字回复。')
  return toast('此浏览器不支持语音朗读')
 }
 if(speechSynthesis.speaking||speechSynthesis.pending){
  stopSpeech()
  return setSpeechUI(false,'已停止朗读')
 }
 const text=($('response')?.textContent||'').trim()
 if(!text)return toast('暂无可朗读内容')
 try{
  const line=new SpeechSynthesisUtterance(text)
  line.lang='zh-CN'
  line.onstart=()=>setSpeechUI(true,'正在朗读…')
  line.onend=()=>setSpeechUI(false,'')
  line.onerror=()=>setSpeechUI(false,'语音朗读不可用，文字内容不受影响。')
  speechSynthesis.speak(line)
 }catch{
  setSpeechUI(false,'语音朗读不可用，文字内容不受影响。')
 }
}

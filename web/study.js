// 本机草稿与图谱位置存储键：按演示/校园模式、账号与主题集合严格隔离
const key=()=>'exam-'+S.demo+'-'+S.user+'-'+pid+'-'+JSON.stringify(Q.map(q=>q.title))
const recapMapKey=subset=>`zh-graph-v1:${S.demo}:${S.user}:recap:${subset.map(g=>g.tag).join('|')}`
const mindMapKey=tag=>`zh-graph-v1:${S.demo}:${S.user}:mindmap:${tag}`
const isSafeHttps=u=>typeof u==='string'&&u.startsWith('https://')
const isValidAns=v=>Number.isInteger(v)&&v>=0&&v<4
const nonNegInt=(v,fallback=0)=>{if(v===null||v===undefined||v===''||typeof v==='boolean')return fallback;const n=Number(v);return Number.isInteger(n)&&n>=0?n:fallback}
// 统一空答案展示：未作答或非法索引一律返回「未作答」，避免出现 letters[null] 或 undefined
const formatAnswerLetter=ans=>isValidAns(ans)?letters[ans]:'未作答'
const formatOptionText=(q,ans)=>isValidAns(ans)?(q?.options?.[ans]??'未作答'):'未作答'

const VIDEO_STATUS={
 creating:['正在创建视频任务，请稍候查询','badge-info'],
 unknown:['创建结果不确定，禁止重复提交','badge-err'],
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
// 对齐服务端时钟偏移量：兼容 app.js 的 syncClock() 或直接更新 localOffset
function syncLocalClock(data){
 if(!data)return
 if(typeof syncClock==='function')syncClock(data)
 else if(typeof data.now==='number'&&Number.isFinite(data.now))localOffset=data.now-Date.now()/1000
}
function sameAnswers(a,b){
 if(!Array.isArray(a)||!Array.isArray(b)||a.length!==b.length)return false
 for(let i=0;i<a.length;i++)if(a[i]!==b[i])return false
 return true
}
function validAnswerList(list,len){
 return Array.isArray(list)&&list.length===len&&list.every(v=>v===null||isValidAns(v))
}
function isPaperExpiredSafe(p){
 if(!p)return false
 if(typeof isPaperExpired==='function')return isPaperExpired(p)
 return p.expired===true||(typeof p.endAt==='number'&&p.endAt>0&&p.endAt<=now())
}
function paperTitleOf(meta){
 return meta?.title||S?.papers?.find(p=>p.id==pid)?.title||'试卷'
}

let restoredDraft=false,submitting=false,studyError=null,lessonReqId=0,lessonError=null,materialBusy=false,movieBusy=false,videoState=null,videoError=null,askPending=false,lastAsked=''
// 限时考试、暂停轮询、云端草稿同步与跨设备冲突状态机变量
let examTimer=null,examPollTimer=null,examLocked=false,examPaused=false,examPausedMeta=null,examLockReason='',examSettling=false,examStateChecking=false
let draftRevision=0,lastSyncedAnswers=null,draftConflict=null
let draftSyncState='idle',draftSyncMsg='',draftSyncTimer=null,draftSyncInFlight=false,draftSyncPromise=null,draftSyncQueued=false,draftUnavailable=false

function clearExamTimers(){
 if(examTimer){clearInterval(examTimer);examTimer=null}
 if(draftSyncTimer){clearTimeout(draftSyncTimer);draftSyncTimer=null}
 if(examPollTimer){clearInterval(examPollTimer);examPollTimer=null}
}
function back(){clearExamTimers();examPaused=false;draftConflict=null;go(training?1:0)}
function paperHeading(){return `<div class="exam-header">${btn('← 返回','back()','link')}<b>${training?esc(training):esc(paperTitleOf(examPausedMeta))}</b></div>`}

function formatRemain(sec){
 const s=Math.max(0,Math.ceil(sec))
 if(s<=0)return '00:00'
 const h=Math.floor(s/3600),m=Math.floor((s%3600)/60),rem=s%60
 const pad=v=>String(v).padStart(2,'0')
 return h>0?`${h}:${pad(m)}:${pad(rem)}`:`${pad(m)}:${pad(rem)}`
}
function timerClass(rem){return rem<=0?'ended':rem<=60?'urgent':rem<=300?'warn':''}
// 判定考试是否需要锁定：仅对正式考试生效（截止或被教师临时关闭）
function computeExamLock(data){
 if(training||role!='student'||!data||data.answers)return {locked:false,expired:false,paused:false,reason:''}
 const endAt=typeof data.endAt==='number'&&data.endAt>0?data.endAt:null
 if(data.expired===true||(endAt!==null&&endAt<=now())){
  return {locked:true,expired:true,paused:false,reason:'考试已截止，当前已停止作答与提交，正在向服务器查询最终结果。'}
 }
 if(data.active===0){
  return {locked:true,expired:false,paused:true,reason:'本场考试已被教师临时关闭，暂不可作答、保存或交卷；重新开放后将恢复原截止时间与草稿。'}
 }
 return {locked:false,expired:false,paused:false,reason:''}
}
function renderExamTimer(){
 if(training||typeof R?.endAt!=='number'||R.endAt<=0)return ''
 const rem=Math.max(0,R.endAt-now()),cls=timerClass(rem)
 return `<span id="examTimer" class="exam-timer${cls?' '+cls:''}" role="timer" aria-live="off">${esc(rem<=0?'已截止':'剩余 '+formatRemain(rem))}</span>`
}
function setExamControlsLocked(locked){
 document.querySelectorAll('.choice').forEach(b=>{b.disabled=locked})
 const sb=$('submitExamBtn')
 if(sb&&!submitting)sb.disabled=locked||!!draftConflict
}
// 启动基于服务端时钟偏移的每秒倒计时；已锁定/已截止时不启定时器，避免重复轮询
function startExamTimer(){
 if(examTimer){clearInterval(examTimer);examTimer=null}
 if(training||examLocked||examPaused||!R||R.answers||R.expired===true||typeof R.endAt!=='number'||R.endAt<=0||R.endAt<=now())return
 examTimer=setInterval(()=>{
  const el=$('examTimer')
  if(!el){clearInterval(examTimer);examTimer=null;return}
  const rem=R.endAt-now(),cls=timerClass(rem)
  el.className='exam-timer'+(cls?' '+cls:'')
  el.textContent=rem<=0?'已截止':'剩余 '+formatRemain(rem)
  if(rem<=0){
   clearInterval(examTimer);examTimer=null
   examLocked=true;examLockReason='考试已截止，正在向服务器查询最终结果。'
   setExamControlsLocked(true)
   if(!examSettling&&!submitting){
    examSettling=true
    openPaper(pid,true)
   }
  }
 },1000)
}
// 每 15 秒通过轻量 POST /state 核对考试是否暂停/重开/截止（不会创建草稿）
function startExamPollTimer(){
 if(examPollTimer){clearInterval(examPollTimer);examPollTimer=null}
 if(training||role!='student'||!pid)return
 if(!examPaused&&(!R||R.answers))return
 examPollTimer=setInterval(()=>{pollExamState(false)},15000)
}
async function pollExamState(manual=false){
 if(training||role!='student'||!pid||examStateChecking||submitting)return
 const inPausedView=examPaused&&$('pausedView')?.isConnected
 const inActiveView=!examPaused&&R&&!R.answers&&$('syncBar')?.isConnected
 if(!inPausedView&&!inActiveView)return
 const paperId=pid
 examStateChecking=true
 try{
  const s=await api('state')
  syncLocalClock(s)
  if(pid!==paperId||training!==null)return
  S=s;role=s.role;demo=s.demo
  const p=(s.papers||[]).find(item=>item.id==paperId)
  if(p?.result){
   clearExamTimers();examPaused=false;draftConflict=null
   toast('考试已完成结算')
   return openPaper(paperId,true)
  }
  if(inPausedView){
   if(p&&p.active&&!isPaperExpiredSafe(p)){
    examPaused=false;toast('考试已重新开放，正在恢复作答与草稿…')
    return openPaper(paperId,true)
   }
   if(p&&isPaperExpiredSafe(p))return renderExpiredView(p)
   if(manual)toast('考试仍处于暂停状态，请稍后再试')
   return
  }
  if(inActiveView){
   if(p&&!p.active&&!isPaperExpiredSafe(p)){
    clearExamTimers()
    toast('教师已暂时关闭本场考试')
    return renderPausedView(p)
   }
   if(p&&isPaperExpiredSafe(p)){
    clearExamTimers()
    return renderExpiredView(p)
   }
   if(p&&typeof p.endAt==='number'&&p.endAt>0){
    R.endAt=p.endAt;R.active=p.active;R.expired=!!p.expired
    startExamTimer()
   }
   if(manual&&!p)toast('暂未获取到最新状态，请稍后重试')
  }
 }catch(e){
  if(manual&&e.code!=='LOGIN_REQUIRED')toast(e.message||'状态查询失败，请稍后重试')
 }finally{
  examStateChecking=false
 }
}
function checkPausedStatus(el){
 return el?busy(el,()=>pollExamState(true),'查询中…'):pollExamState(true)
}
// 专用暂停页：教师临时关闭时锁定作答并保留本机与云端草稿
function renderPausedView(meta){
 clearExamTimers()
 examLocked=true;examPaused=true;examPausedMeta=meta||examPausedMeta||{};examLockReason='教师已暂时关闭本场考试'
 const endAt=typeof examPausedMeta.endAt==='number'&&examPausedMeta.endAt>0?examPausedMeta.endAt:null
 frame(`<div id="pausedView" class="narrow stack">${paperHeading()}
  <section class="card paused-card" role="alert">
   <div><span class="pill badge-warn">考试已暂停</span></div>
   <h2>${esc(paperTitleOf(examPausedMeta))}</h2>
   <p>教师已暂时关闭本场考试，当前已锁定答题与交卷。你已同步的云端草稿与本机草稿均已保留，重新开放后将恢复作答且原截止时间不变。</p>
   ${endAt?`<div class="paused-meta">原定截止时间：${esc(when(endAt))}</div>`:''}
   <div class="row wrap">${btn('查询最新状态','checkPausedStatus(this)','primary')+btn('返回考试大厅','back()','')}</div>
  </section></div>`,active,true)
 startExamPollTimer()
}
function renderExpiredView(meta){
 clearExamTimers()
 examLocked=true;examPaused=false;examPausedMeta=meta||examPausedMeta||{};examLockReason='考试已截止'
 const endAt=typeof examPausedMeta.endAt==='number'&&examPausedMeta.endAt>0?examPausedMeta.endAt:null
 frame(`<div class="narrow stack">${paperHeading()}
  <section class="card paused-card" role="alert">
   <div><span class="pill badge-err">考试已截止</span></div>
   <h2>${esc(paperTitleOf(examPausedMeta))}</h2>
   <p>本场考试已过截止时间，当前已停止作答与提交。如已完成作答或待结算，可点击下方按钮查询服务器最终结果。</p>
   ${endAt?`<div class="paused-meta">截止时间：${esc(when(endAt))}</div>`:''}
   <div class="row wrap">${btn('查询最终结果','openPaper('+pid+',true)','primary')+btn('返回考试大厅','back()','')}</div>
  </section></div>`,active,true)
}
function renderNotStartedView(meta){
 clearExamTimers()
 examLocked=true;examPaused=false;examPausedMeta=meta||examPausedMeta||{};examLockReason='尚未开考'
 const start=typeof examPausedMeta.start==='number'&&examPausedMeta.start>0?examPausedMeta.start:null
 frame(`<div class="narrow stack">${paperHeading()}
  <section class="card paused-card" role="status">
   <div><span class="pill badge-info">尚未开考</span></div>
   <h2>${esc(paperTitleOf(examPausedMeta))}</h2>
   <p>本场考试尚未到达开考时间，请在开放后进入作答。</p>
   ${start?`<div class="paused-meta">开考时间：${esc(when(start))}</div>`:''}
   <div class="row wrap">${btn('刷新状态','openPaper('+pid+',true)','primary')+btn('返回考试大厅','back()','')}</div>
  </section></div>`,active,true)
}

function renderSyncBarInner(){
 if(training)return ''
 if(draftConflict)return `<span class="sync-badge sync-conflict">存在跨设备草稿冲突</span><span class="muted">请先处理冲突卡片后再同步或交卷</span>`
 const map={
  idle:['',''],
  pending:['sync-pending','同步中…'],
  synced:['sync-ok','已同步'],
  offline:['sync-offline','未同步（已保存在本机）'],
  conflict:['sync-conflict','检测到新版本草稿，已更新版本'],
  locked:['sync-offline','考试已锁定，暂停同步']
 }
 const state=examLocked?'locked':draftSyncState
 const [cls,label]=map[state]||map.idle
 if(!cls)return `<span class="muted">${esc(draftSyncMsg||'本机自动保存')}</span>`
 const showRetry=(state==='offline'||state==='conflict')&&!examLocked&&!draftConflict
 return `<span class="sync-badge ${cls}">${esc(label)}</span>${draftSyncMsg?`<span class="muted">${esc(draftSyncMsg)}</span>`:''}${showRetry?'<button type="button" class="link" onclick="syncDraft(true)">立即同步</button>':''}`
}
function updateSyncBar(){
 const bar=$('syncBar')
 if(bar)bar.innerHTML=renderSyncBarInner()
}
// 300ms 防抖同步触发：每次点击选项先写本机，冲突未解时严禁自动覆盖云端
function scheduleDraftSync(){
 if(training||examLocked||examPaused||submitting||draftUnavailable||draftConflict)return
 clearTimeout(draftSyncTimer)
 draftSyncState='pending';draftSyncMsg='';updateSyncBar()
 draftSyncTimer=setTimeout(()=>{draftSyncTimer=null;syncDraft(false)},300)
}
// 直接调用 /draft 并保留后端结构化字段（code / revision / data）
async function postDraft(payload){
 let r
 try{
  r=await fetch('/draft',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
 }catch{
  return {ok:false,network:true,status:0,code:'NETWORK_ERROR',data:{},error:'网络中断，恢复联网后将自动重试'}
 }
 const text=await r.text()
 let x={}
 try{x=text?JSON.parse(text):{}}catch{return {ok:false,status:r.status,code:'INVALID_JSON',data:{},error:'草稿同步返回异常（HTTP '+r.status+'）'}}
 syncLocalClock(x)
 if(x.login){demo=x.demo;login();return {ok:false,login:true,status:r.status,code:'LOGIN_REQUIRED',data:x,error:'请重新登录'}}
 if(!r.ok)return {
  ok:false,
  status:r.status,
  code:typeof x.code==='string'?x.code:'',
  revision:typeof x.revision==='number'?x.revision:undefined,
  data:x,
  error:x.error||('同步失败（HTTP '+r.status+'）')
 }
 return {ok:true,status:r.status,data:x}
}
// 进入跨设备草稿冲突处理流程：暂停自动同步与交卷，拉取云端真实版本展示差异
async function enterDraftConflict(serverRev,message){
 if(draftSyncTimer){clearTimeout(draftSyncTimer);draftSyncTimer=null}
 draftSyncQueued=false
 draftSyncState='conflict'
 draftSyncMsg=message||'检测到其他设备更新了草稿'
 const paperId=pid
 draftConflict={
  localAnswers:A.slice(),
  localRevision:nonNegInt(draftRevision,0),
  cloudAnswers:null,
  cloudRevision:typeof serverRev==='number'&&serverRev>=0?serverRev:null,
  loading:true,
  showDiff:true,
  error:'',
  message:message||'检测到其他设备已保存更新的草稿，请先对比差异并选择保留哪一份。'
 }
 question()
 try{
  const data=await api('paper',{id:paperId})
  syncLocalClock(data)
  if(pid!==paperId||training!==null||!draftConflict)return
  if(data.answers){
   draftConflict=null;clearExamTimers();removeStore(key());R=data;Q=data.qs
   return review()
  }
  if(data.endAt!==undefined)R.endAt=data.endAt
  if(data.active!==undefined)R.active=data.active
  if(data.expired!==undefined)R.expired=data.expired
  if(data.draft&&validAnswerList(data.draft.answers,Q.length)){
   draftConflict.cloudAnswers=data.draft.answers.slice()
   draftConflict.cloudRevision=nonNegInt(data.draft.revision,draftConflict.cloudRevision??draftRevision)
   draftConflict.loading=false
  }else{
   draftConflict.loading=false
   draftConflict.error='未能获取到云端最新草稿，请重试刷新。'
  }
  question()
 }catch(e){
  if(pid!==paperId||!draftConflict)return
  if(e.code==='EXAM_PAUSED'){draftConflict=null;return renderPausedView(e.data)}
  if(e.code==='EXAM_EXPIRED'){draftConflict=null;return renderExpiredView(e.data)}
  if(e.code==='EXAM_NOT_STARTED'){draftConflict=null;return renderNotStartedView(e.data)}
  if(e.code==='ALREADY_SUBMITTED'){draftConflict=null;clearExamTimers();removeStore(key());return openPaper(paperId,true)}
  draftConflict.loading=false
  draftConflict.error=e.message||'获取云端草稿失败，请重试。'
  question()
 }
}
function toggleConflictDiff(){
 if(!draftConflict)return
 draftConflict.showDiff=!draftConflict.showDiff
 question()
}
function resolveConflictUseCloud(){
 if(!draftConflict||!draftConflict.cloudAnswers)return
 A=draftConflict.cloudAnswers.slice()
 draftRevision=nonNegInt(draftConflict.cloudRevision,draftRevision)
 lastSyncedAnswers=A.slice()
 writeStore(key(),JSON.stringify(A))
 restoredDraft=A.some(v=>v!==null)
 draftConflict=null;draftSyncState='synced';draftSyncMsg='已采用云端最新答案'
 question()
 toast('已切换为云端最新答案')
}
async function resolveConflictKeepLocal(el){
 if(!draftConflict||draftConflict.cloudRevision===null||draftSyncInFlight)return
 if(!confirm('确定用本机答案覆盖云端最新版本吗？云端差异将被替换。'))return
 const paperId=pid,targetRev=nonNegInt(draftConflict.cloudRevision,0),localAns=A.slice()
 const old=el?el.innerHTML:''
 if(el){el.disabled=true;el.textContent='正在覆盖…'}
 draftSyncInFlight=true
 try{
  const res=await postDraft({id:paperId,answers:localAns,revision:targetRev})
  if(res.login||pid!==paperId)return
  if(res.ok&&res.data?.saved===true){
   draftRevision=nonNegInt(res.data.revision,targetRev)
   lastSyncedAnswers=localAns.slice()
   draftConflict=null;draftSyncState='synced';draftSyncMsg='已覆盖并同步至云端'
   question()
   toast('已保留本机答案并同步至云端')
   return
  }
  const code=res.code||''
  if(code==='DRAFT_CONFLICT')return enterDraftConflict(res.revision??res.data?.revision,res.error)
  if(code==='EXAM_PAUSED'){draftConflict=null;return renderPausedView(res.data)}
  if(code==='EXAM_EXPIRED'){draftConflict=null;return renderExpiredView(res.data)}
  if(code==='EXAM_NOT_STARTED'){draftConflict=null;return renderNotStartedView(res.data)}
  if(code==='ALREADY_SUBMITTED'){draftConflict=null;clearExamTimers();removeStore(key());return openPaper(paperId,true)}
  if(draftConflict)draftConflict.error=res.error||'覆盖云端失败，请重试'
  toast(res.error||'覆盖云端失败，请重试')
  question()
 }finally{
  draftSyncInFlight=false
  if(el&&el.isConnected){el.disabled=false;el.innerHTML=old}
 }
}
function cancelConflictAction(){
 if(!draftConflict)return
 draftConflict.showDiff=false
 question()
 toast('已取消交卷，请先处理冲突后再继续')
}
function renderConflictCard(){
 if(!draftConflict)return ''
 const c=draftConflict
 const revMeta=`本机 r${c.localRevision}${c.cloudRevision!==null?' · 云端 r'+c.cloudRevision:''}`
 let diffHtml=''
 if(c.loading){
  diffHtml=statusCard('loading','正在拉取云端最新草稿…')
 }else if(c.error){
  diffHtml=statusCard('error','云端草稿读取失败',c.error,btn('重新获取','enterDraftConflict('+(c.cloudRevision===null?'undefined':c.cloudRevision)+')',''))
 }else if(c.showDiff&&c.cloudAnswers){
  const rows=[]
  for(let i=0;i<Q.length;i++){
   if(c.localAnswers[i]!==c.cloudAnswers[i]){
    rows.push(`<div class="conflict-row"><b>第 ${i+1} 题</b><span>本机 ${esc(formatAnswerLetter(c.localAnswers[i]))} / 云端 ${esc(formatAnswerLetter(c.cloudAnswers[i]))}</span></div>`)
   }
  }
  diffHtml=`<div class="conflict-diff">${rows.length?rows.join(''):'<div class="conflict-row"><span class="muted">两份答案内容一致，仅版本号不同。</span></div>'}</div>`
 }
 return `<section id="conflictCard" class="conflict-card" role="alert">
  <div class="between wrap"><b>跨设备草稿冲突</b><span class="pill badge-warn">${esc(revMeta)}</span></div>
  <p class="muted">${esc(c.message)}</p>
  ${diffHtml}
  <div class="conflict-actions">
   <button type="button" class="primary" ${(!c.cloudAnswers||c.loading)?'disabled':''} onclick="resolveConflictUseCloud()">使用云端答案</button>
   <button type="button" ${(c.cloudRevision===null||c.loading)?'disabled':''} onclick="resolveConflictKeepLocal(this)">保留本机并覆盖云端</button>
   ${c.cloudAnswers?btn(c.showDiff?'收起差异':'查看差异','toggleConflictDiff()','link'):''}
   ${btn('取消交卷','cancelConflictAction()','link')}
  </div>
 </section>`
}

// 云端草稿同步状态机：仅在服务端明确返回 saved:true 时才标记「已同步」
function syncDraft(force=false,allowDuringSubmit=false){
 if(training||role!='student'||!R||R.answers||examLocked||examPaused||draftConflict||(submitting&&!allowDuringSubmit))return Promise.resolve({skipped:true})
 if(!force&&!A.some(v=>v!==null))return Promise.resolve({skipped:true})
 if(draftSyncInFlight){draftSyncQueued=true;return draftSyncPromise||Promise.resolve({queued:true})}
 const paperId=pid,sentAnswers=A.slice(),sentRev=nonNegInt(draftRevision,0)
 draftSyncInFlight=true
 draftSyncState='pending';draftSyncMsg='';updateSyncBar()
 const task=(async()=>{
  try{
   const res=await postDraft({id:paperId,answers:sentAnswers,revision:sentRev})
   if(res.login||pid!==paperId||training!==null||!R||R.answers)return res
   if(res.ok){
    const d=res.data||{}
    if(d.endAt!==undefined)R.endAt=d.endAt
    if(d.active!==undefined)R.active=d.active
    if(d.expired!==undefined)R.expired=d.expired
    if(d.saved===true){
     draftUnavailable=false
     draftRevision=nonNegInt(d.revision,draftRevision)
     lastSyncedAnswers=sentAnswers.slice()
     const lock=computeExamLock(R)
     if(lock.locked){
      clearExamTimers()
      if(lock.paused)return renderPausedView(R)
      if(lock.expired)return renderExpiredView(R)
      examLocked=true;examLockReason=lock.reason;question()
      return res
     }
     if(sameAnswers(sentAnswers,A)){
      draftSyncState='synced';draftSyncMsg=d.updatedAt?'云端已保存':''
     }else{
      draftSyncQueued=true
     }
    }else{
     draftSyncState='offline';draftSyncMsg=d.error||'服务端未确认保存'
    }
    updateSyncBar()
    return res
   }
   const code=res.code||''
   if(code==='DRAFT_CONFLICT'){
    await enterDraftConflict(res.revision??res.data?.revision,res.error)
    return res
   }
   if(code==='EXAM_PAUSED'){clearExamTimers();renderPausedView(res.data);return res}
   if(code==='EXAM_EXPIRED'){clearExamTimers();renderExpiredView(res.data);return res}
   if(code==='EXAM_NOT_STARTED'){clearExamTimers();renderNotStartedView(res.data);return res}
   if(code==='ALREADY_SUBMITTED'){clearExamTimers();removeStore(key());openPaper(paperId,true);return res}
   if(code==='INVALID_REVISION'){
    draftSyncState='conflict';draftSyncMsg=res.error||'草稿版本无效，请刷新试卷状态'
    updateSyncBar()
    return res
   }
   if(res.status===404){
    draftUnavailable=true
    draftSyncState='offline';draftSyncMsg='当前服务暂不支持云端同步，作答已保存本机'
   }else if(!code&&res.status===400&&/截止|已结束/.test(res.error||'')){
    clearExamTimers();renderExpiredView(res.data);return res
   }else if(!code&&res.status===400&&/关闭|暂停|未开放/.test(res.error||'')){
    clearExamTimers();renderPausedView(res.data);return res
   }else if(!code&&res.status===400&&/已交卷|已提交/.test(res.error||'')){
    clearExamTimers();removeStore(key());openPaper(paperId,true);return res
   }else if(!code&&res.status===400&&/版本|冲突|conflict|revision/i.test(res.error||'')){
    await enterDraftConflict(res.revision??res.data?.revision,res.error)
    return res
   }else{
    draftSyncState='offline';draftSyncMsg=res.error||'网络异常，恢复后可重试'
   }
   updateSyncBar()
   return res
  }finally{
   draftSyncInFlight=false
   draftSyncPromise=null
   if(draftSyncQueued&&!draftConflict&&!examPaused&&!examLocked&&!submitting&&!training&&pid===paperId){
    draftSyncQueued=false
    scheduleDraftSync()
   }
  }
 })()
 draftSyncPromise=task
 return task
}

async function openPaper(id,direct=false){
 clearExamTimers()
 training=null;submitting=false;restoredDraft=false;examLocked=false;examPaused=false;examPausedMeta=null;examLockReason='';examSettling=false
 draftRevision=0;lastSyncedAnswers=null;draftConflict=null;draftSyncState='idle';draftSyncMsg='';draftSyncQueued=false;draftUnavailable=false
 if(native&&!direct){location.href='examapp://paper/'+id;return}
 pid=id
 frame(`<div class="narrow stack">${paperHeading()}${statusCard('loading','正在加载试卷…','请稍候，正在读取题目与答题状态。')}</div>`,active,true)
 const view=root.firstElementChild
 try{
  const data=await api('paper',{id})
  syncLocalClock(data)
  if(pid!==id||training!==null||!view?.isConnected)return
  R=data;Q=R.qs
  if(R.answers||role!='student')return review()
  let localSaved=null
  try{
   const parsed=JSON.parse(readStore(key())||'null')
   if(validAnswerList(parsed,Q.length))localSaved=parsed
  }catch{}
  const srv=R.draft&&validAnswerList(R.draft.answers,Q.length)?R.draft:null
  draftRevision=srv?nonNegInt(srv.revision,0):0
  lastSyncedAnswers=srv?srv.answers.slice():null
  if(srv&&localSaved){
   if(sameAnswers(srv.answers,localSaved)){
    A=localSaved
    if(A.some(v=>v!==null)){draftSyncState='synced';draftSyncMsg='已与云端保持同步'}
    else{draftSyncState='idle';draftSyncMsg=(typeof R.endAt==='number'&&R.endAt>0)?'已进入限时作答，选择后自动同步':''}
   }else{
    A=localSaved;draftSyncState='offline';draftSyncMsg='本机有未同步修改'
   }
  }else if(srv){
   A=srv.answers.slice()
   if(A.some(v=>v!==null)){
    writeStore(key(),JSON.stringify(A))
    draftSyncState='synced';draftSyncMsg='已从云端恢复草稿'
   }else{
    draftSyncState='idle'
    draftSyncMsg=(typeof R.endAt==='number'&&R.endAt>0)?'已进入限时作答，选择后自动同步':''
   }
  }else if(localSaved){
   A=localSaved
   if(A.some(v=>v!==null)){draftSyncState='offline';draftSyncMsg='本机草稿尚未同步到云端'}
  }else{
   A=Q.map(()=>null)
  }
  restoredDraft=A.some(v=>v!==null)
  const lock=computeExamLock(R)
  if(lock.paused)return renderPausedView(R)
  if(lock.expired)return renderExpiredView(R)
  examLocked=lock.locked;examLockReason=lock.reason
  index=Math.max(0,A.indexOf(null))
  // 本机缓存只有答案，没有版本凭据。重进时不能把云端版本直接授予不同的本机答案。
  if(srv && draftRevision>0 && localSaved && !sameAnswers(localSaved,srv.answers)){
   draftConflict={
    localAnswers:localSaved.slice(),localRevision:'未知',
    cloudAnswers:srv.answers.slice(),cloudRevision:draftRevision,
    loading:false,showDiff:true,error:'',
    message:'本机答案与云端已保存的答案不同，请核对后选择保留哪一份。'
   }
   draftSyncState='conflict'
  }
  question()
 }catch(e){
  if(pid!==id||!view?.isConnected)return
  if(e.code==='EXAM_PAUSED')return renderPausedView(e.data)
  if(e.code==='EXAM_EXPIRED')return renderExpiredView(e.data)
  if(e.code==='EXAM_NOT_STARTED')return renderNotStartedView(e.data)
  if(e.code==='ALREADY_SUBMITTED')return openPaper(id,true)
  frame(`<div class="narrow stack">${paperHeading()}${statusCard('error','试卷加载失败',e.message||'请检查网络或服务状态后重试。',btn('重试','openPaper('+id+',true)','primary')+btn('返回','back()',''))}</div>`,active,true)
 }
}
function question(errMsg=''){
 const q=Q[index],num=A.filter(a=>a!==null).length,left=Q.length-num,pct=Q.length?Math.round(num*100/Q.length):0
 const lockAttr=examLocked?'disabled':''
 const submitDisabled=submitting||examLocked||!!draftConflict
 const submitLabel=submitting?'正在提交…':draftConflict?'请先处理草稿冲突':examLocked?'当前不可提交':training?'提交练习':'提交试卷'
 const actionBtns=index<Q.length-1
  ?btn('下一题 →','index++;question()','primary')
  :`<button id="submitExamBtn" class="primary" ${submitDisabled?'disabled':''} onclick="submitExam(this)">${submitLabel}</button>`
 const submitErrHtml=errMsg
  ?statusCard('error','提交失败',errMsg,(!training?btn('查询最终状态','openPaper('+pid+',true)',''):''))
  :''
 frame(`<div class="narrow stack">${paperHeading()}
 ${examLocked?`<div class="exam-locked-banner" role="alert"><b>${esc(examLockReason)}</b>${btn('查询最新状态','openPaper('+pid+',true)','link')}</div>`:''}
 ${renderConflictCard()}
 ${!training&&restoredDraft&&!draftConflict?`<div class="draft-banner" role="status">已恢复答题草稿（已答 ${num} / ${Q.length} 题），交卷后自动清除。</div>`:''}
 ${submitErrHtml}
 <div class="card">
  <div class="between wrap"><span class="pill">单选题　${index+1} / ${Q.length}</span>${renderExamTimer()||`<small>${training?'已练习':'本机已保存'} ${num} / ${Q.length} 题</small>`}</div>
  <progress max="${Q.length}" value="${num}"></progress>
  <div class="exam-progress-meta"><span>已答 ${num} 题</span><span>剩余 ${left} 题 · 完成度 ${pct}%</span></div>
  ${!training?`<div id="syncBar" class="sync-bar" aria-live="polite">${renderSyncBarInner()}</div>`:''}
  <h2>${esc(q.title)}</h2>
  ${q.options.map((o,i)=>`<button type="button" class="choice${A[index]===i?' sel':''}" ${lockAttr} onclick="choose(${i})"><b>${letters[i]}</b><span>${esc(o)}</span></button>`).join('')}
  <div class="exam-actions">${index?btn('上一题','index--;question()',''):'<span></span>'}${actionBtns}</div>
 </div>
 <div class="card"><h3>答题卡</h3><div class="answer-grid">${Q.map((_,i)=>`<button type="button" class="answer-btn${A[i]!==null?' done':''}${index==i?' curr':''}" aria-label="第 ${i+1} 题${A[i]!==null?'，已答':'，未答'}" onclick="index=${i};question()">${i+1}</button>`).join('')}</div></div></div>`,active,true)
 startExamTimer()
 startExamPollTimer()
}
function choose(i){
 if(submitting||examLocked||examPaused)return
 A[index]=i
 if(draftConflict)draftConflict.localAnswers=A.slice()
 if(!training)writeStore(key(),JSON.stringify(A))
 question()
 if(!training&&!draftConflict)scheduleDraftSync()
}
async function submitExam(el){
 if(submitting||examLocked||examPaused)return
 if(draftConflict){
  toast('存在跨设备草稿冲突，请先处理冲突后再交卷')
  $('conflictCard')?.scrollIntoView?.({behavior:'smooth',block:'center'})
  return
 }
 if(training&&A.includes(null)){index=A.indexOf(null);question();return toast('请先完成剩余题目')}
 if(!training){
  const unanswered=A.filter(v=>v===null).length
  const msg=unanswered>0
   ?'还有 '+unanswered+' 道题未作答，未答题不得分。确认现在交卷？提交后无法修改。'
   :'确认交卷？提交后无法修改。'
  if(!confirm(msg))return
 }
 if(draftSyncTimer){clearTimeout(draftSyncTimer);draftSyncTimer=null}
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
  // 1) 若存在在途 /draft 请求，先等待完成，避免 /submit 与 /draft 竞态
  if(draftSyncInFlight&&draftSyncPromise){
   await draftSyncPromise
  }
  if(draftConflict||examPaused||examLocked){
   submitting=false
   if(draftConflict)$('conflictCard')?.scrollIntoView?.({behavior:'smooth',block:'center'})
   return
  }
  // 2) 若有尚未同步到云端的非空答案且后端支持 /draft，先执行一次同步
  if(!draftUnavailable&&A.some(v=>v!==null)&&!sameAnswers(A,lastSyncedAnswers)){
   await syncDraft(false,true)
   if(draftConflict||examPaused||examLocked){
    submitting=false
    if(draftConflict)$('conflictCard')?.scrollIntoView?.({behavior:'smooth',block:'center'})
    return
   }
  }
  // 3) 正式交卷必须携带当前确认的非负整数 revision
  await api('submit',{id:pid,answers:A,revision:nonNegInt(draftRevision,0)})
  // 仅在服务端明确交卷成功后才清除本机草稿
  clearExamTimers();removeStore(key());restoredDraft=false;lastSyncedAnswers=null;submitting=false
  await openPaper(pid,true)
 }catch(e){
  submitting=false
  const code=e.code||''
  if(code==='DRAFT_CONFLICT'){
   await enterDraftConflict(e.revision??e.data?.revision,e.message)
   return
  }
  if(code==='EXAM_PAUSED'){clearExamTimers();renderPausedView(e.data);return}
  if(code==='EXAM_EXPIRED'){clearExamTimers();renderExpiredView(e.data);return}
  if(code==='EXAM_NOT_STARTED'){clearExamTimers();renderNotStartedView(e.data);return}
  if(code==='ALREADY_SUBMITTED'){clearExamTimers();removeStore(key());await openPaper(pid,true);return}
  if(btnEl&&btnEl.isConnected){btnEl.disabled=false;btnEl.innerHTML=old}
  toast(e.message||'提交失败，请重试')
  const tip=code==='INVALID_REVISION'
   ?(e.message||'草稿版本无效，请点击查询最终状态刷新。')
   :(e.message||'提交失败，本机草稿已保留，可重试或查询最终状态。')
  question(tip)
 }
}
function review(){
 clearExamTimers();examPaused=false;draftConflict=null
 const complete=!!R.answers
 let html=Q.map((q,i)=>{
  const ans=complete?R.answers[i]:null
  return `<div class="card"><span class="pill">${esc(q.tag)}</span><h3>${i+1}. ${esc(q.title)}</h3>
  ${q.options.map((o,j)=>`<p class="${j==q.answer?'good':(isValidAns(ans)&&ans==j)?'bad':''}">${letters[j]}. ${esc(o)}</p>`).join('')}
  <div class="note">${complete?'学生答案 '+formatAnswerLetter(ans)+'　':''}正确答案 ${formatAnswerLetter(q.answer)}<br>${esc(q.why)}</div></div>`
 }).join('')
 if(complete&&role=='student'){
  let correctCount=0,wrongCount=0,unansweredCount=0
  Q.forEach((q,i)=>{
   const ans=R.answers[i]
   if(!isValidAns(ans))unansweredCount++
   else if(ans===q.answer)correctCount++
   else wrongCount++
  })
  html=stats([['成绩',R.score+' 分'],['正确',correctCount+' 题'],['错误',wrongCount+' 题'],['未作答',unansweredCount+' 题']])+`<div class="row wrap">${(wrongCount+unansweredCount)>0?btn('重做本次错题','redoThis()'):''}${btn('知识图谱','go(1)','')+btn('学习空间','go(3)','')}</div>`+html
 }
 if(complete)html+=btn(native?'复制复习笔记':'下载复习笔记','notes()','wide')
 frame(`<div class="narrow stack">${paperHeading()}${training?'<small>练习记录独立保存，不改变考试分数。</small>':''}${html}</div>`,role=='student'?1:0,inPaper)
}
async function notes(){
 const title=training||S.papers.find(p=>p.id==pid)?.title||'试卷'
 const text=[title+' · '+R.score+' 分','复习重点',...Q.map(q=>q.tag),'逐题对照',...Q.map((q,i)=>
  (i+1)+'. '+q.title+'\n我的选择：'+formatOptionText(q,R.answers[i])+'\n正确答案：'+formatOptionText(q,q.answer)+'\n'+q.why),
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
  // 返回成绩复盘时保持原 focusTopic（仅在越界时归零）
  if(focusTopic>=groups.length)focusTopic=0
 }catch(e){
  studyError=e.message||'学习数据加载失败，请重试。'
 }
}
async function retryLoadStudy(tab){
 clearExamTimers()
 frame(`<div class="narrow stack">${statusCard('loading','正在重新加载学习数据…')}</div>`,tab)
 const view=root.firstElementChild
 await loadStudy()
 if(!view?.isConnected)return
 ;[null,recap,assistantPage,space][tab]?.()
}
function begin(qs,label){
 if(!qs.length)return toast('没有需要重做的题')
 clearExamTimers()
 submitting=false;restoredDraft=false;examLocked=false;examPaused=false;draftConflict=null;examLockReason='';examSettling=false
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
 clearExamTimers()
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
 clearExamTimers()
 if(studyError)return frame(`<div class="narrow stack"><h1>学习空间</h1>${statusCard('error','学习空间加载失败',studyError,btn('重试','retryLoadStudy(3)','primary'))}</div>`,3)
 frame(`<div class="narrow stack"><h1>学习空间</h1><p class="muted">按历史错题归类，选择一个知识点开始复习。</p>
 ${groups.map((g,i)=>`<button class="topicCard" onclick="detail(${i})"><span class="ico">${String(i+1).padStart(2,'0')}</span><div><h3>${esc(g.tag)}</h3><small>${g.items.length} 道错题 · 讲义 / 讲解视频 / 思维导图</small></div><b>›</b></button>`).join('')||empty('还没有错题。完成考试后，错题会自动归入学习空间。')}</div>`,3)
}

let resource=null,topicTab=0
async function detail(i,ai=false){
 clearExamTimers()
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
function isVideoUnknown(state){
 return state?.status==='unknown'||state?.code==='VIDEO_CREATE_UNKNOWN'
}
function renderVideoBlock(){
 const parts=[]
 if(movieBusy)parts.push(statusCard('loading',resource.hasTask?'正在查询视频进度…':'正在提交视频生成任务…'))
 if(videoError)parts.push(statusCard('error','视频请求失败',videoError,btn('重试','movie()','primary')))
 if(videoState){
  const [label,cls]=VIDEO_STATUS[videoState.status]||[String(videoState.status||'未知状态'),'badge-info']
  parts.push(`<div class="row wrap"><small>任务状态</small><span class="pill ${cls}">${esc(label)}</span></div>`)
  if(videoState.message)parts.push(`<p class="muted">${esc(videoState.message)}</p>`)
  if(isVideoUnknown(videoState)){
   parts.push(`<div class="video-warn-box" role="alert"><b>创建结果待核实</b><p>请求超时或服务状态不明，为避免重复计费，已禁止再次创建任务。请联系管理员核实或稍后刷新页面查看。</p></div>`)
  }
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
 clearExamTimers()
 if(!resource)return
 topicTab=t
 const g=groups[focusTopic],l=resource.lesson
 const src=String(l.source||'本地整理'),srcCls=/AI/i.test(src)?'badge-info':'badge-ok'
 const branches=Array.isArray(l.branches)?l.branches:[]
 const videoUnknown=isVideoUnknown(videoState)||resource.taskStatus==='unknown'
 const videoCreating=videoState?.status==='creating'||resource.taskStatus==='creating'
 const movieBtnLabel=movieBusy?'处理中…':videoUnknown?'结果待核实（已禁止重复创建）':videoCreating?'查询创建进度':resource.hasTask?'查询视频进度':'使用 Seedance 生成视频'
 const movieBtnDisabled=movieBusy||videoUnknown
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
   ${S.models.video?`<button id="movieBtn" class="primary" ${movieBtnDisabled?'disabled':''} onclick="movie(this)">${movieBtnLabel}</button>`:'<div class="note">当前为分镜脚本。配置 Seedance 后可生成讲解视频。</div>'}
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
 <h2>关联错题</h2>${g.items.map(item=>`<details class="card"><summary>${esc(item.exam)} · 第 ${item.number} 题</summary><h3>${esc(item.q.title)}</h3>${isValidAns(item.choice)?`<p class="bad">误选　${esc(formatOptionText(item.q,item.choice))}</p>`:'<p class="muted">作答　未作答</p>'}<p class="good">正确　${esc(formatOptionText(item.q,item.q.answer))}</p><p class="note">${esc(item.q.why)}</p></details>`).join('')}</div>`,3)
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
 if(isVideoUnknown(videoState)||resource.taskStatus==='unknown')return toast('创建结果不确定，已禁止重复提交')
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
  resource.taskStatus=r.status
  if(isVideoUnknown(r)){
   resource.hasTask=true;resource.taskStatus='unknown'
  }else if(r.status==='creating'){
   resource.hasTask=true
  }else if(['failed','expired','cancelled','canceled'].includes(r.status)){
   resource.hasTask=false
  }else{
   resource.hasTask=true
  }
  if(topicTab==1)material(1)
 }catch(e){
  if(reqId!==lessonReqId||!mount?.isConnected)return
  movieBusy=false
  if(e.code==='VIDEO_CREATE_UNKNOWN'){
   videoState={status:'unknown',code:e.code,message:e.message||'创建结果不确定，请勿重复提交。'}
   resource.hasTask=true;resource.taskStatus='unknown';videoError=null
  }else if(e.code==='VIDEO_CREATE_FAILED'){
   videoState={status:'failed',code:e.code,message:e.message||'视频任务创建失败，可确认后重试。'}
   resource.hasTask=false;resource.taskStatus='failed';videoError=null
  }else{
   videoError=e.message||'视频服务请求失败，请重试。'
  }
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
// 本标签页按账号和知识点隔离；退出清除会话。外部接口只携带最近六轮。
let chatTurns=[],chatKey='',chatEpoch=0,releaseAvatar=null,autoRead=false
function closeTutor(){
 chatEpoch++;askPending=false;lastAsked=''
 if(releaseAvatar){releaseAvatar();releaseAvatar=null}
 stopSpeech()
}
function clearTutorSession(){
 closeTutor()
 chatTurns=[];chatKey='';autoRead=false
 try{for(const k of Object.keys(sessionStorage))if(k.startsWith('zh-tutor:'))sessionStorage.removeItem(k)}catch{}
}
function resetTutor(){
 if(!confirm('清空当前知识点的聊天记录并重新开始？'))return
 try{sessionStorage.removeItem(chatKey)}catch{}
 assistantPage()
}
async function showTutor(host){
 if(!host?.isConnected)return
 try{
  const {mount}=await import('/avatar.js')
  if(!host.isConnected||host.querySelector('video'))return
  releaseAvatar=mount(host)
 }catch{
  host.dataset.ready='unavailable'
  host.textContent='当前设备无法使用 3D，可继续文字对话。'
 }
}
function tutorHistory(){
 const log=$('turns')
 if(!log)return
 log.innerHTML=chatTurns.map(([q,a])=>`<div class="bubble student-msg">${esc(q)}</div><div class="bubble tutor-msg">${esc(a)}</div>`).join('')
}
function scrollChat(){
 const area=$('conversation')
 if(area)area.scrollTop=area.scrollHeight
}
function togglePortrait(el){
 const folded=el.closest('.tutor-layout').classList.toggle('folded')
 el.textContent=folded?'展开形象':'收起形象'
 el.setAttribute('aria-expanded',String(!folded))
 scrollChat()
}
function assistantPage(){
 clearExamTimers()
 closeTutor()
 if(studyError)return frame(`<div class="narrow stack"><h1>学衡</h1>${statusCard('error','学习上下文加载失败',studyError,btn('重试','retryLoadStudy(2)','primary'))}</div>`,2)
 const tag=groups[focusTopic]?.tag||''
 chatKey='zh-tutor:'+JSON.stringify([S.demo,S.user,tag])
 try{
  const data=JSON.parse(sessionStorage.getItem(chatKey)||'[]')
  chatTurns=data.filter(p=>Array.isArray(p)&&p.length===2&&p.every(v=>typeof v==='string')).slice(-24)
 }catch{chatTurns=[]}
 const mode=S.models.avatar?'数字人接口':S.models.chat?'AI 辅导':'本地复习'
 const welcome=S.models.avatar||S.models.chat?'可以直接问我，也可以接着追问。问题、当前知识点资料和最近六轮对话会发给已配置的文本服务。':'本地复习支持错因回顾、复习计划和练习提示。自由对话需配置文本模型。'
 frame(`<div class="tutor-layout">
  <section class="mentor">
   <div class="portrait">
    <div class="mentor-name"><h1>学衡</h1><small>${mode}</small></div>
    <div id="actor"><span class="spinner"></span></div>
    <small class="drag-hint">轻点打招呼 · 拖动转头</small>
   </div>
   <div class="mentor-controls">
    ${groups.length?`<label>当前知识点<select id="topicPick" onchange="focusTopic=+this.value;assistantPage()">${groups.map((g,i)=>`<option value="${i}" ${i==focusTopic?'selected':''}>${esc(g.tag)}</option>`).join('')}</select></label>`:'<strong>学习助手</strong>'}
    <div class="row wrap">${tag?btn('重做错题','retry('+focusTopic+')','link')+btn('看讲义','detail('+focusTopic+')','link'):btn('去考试大厅','go(0)','link')}</div>
   </div>
  </section>
  <section class="dialogue">
   <div class="between chat-heading"><strong>辅导对话</strong><div><button class="link fold-portrait" aria-expanded="true" onclick="togglePortrait(this)">收起形象</button><button class="link" onclick="resetTutor()">＋ 新对话</button></div></div>
   <div id="conversation" role="log" aria-label="辅导对话">
    <small class="chat-info">${welcome}</small>
    ${chatTurns.length?'':`<div id="welcomeChat" class="welcome-chat"><b>${tag?'一起复习「'+esc(tag)+'」':'今天想学什么？'}</b><p>${tag?'从这道题开始，先说说你的思路。':'可以问一个概念，也可以让我一步一步讲解。'}</p>${tag?`<div class="focus-question">${esc(groups[focusTopic].items[0].q.title)}</div>`:''}</div>`}
    <div id="turns"></div>
    <div id="questionNow" class="bubble student-msg" hidden></div>
    <div id="response" aria-live="polite"></div>
   </div>
   <div class="composer">
    <div id="askChips" class="row wrap">${['讲讲错因','复习计划','给我练习'].map((v,i)=>btn(v,'ask(this,'+i+')','chip')).join('')}</div>
    <div class="row input-line"><textarea rows="1" aria-label="向学衡提问" id="prompt" maxlength="500" placeholder="问学衡，或继续追问…" onkeydown="if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();ask($('askBtn'))}"></textarea><button id="askBtn" onclick="ask(this)" class="primary">发送</button></div>
    <div class="row speech-tools"><button id="speakBtn" type="button" class="link" onclick="speak()">朗读 / 停止</button><label><input type="checkbox" ${autoRead?'checked':''} onchange="autoRead=this.checked">自动朗读</label></div>
    <span id="speechStatus" class="speech-status" role="status"></span>
   </div>
  </section></div>`,2)
 tutorHistory();scrollChat();showTutor($('actor'))
}
function retryLastAsk(){
 if(lastAsked)ask($('askBtn'),undefined,lastAsked)
}
async function ask(el,i,overrideMsg){
 if(askPending)return
 const message=overrideMsg!==undefined?overrideMsg:(i===undefined?($('prompt')?.value.trim()||''):['请讲讲错因','制定复习计划','给我练习'][i])
 if(!message)return toast('请输入问题')
 const box=$('response'),actor=$('actor'),epoch=chatEpoch
 if(!box)return
 stopSpeech();setSpeechUI(false,'')
 askPending=true;lastAsked=message
 actor.classList.add('actor-thinking')
 setAskDisabled(true)
 $('welcomeChat')?.remove()
 tutorHistory()
 $('questionNow').textContent=message;$('questionNow').hidden=false
 box.className=''
 box.innerHTML=statusCard('loading','学衡正在思考…','正在结合当前知识点整理回答。')
 scrollChat()
 let read=false
 try{
  const history=chatTurns.slice(-6).map(([q,a])=>[q,a.slice(0,2000)])
  const r=await api('tutor',{tag:groups[focusTopic]?.tag||'',message,history})
  if(!box.isConnected||epoch!==chatEpoch)return
  if(!r.text?.trim())throw Error('暂未收到回答，请重试')
  box.className='bubble tutor-msg';box.textContent=r.text
  chatTurns.push([message,r.text]);chatTurns=chatTurns.slice(-24)
  try{sessionStorage.setItem(chatKey,JSON.stringify(chatTurns))}catch{}
  if(i===undefined&&$('prompt').value.trim()===message)$('prompt').value=''
  read=autoRead&&!r.video
  if(r.video&&isSafeHttps(r.video)){
   const video=document.createElement('video')
   video.playsInline=true;video.src=r.video;video.controls=true
   video.onerror=()=>{
    if(!video.isConnected)return
    actor.replaceChildren()
    showTutor(actor)
    setSpeechUI(false,'讲解视频加载失败，已恢复三维助教。')
   }
   if(releaseAvatar){releaseAvatar();releaseAvatar=null}
   actor.replaceChildren(video)
  }
 }catch(e){
  if(!box.isConnected||epoch!==chatEpoch)return
  box.innerHTML=statusCard('error','提问失败',e.message||'服务暂时不可用，请重试。',btn('重试','retryLastAsk()','primary'))
 }finally{
  if(epoch===chatEpoch&&box.isConnected){
   askPending=false;actor.classList.remove('actor-thinking')
   setAskDisabled(false);scrollChat()
   if(read)speak()
  }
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
 const text=(chatTurns.at(-1)?.[1]||'').trim()
 if(!text)return toast('暂无可朗读内容')
 try{
  const line=new SpeechSynthesisUtterance(text)
  const epoch=chatEpoch
  line.lang='zh-CN'
  line.onstart=()=>epoch===chatEpoch&&setSpeechUI(true,'正在朗读…')
  line.onend=()=>epoch===chatEpoch&&setSpeechUI(false,'')
  line.onerror=()=>epoch===chatEpoch&&setSpeechUI(false,'语音朗读不可用，文字内容不受影响。')
  speechSynthesis.speak(line)
 }catch{
  setSpeechUI(false,'语音朗读不可用，文字内容不受影响。')
 }
}

// 恢复联网时自动核对状态并重试未同步草稿（存在冲突或暂停时绝不自动覆盖）；切回前台/聚焦时轻量轮询 /state
window.addEventListener('online',()=>{
 pollExamState(false)
 if(!training&&role=='student'&&R&&!R.answers&&$('syncBar')?.isConnected&&!examLocked&&!examPaused&&!draftConflict&&!submitting){
  if(draftSyncState==='offline'&&A?.some(v=>v!==null))syncDraft(true)
 }
})
document.addEventListener('visibilitychange',()=>{
 if(document.visibilityState==='visible')pollExamState(false)
})
window.addEventListener('focus',()=>{pollExamState(false)})

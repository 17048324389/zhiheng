const $=s=>document.getElementById(s),root=$('root'),roles={student:'学生',teacher:'教师',admin:'管理员'},letters='ABCD'
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;')
let S,role='student',timer,draft=[],paperTitle='',pid,Q,A,index,R
const native=location.search.includes('native')
function toast(s){
  const el=$('toast')
  if(!el)return
  el.textContent=s==null?'':String(s)
  clearTimeout(timer)
  timer=setTimeout(()=>{el.textContent=''},3400)
}
// 根据后端返回的 Unix 秒级时间戳校准本地时钟偏移，确保倒计时与服务端一致
function syncClock(data){
  if(data&&typeof data.now==='number'&&Number.isFinite(data.now)){
    localOffset=data.now-Date.now()/1000
  }
}
async function api(op,d={},opts={}){
  let r
  const init={method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)}
  if(opts&&opts.signal)init.signal=opts.signal
  try{
    r=await fetch('/'+op,init)
  }catch(e){
    if(e?.name==='AbortError'||opts?.signal?.aborted){
      const err=new Error('已停止生成')
      err.code='ABORTED';err.aborted=true;err.status=0;err.data={}
      throw err
    }
    const err=new Error('网络异常或本地服务未启动，请稍后重试')
    err.code='NETWORK_ERROR';err.network=true;err.status=0;err.data={}
    throw err
  }
  const text=await r.text()
  let x
  try{
    x=text?JSON.parse(text):{}
  }catch(_){
    const err=new Error('服务返回异常（HTTP '+r.status+'），请稍后重试')
    err.code='INVALID_JSON';err.status=r.status;err.data={}
    throw err
  }
  syncClock(x)
  if(x.login){
    demo=x.demo;login()
    const err=new Error('请重新登录')
    err.code='LOGIN_REQUIRED';err.status=r.status;err.data=x
    throw err
  }
  if(x.error||!r.ok){
    const err=new Error(x.error||('请求失败（HTTP '+r.status+'），请稍后重试'))
    err.status=r.status
    err.code=typeof x.code==='string'?x.code:''
    err.data=x
    if(typeof x.revision==='number')err.revision=x.revision
    throw err
  }
  return x
}
window.onunhandledrejection=e=>{
  if(e.reason?.aborted||e.reason?.code==='ABORTED')return
  toast(e.reason?.message||'请检查本地服务')
}
const icon=i=>`<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="${['M4 4h11l5 5v11H4z M8 12l3 3 6-7','M6 3h12v18H6z M9 8h6M9 12h6M9 16h3','M21 12a9 9 0 1 1-9-9M8 11l4 4L21 5','M4 20V4M4 20h17M8 15l4-5 3 2 6-7'][i]}"/></svg>`

const art=`<svg class="art" viewBox="0 0 350 240" aria-hidden="true">
<defs><linearGradient id="paper" x2=".6" y2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="#d8e7ff"/></linearGradient><linearGradient id="pen"><stop stop-color="#ffbd42"/><stop offset=".5" stop-color="#ffe090"/><stop offset="1" stop-color="#ff9825"/></linearGradient></defs>
<circle cx="177" cy="124" r="110" fill="#fff" opacity=".13"/><ellipse cx="179" cy="215" rx="115" ry="13" fill="#1844b9" opacity=".15"/>
<g transform="rotate(-13 164 120)"><rect x="81" y="27" width="151" height="186" rx="18" fill="#183ba9"/><rect x="85" y="22" width="151" height="186" rx="18" fill="#789bff"/><rect x="96" y="32" width="129" height="164" rx="11" fill="url(#paper)"/><rect x="128" y="17" width="65" height="25" rx="8" fill="#284fd2"/>
<path d="M117 65h56" stroke="#3661eb" stroke-width="10" stroke-linecap="round"/><path d="M145 96h58m-58 31h48m-48 31h57" stroke="#b1c7f7" stroke-width="8" stroke-linecap="round"/>
<path d="M113 93l6 6 11-12m-17 37 6 6 11-12m-17 37 6 6 11-12" stroke="#3966ed" fill="none" stroke-width="5" stroke-linecap="round"/></g>
<g transform="rotate(32 248 104)"><rect x="234" y="18" width="26" height="121" rx="7" fill="url(#pen)"/><path d="M234 36h26" stroke="white" stroke-width="7"/><path d="M234 136h26l-13 29" fill="#ffdaa8"/><path d="M242 154h10l-5 12" fill="#1d397b"/></g>
<circle cx="231" cy="178" r="37" fill="#079c90"/><circle cx="231" cy="174" r="37" fill="#32d9b1"/><path d="M214 174l12 12 22-24" stroke="white" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
<path fill="#ffce54" d="M51 61l5 14 14 5-14 5-5 14-5-14-14-5 14-5zM304 121l4 11 11 4-11 4-4 11-4-11-11-4 11-4z"/></svg>`
const btn=(t,fn,c='primary')=>`<button class="${c}" onclick="${fn}">${t}</button>`
let demo=false,active=0,tabTimer,localOffset=0,training=null,groups=[],records={},focusTopic=0
const params=new URLSearchParams(location.search), inPaper=native&&params.has('paper')
const paths={
  home:'M3 10l9-7 9 7v10h-7v-6h-4v6H3z',
  review:'M4 4h16v16H4z M8 15v-3m4 3V8m4 7v-5',
  learn:'M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1z M12 6v14',
  person:'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M4 21a8 7 0 0 1 16 0',
  create:'M4 7v13h13 M7 17l4-1L21 6l-3-3L8 13z M15 6l3 3',
  wall:'M3 4h18v13h-7l-5 4v-4H3z M7 9h10M7 13h6',
  clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M12 7v5l4 2',
  spark:'M12 2q1 9 10 10-9 1-10 10Q11 13 2 12 11 11 12 2z',
  people:'M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0M2 20a7 6 0 0 1 14 0M17 4a4 4 0 0 1 0 7M18 14q4 1 4 6',
  reload:'M20 4v6h-6 M20 10a8 8 0 1 0 0 5',
  logo:'M3 16L12 3l1 13H3zm13-9 5 9h-5zM3 20h18'
}
const svg=(key,n=23)=>`<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[key]}"/></svg>`
const brand=`<div class="brand"><span class="logo">${svg('logo',26)}</span>知衡</div>`
const now=()=>Date.now()/1000+localOffset
const when=t=>t?new Date(t*1000).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}):'随时开考'
const isPaperExpired=p=>!!(p&&(p.expired||(p.endAt&&p.endAt<=now())))
function countdown(target){
  const diff=Math.max(0,Math.ceil(target-now()))
  if(diff<=0)return '已到时'
  const d=Math.floor(diff/86400),h=Math.floor((diff%86400)/3600),m=Math.floor((diff%3600)/60),s=diff%60
  const pad=v=>String(v).padStart(2,'0')
  return d>0?`${d}天 ${pad(h)}:${pad(m)}:${pad(s)}`:`${pad(h)}:${pad(m)}:${pad(s)}`
}
// 每秒同步更新大厅/日程中的开考与截止倒计时，到点后自动刷新列表状态
function startCountdownTimer(items,onZero){
  clearInterval(tabTimer)
  if(!items||!items.length)return
  tabTimer=setInterval(()=>{
    const startPills=document.querySelectorAll('[data-countdown]')
    const endPills=document.querySelectorAll('[data-end-countdown]')
    if(!startPills.length&&!endPills.length){clearInterval(tabTimer);return}
    let expired=false
    startPills.forEach(el=>{
      const target=+el.dataset.countdown
      if(target<=now())expired=true
      else el.textContent='距开考 '+countdown(target)
    })
    endPills.forEach(el=>{
      const target=+el.dataset.endCountdown
      if(target<=now())expired=true
      else el.textContent='剩余 '+countdown(target)
    })
    if(expired){clearInterval(tabTimer);onZero()}
  },1000)
}
const empty=s=>`<div class="card empty">${svg('learn',32)}<p>${esc(s)}</p></div>`
const tabs=(a,t,f)=>`<div class="tabs">${a.map((s,i)=>btn(s,f+'('+i+')',t==i?'sel':'')).join('')}</div>`
async function busy(el,action,label='请稍候…'){
  if(!el||el.disabled||el.dataset.busy)return
  const old=el.innerHTML
  el.disabled=true
  el.dataset.busy='1'
  el.setAttribute('aria-busy','true')
  el.textContent=label
  try{
    await action()
  }finally{
    delete el.dataset.busy
    el.disabled=false
    el.removeAttribute('aria-busy')
    el.innerHTML=old
  }
}
function login(adminMode=false,byPassword=false){
  resetHub();clearTutorSession()
  const emailValue=$('email')?.value||''
  clearInterval(tabTimer)
  if(window.speechSynthesis?.speaking)speechSynthesis.cancel()
  S=null;topic='Android';grade='';startAt='';durationMinutes='';groups=[];records={};draft=[];paperTitle='';training=null;focusTopic=0
  if(native&&!params.has('login')){location.href='examapp://logout';return}
  root.innerHTML=`<div class="login"><div class="intro">${brand}<div class="kicker">在线考试系统</div>
  <canvas id="room" aria-label="可旋转的立体考场"></canvas>
  <div class="tip" id="seat">左右拖动旋转考场 · 点选一张课桌</div></div>
  <form class="form" onsubmit="event.preventDefault();sign(this)"><div class="between"><h1>欢迎来到知衡</h1><span class="pill">${demo?'体验版':'校园版'}</span></div>
  <p class="muted">${demo?'选择一个示例账号。验证码自动填入，不发送邮件。':adminMode?'管理员使用独立账号登录，无需校园邮箱。':'学生和教师请使用 @dlmu.edu.cn 邮箱，首次验证自动注册。'}</p>
  ${demo?`<div class="sample-list" role="group" aria-label="体验账号">${Object.entries(roles).map(([k,v])=>`<button type="button" onclick="sample('${k}',this)" aria-pressed="${k==='student'}"><strong>${v}</strong><span>${k}@dlmu.edu.cn</span></button>`).join('')}</div>`:`<div class="tabs auth-tabs"><button type="button" class="${!adminMode&&!byPassword?'sel':''}" onclick="login()">验证码登录</button><button type="button" class="${byPassword?'sel':''}" onclick="login(false,true)">密码登录</button><button type="button" class="${adminMode?'sel':''}" onclick="login(true)">管理员</button></div>`}
  ${adminMode?`<label>管理员账号<input id="adminName" autocomplete="username" maxlength="64" required></label>
  <label>密码<input id="adminPassword" autocomplete="current-password" type="password" maxlength="128" required></label>`:`
  ${demo?'<input id="email" type="hidden" value="student@dlmu.edu.cn">':'<label>校园邮箱<input id="email" type="email" autocomplete="email" placeholder="学号或工号@dlmu.edu.cn" required></label>'}
  ${byPassword?`<label>登录密码<input id="userPassword" type="password" maxlength="128" autocomplete="current-password" required placeholder="输入登录密码"></label>`:`<label>邮箱验证码</label><div class="row otp"><input id="otp" placeholder="6 位验证码" required inputmode="numeric" maxlength="6" autocomplete="one-time-code"><button type="button" id="request" onclick="requestCode(this)">获取验证码</button></div>`}
  `}
  <button class="primary wide" id="signin">${adminMode?'管理员登录':byPassword?'登录':'验证并登录'}　→</button><div class="muted" id="hint" role="status">${demo?'使用真实邮箱？请在电脑上停止体验版，再打开「启动知衡校园版.cmd」。':adminMode?'仅限平台管理员使用。':byPassword?'忘记密码时，可切换至验证码登录。':'验证码 5 分钟内有效。教师身份由校园邮箱名单识别。'}</div></form></div>`
  if(!demo&&$('email'))$('email').value=emailValue
  if(typeof classroom==='function')classroom()
}
function sample(k,b){
  $('email').value=k+'@dlmu.edu.cn';$('otp').value=''
  const hint=$('hint');hint.className='muted';hint.textContent='已选择'+roles[k]+'，点击获取验证码后即可登录。'
  for(let el of b.parentElement.children)el.setAttribute('aria-pressed',String(b===el))
}
function requestCode(el){return busy(el,async()=>{
  const hint=$('hint')
  try{
    const email=$('email').value.trim()
    const r=await api('code',{email})
    if(!el.isConnected||$('email').value.trim()!==email)return
    if(hint)hint.className='muted'
    if(r.sample){$('otp').value=r.sample;if(hint)hint.textContent='已填入体验验证码，请点击验证并登录。'}
    else{if(hint)hint.textContent='验证码已发送，请查收校园邮箱。';$('otp').focus()}
  }catch(e){
    if(hint){hint.className='bad';hint.textContent=e.message}
    toast(e.message)
  }
},'发送中…')}
async function sign(form){
  const hint=$('hint')
  await busy($('signin'),async()=>{
    try{
      if($('adminName'))await api('admin-login',{username:$('adminName').value.trim(),password:$('adminPassword').value})
      else{
        const email=$('email').value.trim()
        const result=$('userPassword')?await api('password-login',{email,password:$('userPassword').value}):await api('login',{email,code:$('otp').value})
        if(result.needsPassword)return setupPassword(result.user)
      }
      if(native)location.href='examapp://workspace'
      else await go(0)
    }catch(e){
      if(hint){hint.className='bad';hint.textContent=e.message}
      toast(e.message)
    }
  },'登录中…')
}
function setupPassword(email){
  root.innerHTML=`<dialog class="password-dialog" aria-labelledby="setupTitle">
    <form class="stack" id="setupForm">
      <div class="between">${brand}<span class="pill">邮箱已验证</span></div>
      <h1 id="setupTitle">设置登录密码</h1>
      <p class="muted">${esc(email)}<br>设置后，可使用密码或邮箱验证码登录。</p>
      <input autocomplete="username" type="hidden" value="${esc(email)}">
      <label>新密码<input type="password" id="firstPassword" placeholder="至少 8 位" autocomplete="new-password" minlength="8" maxlength="128" required></label>
      <label>确认密码<input type="password" id="repeatPassword" placeholder="再次输入密码" autocomplete="new-password" minlength="8" maxlength="128" required></label>
      <div role="alert" class="bad" id="setupError"></div>
      <button class="primary wide" id="savePassword">保存并进入知衡</button>
      <button type="button" class="link" onclick="logout()">返回登录</button>
    </form></dialog>`
  const dlg=root.querySelector('dialog')
  dlg.oncancel=e=>e.preventDefault()
  dlg.showModal()
  $('setupForm').onsubmit=e=>{
    e.preventDefault()
    const password=$('firstPassword').value,error=$('setupError')
    if(password!==$('repeatPassword').value){error.textContent='两次输入的密码不一致';return}
    busy($('savePassword'),async()=>{
      try{
        await api('set-password',{password})
        dlg.close()
        if(native)location.href='examapp://workspace'
        else await go(0)
      }catch(err){error.textContent=err.message}
    })
  }
}
async function logout(){await api('logout');login()}
function frame(body,tab=active,hide=false){
  dismissHub();if($('actor'))closeTutor()
  clearInterval(tabTimer);active=tab
  if(window.speechSynthesis?.speaking)speechSynthesis.cancel()
  const menus=role=='student'?[['考试大厅','home'],['成绩复盘','review'],['学衡','spark'],['学习空间','learn'],['我的','person']]:
    role=='teacher'?[['考试管理','home'],['出题','create'],['考情分析','review'],['我的','person']]:[['平台概览','home'],['账号管理','people'],['回音壁','wall'],['我的','person']]
  let nav=menus.map(([name,key],i)=>btn(svg(key)+'<span>'+name+'</span>','go('+i+')',(i==tab?'current ':'')+(key=='spark'?'center':''))).join('')
  const initial=esc((S?.name||'?')[0])
  root.innerHTML=`<header><div class="between">${brand}<div class="user">${hide?"":hubButtons()}${demo?'<span class="pill">体验版</span>':''}<small>${roles[role]}端</small><b>${esc(S?.name||'')}</b><span class="avatar">${initial}</span></div></div></header>
  <div class="page">${body}</div>${hide?'':`<nav aria-label="底部导航">${nav}</nav>`}`
  window.scrollTo(0,0)
  mountHub(hide)
}
async function refresh(){
  S=await api('state');role=S.role;demo=S.demo
  syncClock(S)
}
function showError(msg,retryFn,tab=active){
  const body=`<div class="narrow stack"><div class="status-card status-error"><div><b>加载失败</b><p>${esc(msg)}</p><div class="retry-row">${btn('重试',retryFn,'primary')}</div></div></div></div>`
  if(S)frame(body,tab)
  else root.innerHTML=`<div class="page">${body}</div>`
}
// 统一角色路由分发：学生(5 tab)、教师(4 tab)、管理员(4 tab)
async function go(i,reuseState=false){
  if(inPaper){location.href='examapp://home/'+i;return}
  training=null
  try{
    if(!reuseState&&!(role==='admin'&&S&&(i===0||i===1||i===2||i===3)))await refresh()
    if(!i)return hall()
    if(role=='student'){
      if(i==4)return profile()
      await loadStudy()
      return [null,recap,assistantPage,space][i]()
    }
    if(i==3)return profile()
    if(role=='teacher')return i==1?editor():analysis()
    return i==1?accounts():wall()
  }catch(e){
    if(e.message==='请重新登录')return
    showError(e.message||'请求失败，请稍后重试','go('+i+')',i)
  }
}
const stats=a=>`<div class="stats${a.length>=4?' stats-4':''}">${a.map(([k,v],i)=>`<div><span class="ico ${['','mint','orange','slate'][i%4]}">${icon(i%4)}</span><div><small>${esc(k)}</small><b>${v}</b></div></div>`).join('')}</div>`
// 仅在后端返回 S.setup 时展示校园配置状态卡片，避免误导未配置环境
function setupCard(){
  if(role!='admin'||!S.setup)return ''
  const mailOk=!!S.setup.mailConfigured
  const teachers=Number(S.setup.teacherCount)||0
  const classes=Number(S.setup.classCount)||0
  return `<h2>校园配置状态</h2><div class="card"><div class="setup-grid">
  <div class="setup-item"><small>发件配置</small><div><span class="${mailOk?'badge-info':'badge-warn'}">${mailOk?'已填写（未实测收信）':'未填写'}</span></div></div>
  <div class="setup-item"><small>教师名单数</small><b>${teachers} 人</b></div>
  <div class="setup-item"><small>配置班级数</small><b>${classes} 个</b></div>
  </div><p class="setup-note">配置已填仅表示本机 .env 非空，不代表真实收信或外部接口联调成功</p></div>`
}
// 安全读取本机未提交的考试草稿进度（匹配 study.js 的 exam-<demo>-<user>-<pid>- 前缀）
function findLocalDraftProgress(p){
  if(!S||!p||p.result)return null
  const prefix=`exam-${S.demo}-${S.user}-${p.id}-`
  try{
    for(let i=0;i<localStorage.length;i++){
      const k=localStorage.key(i)
      if(k&&k.startsWith(prefix)){
        const arr=JSON.parse(localStorage.getItem(k)||'null')
        if(Array.isArray(arr)&&arr.length){
          const answered=arr.filter(v=>v!==null&&v!==undefined).length
          if(answered>0)return {answered,total:arr.length}
        }
      }
    }
  }catch(_){}
  return null
}
function hall(filter=0){
  const stu=role=='student',ad=role=='admin',all=S.papers,done=all.filter(p=>p.result),pending=all.filter(p=>!p.result&&p.active&&!isPaperExpired(p))
  const current=pending.filter(p=>p.start<=now()),future=pending.filter(p=>p.start>now()).sort((a,b)=>a.start-b.start)
  const paused=all.filter(p=>!p.result&&!p.active&&!isPaperExpired(p))
  const endedUnsub=all.filter(p=>!p.result&&isPaperExpired(p))
  const list=stu?[current.concat(paused),future,done.concat(endedUnsub)][filter]:[all,all.filter(p=>p.active&&!isPaperExpired(p)),all.filter(p=>!p.active||isPaperExpired(p))][filter]
  const sums=stu?[['待考试',current.length],['未开始',future.length],['已完成',done.length]]:[['已发布',pending.length],['定时开考',future.length],['收到答卷',all.reduce((a,p)=>a+p.submitted,0)]]
  const timers=all.filter(p=>p.active&&!p.result&&(p.start>now()||(p.endAt&&p.endAt>now())))

  let heroHtml=''
  if(stu){
    const withDraft=current.map(p=>({p,d:findLocalDraftProgress(p)})).filter(x=>x.d)
    const draftPick=withDraft.sort((a,b)=>b.d.answered-a.d.answered)[0]
    const activePick=draftPick?.p||current.slice().sort((a,b)=>(a.endAt||4102444800)-(b.endAt||4102444800))[0]
    if(activePick){
      const dp=draftPick?.p.id===activePick.id?draftPick.d:null
      const endTag=activePick.endAt&&activePick.endAt>now()?`<span class="hero-badge" data-end-countdown="${activePick.endAt}">剩余 ${countdown(activePick.endAt)}</span>`:'<span class="hero-badge">不限时</span>'
      const draftTag=dp?`<span class="hero-badge">草稿 ${dp.answered}/${dp.total}</span>`:''
      heroHtml=`<section class="hero hero-focus"><div>
        <div class="hero-kicker">${dp?'继续作答':'正在进行'} · ${esc(activePick.grade||S.grade)}</div>
        <h1>${esc(activePick.title)}</h1>
        <div class="hero-meta-row"><span class="hero-badge">${activePick.count} 道单选题</span><span class="hero-badge">满分 100 分</span>${endTag}${draftTag}</div>
        ${btn((dp?'继续作答':'开始考试')+'　→','openPaper('+activePick.id+')','hero-cta')}
      </div>${art}</section>`
    }else if(future.length){
      const next=future[0]
      heroHtml=`<section class="hero hero-focus"><div>
        <div class="hero-kicker">即将开考 · ${esc(next.grade||S.grade)}</div>
        <h1>${esc(next.title)}</h1>
        <div class="hero-meta-row"><span class="hero-badge">${next.count} 道单选题</span><span class="hero-badge">开考 ${when(next.start)}</span><span class="hero-badge" data-countdown="${next.start}">距开考 ${countdown(next.start)}</span></div>
        ${btn('查看考试安排　→','schedule()','hero-cta')}
      </div>${art}</section>`
    }else if(paused.length){
      const pv=paused[0]
      heroHtml=`<section class="hero hero-focus"><div>
        <div class="hero-kicker">考试已暂停 · ${esc(pv.grade||S.grade)}</div>
        <h1>${esc(pv.title)}</h1>
        <div class="hero-meta-row"><span class="hero-badge">教师已暂时关闭</span><span class="hero-badge">草稿已保留</span></div>
        ${btn('查看状态　→','openPaper('+pv.id+')','hero-cta')}
      </div>${art}</section>`
    }else{
      heroHtml=`<section class="hero hero-focus"><div>
        <div class="hero-kicker">${esc(S.grade)} · 考试大厅</div>
        <h1>当前暂无待考安排</h1>
        <div class="hero-meta-row"><span class="hero-badge">${done.length?'已完成 '+done.length+' 场考试':'暂无待考任务'}</span><span class="hero-badge">随时复盘巩固</span></div>
        ${btn('去成绩复盘　→','go(1)','hero-cta')}
      </div>${art}</section>`
    }
  }else if(ad){
    heroHtml=`<section class="hero hero-focus"><div>
      <div class="hero-kicker">管理员工作台</div>
      <h1>平台概览</h1>
      <div class="hero-meta-row"><span class="hero-badge">${S.users.length} 个账号</span><span class="hero-badge">${S.classes.length?S.classes.length+' 个班级':'待配置班级'}</span></div>
      ${btn('管理账号　→','go(1)','hero-cta')}
    </div>${art}</section>`
  }else{
    heroHtml=`<section class="hero hero-focus"><div>
      <div class="hero-kicker">教师工作台</div>
      <h1>考试管理</h1>
      <div class="hero-meta-row"><span class="hero-badge">${pending.length} 场已发布</span><span class="hero-badge">${all.reduce((a,p)=>a+p.submitted,0)} 份答卷</span></div>
      ${btn('＋ 创建试卷　→','go(1)','hero-cta')}
    </div>${art}</section>`
  }

  const last=done.slice().sort((a,b)=>String(b.result.stamp||'').localeCompare(String(a.result.stamp||'')))[0]
  const recentCard=stu&&last?`<div class="recent-card">
    <span class="ico ${last.result.score>=60?'mint':'orange'}">${svg('review',22)}</span>
    <div class="grow">
      <div class="between wrap"><small>最近成绩 · 快速复盘</small><span class="pill ${last.result.score>=60?'mint':'badge-warn'}">${last.result.score} 分</span></div>
      <strong>${esc(last.title)}</strong>
    </div>
    <div class="recent-card-actions">
      ${btn('复盘错题','openPaper('+last.id+')','')}
      ${btn('问学衡','askAboutPaper('+last.id+')','primary')}
    </div>
  </div>`:''

  const avgScore=done.length?Math.round(done.reduce((s,p)=>s+(Number(p.result?.score)||0),0)/done.length):0
  const progressCard=stu&&done.length?`<div class="progress-card">
    <div class="between wrap"><small>课程考试进度</small><b>${done.length} / ${all.length} 场 · 均分 ${avgScore} 分</b></div>
    <div class="progress-bar-wrap"><progress value="${done.length}" max="${Math.max(1,all.length)}"></progress></div>
  </div>`:''

  frame(`${heroHtml}<div class="quick-strip">${stats(sums)}${progressCard}</div>${recentCard}
  <div class="between"><h2>${stu?'我的考试':'试卷列表'}</h2>${btn(svg('reload',16)+' 刷新','go(0)','link')}</div>
  ${tabs(stu?['进行中','即将开始','已完成']:['全部','已发布','已关闭'],filter,'hall')}
  ${list.length?'<div class="grid">'+list.map(paperTile).join('')+'</div>':empty(stu&&S.grade=='待分班'?'请联系管理员为你的邮箱分班':'此栏暂无考试')}
  ${ad?setupCard()+`<h2>服务配置</h2><div class="card stack">${['chat','video','avatar'].map((k,i)=>`<div class="between">${['文本模型','Seedance','学衡数字人'][i]}<span class="${S.models[k]?'badge-ok':'badge-warn'}">${S.models[k]?'已配置':'未配置'}</span></div>`).join('')}</div>`:''}`,0)
  startCountdownTimer(timers,()=>hall(filter))
}
// 试卷卡片：兼容无 endAt 不限时旧数据，并区分未开始、进行中、已暂停/已关闭、已截止状态
function paperTile(p){
  const stu=role=='student',expired=isPaperExpired(p),after=p.start>now()
  const label=p.result?'已完成':expired?'已截止':!p.active?(stu?'已暂停':'已关闭'):after?'未开始':'进行中'
  const pillCls=label=='进行中'?'mint':label=='未开始'?'badge-info':label=='已截止'?'badge-err':(label=='已暂停'||label=='已关闭')?'badge-warn':''
  const showStartCountdown=after&&!p.result&&p.active&&!expired
  const showEndCountdown=!!(p.endAt&&p.endAt>now()&&p.active&&!p.result&&!after)
  const localDraft=stu&&!p.result&&!expired&&p.active&&!after?findLocalDraftProgress(p):null
  const metaRight=p.result?p.result.score+' 分':stu?(p.endAt?'限时作答':'不限时'):p.submitted+' 份答卷'
  const teacherToggle=stu?'':(expired?'<button disabled>已截止不可重开</button>':btn(p.active?'关闭':'开放','switchPaper('+p.id+',this)',''))
  const actionBtn=stu?(p.result?btn('查看复盘','openPaper('+p.id+')','primary'):expired?'<span class="muted">已截止</span>':!p.active?btn('查看状态','openPaper('+p.id+')',''):after?'<span class="muted">等待开考</span>':btn('进入考试','openPaper('+p.id+')','primary')):btn('查看试题','openPaper('+p.id+')','')
  return `<article class="card paper"><div class="between wrap"><div class="row wrap" style="gap:6px"><span class="pill ${pillCls}">${label}</span>${localDraft?`<span class="badge-info">草稿 ${localDraft.answered}/${localDraft.total}</span>`:''}</div><small>${esc(p.grade)}</small></div>
  <h3>${esc(p.title)}</h3><small>${p.count} 道单选题　·　满分 100 分</small>
  <p class="muted">${svg('clock',15)} <span>${when(p.start)}${p.endAt?' · 截止 '+when(p.endAt):''}</span>${showStartCountdown?` <span class="countdown-pill" data-countdown="${p.start}">距开考 ${countdown(p.start)}</span>`:''}${showEndCountdown?` <span class="countdown-pill" data-end-countdown="${p.endAt}">剩余 ${countdown(p.endAt)}</span>`:''}</p>
  <div class="between wrap"><b>${metaRight}</b><div class="row wrap">
  ${teacherToggle}
  ${actionBtn}
  ${role=='teacher'?btn('考情','analysis('+p.id+')',''):''}</div></div></article>`
}
async function switchPaper(id,el){
  const run=async()=>{await api('switch',{id});await go(0)}
  return el?busy(el,run,'处理中…'):run()
}
function profile(){
  frame(`<div class="narrow stack"><h1>我的</h1><div class="card stack"><div class="row"><span class="avatar profileFace">${esc((S.name||'?')[0])}</span><div><h3>${esc(S.name)} · ${roles[role]}</h3><small>${esc(S.user)}　${esc(S.grade)}</small></div></div>
  <details><summary>编辑个人信息</summary><label>姓名<input maxlength="20" id="nickname" value="${esc(S.name)}"></label>${btn('保存姓名','rename(this)')}</details></div>
  ${btn(svg('clock')+' 考试时间安排 <b>›</b>','schedule()','menu')+btn(svg('wall')+' 回音壁 <b>›</b>','wall()','menu')+btn('退出登录','logout()','wide bad')}</div>`,role=='student'?4:3)
}
async function rename(el){
  const run=async()=>{await api('profile',{name:$('nickname').value});toast('姓名已更新');await refresh();await go(active,true)}
  return el?busy(el,run,'保存中…'):run()
}
function schedule(){
  const arr=S.papers.filter(p=>!p.result&&p.active&&!isPaperExpired(p)).sort((a,b)=>a.start-b.start)
  const timers=arr.filter(p=>p.start>now()||(p.endAt&&p.endAt>now()))
  frame(`<div class="narrow stack">${btn('← 我的','profile()','link')}<h1>考试时间安排</h1>${arr.map(paperTile).join('')||empty('暂无待考安排')}</div>`,role=='student'?4:3)
  startCountdownTimer(timers,()=>schedule())
}
async function wall(){
  if(role==='admin')frame('<div class="narrow stack"><h1>回音壁</h1><p role="status">正在加载留言…</p></div>',2)
  const loadingPage=role==='admin'?root.querySelector('.page'):null
  try{
    const {posts}=await api('wall')
    if(loadingPage&&!loadingPage.isConnected)return
    frame(`<div class="narrow stack"><h1>回音壁</h1><p class="muted">对全平台公开 · 仅管理员可回复，请勿填写隐私信息</p>
    <div class="card"><textarea id="message" maxlength="500" placeholder="分享建议或反馈使用问题…"></textarea>${btn('发布反馈','sendPost(this)')}</div>
    ${posts.length?posts.map(p=>`<article class="card"><div class="between wrap"><b>${esc(p.name)} · ${roles[p.role]||esc(p.role)}</b><small>${esc(p.stamp)}</small></div>
    <p class="pre">${esc(p.message)}</p>${p.reply?`<div class="note"><b>管理员回复</b>　<small>${esc(p.replytime)}</small><br>${esc(p.reply)}</div>`:''}
    ${role=='admin'?`<details><summary>${p.reply?'编辑回复':'回复'}</summary><textarea id="reply${p.id}" maxlength="600">${esc(p.reply||'')}</textarea>${btn('提交回复','sendPost(this,'+p.id+')')}</details>`:''}</article>`).join(''):empty('暂无留言，欢迎发布第一条反馈。')}</div>`,role=='admin'?2:role=='student'?4:3)
  }catch(e){
    if(e.message==='请重新登录')return
    if(loadingPage&&!loadingPage.isConnected)return
    showError(e.message||'加载回音壁失败','wall()',role=='admin'?2:role=='student'?4:3)
  }
}
function sendPost(el,id){return busy(el,async()=>{
  const message=$(id?'reply'+id:'message').value
  await api(id?'reply':'post',{id,message})
  await wall()
},'提交中…')}
function accounts(){
  const hasClasses=Array.isArray(S.classes)&&S.classes.length>0
  const noClassBanner=hasClasses?'':`<div class="status-card status-empty"><div><b>尚未配置班级名单</b><p>当前未检测到可用班级，学生暂无法分配班级。请联系运维配置 CLASS_NAMES 后刷新。</p></div></div>`
  frame(`<div class="narrow stack"><h1>账号管理</h1>${noClassBanner}${S.users.map((u,i)=>`<div class="card"><div class="between wrap"><b>${esc(u.name)} · ${roles[u.role]||esc(u.role)}</b>${u.role=='admin'?'':btn(u.enabled?'停用':'启用','userAction('+i+',undefined,this)','')}</div><p class="muted">${esc(u.email)}　${u.enabled?'正常':'已停用'}</p>${u.role=='student'?`<select aria-label="分配班级" ${hasClasses?'':'disabled'} onchange="userAction(${i},this.value)">${hasClasses?`<option value="" disabled ${S.classes.includes(u.grade)?'':'selected'}>待分班</option>${classOptions(u.grade)}`:`<option value="" disabled selected>请先配置班级</option>`}</select>`:''}</div>`).join('')}</div>`,1)
}
async function userAction(i,grade,el){
  const run=async()=>{
    await api(grade?'assign':'toggle',{id:S.users[i].email,grade})
    await refresh()
    if(active===1)accounts()
  }
  return el?busy(el,run,'处理中…'):run()
}
async function boot(){
  let s
  try{
    const r=await fetch('/state',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})
    const text=await r.text()
    s=text?JSON.parse(text):{}
    if(!r.ok)throw Error(s.error||'服务响应异常（HTTP '+r.status+'）')
  }catch(e){
    root.innerHTML=`<div class="page"><div class="narrow stack"><div class="status-card status-error"><div><b>无法连接本地服务</b><p>${esc(e.message||'请检查本地服务是否已启动')}</p><div class="retry-row">${btn('重试','boot()','primary')}</div></div></div></div></div>`
    return
  }
  demo=s.demo
  if(s.login)return login()
  if(s.needsPassword)return setupPassword(s.user)
  if(native&&params.has('login')){location.href='examapp://workspace';return}
  S=s;role=S.role;syncClock(S)
  if(inPaper)return openPaper(+params.get('paper'),true)
  await go(+params.get('tab')||0,true)
}
window.addEventListener('DOMContentLoaded',boot)

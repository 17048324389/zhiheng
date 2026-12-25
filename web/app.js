const $=s=>document.getElementById(s),root=$('root'),roles={student:'学生',teacher:'教师',admin:'管理员'},letters='ABCD'
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
let S,role='student',timer,draft=[],paperTitle='',pid,Q,A,index,R
const native=location.search.includes('native')
function toast(s){$('toast').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('toast').textContent='',3400)}
async function api(op,d={}){
 let r=await fetch('/'+op,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)})
 let x=await r.json()
 if(x.login){demo=x.demo;login();throw Error('请重新登录')}
 if(x.error)throw Error(x.error)
 return x
}
window.onunhandledrejection=e=>toast(e.reason.message||'请检查本地服务')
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
const empty=s=>`<div class="card empty">${svg('learn',32)}<p>${s}</p></div>`
const tabs=(a,t,f)=>`<div class="tabs">${a.map((s,i)=>btn(s,f+'('+i+')',t==i?'sel':'')).join('')}</div>`
async function busy(el,action,label='请稍候…'){
 if(el.disabled)return
 let old=el.innerHTML;el.disabled=true;el.textContent=label
 try{await action()}finally{el.disabled=false;el.innerHTML=old}
}
function login(adminMode=false){
 clearInterval(tabTimer);if(window.speechSynthesis?.speaking)speechSynthesis.cancel();S=null;topic="Android";grade="";startAt="";groups=[];records={};draft=[];paperTitle='';training=null;focusTopic=0
 if(native&&!params.has('login')){location.href='examapp://logout';return}
 root.innerHTML=`<div class="login"><div class="intro">${brand}<div class="kicker">在线考试系统</div>
 <canvas id="room" aria-label="可旋转的立体考场"></canvas>
 <div class="tip" id="seat">左右拖动旋转考场 · 点选一张课桌</div></div>
 <form class="form" onsubmit="event.preventDefault();sign(this)"><div class="between"><h1>欢迎来到知衡</h1><span class="pill">${demo?'演示环境':'校园版'}</span></div>
 <p class="muted">${adminMode?'管理员使用独立账号登录，无需校园邮箱。':'学生和教师仅限海大邮箱，首次验证自动注册。'}</p>
 ${demo?`<div class="tabs">${Object.entries(roles).map(([k,v])=>`<button type="button" onclick="sample('${k}',this)" class="${k=='student'?'sel':''}">${v}</button>`).join('')}</div>`:`<div class="tabs"><button type="button" class="${adminMode?'':'sel'}" onclick="login()">学生 / 教师</button><button type="button" class="${adminMode?'sel':''}" onclick="login(true)">管理员</button></div>`}
 ${adminMode?`<label>管理员账号<input id="adminName" autocomplete="username" maxlength="64" required></label>
 <label>密码<input id="adminPassword" autocomplete="current-password" type="password" maxlength="128" required></label>`:`
 <label>校园邮箱<input id="email" type="email" autocomplete="email" placeholder="学号或工号@dlmu.edu.cn" value="${demo?'student@dlmu.edu.cn':''}" required></label>
 <label>邮箱验证码</label><div class="row otp"><input id="otp" placeholder="6 位验证码" required inputmode="numeric" maxlength="6" autocomplete="one-time-code"><button type="button" id="request" onclick="requestCode(this)">获取验证码</button></div>
 `}
 <button class="primary wide" id="signin">${adminMode?'管理员登录':'验证并登录'}　→</button><div class="muted" id="hint">${demo?'示例邮箱仅用于演示，点获取验证码自动填入，不发送邮件。':adminMode?'仅限平台管理员使用。':'验证码 5 分钟内有效。教师身份由校园邮箱名单识别。'}</div></form></div>`
 classroom()
}
function sample(k,b){
 $('email').value=k+'@dlmu.edu.cn';$('otp').value=''
 for(let el of b.parentElement.children)el.classList.toggle('sel',b==el)
}
function requestCode(el){return busy(el,async()=>{
 const r=await api('code',{email:$('email').value.trim()})
 if(!el.isConnected)return
 if(r.sample){$('otp').value=r.sample;$('hint').textContent='已填入演示验证码，请点击验证并登录。'}
 else{$('hint').textContent='验证码已发送，请查收校园邮箱。';$('otp').focus()}
},'发送中…')}
async function sign(form){
 await busy($('signin'),async()=>{
 if($('adminName'))await api('admin-login',{username:$('adminName').value.trim(),password:$('adminPassword').value})
 else await api('login',{email:$('email').value.trim(),code:$('otp').value})
 if(native)location.href='examapp://workspace'
 else await go(0)
 })
}
async function logout(){await api('logout');login()}
function frame(body,tab=active,hide=false){
 clearInterval(tabTimer);active=tab
 if(window.speechSynthesis?.speaking)speechSynthesis.cancel()
 const menus=role=='student'?[['考试大厅','home'],['成绩复盘','review'],['学衡','spark'],['学习空间','learn'],['我的','person']]:
 role=='teacher'?[['考试管理','home'],['出题','create'],['考情分析','review'],['我的','person']]:[['平台概览','home'],['账号管理','people'],['回音壁','wall'],['我的','person']]
 let nav=menus.map(([name,key],i)=>btn(svg(key)+'<span>'+name+'</span>','go('+i+')',(i==tab?'current ':'')+(key=='spark'?'center':''))).join('')
 root.innerHTML=`<header><div class="between">${brand}<div class="user">${demo?'<span class="pill">演示</span>':''}<small>${roles[role]}端</small><b>${esc(S.name)}</b><span class="avatar">${esc(S.name[0])}</span></div></div></header>
 <div class="page">${body}</div>${hide?'':`<nav aria-label="底部导航">${nav}</nav>`}`
 window.scrollTo(0,0)
}
async function refresh(){
 S=await api('state');role=S.role;demo=S.demo;localOffset=S.now-Date.now()/1000
}
async function go(i){
 if(inPaper){location.href='examapp://home/'+i;return}
 training=null
 await refresh()
 if(!i)return hall()
 if(role=='student'){
   if(i==4)return profile()
   await loadStudy()
   return [null,recap,assistantPage,space][i]()
 }
 if(i==3)return profile()
 if(role=='teacher')return i==1?editor():analysis()
 return i==1?accounts():wall()
}
const stats=a=>`<div class="stats">${a.map(([k,v],i)=>`<div><span class="ico ${['','mint','orange'][i]}">${icon(i+1)}</span><div><small>${k}</small><b>${v}</b></div></div>`).join('')}</div>`
function hall(filter=0){
 const stu=role=='student',ad=role=='admin',all=S.papers,done=all.filter(p=>p.result),pending=all.filter(p=>!p.result&&p.active)
 const current=pending.filter(p=>p.start<=now()),future=pending.filter(p=>p.start>now()).sort((a,b)=>a.start-b.start)
 const top=current[0]||future[0]
 let hero=stu?['考试大厅',current.length?'有 '+current.length+' 场考试可以开始':'暂无进行中的考试',current.length?'开始考试':'考试安排',current.length?'openPaper('+top.id+')':'schedule()']:ad?['平台概览',S.users.length+' 个账号 · '+S.classes.length+' 个班级','管理账号','go(1)']:['考试管理','发布试卷，查看各班答题情况','＋ 创建试卷','go(1)']
 const list=stu?[current,future,done][filter]:[all,all.filter(p=>p.active),all.filter(p=>!p.active)][filter]
 const sums=stu?[['待考试',current.length],['未开始',future.length],['已完成',done.length]]:[['已发布',pending.length],['定时开考',future.length],['收到答卷',all.reduce((a,p)=>a+p.submitted,0)]]
 frame(`<section class="hero"><div><small>${esc(stu?S.grade:roles[role]+'工作台')}</small><h1>${hero[0]}</h1><p>${hero[1]}</p>${btn(hero[2]+'　→',hero[3],'')}</div>${art}</section>${stats(sums)}
 <div class="between"><h2>${stu?'我的考试':'试卷列表'}</h2>${btn(svg('reload',16)+' 刷新','go(0)','link')}</div>
 ${tabs(stu?['进行中','即将开始','已完成']:['全部','已发布','已关闭'],filter,'hall')}
 ${list.length?'<div class="grid">'+list.map(paperTile).join('')+'</div>':empty(stu&&S.grade=='待分班'?'请联系管理员为你的邮箱分班':'此栏暂无考试')}
 ${ad?`<h2>服务配置</h2><div class="card stack">${['chat','video','avatar'].map((k,i)=>`<div class="between">${['文本模型','Seedance','学衡数字人'][i]}<b>${S.models[k]?'已配置':'未配置'}</b></div>`).join('')}</div>`:''}`,0)
 if(future.length)tabTimer=setInterval(()=>{if(future[0].start<=now())hall(0)},1000)
}
function paperTile(p){
 let stu=role=='student',after=p.start>now(),label=p.result?'已完成':!p.active?'已关闭':after?'未开始':'进行中'
 return `<article class="card paper"><div class="between"><span class="pill ${label=='进行中'?'mint':''}">${label}</span><small>${esc(p.grade)}</small></div>
 <h3>${esc(p.title)}</h3><small>${p.count} 道单选题　·　满分 100 分</small>
 <p class="muted">${svg('clock',15)} ${when(p.start)}</p>
 <div class="between wrap"><b>${p.result?p.result.score+' 分':stu?'不限时':p.submitted+' 份答卷'}</b><div class="row wrap">
 ${stu?'':btn(p.active?'关闭':'开放','switchPaper('+p.id+')','')}
 ${stu&&after&&!p.result?'等待开考':btn(stu?(p.result?'查看复盘':'进入考试'):'查看试题','openPaper('+p.id+')',stu?'primary':'')}
 ${role=='teacher'?btn('考情','analysis('+p.id+')'):''}</div></div></article>`
}
async function switchPaper(id){await api('switch',{id});go(0)}
function profile(){
 frame(`<div class="narrow stack"><h1>我的</h1><div class="card stack"><div class="row"><span class="avatar profileFace">${esc(S.name[0])}</span><div><h3>${esc(S.name)} · ${roles[role]}</h3><small>${esc(S.user)}　${esc(S.grade)}</small></div></div>
 <details><summary>编辑个人信息</summary><label>姓名<input maxlength="20" id="nickname" value="${esc(S.name)}"></label>${btn('保存姓名','rename()')}</details></div>
 ${btn(svg('clock')+' 考试时间安排 <b>›</b>','schedule()','menu')+btn(svg('wall')+' 回音壁 <b>›</b>','wall()','menu')+btn('退出登录','logout()','wide bad')}</div>`,role=='student'?4:3)
}
async function rename(){await api('profile',{name:$('nickname').value});go(active)}
function schedule(){
 let arr=S.papers.filter(p=>!p.result&&p.active).sort((a,b)=>a.start-b.start)
 frame(`<div class="narrow stack">${btn('← 我的','profile()','link')}<h1>考试时间安排</h1>${arr.map(paperTile).join('')||empty('暂无待考安排')}</div>`,role=='student'?4:3)
}
async function wall(){
 let {posts}=await api('wall')
 frame(`<div class="narrow stack"><h1>回音壁</h1><p class="muted">对全平台公开 · 仅管理员可回复，请勿填写隐私信息</p>
 <div class="card"><textarea id="message" maxlength="500" placeholder="分享建议或反馈使用问题…"></textarea>${btn('发布反馈','sendPost(this)')}</div>
 ${posts.map(p=>`<article class="card"><div class="between"><b>${esc(p.name)} · ${roles[p.role]}</b><small>${p.stamp}</small></div>
 <p class="pre">${esc(p.message)}</p>${p.reply?`<div class="note"><b>管理员回复</b>　<small>${p.replytime}</small><br>${esc(p.reply)}</div>`:''}
 ${role=='admin'?`<details><summary>${p.reply?'编辑回复':'回复'}</summary><textarea id="reply${p.id}" maxlength="600">${esc(p.reply||'')}</textarea>${btn('提交回复','sendPost(this,'+p.id+')')}</details>`:''}</article>`).join('')}</div>`,role=='admin'?2:role=='student'?4:3)
}
function sendPost(el,id){return busy(el,async()=>{await api(id?'reply':'post',{id,message:$(id?'reply'+id:'message').value});wall()})}
function accounts(){
 frame(`<div class="narrow stack"><h1>账号管理</h1>${S.users.map((u,i)=>`<div class="card"><div class="between"><b>${esc(u.name)} · ${roles[u.role]}</b>${u.role=='admin'?'':btn(u.enabled?'停用':'启用','userAction('+i+')','')}</div><p class="muted">${esc(u.email)}　${u.enabled?'正常':'已停用'}</p>${u.role=='student'?`<select aria-label="分配班级" onchange="userAction(${i},this.value)"><option disabled ${S.classes.includes(u.grade)?'':'selected'}>待分班</option>${classOptions(u.grade)}</select>`:''}</div>`).join('')}</div>`,1)
}
async function userAction(i,grade){await api(grade?'assign':'toggle',{id:S.users[i].email,grade});go(1)}
async function boot(){
 let s=await (await fetch('/state',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).json()
 demo=s.demo
 if(s.login)return login()
 if(native&&params.has('login')){location.href='examapp://workspace';return}
 S=s;role=S.role
 if(inPaper)return openPaper(+params.get('paper'),true)
 await go(+params.get('tab')||0)
}
window.addEventListener('DOMContentLoaded',boot)

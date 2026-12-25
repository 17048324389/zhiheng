const key=()=> 'exam-'+S.demo+'-'+S.user+'-'+pid+'-'+JSON.stringify(Q.map(q=>q.title))
function back(){go(training?1:0)}
async function openPaper(id,direct=false){
 training=null;if(native&&!direct){location.href='examapp://paper/'+id;return}
 pid=id;R=await api('paper',{id});Q=R.qs
 if(R.answers||role!='student')return review()
 A=JSON.parse(localStorage.getItem(key())||'null')||Q.map(()=>null);index=Math.max(0,A.indexOf(null));question()
}
const heading=()=>`<div class="between">${btn('← 返回','back()','link')}<b>${training?training:esc(S.papers.find(p=>p.id==pid)?.title||'试卷')}</b></div>`
function question(){
 let q=Q[index],num=A.filter(a=>a!==null).length
 frame(`<div class="narrow stack">${heading()}<div class="card">
 <div class="between"><span class="pill">单选题　${index+1} / ${Q.length}</span><small>${training?'已练习':'本机已保存'} ${num} 题</small></div>
 <progress max="${Q.length}" value="${num}"></progress><h2>${esc(q.title)}</h2>
 ${q.options.map((o,i)=>btn('<b>'+letters[i]+'</b>'+esc(o),'choose('+i+')','choice '+(A[index]===i?'sel':''))).join('')}
 <div class="between">${index?btn('上一题','index--;question()',''):'<span></span>'}${index<Q.length-1?btn('下一题 →','index++;question()'):btn(training?'提交练习':'提交试卷','submitExam()')}</div></div>
 <div class="card"><h3>答题卡</h3><div class="row wrap">${Q.map((_,i)=>btn(i+1,'index='+i+';question()',index==i?'primary':A[i]!==null?'mint':'')).join('')}</div></div></div>`,active,true)
}
function choose(i){A[index]=i;if(!training)localStorage.setItem(key(),JSON.stringify(A));question()}
async function submitExam(){
 if(A.includes(null)){index=A.indexOf(null);question();return toast('请先完成剩余题目')}
 if(training){
 const items=Q.map((q,i)=>({tag:q.tag,correct:q.answer===A[i]}))
 await api('record',{items})
 const wrong=items.filter(x=>!x.correct).length
 R={answers:A,wrong,score:Math.round(100*(1-wrong/Q.length))}
 return review()
 }
 if(!confirm('确认交卷？提交后无法修改。'))return
 await api('submit',{id:pid,answers:A});localStorage.removeItem(key());await openPaper(pid,true)
}
function review(t=0){
 let complete=!!R.answers
 let html=Q.map((q,i)=>`<div class="card"><span class="pill">${esc(q.tag)}</span><h3>${i+1}. ${esc(q.title)}</h3>
 ${q.options.map((o,j)=>`<p class="${j==q.answer?'good':R.answers?.[i]==j?'bad':''}">${letters[j]}. ${esc(o)}</p>`).join('')}
 <div class="note">${complete?'学生答案 '+letters[R.answers[i]]+'　':''}正确答案 ${letters[q.answer]}<br>${esc(q.why)}</div></div>`).join('')
 if(complete&&role=='student'){
 html=stats([['成绩',R.score+' 分'],['正确',Q.length-R.wrong+' 题'],['错题',R.wrong+' 题']])+`<div class="row wrap">${R.wrong?btn('重做本次错题','redoThis()'):''}${btn('知识图谱','go(1)','')+btn('学习空间','go(3)','')}</div>`+html
 }
 if(complete)html+=btn(native?'复制复习笔记':'下载复习笔记','notes()','wide')
 frame(`<div class="narrow stack">${heading()}${training?'<small>练习记录独立保存，不改变考试分数。</small>':''}${html}</div>`,role=='student'?1:0,inPaper)
}
async function notes(){
 const title=training||S.papers.find(p=>p.id==pid).title
 const text=[title+' · '+R.score+' 分','复习重点',...Q.map(q=>q.tag),'逐题对照',...Q.map((q,i)=>
 (i+1)+'. '+q.title+'\n我的选择：'+q.options[R.answers[i]]+'\n正确答案：'+q.options[q.answer]+'\n'+q.why),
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
 let data=await api('study');groups=data.groups;records=data.history
 if(focusTopic>=groups.length)focusTopic=0
}
function begin(qs,label){
 if(!qs.length)return toast('没有需要重做的题')
 training=label;Q=qs;index=0;A=qs.map(()=>null);question()
}
function redoThis(){begin(Q.filter((q,i)=>R.answers[i]!=q.answer),'本次错题重做')}
function retry(i=-1){
 begin((i<0?groups:[groups[i]]).flatMap(g=>g.items.map(a=>a.q)).slice(0,300),'错题重做')
}
async function variant(el,i=-1){
 if(S.models.chat&&!confirm('发送错题及练习情况给文本模型生成新题，可能产生费用。继续吗？'))return
 await busy(el,async()=>{
 let r=await api('practice',{tag:groups[i]?.tag||'',ai:S.models.chat})
 if(el.isConnected)begin(r.qs,S.models.chat?'AI 专项重练':'本地巩固练习')
 },'正在组题…')
}
const variantLabel=()=>S.models.chat?'AI 出题重练':'本地巩固练习'
function recap(){
 const done=S.papers.filter(p=>p.result)
 const n=groups.reduce((s,g)=>s+g.items.length,0)
 frame(`<div class="narrow stack"><h1>成绩复盘</h1>
 ${stats([['已完成',done.length],['历史错题',n],['知识点',groups.length]])}
 ${n?`<div class="row wrap">${btn('错题重做','retry()')+btn(variantLabel(),'variant(this)','')}</div>
 <div class="between"><h2>错题知识图谱</h2>${btn('重置位置','renderMap()','link')}</div>
 <div class="mapbox"><div id="graph"></div><div class="graphhint">拖动或点选小球 · 青线表示同卷错题</div></div>
 <div id="focus"></div>
 <div class="row wrap" id="topics">${groups.map((g,i)=>btn(esc(g.tag),'selectTopic('+i+')','chip')).join('')}</div>
 <small>${S.models.chat?'AI 按重练正确率与错题数优先覆盖薄弱知识点。':'当前为本地练习，配置文本模型后可按薄弱点生成 AI 变式题。'}</small>`:empty(done.length?'暂无错题，继续保持！':'交卷后会在这里生成你的知识图谱。')}
 <h2>考试记录</h2><div class="grid">${done.map(paperTile).join('')}</div></div>`,1)
 if(n)renderMap()
}
function renderMap(){
 const start=Math.floor(focusTopic/6)*6
 const subset=groups.slice(start,start+6),links=[]
 subset.forEach((g,i)=>subset.slice(i+1).forEach((h,k)=>{
   if(g.items.some(x=>h.items.some(y=>x.paper==y.paper)))links.push([i,i+1+k])
 }))
 graph('错题图谱',subset.map(g=>g.tag),i=>selectTopic(i+start),focusTopic-start,links)
 updateFocus()
}
function selectTopic(i){
 const page=Math.floor(focusTopic/6)
 focusTopic=i
 if(Math.floor(i/6)!=page)return renderMap()
 document.querySelectorAll('#graph .node').forEach((n,j)=>n.classList.toggle('picked',i%6==j))
 updateFocus()
}
function updateFocus(){
 const g=groups[focusTopic],r=records[g.tag]
 $('focus').innerHTML=`<div class="card"><div class="between"><h3>${esc(g.tag)}</h3><span class="pill">${g.items.length} 道错题</span></div>
 <p>${esc(g.items[0].q.why)}</p><small>重练答对 ${r?.correct||0} / ${r?.attempts||0} 题</small>
 <div class="row wrap">${btn('学习此知识点','detail('+focusTopic+')','link')+btn('重做','retry('+focusTopic+')','link')}</div></div>`
 document.querySelectorAll('.chip').forEach((b,i)=>b.classList.toggle('sel',focusTopic==i))
}
function space(){
 frame(`<div class="narrow stack"><h1>学习空间</h1><p class="muted">按历史错题归类，选择一个知识点开始复习。</p>
 ${groups.map((g,i)=>`<button class="topicCard" onclick="detail(${i})"><span class="ico">${String(i+1).padStart(2,'0')}</span><div><h3>${esc(g.tag)}</h3><small>${g.items.length} 道错题 · 讲义 / 讲解视频 / 思维导图</small></div><b>›</b></button>`).join('')||empty('还没有错题。完成考试后，错题会自动归入学习空间。')}</div>`,3)
}
let resource,topicTab=0
async function detail(i,ai=false){
 focusTopic=i
 const tag=groups[i].tag,view=root.firstElementChild
 const data=await api('lesson',{tag,ai})
 if(focusTopic!==i||!view.isConnected)return
 resource=data;material(0)
}
function material(t){
 topicTab=t
 const g=groups[focusTopic],l=resource.lesson
 let html=[
 `<div class="card stack"><div class="between"><h3>复习讲义</h3><span class="pill">${esc(l.source)}</span></div>
 ${l.diagnosis?'<div class="note">'+esc(l.diagnosis)+'</div>':''}
 <div class="pre">${esc(l.lecture)}</div>
 ${S.models.chat?btn('AI 协作生成学习资料','buildMaterials(this)','primary wide'):'<small>配置文本模型后可协作生成错因诊断、讲义、导图与分镜。</small>'}</div>`,
 `<div class="card stack"><h3>讲解视频</h3><div id="movie"></div><p class="pre">${esc(l.script)}</p>
 ${S.models.video?btn(resource.hasTask?'查询视频进度':'使用 Seedance 生成视频','movie(this)'):'<div class="note">当前为分镜脚本。配置 Seedance 后可生成讲解视频。</div>'}</div>`,
 `<div class="mapbox"><div id="graph"></div><div class="graphhint">拖动分支 · 轻触展开</div></div><div class="card" id="branch"></div>`][t]
 frame(`<div class="narrow stack">${btn('← 学习空间','space()','link')}<h1>${esc(g.tag)}</h1>
 ${tabs(['讲义','讲解视频','思维导图'],t,'material')}${html}
 <div class="row wrap">${btn('重做错题','retry('+focusTopic+')')+btn(variantLabel(),'variant(this,'+focusTopic+')','')+btn('问学衡','assistantPage()','link')}</div>
 <h2>关联错题</h2>${g.items.map(item=>`<details class="card"><summary>${esc(item.exam)} · 第 ${item.number} 题</summary><h3>${esc(item.q.title)}</h3><p class="bad">误选　${esc(item.q.options[item.choice])}</p><p class="good">正确　${esc(item.q.options[item.q.answer])}</p><p class="note">${esc(item.q.why)}</p></details>`).join('')}</div>`,3)
 if(t==2){
 const pick=i=>{$('branch').innerHTML=`<h3>${esc(l.branches[i].label)}</h3>${esc(l.branches[i].detail)}`}
 graph(g.tag,l.branches.map(b=>b.label),pick,0);pick(0)
 }
}
function buildMaterials(el){
 if(confirm('将本知识点的错题和误选发送给文本模型，分两步生成学习资料。可能产生费用，是否继续？'))
 return busy(el,()=>detail(focusTopic,true),'分析错因并生成资料…')
}
function movie(el){
 if(!resource.hasTask&&!confirm('将当前分镜发送到火山方舟，可能产生视频生成费用。继续吗？'))return
 return busy(el,async()=>{
 let r=await api('video',{tag:groups[focusTopic].tag,confirmed:!resource.hasTask})
 if(!el.isConnected)return
 resource.hasTask=!['failed','expired','cancelled','canceled'].includes(r.status)
 material(1)
 $('movie').textContent='任务状态　'+({submitted:'已提交',running:'生成中',queued:'排队中',succeeded:'已完成',failed:'失败，可重试',expired:'已过期'}[r.status]||r.status)
 if(r.url){let v=document.createElement('video');v.controls=true;v.playsInline=true;v.src=r.url;v.style.width='100%';$('movie').appendChild(v)}
 })
}

function assistantPage(){
 let tag=groups[focusTopic]?.tag||''
 frame(`<div class="narrow stack"><section class="stage">
 <div class="between"><h1>学衡</h1><span class="pill">${S.models.avatar?'数字人接口':S.models.chat?'AI 辅导':'本地演示'}</span></div>
 <div id="actor"><div class="orbit"></div><div class="bot"><i></i><div class="visor"><b></b><b></b><em></em></div></div></div>
 <p>${tag?'一起复习「'+esc(tag)+'」':'你好，我是你的学习助手'}</p></section>
 ${groups.length?`<label>当前知识点<select onchange="focusTopic=+this.value;assistantPage()">${groups.map((g,i)=>`<option value="${i}" ${i==focusTopic?'selected':''}>${esc(g.tag)}</option>`).join('')}</select></label>`:''}
 <div class="card stack"><div id="response" class="pre">${S.models.avatar||S.models.chat?'输入问题，会发送问题和当前知识点资料给已配置的服务。':'本地模式支持错因回顾、复习计划和练习提示。接入模型后可自由提问。'}</div>
 <div class="row wrap">${['讲讲错因','复习计划','给我练习'].map((v,i)=>btn(v,'ask(this,'+i+')','chip')).join('')}</div>
 <div class="row"><input id="prompt" maxlength="500" placeholder="向学衡提问…" onkeydown="if(event.key==='Enter'&&!event.isComposing)ask($('askBtn'))"><button id="askBtn" onclick="ask(this)" class="primary">发送</button></div>
 <div class="row wrap">${btn('朗读 / 停止','speak()','link')}${tag?btn('重做错题','retry('+focusTopic+')','link')+btn('看讲义','detail('+focusTopic+')','link'):btn('去考试大厅','go(0)','link')}</div></div></div>`,2)
}
async function ask(el,i){
 let message=i===undefined?$('prompt').value.trim():['请讲讲错因','制定复习计划','给我练习'][i]
 if(!message)return toast('请输入问题')
 let box=$('response')
 if(box.dataset.busy)return
 box.dataset.busy=1
 try{
 await busy(el,async()=>{
 let r=await api('tutor',{tag:groups[focusTopic]?.tag||'',message})
 if(!box.isConnected)return
 box.textContent=r.text;$('prompt').value=''
 if(r.video){let video=document.createElement('video');video.playsInline=true;video.src=r.video;video.controls=true;$('actor').replaceChildren(video)}
 })
 }finally{delete box.dataset.busy}
}
function speak(){
 if(!('speechSynthesis'in window))return toast('此浏览器不支持语音朗读')
 if(speechSynthesis.speaking){speechSynthesis.cancel();$('actor').classList.remove('talk');return}
 let line=new SpeechSynthesisUtterance($('response').textContent)
 const actor=$('actor')
 line.lang='zh-CN';line.onstart=()=>actor.classList.add('talk')
 line.onend=line.onerror=()=>actor.classList.remove('talk')
 speechSynthesis.speak(line)
}

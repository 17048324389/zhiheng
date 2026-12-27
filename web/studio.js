let topic='Android',qty=3
let grade='',startAt='',durationMinutes=''
const classOptions=chosen=>S.classes.length?S.classes.map(v=>`<option ${v==chosen?'selected':''}>${esc(v)}</option>`).join(''):'<option value="" disabled selected>请先配置班级</option>'
function setStudioStatus(kind,title,detail=''){
  const box=$('studioStatus')
  if(!box)return
  if(!kind){box.innerHTML='';return}
  const cls=kind==='loading'?'status-loading':kind==='error'?'status-error':'status-empty'
  const lead=kind==='loading'?'<span class="spinner" aria-hidden="true"></span>':''
  box.innerHTML=`<div class="status-card ${cls}">${lead}<div><b>${esc(title)}</b>${detail?`<p>${esc(detail)}</p>`:''}</div></div>`
}
function editor(){
  const hasClasses=Array.isArray(S.classes)&&S.classes.length>0
  grade=hasClasses?(S.classes.includes(grade)?grade:S.classes[0]):''
  const noClassWarning=hasClasses?'':`<div class="status-card status-empty"><div><b>尚未配置班级，暂无法发布试卷</b><p>当前未检测到可用班级名单，请先联系管理员配置 CLASS_NAMES 后刷新。</p></div></div>`
  const startPreview=startAt&&new Date(startAt).getTime()?when(Math.floor(new Date(startAt).getTime()/1000)):'立即开考'
  const durTrim=String(durationMinutes??'').trim()
  const durPreview=durTrim?durTrim+' 分钟':'不限时'
  frame(`<div class="narrow stack"><div class="between wrap"><h1>创建试卷</h1><span class="badge-info">${draft.length} / 30 题</span></div>${noClassWarning}<div class="card"><label>试卷名称<input maxlength="60" id="title" value="${esc(paperTitle)}" placeholder="例如：移动开发期末测验" oninput="paperTitle=this.value"></label>
  <div class="row"><label class="grow">发布班级<select id="grade" ${hasClasses?'':'disabled'} onchange="grade=this.value">${classOptions(grade)}</select></label></div>
  <label>开考时间 · 留空立即开考<input type="datetime-local" id="start" value="${esc(startAt)}" oninput="startAt=this.value"></label>
  <label>作答时长（分钟）· 留空表示不限时<input type="number" id="duration" min="1" max="10080" step="1" inputmode="numeric" value="${esc(durationMinutes)}" placeholder="留空表示不限时" oninput="durationMinutes=this.value;const d=$('durationPreview');if(d)d.textContent=this.value.trim()?this.value.trim()+' 分钟':'不限时'"></label></div>
  <div class="card stack"><h3>批量导入</h3>
  <div class="row wrap"><a href="/template.csv" download="知衡试题模板.csv" class="download">下载 CSV 模板</a><label class="download">上传试题<input id="csv" type="file" accept=".csv,text/csv" onchange="importFile(this)" hidden></label></div>
  <small>请替换示例行，保存为 UTF-8 CSV（≤ 300KB）。每张试卷最多 30 题。</small></div>
  <div class="card"><div class="between wrap"><h3>✦ 出题助手</h3><span class="pill">${S.models.chat?'在线模型':'本地题库'}</span></div>
  <p class="muted">${S.models.chat?'主题将发送给配置的模型，请核对答案与解析。':'支持 Android、Intent、界面、网络等，按匹配数量添加。'}</p>
  <div class="row wrap"><textarea class="grow" aria-label="主题" placeholder="例如：围绕 Activity 生命周期出三道易混淆的情境题" oninput="topic=this.value">${esc(topic)}</textarea><select aria-label="题数" style="width:105px" onchange="qty=+this.value">${[1,2,3,4,5,6,7,8].map(n=>`<option value="${n}" ${qty==n?'selected':''}>${n} 题</option>`).join('')}</select></div>
  <div class="row wrap">${btn(S.models.chat?'AI 一键出题':'题库选题','generate(this)')}${btn('＋ 手动添加','add()','')}</div></div>
  <div id="studioStatus"></div>
  ${draft.map((q,i)=>`<div class="card"><div class="between"><h3>单选题 ${i+1}</h3>${btn('移除','removeQ('+i+')','link')}</div>
  ${['tag','title'].map((k,j)=>`<label>${['知识点','题干'][j]}<input value="${esc(q[k])}" oninput="draft[${i}].${k}=this.value"></label>`).join('')}
  ${q.options.map((o,j)=>`<div class="row">${letters[j]}<input aria-label="选项${letters[j]}" value="${esc(o)}" oninput="draft[${i}].options[${j}]=this.value"></div>`).join('')}
  <label>正确选项<select onchange="draft[${i}].answer=+this.value">${q.options.map((_,j)=>`<option value="${j}" ${q.answer==j?'selected':''}>${letters[j]}</option>`).join('')}</select></label>
  <label>答案解析<textarea oninput="draft[${i}].why=this.value">${esc(q.why)}</textarea></label></div>`).join('')}
  ${draft.length?btn(S.models.chat?'发送试卷给模型复核':'审题助手 · 本地检查','audit(this)','wide')+'<div id="audit"></div>'+`<div class="publish-summary"><span>发布对象：<b>${esc(grade||'未配置班级')}</b></span><span>开考：<b>${esc(startPreview)}</b></span><span>时长：<b id="durationPreview">${esc(durPreview)}</b></span></div>`+`<button class="wide primary" ${hasClasses?'':'disabled'} onclick="publish(this)">确认并发布 · ${draft.length} 题</button>`:''}</div>`,1)
  const narrow=document.querySelector('.narrow')
  if(narrow)narrow.oninput=()=>{const box=$('audit');if(box){box.textContent='';box.className=''}}
}
async function audit(el){
  const box=$('audit'),snapshot=JSON.stringify(draft)
  return busy(el,async()=>{
    try{
      const r=await api('audit',{qs:draft})
      if(!box||!box.isConnected)return
      if(snapshot!==JSON.stringify(draft))return toast('题目已修改，请重新检查')
      box.className='note';box.textContent=r.report;box.scrollIntoView({block:'center'})
    }catch(e){
      if(box&&box.isConnected){box.className='status-card status-error';box.textContent=e.message}
      toast(e.message)
    }
  },'检查中…')
}
async function generate(el){
  return busy(el,async()=>{
    setStudioStatus('loading',S.models.chat?'正在调用模型出题…':'正在从本地题库筛选…','请稍候，完成后将自动追加到题目列表。')
    try{
      const data=await api('generate',{topic,n:qty})
      if(!el.isConnected)return
      const addList=data.qs.filter(q=>!draft.some(x=>x.title==q.title))
      draft.push(...addList)
      if(!paperTitle)paperTitle=topic.slice(0,35)+' 专项测验'
      editor();toast('新增 '+addList.length+' 道题，已跳过重复题')
    }catch(e){
      if(el.isConnected)setStudioStatus('error','出题失败',e.message)
      toast(e.message)
    }
  },'生成中…')
}
function add(){draft.push({tag:'',title:'',options:['','','',''],answer:0,why:''});editor();window.scrollTo(0,document.body.scrollHeight)}
function removeQ(i){draft.splice(i,1);editor()}

async function importFile(input){
  const file=input.files[0]
  if(!file)return
  if(file.size>300000){input.value='';setStudioStatus('error','文件过大','CSV 文件不能超过 300KB。');return toast('模板文件过大')}
  setStudioStatus('loading','正在解析 CSV 试题…',file.name)
  input.disabled=true
  try{
    const csv=await file.text()
    const {qs}=await api('import',{csv})
    if(!input.isConnected)return
    if(draft.length+qs.length>30){
      setStudioStatus('error','题目数量超出上限','每份试卷最多 30 题，当前已有 '+draft.length+' 题。')
      return toast('每份试卷最多 30 题')
    }
    draft.push(...qs)
    if(!paperTitle)paperTitle=file.name.replace(/\.csv$/i,'').slice(0,60)
    editor();toast('已载入 '+qs.length+' 题，请核对后发布')
  }catch(e){
    if(input.isConnected)setStudioStatus('error','导入失败，请检查 CSV 格式',e.message)
    toast(e.message)
  }finally{
    input.value=''
    input.disabled=false
  }
}
async function publish(el){
  if(!Array.isArray(S.classes)||!S.classes.length)return toast('请先配置班级后再发布试卷')
  if(!grade||!S.classes.includes(grade))return toast('请选择有效的发布班级')
  const start=startAt?Math.floor(new Date(startAt).getTime()/1000):0
  if(startAt&&(!start||start<=now()))return toast('请选择未来时间，或清空时间立即开考')
  const rawDur=String(durationMinutes??'').trim()
  let parsedDur=null
  if(rawDur!==''){
    if(!/^\d+$/.test(rawDur)||+rawDur<1||+rawDur>10080){
      setStudioStatus('error','作答时长不正确','请填写 1 到 10080 之间的整数分钟，或留空表示不限时。')
      return toast('作答时长须为 1–10080 的整数')
    }
    parsedDur=+rawDur
  }
  const durText=parsedDur?'限时 '+parsedDur+' 分钟':'不限时'
  if(!confirm('发给'+grade+'（共 '+draft.length+' 题，'+durText+'），'+(start?when(start)+' 开考':'立即开考')+'？'))return
  await busy(el,async()=>{
    try{
      const payload={title:paperTitle,qs:draft,grade,start}
      if(parsedDur!==null)payload.durationMinutes=parsedDur
      await api('publish',payload)
      draft=[];paperTitle='';startAt='';durationMinutes=''
      await go(0);toast('试卷已发布')
    }catch(e){
      if(el.isConnected)setStudioStatus('error','发布失败',e.message)
      toast(e.message)
    }
  },'发布中…')
}
let metrics,bands,chartId
async function analysis(id){
  if(!S.papers.length)return frame('<h1>考情分析</h1>'+empty('发布第一张试卷后，在此查看考情。'),2)
  id=id||S.papers.reduce((a,b)=>a.submitted>=b.submitted?a:b).id
  chartId=id
  let data
  try{
    data=await api('analysis',{id})
  }catch(e){
    if(e.message==='请重新登录')return
    return showError(e.message||'考情数据加载失败','analysis('+id+')',2)
  }
  if(chartId!=id)return
  const {rows,qs,counts}=data
  const sent=rows.filter(r=>r.score!==null&&r.score!==undefined)
  const missing=rows.filter(r=>r.score===null||r.score===undefined)
  const n=sent.length,m=missing.length
  const isValidAnsIdx=a=>Number.isInteger(a)&&a>=0&&a<4
  const readCount=(arr,i,fallback)=>{
    const raw=Array.isArray(arr)?arr[i]:undefined
    return raw!==null&&raw!==undefined&&raw!==''&&Number.isFinite(Number(raw))?Number(raw):fallback
  }
  const qStats=qs.map((q,i)=>{
    const ok=readCount(counts,i,0)
    const fallbackWrong=sent.filter(r=>Array.isArray(r.answers)&&isValidAnsIdx(r.answers[i])&&r.answers[i]!==q.answer).length
    const fallbackUnans=sent.filter(r=>Array.isArray(r.answers)&&!isValidAnsIdx(r.answers[i])).length
    return {ok,wrong:readCount(data.wrongCounts,i,fallbackWrong),unans:readCount(data.unansweredCounts,i,fallbackUnans)}
  })
  const passed=sent.filter(r=>r.score>=60).length
  const avg=n?Math.round(sent.reduce((s,r)=>s+r.score,0)/n):0
  const rate=n?Math.round(passed*100/n):0
  metrics={rows,qs,counts,n,m}
  bands=[[0,59],[60,69],[70,79],[80,89],[90,100]]
  // 按知识点标签汇总题目数与综合正确率（仅统计已交卷学生）
  const topicMap=new Map()
  qs.forEach((q,i)=>{
    const tag=(q.tag||'未分类').trim()||'未分类'
    const cur=topicMap.get(tag)||{tag,count:0,correct:0}
    cur.count+=1
    cur.correct+=qStats[i].ok
    topicMap.set(tag,cur)
  })
  const topicSummary=[...topicMap.values()]
  const deadlineBadge=data.expired||data.endAt?`<div class="row wrap">${data.expired?'<span class="badge-err">已截止</span>':'<span class="badge-info">限时考试</span>'}${data.endAt?`<small>截止时间：${when(data.endAt)}</small>`:''}</div>`:''
  const num=(v,end='')=>`<span data-count="${v}">0</span>${end}`
  frame(`<div class="narrow stack"><h1>考情分析</h1><select id="paperSelect" aria-label="选择试卷" onchange="analysis(+this.value)">${S.papers.map(p=>`<option value="${p.id}" ${p.id==id?'selected':''}>${esc(p.grade)} · ${esc(p.title)} (#${p.id})</option>`).join('')}</select>${deadlineBadge}
  <div class="dash"><div class="ring"><div>${n?num(rate,'%'):'—'}<small>通过率</small></div></div>
  <div class="dash-meta"><small>交卷人数 / 应考</small><h1>${num(n)} / ${rows.length}</h1>
  <div class="dash-kpis"><div><small>平均分</small><b>${n?num(avg)+' 分':'—'}</b></div><div><small>通过人数</small><b>${num(passed)} 人</b></div><div><small>未交卷</small><b>${num(m)} 人</b></div></div></div></div>
  <small>平均分与通过率仅按已交卷人数统计（60 分及格），未交卷不计为 0 分。${S.demo?'含预置班级数据。':''}</small>
  <div class="card"><div class="between wrap"><h3>分数分布</h3><span class="badge-info">已交卷 ${n} · 未交卷 ${m}</span></div>
  <div class="bars">${bands.map(([lo,hi],i)=>{
    const amount=sent.filter(r=>r.score>=lo&&r.score<=hi).length
    return `<button onclick="roster(${i})"><b>${amount}</b><i style="height:${Math.max(3,115*amount/Math.max(1,n))}px"></i><small>${lo}–${hi}</small></button>`
  }).join('')}</div>
  <div class="roster-filters"><button class="roster-chip sel" data-filter="-1" onclick="roster(-1)">全部名单</button><button class="roster-chip" data-filter="-2" onclick="roster(-2)">未交卷 (${m})</button></div>
  <div id="roster"></div></div>
  <div class="card stack"><h3>知识点汇总</h3><div class="topic-summary-list">${topicSummary.map(t=>{
    const total=t.count*n
    const pct=total?Math.round(t.correct*100/total):null
    return `<div class="topic-summary-row"><div class="topic-summary-meta"><span><b>${esc(t.tag)}</b>（${t.count} 题）</span><b>${pct===null?'—':pct+'%'}</b></div><progress value="${t.correct}" max="${total||1}"></progress></div>`
  }).join('')}</div></div>
  <div class="card stack"><h3>逐题正确率</h3>${qs.map((q,i)=>{
    const {ok,wrong,unans}=qStats[i]
    const pct=n?Math.round(ok*100/n):null
    return `<details><summary class="q-summary"><span class="q-meta-row"><span>第 ${i+1} 题 · ${esc(q.tag||'未分类')}</span><b>${pct===null?'—':pct+'%'}</b></span><span class="q-breakdown">正确 ${ok} · 答错 ${wrong} · 未作答 ${unans}</span><progress value="${ok}" max="${n||1}"></progress></summary>
    <b>${esc(q.title)}</b>${q.options.map((o,j)=>`<div class="q-option-row ${q.answer==j?'good':''}"><span>${letters[j]} · ${esc(o)}</span><b>${sent.filter(r=>r.answers&&r.answers[i]===j).length}人</b></div>`).join('')}<div class="q-option-row q-unanswered-row"><span>未作答</span><b>${unans}人</b></div><p class="note">${esc(q.why)}</p></details>`
  }).join('')}</div></div>`,2)
  roster(-1)
  const nums=document.querySelectorAll('[data-count]'),ring=document.querySelector('.ring'),start=performance.now()
  const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches
  function animate(t){
    if(!ring||!ring.isConnected)return
    const k=reduce?1:1-Math.pow(1-Math.min(1,(t-start)/900),3)
    nums.forEach(node=>node.textContent=Math.round(+node.dataset.count*k))
    ring.style.setProperty('--pct',(n?rate*k:0)+'%')
    if(k<1)requestAnimationFrame(animate)
  }
  requestAnimationFrame(animate)
}
function roster(i){
  document.querySelectorAll('.bars button').forEach((b,j)=>b.classList.toggle('sel',i===j))
  document.querySelectorAll('.roster-chip').forEach(b=>b.classList.toggle('sel',+b.dataset.filter===i))
  const rows=metrics.rows.filter(r=>{
    const unsub=r.score===null||r.score===undefined
    if(i===-1)return true
    if(i===-2)return unsub
    return !unsub&&r.score>=bands[i][0]&&r.score<=bands[i][1]
  })
  const label=i===-1?'全部':i===-2?'未交卷':bands[i].join('–')+' 分'
  const listHtml=rows.length?`<div class="list">${rows.map(r=>{
    const unsub=r.score===null||r.score===undefined
    const badge=unsub?'<span class="unsubmitted-tag">未交卷</span>':`<b>${r.score} 分</b>`
    const body=r.answers?r.answers.map((a,j)=>{
      const valid=Number.isInteger(a)&&a>=0&&a<4
      const choiceText=valid?letters[a]:'未作答'
      const correct=valid&&a===metrics.qs[j].answer
      return `<p class="${correct?'good':'bad'}">${j+1}. ${esc(metrics.qs[j].title)}　选 ${choiceText} / 答案 ${letters[metrics.qs[j].answer]}</p>`
    }).join(''):'<p class="muted">尚未提交答卷</p>'
    return `<details><summary class="roster-summary"><span class="roster-name">${esc(r.name)}</span>${badge}</summary>${body}</details>`
  }).join('')}</div>`:`<p class="muted" style="padding:12px 0">此筛选下暂无学生</p>`
  $('roster').innerHTML=`<small>${label} · ${rows.length} 人${i===-2?'':'　点击姓名查看答卷'}</small>${listHtml}`
}

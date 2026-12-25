let topic='Android',qty=3
let grade='',startAt=''
const classOptions=chosen=>S.classes.map(v=>`<option ${v==chosen?'selected':''}>${esc(v)}</option>`).join('')
function editor(){
 grade=grade||S.classes[0]
 frame(`<div class="narrow stack"><h1>创建试卷</h1><div class="card"><label>试卷名称<input maxlength="60" id="title" value="${esc(paperTitle)}" placeholder="例如：移动开发期末模拟" oninput="paperTitle=this.value"></label>
 <div class="row"><label class="grow">发布班级<select id="grade" onchange="grade=this.value">${classOptions(grade)}</select></label></div>
 <label>开考时间 · 留空立即开考<input type="datetime-local" id="start" value="${esc(startAt)}" oninput="startAt=this.value"></label></div>
 <div class="card stack"><h3>批量导入</h3>
 <div class="row wrap"><a href="/template.csv" download="知衡试题模板.csv" class="download">下载 CSV 模板</a><label class="download">上传试题<input id="csv" type="file" accept=".csv,text/csv" onchange="importFile(this)" hidden></label></div>
 <small>请替换示例行，保存为 UTF-8 CSV。每张试卷最多 30 题。</small></div>
 <div class="card"><div class="between"><h3>✦ 出题助手</h3><span class="pill">${S.models.chat?'在线模型':'本地题库'}</span></div>
 <p class="muted">${S.models.chat?'主题将发送给配置的模型，请核对答案与解析。':'支持 Android、Intent、界面、网络等，按匹配数量添加。'}</p>
 <div class="row"><textarea aria-label="主题" placeholder="例如：围绕 Activity 生命周期出三道易混淆的情境题" oninput="topic=this.value">${esc(topic)}</textarea><select aria-label="题数" style="width:105px" onchange="qty=+this.value">${[1,2,3,4,5,6,7,8].map(n=>`<option value="${n}" ${qty==n?'selected':''}>${n} 题</option>`).join('')}</select></div>
 <div class="row">${btn(S.models.chat?'AI 一键出题':'题库选题','generate(this)')}${btn('＋ 手动添加','add()','')}</div></div>
 ${draft.map((q,i)=>`<div class="card"><div class="between"><h3>单选题 ${i+1}</h3>${btn('移除','removeQ('+i+')','link')}</div>
 ${['tag','title'].map((k,j)=>`<label>${['知识点','题干'][j]}<input value="${esc(q[k])}" oninput="draft[${i}].${k}=this.value"></label>`).join('')}
 ${q.options.map((o,j)=>`<div class="row">${letters[j]}<input aria-label="选项${letters[j]}" value="${esc(o)}" oninput="draft[${i}].options[${j}]=this.value"></div>`).join('')}
 <label>正确选项<select onchange="draft[${i}].answer=+this.value">${q.options.map((_,j)=>`<option value="${j}" ${q.answer==j?'selected':''}>${letters[j]}</option>`).join('')}</select></label>
 <label>答案解析<textarea oninput="draft[${i}].why=this.value">${esc(q.why)}</textarea></label></div>`).join('')}
 ${draft.length?btn(S.models.chat?'发送试卷给模型复核':'审题助手 · 本地检查','audit(this)','wide')+'<div id="audit"></div>'+btn('确认并发布 · '+draft.length+' 题','publish(this)','wide primary'):''}</div>`,1)
 document.querySelector('.narrow').oninput=()=>{if($('audit'))$('audit').textContent=''}
}
async function audit(el){
 el.disabled=true
 try{
  const box=$('audit'),snapshot=JSON.stringify(draft),r=await api('audit',{qs:draft})
  if(snapshot!==JSON.stringify(draft))return toast('题目已修改，请重新检查')
  box.className='note';box.textContent=r.report;box.scrollIntoView({block:'center'})
 }finally{el.disabled=false}
}
async function generate(el){el.disabled=true;el.textContent='生成中…';try{
 let data=await api('generate',{topic,n:qty})
 if(!el.isConnected)return
 let add=data.qs.filter(q=>!draft.some(x=>x.title==q.title));draft.push(...add)
 if(!paperTitle)paperTitle=topic.slice(0,35)+' 专项测验'
 editor();toast('新增 '+add.length+' 道题，已跳过重复题')
}finally{el.disabled=false;el.textContent=S.models.chat?'AI 一键出题':'题库选题'}}
function add(){draft.push({tag:'',title:'',options:['','','',''],answer:0,why:''});editor();window.scrollTo(0,document.body.scrollHeight)}
function removeQ(i){draft.splice(i,1);editor()}

async function importFile(input){
 const file=input.files[0]
 if(!file)return
 if(file.size>300000)return toast('模板文件过大')
 let csv=await file.text()
 input.value=''
 let {qs}=await api('import',{csv})
 if(!input.isConnected)return
 if(draft.length+qs.length>30)return toast('每份试卷最多 30 题')
 draft.push(...qs)
 if(!paperTitle)paperTitle=file.name.replace(/\.csv$/i,'').slice(0,60)
 editor();toast('已载入 '+qs.length+' 题，请核对后发布')
}
async function publish(el){
 let start=startAt?Math.floor(new Date(startAt).getTime()/1000):0
 if(startAt&&(!start||start<=now()))return toast('请选择未来时间，或清空时间立即开考')
 if(!confirm('发给'+grade+'，'+(start?when(start)+' 开考':'立即开考')+'？'))return
 await busy(el,async()=>{
 await api('publish',{title:paperTitle,qs:draft,grade,start});draft=[];paperTitle='';startAt='';await go(0);toast('试卷已发布')
 })
}
let metrics,bands,chartId
async function analysis(id){
 if(!S.papers.length)return frame('<h1>考情分析</h1>'+empty('发布第一张试卷后，在此查看考情。'),2)
 id=id||S.papers.reduce((a,b)=>a.submitted>=b.submitted?a:b).id
 chartId=id
 const {rows,qs,counts}=await api('analysis',{id})
 if(chartId!=id)return
 let sent=rows.filter(r=>r.score!==null),n=sent.length,passed=sent.filter(r=>r.score>=60).length,avg=n?Math.round(sent.reduce((s,r)=>s+r.score,0)/n):0
 let rate=n?Math.round(passed*100/n):0
 metrics={rows,qs,counts,n}
 bands=[[0,59],[60,69],[70,79],[80,89],[90,100]]
 const num=(v,end='')=>`<span data-count="${v}">0</span>${end}`
 frame(`<div class="narrow stack"><h1>考情分析</h1><select id="paperSelect" aria-label="选择试卷" onchange="analysis(+this.value)">${S.papers.map(p=>`<option value="${p.id}" ${p.id==id?'selected':''}>${esc(p.grade)} · ${esc(p.title)} (#${p.id})</option>`).join('')}</select>
 <div class="dash"><div class="ring"><div>${n?num(rate,'%'):'—'}<small>通过率</small></div></div>
 <div><small>交卷人数 / 应考</small><h1>${num(n)} / ${rows.length}</h1><small>平均分　　通过人数</small><h2>${n?num(avg):'—'} 分　　 ${num(passed)} 人</h2></div></div>
 <small>按已交卷人数计算通过率，60 分及格。${S.demo?'含模拟班级数据。':''}</small>
 <div class="card"><div class="between"><h3>分数分布</h3>${btn('全部名单','roster(-1)','link')}</div><div class="bars">${bands.map(([lo,hi],i)=>{
 let amount=sent.filter(r=>r.score>=lo&&r.score<=hi).length
 return `<button onclick="roster(${i})"><b>${amount}</b><i style="height:${Math.max(3,115*amount/Math.max(1,n))}px"></i><small>${lo}–${hi}</small></button>`
 }).join('')}</div><div id="roster"></div></div>
 <div class="card stack"><h3>知识点正确率</h3>${qs.map((q,i)=>`<details><summary>${i+1}. ${esc(q.tag)}　${n?Math.round(counts[i]*100/n)+'%':'—'}<progress value="${counts[i]}" max="${n||1}"></progress></summary>
 <b>${esc(q.title)}</b>${q.options.map((o,j)=>`<div class="between ${q.answer==j?'good':''}"><span>${letters[j]} · ${esc(o)}</span><b>${sent.filter(r=>r.answers[i]==j).length}人</b></div>`).join('')}<p class="note">${esc(q.why)}</p></details>`).join('')}</div></div>`,2)
 roster(-1)
 const nums=document.querySelectorAll('[data-count]'),ring=document.querySelector('.ring'),start=performance.now()
 function animate(t){
 if(!ring.isConnected)return
 let k=1-Math.pow(1-Math.min(1,(t-start)/1000),3)
 if(matchMedia('(prefers-reduced-motion: reduce)').matches)k=1
 nums.forEach(node=>node.textContent=Math.round(+node.dataset.count*k))
 ring.style.setProperty('--pct',rate*k+'%')
 if(k<1)requestAnimationFrame(animate)
 }
 requestAnimationFrame(animate)
}
function roster(i){
 document.querySelectorAll('.bars button').forEach((b,j)=>b.classList.toggle('sel',i===j))
 let rows=metrics.rows.filter(r=>i<0||r.score!==null&&r.score>=bands[i][0]&&r.score<=bands[i][1])
 $('roster').innerHTML=`<small>${i<0?'全部':bands[i].join('–')+' 分'} · ${rows.length} 人　点击姓名查看答卷</small><div class="list">${rows.map(r=>`<details><summary>${esc(r.name)}　${r.score===null?'未交卷':r.score+' 分'}</summary>${r.answers?r.answers.map((a,j)=>`<p class="${a==metrics.qs[j].answer?'good':'bad'}">${j+1}. ${esc(metrics.qs[j].title)}　选 ${letters[a]} / 答案 ${letters[metrics.qs[j].answer]}</p>`).join(''):''}</details>`).join('')}</div>`
}

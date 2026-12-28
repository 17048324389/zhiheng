import {material,generate,video,assistant} from './services.mjs'
const parse=JSON.parse, dump=JSON.stringify
export async function route(c){
 const {check,stmt,db,run,one,all,now,u,op,d,me,classes,teachers,env,ctx,limit,sid}=c
 const role=me.role,student=role==='student',teacher=role==='teacher',admin=role==='admin'
 if(op==='assistant')return assistant(c)
 if(op==='mail-check'){
  check(admin)
  try{await (await import('./mail.mjs')).send(env,null);return {ready:true}}
  catch{check(false,'发件服务认证失败')}
 }
 const field=(v,n)=>{check(typeof v==='string'&&v.trim()&&v.trim().length<=n,'请检查输入内容及长度');return v.trim()}
 const grade=()=>{check(classes.includes(d.grade),'请选择已有班级');return d.grade}
 const timing=p=>{const expired=p.end_at!=null&&p.end_at<=now;return {now,endAt:p.end_at,expired,active:expired?0:p.active}}
 const notify=(key,kind,msg)=>stmt('INSERT INTO notices(user,kind,body) VALUES(?,?,?)',key,kind,msg)
 if(op==='inbox'){
  if(student&&env.ARK_KEY)ctx.waitUntil((async()=>{
   const tasks=await all("SELECT tag,task FROM resources WHERE user=? AND task IS NOT NULL AND task NOT LIKE 'pending:%' AND NOT EXISTS(SELECT 1 FROM notices WHERE user=? AND event='video:'||task) LIMIT 2",u,u)
   for(const t of tasks)await video(c,t,null,false)
  })().catch(()=>{}))
  return {items:await all('SELECT id,kind,body,stamp,seen FROM notices WHERE user=? ORDER BY id DESC LIMIT 80',u),unread:(await one('SELECT COUNT(*) n FROM notices WHERE user=? AND seen=0',u)).n}
 }
 if(op==='read-inbox'){await run('UPDATE notices SET seen=1 WHERE user=? AND id<=?',u,+d.until);return {}}
 if(op==='end-others'){await run('DELETE FROM sessions WHERE email=? AND id<>?',u,sid);return {}}
 if(op==='profile'){await run('UPDATE people SET name=? WHERE email=?',field(d.name,20),u);return {}}
 if(op==='wall')return {posts:await all('SELECT a.id,a.message,a.stamp,a.reply,a.replytime,b.name,b.role FROM posts a JOIN people b ON a.author=b.email ORDER BY a.id DESC LIMIT 500')}
 if(op==='post'){await limit('post:'+u,10,60);await run('INSERT INTO posts(author,message) VALUES(?,?)',u,field(d.message,500));return {}}
 if(op==='reply'){
  check(admin);const author=await one('SELECT author FROM posts WHERE id=?',+d.id);check(author,'帖子不存在')
  await db.batch([stmt("UPDATE posts SET reply=?,replytime=datetime('now','+8 hours') WHERE id=?",field(d.message,600),+d.id),notify(author.author,'回音壁有新回复',d.message.slice(0,180))]);return {}
 }
 if(op==='toggle'||op==='assign'){
  check(admin&&d.id!==u)
  if(op==='assign')check(await run("UPDATE people SET grade=? WHERE email=? AND role='student'",grade(),d.id))
  else await db.batch([stmt("UPDATE people SET enabled=1-enabled WHERE email=? AND role!='admin'",d.id),stmt('DELETE FROM sessions WHERE email=?',d.id)])
  return {}
 }
 if(['generate','audit','import','publish'].includes(op)){
  check(teacher)
  if(op==='import'||op==='audit')return {}
  if(op==='generate')return generate(c,field(d.topic,600),Number(d.n))
  const qs=d.qs,start=d.start||0,m=d.durationMinutes==null||d.durationMinutes===''?null:Number(d.durationMinutes)
  check(Array.isArray(qs)&&qs.length>=1&&qs.length<=30,'请准备 1 至 30 道题')
  for(const q of qs){
   field(q.tag,50);field(q.title,1500);field(q.why,1500)
   check(Array.isArray(q.options)&&q.options.length===4&&new Set(q.options.map(t=>field(t,1500))).size===4&&Number.isInteger(q.answer)&&q.answer>=0&&q.answer<=3,'请检查选项及答案')
  }
  check(new Set(qs.map(q=>q.title.trim())).size===qs.length,'请移除重复题目')
  check(Number.isSafeInteger(+start)&&+start>=0&&+start<4102444800&&(m===null||Number.isInteger(m)&&m>=1&&m<=10080),'请检查起止时间')
  const endAt=m===null?null:(+start||now)+m*60
  check(!endAt||endAt>now,'考试截止时间已过')
  const {id}=await one('INSERT INTO papers(title,qs,owner,grade,start,end_at) VALUES(?,?,?,?,?,?) RETURNING id',field(d.title,60),dump(qs),u,grade(),+start,endAt)
  return {id,now,endAt}
 }
 // Draft scores are internal. One atomic update publishes them only after expiry.
 if(['state','study','paper','switch','analysis','draft','submit'].includes(op))
  await run("UPDATE attempts SET stamp=datetime('now','+8 hours') WHERE stamp IS NULL AND paper IN(SELECT id FROM papers WHERE end_at<=?)",now)
 if(op==='state'){
  const list=await all("SELECT p.id,p.title,p.start,p.grade,p.end_at,p.active,json_array_length(p.qs) count,a.score,a.stamp,(SELECT COUNT(*) FROM attempts b WHERE b.paper=p.id AND b.stamp IS NOT NULL) submitted FROM papers p LEFT JOIN attempts a ON a.paper=p.id AND a.user=? AND a.stamp IS NOT NULL WHERE "+(student?'(p.grade=? OR a.stamp IS NOT NULL)':teacher?'p.owner=?':'1=?')+' ORDER BY p.id DESC',u,student?me.grade:teacher?u:1)
  const papers=list.map(({score,stamp,submitted,...p})=>({...p,...timing(p),result:stamp?{score,stamp}:null,submitted:student?0:submitted}))
  return {user:u,role,name:me.name,grade:me.grade,classes,papers,demo:false,now,models:{chat:!!env.CHAT_KEY,video:!!env.ARK_KEY,avatar:false,mobile:false,online:false},
   users:admin?await all('SELECT email,role,name,grade,enabled FROM people ORDER BY rowid DESC'):[],
   setup:admin?{mailConfigured:!!env.QQ_SMTP_CODE,teacherCount:teachers.length,classCount:classes.length}:undefined}
 }
 if(['study','practice','lesson','record','video'].includes(op)){
  check(student)
  const groups=new Map()
  for(const r of await all('SELECT p.id,p.title,p.qs,a.answers FROM papers p JOIN attempts a ON p.id=a.paper WHERE a.user=? AND a.stamp IS NOT NULL ORDER BY a.stamp DESC,p.id DESC',u)){
   const answers=parse(r.answers)
   parse(r.qs).forEach((q,i)=>{
    if(q.answer===answers[i])return
    const tag=q.tag.trim()
    if(!groups.has(tag))groups.set(tag,[])
    groups.get(tag).push({paper:r.id,exam:r.title,number:i+1,q,choice:answers[i]})
   })
  }
  if(op==='record'){
   check(Array.isArray(d.items)&&d.items.length&&d.items.length<=300)
   const counts=new Map()
   for(const {tag,correct} of d.items){
    check(groups.has(tag)&&typeof correct==='boolean')
    const t=counts.get(tag)||[0,0];t[0]++;t[1]+=Number(correct);counts.set(tag,t)
   }
   await db.batch([...counts].map(([tag,[n,k]])=>stmt('INSERT INTO practice VALUES(?,?,?,?) ON CONFLICT(user,tag) DO UPDATE SET attempts=attempts+excluded.attempts,correct=correct+excluded.correct',u,tag,n,k)));return {}
  }
  const history=Object.fromEntries((await all('SELECT tag,attempts,correct FROM practice WHERE user=?',u)).map(r=>[r.tag,r]))
  const data={groups:[...groups].map(([tag,items])=>({tag,items})),history}
  if(op==='study')return data
  return material(c,groups,data)
 }
 const id=Number(d.id)
 check(Number.isSafeInteger(id)&&id>0,'试卷编号不正确')
 const p=await one('SELECT * FROM papers WHERE id=?',id)
 check(p&&(student||admin||p.owner===u))
 const t=timing(p),qs=parse(p.qs)
 if(op==='switch'){
  check(!student);check(await run('UPDATE papers SET active=1-active WHERE id=? AND (end_at IS NULL OR end_at>unixepoch())',id),'考试已截止',{...t,code:'EXAM_EXPIRED'});return {}
 }
 if(op==='analysis'){
  check(!student)
  const rows=await all("SELECT b.name,a.score,a.stamp,a.answers FROM people b LEFT JOIN attempts a ON a.user=b.email AND a.paper=? AND a.stamp IS NOT NULL WHERE (b.grade=? AND b.role='student' AND b.enabled=1) OR a.stamp IS NOT NULL ORDER BY a.score DESC",id,p.grade)
  const counts=qs.map(()=>0),wrongCounts=[...counts],unansweredCounts=[...counts]
  for(const r of rows){
   if(!r.stamp){delete r.answers;continue}
   r.answers=parse(r.answers)
   r.answers.forEach((v,i)=>(v==null?unansweredCounts:v===qs[i].answer?counts:wrongCounts)[i]++)
  }
  return {rows,qs,counts,wrongCounts,unansweredCounts,...t}
 }
 if(!student){check(op==='paper');return {qs,...t}}
 const r=await one('SELECT * FROM attempts WHERE paper=? AND user=?',id,u)
 if(r?.stamp){
  check(op==='paper','已交卷',{...t,code:'ALREADY_SUBMITTED'})
  return {qs,answers:parse(r.answers),score:r.score,...t}
 }
 check(p.grade===me.grade);check(!t.expired,'考试已截止',{...t,code:'EXAM_EXPIRED'})
 check(t.active,'考试已暂停',{...t,code:'EXAM_PAUSED'})
 check(p.start<=now,'尚未开考',{...t,start:p.start,code:'EXAM_NOT_STARTED'})
 const guard="EXISTS(SELECT 1 FROM papers p JOIN people b ON b.grade=p.grade WHERE p.id=? AND b.email=? AND b.enabled=1 AND active=1 AND start<=unixepoch() AND (end_at IS NULL OR end_at>unixepoch()))"
 if(op==='paper'){
  if(!r&&p.end_at)await run('INSERT OR IGNORE INTO attempts SELECT ?,?,?,0,0,NULL WHERE '+guard,id,u,dump(qs.map(()=>null)),id,u)
  const saved=await one('SELECT answers,revision FROM attempts WHERE paper=? AND user=? AND stamp IS NULL',id,u)
  return {qs:qs.map(({title,options})=>({title,options})),draft:saved?{answers:parse(saved.answers),revision:saved.revision,updatedAt:now}:null,...t}
 }
 check(['draft','submit'].includes(op))
 const a=d.answers,v=d.revision
 check(Array.isArray(a)&&a.length===qs.length&&a.every(x=>x===null||Number.isInteger(x)&&x>=0&&x<=3),'答案不合法')
 check(Number.isSafeInteger(v)&&v>=0,'请提供草稿版本',{code:'INVALID_REVISION'})
 const score=Math.round(100*qs.filter((q,i)=>q.answer===a[i]).length/qs.length)
 const changed=await run("INSERT INTO attempts SELECT ?,?,?,?,?,CASE WHEN ? THEN datetime('now','+8 hours') END WHERE "+guard+" AND ?=COALESCE((SELECT revision FROM attempts WHERE paper=? AND user=?),0) ON CONFLICT(paper,user) DO UPDATE SET answers=excluded.answers,revision=excluded.revision,score=excluded.score,stamp=excluded.stamp WHERE stamp IS NULL AND revision=?",id,u,dump(a),v+1,score,+(op==='submit'),id,u,v,id,u,v)
 if(!changed){
  const current=await one('SELECT stamp,revision FROM attempts WHERE paper=? AND user=?',id,u)
  check(!current?.stamp,'已交卷',{code:'ALREADY_SUBMITTED'})
  check(false,'草稿或考试状态已改变，请重新打开试卷',{code:'DRAFT_CONFLICT',revision:current?.revision||0})
 }
 return op==='submit'?{}:{saved:true,revision:v+1,updatedAt:now}
}

// Node 24. Exercise the deployed handler with in-memory SQLite, no external mail or AI.
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {registerHooks} from 'node:module'
registerHooks({resolve(s,c,next){
 if(s==='cloudflare:sockets')return {shortCircuit:true,url:'data:text/javascript,export const connect=()=>{}'}
 return next(s,c)
}})
const worker=(await import('./worker.mjs')).default
const sql=new DatabaseSync(':memory:')
sql.exec(readFileSync(new URL('./schema.sql',import.meta.url),'utf8'))
const DB={prepare(s){return {bind(...args){
 const q=sql.prepare(s)
 return {first:()=>q.get(...args),all:()=>({results:q.all(...args)}),run:()=>({meta:q.run(...args)})}
}}},batch:ops=>ops.map(q=>q.run())}
const env={DB,PEPPER:crypto.randomUUID(),TEACHER_EMAILS:'t@dlmu.edu.cn',CLASS_NAMES:'一班'}
const digest=async k=>Buffer.from(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(k))).toString('hex')
let count=0
async function call(token,op,d={},expected=false){
 const res=await worker.fetch(new Request('https://local/'+op,{method:'POST',body:JSON.stringify(d),headers:{'content-type':'application/json','authorization':'Bearer '+token}}),env,{})
 const r=await res.json()
 assert.equal(!!r.error,expected,op+' '+r.error);count++
 return r
}
const login=async email=>{
 const code='123456',password=crypto.randomUUID()
 sql.prepare('INSERT INTO otp VALUES(?,?,unixepoch(),0)').run(email,await digest(env.PEPPER+email+code))
 const r=await call('','login',{email,code})
 assert(r.needsPassword)
 await call('','login',{email,code},true)
 await call(r.token,'set-password',{password})
 await call(r.token,'logout')
 await call('','password-login',{email,password:'invalid'},true)
 return (await call('','password-login',{email,password})).token
}
const t=await login(env.TEACHER_EMAILS),s=await login('s@dlmu.edu.cn')
const a=crypto.randomUUID()
sql.exec("INSERT INTO people VALUES('@administrator','admin','管理员','',1,NULL)")
sql.prepare("INSERT INTO sessions VALUES(?,'@administrator',unixepoch()+600)").run(await digest('Bearer '+a))
await call(a,'assign',{id:'s@dlmu.edu.cn',grade:'一班'})
const q={title:'选择甲',answer:0,tag:'基础',options:['甲','乙','丙','丁'],why:'解析'}
const body={title:'单元测验',grade:'一班',durationMinutes:5,qs:[q,{...q,title:'重选甲'}]}
await call(s,'publish',body,true)
const {id}=await call(t,'publish',body)
assert.equal((await call(s,'state')).papers.length,1)
assert(!('answer' in (await call(s,'paper',{id})).qs[0]))
await call(s,'analysis',{id},true)
const payload={id,revision:0,answers:[0,null]}
await call(s,'draft',payload)
assert.equal((await call(s,'submit',payload,true)).code,'DRAFT_CONFLICT')
await call(t,'switch',{id})
assert.equal((await call(s,'paper',{id},true)).code,'EXAM_PAUSED')
await call(t,'switch',{id})
await call(s,'submit',{...payload,revision:1})
await call(s,'submit',{...payload,revision:1},true)
assert.equal((await call(s,'paper',{id})).score,50)
assert.deepEqual((await call(t,'analysis',{id})).unansweredCounts,[0,1])
assert.equal((await call(s,'study')).groups[0].items[0].choice,null)
await call(s,'record',{items:[{tag:'基础',correct:true}]})
assert.equal((await call(s,'study')).history['基础'].correct,1)
const second=await call(t,'publish',body)
await call(s,'paper',{id:second.id})
sql.prepare('UPDATE papers SET end_at=unixepoch()-1 WHERE id=?').run(second.id)
assert.equal((await call(s,'paper',{id:second.id})).score,0)
await call(s,'post',{message:'建议'})
await call(t,'reply',{id:1,message:'回复'},true)
await call(a,'reply',{id:1,message:'回复'})
assert.equal((await call(s,'wall')).posts[0].reply,'回复')
assert((await call(s,'inbox')).unread>0)
await call(a,'toggle',{id:'s@dlmu.edu.cn'})
assert((await call(s,'state')).login)
// /code 发码链路：邮箱后缀校验、成功落库、发信失败回滚、60 秒内禁止重发。
// 通过 env.sendMail 注入模拟发信，不连接真实 SMTP、不发送真实邮件。
const codeRequest=async(email,sendMail)=>{
 const res=await worker.fetch(new Request('https://local/code',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({email})}),{...env,sendMail},{})
 return {status:res.status,body:await res.json()}
}
const otpCount=async email=>Number((await DB.prepare('SELECT COUNT(*) n FROM otp WHERE email=?').bind(email).first()).n)
const mailed=[]
const first=await codeRequest('2024otp01@dlmu.edu.cn',async(e,to,code)=>{mailed.push({to,code})})
assert.equal(first.status,200,'合法邮箱发码应返回 200')
assert.deepEqual(first.body,{})
assert.equal(mailed.length,1)
assert.match(mailed[0].code,/^\d{6}$/)
assert.equal(await otpCount('2024otp01@dlmu.edu.cn'),1)
const invalid=await codeRequest('bad@example.org',async()=>{throw new Error('invalid email must not send')})
assert.equal(invalid.status,400)
assert.match(invalid.body.error,/dlmu\.edu\.cn/)
assert.equal(mailed.length,1,'非法邮箱不得触发发信')
const failed=await codeRequest('2024otp02@dlmu.edu.cn',async()=>{throw new Error('smtp unavailable')})
assert.equal(failed.status,400)
assert.match(failed.body.error,/发件邮箱暂时无法投递/)
assert.equal(await otpCount('2024otp02@dlmu.edu.cn'),0,'发信失败应回滚验证码记录')
const resend=await codeRequest('2024otp01@dlmu.edu.cn',async()=>{throw new Error('cooldown must not send')})
assert.equal(resend.status,400)
assert.match(resend.body.error,/60 秒/)
assert.equal(mailed.length,1,'60 秒重发限制内不得再次发信')
count+=4
console.log('PASS',count,'requests')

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
console.log('PASS',count,'requests')

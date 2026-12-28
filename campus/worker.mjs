import {send} from './mail.mjs'
import {route} from './routes.mjs'
const enc=new TextEncoder(),hex=x=>Array.from(new Uint8Array(x),v=>v.toString(16).padStart(2,'0')).join('')
const random=()=>hex(crypto.getRandomValues(new Uint8Array(32)))
const digest=async s=>hex(await crypto.subtle.digest('SHA-256',enc.encode(s)))
async function hash(p,salt,pepper){
 const key=await crypto.subtle.importKey('raw',enc.encode(p+'\0'+pepper),'PBKDF2',false,['deriveBits'])
 return salt+':'+hex(await crypto.subtle.deriveBits({name:'PBKDF2',salt:enc.encode(salt),iterations:100000,hash:'SHA-256'},key,256))
}
const json=(d,status=200)=>Response.json(d,{status,headers:{'Cache-Control':'no-store'}})
function check(ok,error='操作未获授权',rest={}){if(!ok)throw {safe:{error,...rest}}}
async function handle(req,env,ctx){
 const op=new URL(req.url).pathname.slice(1)
 if(op==='health')return {campus:!!(env.DB&&env.PEPPER),version:'0.5.0'}
 check(env.DB&&env.PEPPER,'校园服务尚未完成配置')
 check(req.method==='POST' && req.headers.get('content-type')?.startsWith('application/json') && +req.headers.get('content-length')<=500000)
 const d=await req.json()
 check(d&&typeof d==='object'&&!Array.isArray(d))
 const demoTeacher='zhiheng-stage-teacher@dlmu.edu.cn'
 const demoStudent='zhiheng-stage-student@dlmu.edu.cn'
 const demoEmail=[demoTeacher,demoStudent].includes(String(d.email).trim().toLowerCase())
 const demoLogin=demoEmail&&op==='password-login'||op==='admin-login'&&d.username==='zhiheng-stage-admin'
 const demoSession=(req.headers.get('authorization')||'').startsWith('Bearer stage.')
 const demo=demoLogin||demoSession&&!['code','login','password-login','admin-login'].includes(op)
 check(!demoEmail||op!=='code'&&op!=='login','答辩账号请使用密码登录')
 if(demo){
  check(env.DEMO_DB&&env.DEMO_AUTH,'答辩环境尚未配置')
  const credentials=JSON.parse(env.DEMO_AUTH)
  env={...env,DB:env.DEMO_DB,PEPPER:credentials.pepper,ADMIN_USERNAME:'zhiheng-stage-admin',ADMIN_HASH:credentials.admin,TEACHER_EMAILS:demoTeacher,CLASS_NAMES:'答辩班'}
 }
 const db=env.DB, stmt=(s,...p)=>db.prepare(s).bind(...p),one=(...x)=>stmt(...x).first(),all=async(...x)=>(await stmt(...x).all()).results,run=async(...x)=>(await stmt(...x).run()).meta.changes
 const now=Math.floor(Date.now()/1000),sid=await digest(req.headers.get('authorization')||'')
 const teachers=(env.TEACHER_EMAILS||'').split(',').map(x=>x.trim().toLowerCase()),classes=(env.CLASS_NAMES||'').split(',').map(x=>x.trim()).filter(Boolean)
 const limit=async (key,n,seconds)=>{
  const slot=Math.floor(now/seconds)
  const r=await one('INSERT INTO limits(k,n) VALUES(?,1) ON CONFLICT(k) DO UPDATE SET n=n+1 RETURNING n',slot+':'+key)
  check(r.n<=n,'操作过于频繁，请稍后重试')
 }
 const ip=req.headers.get('cf-connecting-ip')||'local'
 if(op==='logout'){await run('DELETE FROM sessions WHERE id=?',sid);return {}}
 if(['code','login','admin-login','password-login'].includes(op)){
  const admin=op==='admin-login',u=admin?'@administrator':String(d.email).trim().toLowerCase()
  check(admin||(/^[a-z0-9][a-z0-9._+-]{0,63}@dlmu\.edu\.cn$/.test(u)&&!u.includes('..')&&!u.includes('.@')),'仅支持 @dlmu.edu.cn 校园邮箱')
  await limit('auth:'+ip,25,60)
  if(op==='code'){
   await limit('mail:'+ip,6,600);await limit('mail',60,3600)
   let v;do{v=crypto.getRandomValues(new Uint32Array(1))[0]}while(v>=4294000000)
   const code=String(v%1000000).padStart(6,'0'),h=await digest(env.PEPPER+u+code)
   check(await run('INSERT INTO otp VALUES(?,?,?,0) ON CONFLICT(email) DO UPDATE SET hash=excluded.hash,stamp=excluded.stamp,tries=0 WHERE stamp<=?',u,h,now,now-60),'请间隔 60 秒后再获取验证码')
   try{await (env.sendMail||send)(env,u,code)}catch{await run('DELETE FROM otp WHERE email=? AND hash=?',u,h);check(false,'发件邮箱暂时无法投递，请稍后重试')}
   return {}
  }
  if(op==='login'){
   check(/^\d{6}$/.test(d.code),'请填写 6 位验证码')
   const h=await digest(env.PEPPER+u+d.code)
   const [ok]=await db.batch([stmt('DELETE FROM otp WHERE email=? AND hash=? AND stamp>? AND tries<5',u,h,now-300),stmt('UPDATE otp SET tries=tries+1 WHERE email=? AND stamp<=?',u,now)])
   check(ok.meta.changes,'验证码错误或已失效')
  }else{
   await limit('pw:'+u,5,60)
   const saved=admin?env.ADMIN_HASH:(await one('SELECT pw FROM people WHERE email=?',u))?.pw
   check(typeof d.password==='string'&&d.password.length<=128,'登录信息有误')
   const candidate=await hash(d.password,saved?.split(':')[0]||random(),env.PEPPER)
   check(saved&&candidate===saved&&(!admin||d.username===env.ADMIN_USERNAME),'账号或密码错误')
  }
  const role=admin?'admin':teachers.includes(u)?'teacher':'student'
  const me=await one("INSERT INTO people(email,role,name,grade) VALUES(?,?,?,?) ON CONFLICT(email) DO UPDATE SET role=excluded.role RETURNING enabled,pw",u,role,admin?'管理员':u.split('@')[0].slice(0,20),role==='student'?'待分班':'')
  check(me.enabled,'账号已停用')
  const token=(demo?'stage.':'')+random()
  await db.batch([stmt('DELETE FROM sessions WHERE id=? OR expires<=?',sid,now),stmt("INSERT INTO notices(user,kind,body) SELECT ?,'安全提醒','其他设备仍有登录会话。如非本人操作，请退出其他会话。' WHERE EXISTS(SELECT 1 FROM sessions WHERE email=?)",u,u),stmt("INSERT INTO notices(user,kind,body) VALUES(?,'登录成功','Android · 已登录知衡')",u),stmt('INSERT INTO sessions VALUES(?,?,?)',await digest('Bearer '+token),u,now+28800),stmt('DELETE FROM otp WHERE stamp<?',now-300)])
  return {token,user:u,needsPassword:!admin&&!me.pw}
 }
 const me=await one('SELECT p.* FROM sessions s JOIN people p ON p.email=s.email WHERE s.id=? AND s.expires>? AND p.enabled=1',sid,now)
 if(!me)return {login:true,demo:false}
 const u=me.email
 if(!me.pw&&me.role!=='admin'){
  if(op==='state')return {needsPassword:true,user:u,demo:false}
  check(op==='set-password'&&typeof d.password==='string'&&d.password.trim()&&d.password.length>=8&&d.password.length<=128,'请设置 8 至 128 位密码')
  const pw=await hash(d.password,random(),env.PEPPER)
  const [r]=await db.batch([stmt('UPDATE people SET pw=? WHERE email=? AND pw IS NULL AND EXISTS(SELECT 1 FROM sessions WHERE id=?)',pw,u,sid),stmt('DELETE FROM sessions WHERE email=? AND id<>? AND EXISTS(SELECT 1 FROM people WHERE email=? AND pw=?)',u,sid,u,pw)])
  check(r.meta.changes,'请重新登录');return {user:u}
 }
 return route({check,stmt,db,run,one,all,now,u,op,d,me,classes,teachers,env,ctx,limit,sid})
}
export default {async fetch(r,e,c){try{return json(await handle(r,e,c))}catch(err){if(!err.safe)console.error('Campus handler failure',new URL(r.url).pathname,String(err.message||err).replace(/[\w.+-]+@[\w.-]+/g,'[email]'));return json(err.safe||{error:'校园服务暂时不可用，请重试'},err.safe?400:503)}}}

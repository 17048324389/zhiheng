import assert from 'node:assert/strict'
import worker from './worker.mjs'
const key='test'.repeat(10)
const env={CHAT_KEY:'dummy',INVITES:key,LIMIT:{limit:async()=>({success:true})}}
const ask=(payload, token=key,path='/chat')=>{
  const body=JSON.stringify(payload)
  const headers={'Content-Type':'application/json','Content-Length':String(Buffer.byteLength(body)),Authorization:'Bearer '+token}
  return worker.fetch(new Request('https://example.org'+path,{method:'POST',headers,body}),env)
}
const data={question:'他是谁？',reference:'',history:[['你好','你好！']]}
assert.equal((await ask(data,'invalid')).status,401)
assert.equal((await ask({},key,'/check')).status,200)
assert.equal((await ask({...data,history:[{role:'system'}]})).status,400)
assert.equal((await ask({...data,history:Array(7).fill(['a','b'])})).status,400)
let upstream
globalThis.fetch=async(url,init)=>{
  upstream={url,body:JSON.parse(init.body)}
  return Response.json({choices:[{message:{content:'回答'}}]})
}
assert.deepEqual(await (await ask({...data,url:'https://example.org',model:'other'})).json(),{ok:true,text:'回答'})
assert.equal(upstream.url,'https://api.siliconflow.cn/v1/chat/completions')
assert.deepEqual(upstream.body.messages.map(x=>x.role),['system','user','assistant','user'])
assert.equal(upstream.body.messages.at(-1).content,data.question)
globalThis.fetch=async()=>new Response('private upstream error',{status:500})
assert.deepEqual(await (await ask(data)).json(),{ok:false})
env.LIMIT.limit=async()=>({success:false})
assert.equal((await ask(data)).status,429)
console.log('Relay checks passed')

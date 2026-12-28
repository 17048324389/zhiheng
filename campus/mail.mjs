import {connect} from 'cloudflare:sockets'
export async function send(env,to,code){
 const socket=connect({hostname:'smtp.qq.com',port:465},{secureTransport:'on'})
 const reader=socket.readable.getReader(),writer=socket.writable.getWriter()
 const enc=new TextEncoder(),dec=new TextDecoder()
 let buffer=''
 async function step(expect,line){
   if(line!==undefined)await writer.write(enc.encode(line+'\r\n'))
   for(;;){
    while(!buffer.includes('\r\n')){
     const {done,value}=await reader.read()
     if(done||buffer.length>16384)throw Error()
     buffer+=dec.decode(value)
    }
    const end=buffer.indexOf('\r\n'),reply=buffer.slice(0,end)
    buffer=buffer.slice(end+2)
    if(+reply.slice(0,3)!==expect)throw Error()
    if(reply[3]!=='-')break
   }
 }
 const encode=s=>btoa(String.fromCharCode(...enc.encode(s)))
 const timer=setTimeout(()=>socket.close().catch(()=>{}),18000)
 try{
  await step(220);await step(250,'EHLO campus.local')
  await step(334,'AUTH LOGIN');await step(334,btoa(env.QQ_EMAIL));await step(235,btoa(env.QQ_SMTP_CODE))
  if(!to){await step(221,'QUIT');return}
  await step(250,'MAIL FROM:<'+env.QQ_EMAIL+'>');await step(250,'RCPT TO:<'+to+'>');await step(354,'DATA')
  await step(250,['From: <'+env.QQ_EMAIL+'>','To: <'+to+'>','Date: '+new Date().toUTCString(),'Subject: =?UTF-8?B?'+encode('知衡校园版登录验证码')+'?=','MIME-Version: 1.0','Content-Type: text/plain; charset=UTF-8','Content-Transfer-Encoding: base64','',encode('本次验证码为 '+code+' ，5 分钟内有效。请勿转发。如非本人操作，请忽略。').match(/.{1,72}/g).join('\r\n'),'.'].join('\r\n'))
 }finally{clearTimeout(timer);socket.close().catch(()=>{})}
}

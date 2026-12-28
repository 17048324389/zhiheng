function deviceLogin(create=false){
 const saved=$('email')?.value||''
 login(false,true)
 const form=$('signin').form
 form.querySelector('[data-campus-route]')?.remove()
 form.querySelector('h1').textContent='本机练习'
 form.querySelector('.pill').textContent='离线'
 form.querySelector('p').textContent='只在这台手机保存练习记录，不验证邮箱归属，不参加班级考试。请使用独立密码。'
 form.querySelector('.tabs').innerHTML='<button type="button" onclick="deviceLogin(false)">本机登录</button><button type="button" onclick="deviceLogin(true)">本机注册</button>'
 form.querySelector('.tabs').children[+create].classList.add('sel')
 $('email').value=saved
 $('userPassword').minLength=8
 $('userPassword').placeholder='至少 8 位，请勿使用校园密码'
 $('signin').textContent=create?'注册并练习':'进入练习'
 $('hint').textContent='本机账号与校园账号相互独立。'
 $('localEntry').textContent='返回校园版登录'
 $('localEntry').onclick=()=>login()
 form.onsubmit=e=>{
   e.preventDefault()
   busy($('signin'),async()=>{
    try{
      await api(create?'device-register':'device-login',{email:$('email').value,password:$('userPassword').value})
      location.href='examapp://workspace'
    }catch(e){$('hint').textContent=e.message}
   })
 }
}
function campusSwitch(){
 const line=document.createElement('div')
 line.dataset.campusRoute=''
 line.style.cssText='display:flex;align-items:center;justify-content:space-between;gap:6px;margin:6px 0;color:#465875;font-size:13px'
 line.innerHTML='<span>正在检测组长电脑…</span><button type="button" class="link">切换线路</button>'
 $('signin').form.querySelector('.tabs').after(line)
 const state=line.firstChild,btn=line.lastChild
 const usePC=()=>document.cookie.split('; ').includes('pcmode=1')
 function select(enabled){
  document.cookie='pcmode='+(enabled?'1':'0')+'; Path=/; SameSite=Strict'
  state.textContent=enabled?'当前线路 · 组长电脑':'当前线路 · 云端直连'
  btn.textContent=enabled?'改用云端':'改用组长电脑'
 }
 btn.disabled=true
 async function probe(manual){
  const reachable=await api('pc-available').then(r=>r.ready).catch(()=>false)
  if(!line.isConnected)return
  select(reachable)
  btn.disabled=false
  if(!reachable&&manual)$('hint').textContent='无法连到组长电脑，请确认在同一局域网且电脑已启动服务。当前仍使用云端。'
 }
 btn.onclick=()=>{localStorage.setItem('pc-pref',usePC()?'cloud':'pc');if(usePC())select(false);else probe(true)}
 select(false)
 btn.disabled=false
 if(localStorage.getItem('pc-pref')==='pc')probe(false)
}

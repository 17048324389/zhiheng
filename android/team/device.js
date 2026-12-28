function deviceLogin(create=false){
 const saved=$('email')?.value||''
 login(false,true)
 const form=$('signin').form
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

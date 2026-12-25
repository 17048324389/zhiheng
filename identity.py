"""学校邮箱一次性验证码。演示模式只接受预设虚构身份。"""
from email.message import EmailMessage
import os, re, secrets, smtplib, ssl, threading, time

DEMO=os.getenv('ZH_MODE','school')=='demo'
SUFFIX='@dlmu.edu.cn'
SAMPLES={role+SUFFIX:role for role in ('student','teacher','admin')}
lock=threading.Lock()
pending={}
recent=[]

def require(test,message='当前身份无权执行此操作'):
    if not test: raise ValueError(message)

def normalize(raw):
    address=str(raw).strip().lower()
    require(re.fullmatch(r'[a-z0-9][a-z0-9._+-]{0,63}@dlmu\.edu\.cn',address) and '..' not in address and '.@' not in address,'仅支持 @dlmu.edu.cn 校园邮箱')
    if DEMO: require(address in SAMPLES,'演示库仅支持下方三个示例邮箱')
    return address

def role_of(email):
    if DEMO: return SAMPLES.get(email,'student')
    for role in ('admin','teacher'):
        if email in [e.strip().lower() for e in os.getenv(role.upper()+'_EMAILS','').split(',')]:
            return role
    return 'student'

def send_code(email):
    code=f'{secrets.randbelow(1000000):06}'
    if DEMO:
        with lock: pending[email]=(code,time.time(),0)
        return dict(sample=code)
    sender=os.getenv('QQ_EMAIL','').strip()
    key=os.getenv('QQ_SMTP_CODE','').strip()
    require(sender and key,'请先在电脑 .env 配置 QQ_EMAIL 和 QQ_SMTP_CODE，重启服务后再试')
    now=time.time()
    with lock:
        recent[:]=[t for t in recent if t>now-3600]
        require(len(recent)<60,'验证码发送已达每小时上限')
        require(now-pending.get(email,('',0,0))[1]>=60,'请在 60 秒后重新获取')
        recent.append(now)
        pending[email]=(code,now,0)
    msg=EmailMessage()
    msg['From']=sender
    msg['To']=email
    msg['Subject']='知衡 · 校园邮箱验证码'
    msg.set_content(f'你的知衡验证码为 {code}，5 分钟内有效。请勿转发给他人。如非本人操作，请忽略。')
    try:
        with smtplib.SMTP_SSL('smtp.qq.com',465,context=ssl.create_default_context(),timeout=15) as s:
            s.login(sender,key)
            s.send_message(msg)
    except Exception:
        with lock: pending.pop(email,None)
        raise ValueError('发送失败，请检查 QQ 邮箱 SMTP 开关、授权码及网络') from None
    return {}

def verify(email,entered):
    with lock:
        code,stamp,n=pending.get(email,('',0,0))
        require(code and time.time()-stamp<300 and n<5,'请重新获取验证码')
        if not secrets.compare_digest(str(entered).strip().encode(),code.encode()):
            pending[email]=(code,stamp,n+1)
            raise ValueError('验证码不正确')
        del pending[email]

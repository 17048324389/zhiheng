"""学校邮箱一次性验证码。演示模式只接受预设虚构身份。"""
from email.message import EmailMessage
import hashlib, os, re, secrets, smtplib, ssl, threading, time

DEMO=os.getenv('ZH_MODE','school')=='demo'
SUFFIX='@dlmu.edu.cn'
SAMPLES={role+SUFFIX:role for role in ('student','teacher','admin')}
lock=threading.Lock()
pending={}
recent=[]
# 独立主键不属于校园邮箱空间，修改用户名后保留管理记录。
ADMIN_ID='@administrator'
admin_failures=[]
password_attempts=[]

def hash_password(password):
    require(6<=len(password)<=128,'管理员密码需为 6 到 128 位')
    salt=secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000)
    return f'pbkdf2_sha256:600000:{salt.hex()}:{digest.hex()}'

def matches_password(record,password):
    if not isinstance(password,str) or not 6<=len(password)<=128:return False
    try:
        kind,cost,salt,digest=record.split(':')
        if kind!='pbkdf2_sha256' or cost!='600000':return False
        computed=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600000)
        return secrets.compare_digest(computed.hex(),digest)
    except (ValueError,AttributeError):
        return False

def check_password(email,record,password):
    now=time.monotonic()
    with lock:
        password_attempts[:]=[(u,t) for u,t in password_attempts if t>now-60]
        require(len(password_attempts)<60 and sum(u==email for u,_ in password_attempts)<5,
                '密码尝试过于频繁，请稍后重试或使用邮箱验证码')
        password_attempts.append((email,now))
    # 不存在账号也执行同样的口令校验。
    valid=matches_password(record or ('pbkdf2_sha256:600000:'+'0'*32+':'+'0'*64),password)
    require(record and valid,'邮箱或密码错误，首次使用请通过邮箱验证码登录')
    with lock:
        password_attempts[:]=[(u,t) for u,t in password_attempts if u!=email]

def verify_admin(username,password):
    account=os.getenv('ADMIN_USERNAME','').strip()
    record=os.getenv('ADMIN_PASSWORD_HASH','')
    require(not DEMO)
    require(account and record,'请先在电脑的知衡配置工具设置管理员账号和密码')
    with lock:
        now=time.monotonic()
        admin_failures[:]=[t for t in admin_failures if t>now-60]
        require(len(admin_failures)<5,'尝试过于频繁，请稍后再试')
        valid=username==account and matches_password(record,password)
        if not valid:
            admin_failures.append(now)
            raise ValueError('管理员账号或密码错误')
        admin_failures.clear()

def require(test,message='当前身份无权执行此操作'):
    if not test: raise ValueError(message)

def normalize(raw):
    address=str(raw).strip().lower()
    require(re.fullmatch(r'[a-z0-9][a-z0-9._+-]{0,63}@dlmu\.edu\.cn',address) and '..' not in address and '.@' not in address,'仅支持 @dlmu.edu.cn 校园邮箱')
    if DEMO: require(address in SAMPLES,'演示版不发邮件，请选择示例账号。真实邮箱请使用校园版。')
    return address

def teacher_emails():
    return {e.strip().lower() for e in os.getenv('TEACHER_EMAILS','').split(',') if e.strip()}

def role_of(email):
    if DEMO: return SAMPLES.get(email,'student')
    if email==ADMIN_ID:return 'admin'
    if email in teacher_emails():
        return 'teacher'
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
        # 验证成功会删除 pending，发送间隔仍按最近一小时的记录计算。
        recent[:]=[(addr,t) for addr,t in recent if t>now-3600]
        require(len(recent)<60,'验证码发送已达每小时上限')
        require(not any(addr==email and now-t<60 for addr,t in recent),'请在 60 秒后重新获取')
        recent.append((email,now))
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
    except Exception as exc:
        with lock:
            if pending.get(email,(None,None))[1]==now:
                pending.pop(email,None)
            # 失败允许重试，但仍计入全服务每小时的尝试上限。
            recent[:]=[(None,t) if (addr,t)==(email,now) else (addr,t) for addr,t in recent]
        if isinstance(exc,smtplib.SMTPAuthenticationError):
            reason='QQ 邮箱认证失败，请检查 SMTP 开关、发件邮箱和授权码'
        elif isinstance(exc,smtplib.SMTPRecipientsRefused):
            reason='收件地址被拒绝，请核对校园邮箱'
        elif isinstance(exc,TimeoutError):
            reason='连接 QQ 邮箱超时，请检查网络后重试'
        else:
            reason='发送失败，请检查 QQ 邮箱 SMTP 服务和网络'
        raise ValueError(reason) from None
    return {}

def verify(email,entered):
    with lock:
        code,stamp,n=pending.get(email,('',0,0))
        require(code and time.time()-stamp<300 and n<5,'请重新获取验证码')
        if not secrets.compare_digest(str(entered).strip().encode(),code.encode()):
            pending[email]=(code,stamp,n+1)
            raise ValueError('验证码不正确')
        del pending[email]

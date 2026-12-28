"""Campus and device-only sessions never share credentials, records or roles."""
import json,re,os,secrets,threading,time,socket,ssl,uuid
from http.cookies import SimpleCookie
from urllib.request import build_opener,HTTPRedirectHandler,Request
from urllib.error import HTTPError,URLError
import server,identity,agents,learning,coach

BASE='CAMPUS_ENDPOINT'
PC='https://172.29.221.179:18751'
PC_CERT=''
def pc_transport():
    from urllib.request import ProxyHandler,HTTPSHandler
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=PC_CERT)
    return build_opener(ProxyHandler({}),Direct,HTTPSHandler(context=context))

def available():
    if not PC_CERT:return False
    try:
        with pc_transport().open(PC+'/health',timeout=1.8) as r:
            return json.load(r).get('server')=='campus-pc'
    except Exception:return False
class Direct(HTTPRedirectHandler):
    def redirect_request(self,*a):return None

class CampusRemoteError(ValueError):
    def __init__(self,message,code,status=None,rid=None):
        super().__init__(message)
        self.code=code
        self.status=status
        self.request_id=rid

def _campus_log(op,code,started,rid,status=None):
    ms=int((time.monotonic()-started)*1000)
    print('campus_remote op=%s code=%s http=%s ms=%d rid=%s'%(op,code,status if status is not None else '-',ms,rid),flush=True)

def remote(op,d,sid,pc=False):
    try:
        return request_campus(op,d,sid,pc)
    except CampusRemoteError as error:
        # A certificate verification failure happens before sending the HTTP request.
        # Only switch between the configured cloud endpoint and the pinned PC.
        if getattr(error,'certificate_failure',False) and (pc or available()):
            return request_campus(op,d,sid,not pc)
        if pc and op in ('state','wall','inbox') and error.code in (
            'CAMPUS_CONNECTION','CAMPUS_NETWORK','CAMPUS_TIMEOUT','CAMPUS_TLS','PC_UPSTREAM'
        ):
            return request_campus(op,d,sid,False)
        raise

def request_campus(op,d,sid,pc=False):
    rid=uuid.uuid4().hex[:12]
    started=time.monotonic()
    timeout=75 if op in ('lesson','practice','generate','video','assistant') else (40 if op=='code' else 25)
    if not isinstance(BASE,str) or not BASE.startswith('https://') or 'CAMPUS_ENDPOINT' in BASE:
        _campus_log(op,'CAMPUS_CONFIG',started,rid)
        raise CampusRemoteError('校园服务地址未正确配置，请联系管理员。也可返回登录页选择本机练习。','CAMPUS_CONFIG',rid=rid)
    if pc and op in ('state','wall','inbox'):timeout=5
    req=Request((PC if pc else BASE)+'/'+op,json.dumps(d,ensure_ascii=False).encode(),
          {'Authorization':'Bearer '+sid,'Content-Type':'application/json','User-Agent':'Zhiheng/0.5 Android','X-Request-Id':rid})
    try:
        with (pc_transport() if pc else build_opener(Direct)).open(req,timeout=timeout) as r:
            raw=r.read()
        try:
            return json.loads(raw)
        except (ValueError,UnicodeError):
            _campus_log(op,'CAMPUS_BAD_RESPONSE',started,rid)
            raise CampusRemoteError('校园服务返回内容无法解析，请稍后重试。错误编号 %s'%rid,'CAMPUS_BAD_RESPONSE',rid=rid) from None
    except HTTPError as e:
        msg=None;code=None
        try:
            payload=json.loads(e.read().decode('utf-8'))
            if isinstance(payload,dict):
                msg=payload.get('error')
                code=payload.get('code')
        except Exception:
            msg=None
        if not code:
            if e.code==429:code='CAMPUS_RATE_LIMIT'
            elif e.code in (401,403):code='CAMPUS_AUTH'
            elif 500<=e.code<600:code='CAMPUS_BAD_GATEWAY'
            else:code='CAMPUS_HTTP_%d'%e.code
        _campus_log(op,code,started,rid,e.code)
        if msg:
            raise CampusRemoteError(str(msg),code,status=e.code,rid=rid) from None
        if e.code==429:
            friendly='校园服务当前请求较多，请稍后再试，请勿重复获取验证码。'
        elif e.code in (401,403):
            friendly='登录状态已失效或没有访问权限，请重新登录。'
        elif 500<=e.code<600:
            friendly='校园服务暂时不可用（HTTP %d），请稍后重试。'%e.code
        else:
            friendly='校园服务请求未被接受（HTTP %d），请稍后重试。'%e.code
        raise CampusRemoteError(friendly+' 错误编号 %s'%rid,code,status=e.code,rid=rid) from None
    except CampusRemoteError:
        raise
    except URLError as e:
        reason=getattr(e,'reason',e)
        if isinstance(reason,ssl.SSLError):
            code='CAMPUS_TLS'
            msg='校园服务安全证书校验失败。为保护账号安全不会关闭证书校验，请校准系统时间、切换网络后重试，或联系管理员配置受信访问域名。'
        elif isinstance(reason,socket.gaierror):
            code='CAMPUS_DNS'
            msg='无法解析校园服务域名，请检查当前网络，或切换 Wi-Fi / 移动数据后重试。也可返回登录页选择本机练习。'
        elif isinstance(reason,(TimeoutError,socket.timeout)):
            code='CAMPUS_TIMEOUT'
            msg='连接校园服务超时（%d 秒），可能是当前网络较慢或邮件发送耗时较长，请稍后重试，请勿重复点击获取验证码。'%timeout
        elif isinstance(reason,ConnectionError):
            code='CAMPUS_CONNECTION'
            msg='与校园服务的连接被中断，请检查网络后重试。也可返回登录页选择本机练习。'
        else:
            code='CAMPUS_NETWORK'
            msg='无法连接校园服务，请检查网络。也可返回登录页选择本机练习。'
        _campus_log(op,code,started,rid)
        error=CampusRemoteError(msg+' 错误编号 %s'%rid,code,rid=rid)
        error.certificate_failure=isinstance(reason,ssl.SSLCertVerificationError)
        raise error from None
    except (socket.timeout,TimeoutError):
        _campus_log(op,'CAMPUS_TIMEOUT',started,rid)
        raise CampusRemoteError('连接校园服务超时（%d 秒），请稍后重试，请勿重复点击获取验证码。'%timeout,'CAMPUS_TIMEOUT',rid=rid) from None
    except Exception:
        _campus_log(op,'CAMPUS_NETWORK',started,rid)
        raise CampusRemoteError('无法连接校园服务，请检查网络。也可返回登录页选择本机练习。错误编号 %s'%rid,'CAMPUS_NETWORK',rid=rid) from None

def review_request(message):
    return re.search(r'错题|错因|复盘|组卷|重做|复习计划|给我练习|这[一套道题]|第[一二三四五六七八九十0-9]+题',message)

def local_tools(op,d,data):
    if op=='paper' and 'score' in data:data.update(agents.review(data['qs'],data['answers']))
    if op=='audit':return dict(report=agents.audit(agents.check(d['qs'])))
    if op=='import':return dict(qs=server.parse_csv(d.get('csv')))
    if op in ('generate','practice') and 'qs' in data: data['qs']=agents.check(data['qs'])
    if op in ('lesson','practice','tutor','remix') and 'groups' in data:
        groups={g['tag']:g['items'] for g in data['groups']}
        tag=d.get('tag','')
        if op=='lesson':return dict(lesson=learning.local_lesson(tag,groups[tag]),hasTask=data.get('hasTask',False))
        if op=='practice':return dict(qs=learning.practice(groups,tag,False,data.get('history',{})))
        pid=d.get('paper')
        msg=str(d.get('message',''))
        if op=='tutor' and any(x in msg for x in ['最近','近期','所有考试','近几']):pid,tag=None,''
        items=sorted([a for k,vals in groups.items() for a in vals if not tag or k==tag for a in vals if pid is None or a['paper']==pid],key=lambda a:(-a['paper'],a['number']))
        title=items[0]['exam'] if pid and items else tag or '近期考试'
        if op=='remix':
            identity.require(items,'暂无可练习的错题')
            qs=[a['q'] for a in items[:30]]
            secrets.SystemRandom().shuffle(qs)
            return dict(qs=qs,title=title+' · 错题重练')
        if re.fullmatch(r'[你好您好嗨哈喽学衡！!。？?，,\s]+',msg) or any(t in msg for t in ('你是谁','你能做什么','介绍一下自己')):
            return dict(text='你好，我是学衡。离线时可以陪你复习错题、安排复习和打开应用内页面。你可以问我“怎么使用知识图谱”。')
        if '知识图谱' in msg:
            return dict(text='在成绩复盘里打开知识图谱，拖动节点查看关系，点选知识点进入对应资料。')
        if '<unk>' in msg.lower():
            return dict(text='语音里有一段未识别，可以修改输入或重新说一遍。')
        review = review_request(msg)
        if op=='tutor' and not review:
            return dict(text='这条问题没有使用试卷内容。当前版本的学衡支持离线复习和应用操作，暂不能查询通用知识。试试“打开考试大厅”或“怎么使用知识图谱”。')
        if not items:return dict(text='当前范围没有错题。可以说“打开考试大厅”参加考试。')
        if any(t in msg for t in ('练','组卷','重做','总结','统计','汇总','复盘','整理')):
            return dict(text=coach.summary(title,items),practice=dict(paper=pid,tag=tag,count=min(30,len(items))))
        if pid or '第' in msg or '错因' in msg or '分析' in msg:return dict(text=coach.explain(title,items,msg))
        if tag:return learning.local_tutor(msg,groups,tag,learning.local_lesson(tag,items))
        return dict(text='我能帮你总结最近的错题、重组练习卷，或打开学习空间。')
    return data

class CampusHandler(server.Handler):
    def route(self,db,op,d):
        if op=='pc-available':return {'ready':available()}
        try:return self.campus_route(db,op,d)
        except CampusRemoteError as e:
            # Return a safe JSON error object directly, before generic ValueError handling.
            return dict(error=str(e),code=e.code,requestId=e.request_id,status=e.status)

    def campus_route(self,db,op,d):
        c=SimpleCookie(self.headers.get('Cookie',''))
        sid=c['sid'].value if 'sid' in c else ''
        if op=='link-tutor':raise ValueError('此功能已关闭')
        if op in ('device-register','device-login'):
            email=identity.normalize(d.get('email'))
            password=d.get('password')
            identity.require(isinstance(password,str) and 8<=len(password)<=128 and password.strip(),'密码需为 8 至 128 位')
            if op=='device-register':
                record=identity.hash_password(password)
                identity.require(db.execute("INSERT OR IGNORE INTO people(email,role,name,grade) VALUES(?,'student',?,?)",(email,email.split('@')[0][:20],server.CLASSES[0])).rowcount,'本机已有此账号，请直接登录')
                db.execute('INSERT INTO credentials VALUES(?,?)',(email,record))
            else:
                row=db.execute('SELECT password_hash FROM credentials WHERE email=?',(email,)).fetchone()
                identity.check_password(email,row[0] if row else '',password)
            self.cookie=secrets.token_urlsafe(32)
            server.sessions[self.cookie]=(email,time.time()+28800)
            return dict(user=email)
        if op in ('login','password-login','admin-login','code') or sid.startswith('cloud.'):
            original=d
            if op=='tutor' and not review_request(str(d.get('message',''))):
                return remote('assistant',{'message':d.get('message',''),'history':d.get('history',[]) if not (d.get('paper') or d.get('tag')) else []},sid[6:],pc=bool(PC_CERT and 'pcmode' in c and c['pcmode'].value=='1'))
            if op in ('tutor','remix','import','audit'):d={}
            data=remote('study' if op in ('tutor','remix') else op,d,sid[6:] if sid.startswith('cloud.') else '',pc=bool(PC_CERT and 'pcmode' in c and c['pcmode'].value=='1'))
            if 'token' in data:self.cookie='cloud.'+data.pop('token')
            if data.get('login') or op=='logout':self.cookie='expired'
            if data.get('login'):return data
            return local_tools(op,original,data)
        if op in ('tutor','remix'):
            data=super().route(db,'study',{})
            if data.get('login'):return data
            return local_tools(op,d,data)
        data=super().route(db,op,d)
        if op=='state' and data.get('user'):data['user']='本机 · '+data['user']
        return data

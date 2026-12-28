"""Campus and device-only sessions never share credentials, records or roles."""
import json,os,secrets,threading,time
from http.cookies import SimpleCookie
from urllib.request import build_opener,HTTPRedirectHandler,Request
from urllib.error import HTTPError
import server,identity,agents,learning,coach

BASE='CAMPUS_ENDPOINT'
class Direct(HTTPRedirectHandler):
    def redirect_request(self,*a):return None

def remote(op,d,sid):
    try:
        r=build_opener(Direct).open(Request(BASE+'/'+op,json.dumps(d,ensure_ascii=False).encode(),
          {'Authorization':'Bearer '+sid,'Content-Type':'application/json','User-Agent':'Zhiheng/0.5 Android'}),timeout=75 if op in ('lesson','practice','generate','video') else 25)
        with r:return json.load(r)
    except HTTPError as e:
        try:msg=json.load(e).get('error')
        except Exception:msg=None
        raise ValueError(msg or '校园服务暂不可用，请稍后重试') from None
    except Exception:raise ValueError('无法连接校园服务，请检查网络。也可返回登录页选择本机练习。') from None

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
        if not items:return dict(text='当前范围没有错题。可以说“打开考试大厅”参加考试。')
        if any(t in msg for t in ('练','组卷','重做','总结','统计','汇总','复盘','整理')):
            return dict(text=coach.summary(title,items),practice=dict(paper=pid,tag=tag,count=min(30,len(items))))
        if pid or '第' in msg or '错因' in msg or '分析' in msg:return dict(text=coach.explain(title,items,msg))
        if tag:return learning.local_tutor(msg,groups,tag,learning.local_lesson(tag,items))
        return dict(text='我能帮你总结最近的错题、重组练习卷，或打开学习空间。')
    return data

class CampusHandler(server.Handler):
    def route(self,db,op,d):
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
            if op in ('tutor','remix','import','audit'):d={}
            data=remote('study' if op in ('tutor','remix') else op,d,sid[6:] if sid.startswith('cloud.') else '')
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

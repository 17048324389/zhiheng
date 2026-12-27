"""校园版离线契约测试。使用临时数据库和虚构收件箱，禁止真实外部调用。"""
import os,sys,tempfile,pathlib,threading,urllib.request,urllib.error,http.cookiejar,re,json,time
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
os.environ.update(ZH_MODE='school',ZH_SKIP_DOTENV='1',EXAM_PORT='18766',QQ_EMAIL='fake@qq.com',QQ_SMTP_CODE='fake',
    TEACHER_EMAILS='t@dlmu.edu.cn, T@dlmu.edu.cn,other@dlmu.edu.cn,',ADMIN_EMAILS='admin@dlmu.edu.cn',CLASS_NAMES='A,B',
    CHAT_KEY='fake',CHAT_MODEL='mock',ARK_KEY='fake',SEEDANCE_MODEL='mock',AVATAR_KEY='fake',AVATAR_URL='https://invalid.local/avatar')
import server,agents,identity
from bank import QUESTIONS
admin_password=os.urandom(16).hex()
os.environ.update(ADMIN_USERNAME='test-manager',ADMIN_PASSWORD_HASH=identity.hash_password(admin_password))
inbox={}
class SMTP:
    def __init__(self,*args,**kw):assert args==('smtp.qq.com',465)
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def login(self,*a):pass
    def send_message(self,m):
        inbox[str(m['To'])]=re.search(r'\d{6}',m.get_content()).group()
def fake_api(url,key,data=None):
    if url.endswith('/avatar'):return {'text':'数字人模拟','video_url':'https://invalid.local/clip.mp4'}
    if url==agents.ARK:return {'id':'mock-10'}
    if url.endswith('mock-10'):return {'status':'succeeded','content':{'video_url':'https://invalid.local/v.mp4'}}
    prompt=data['messages'][0]['content']
    if '单选题' in prompt:result=json.dumps([QUESTIONS[2]])
    elif '分支' in prompt:result=json.dumps(dict(lecture='讲义',script='分镜',branches=[dict(label='概念',detail='示例')]*3))
    else:result='分析'
    return {'choices':[{'message':{'content':result}}]}
def session():
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def call(op,bad=False,allow_rejection=False,full_error=False,**args):
        req=urllib.request.Request(f'http://127.0.0.1:{server.PORT}/'+op,json.dumps(args).encode(),{'Content-Type':'application/json'})
        try:
            r=json.load(client.open(req,timeout=15))
            assert not bad,(op,r)
            return r
        except urllib.error.HTTPError as e:
            assert (bad or allow_rejection) and e.code==400,(op,e.read())
            payload=json.load(e)
            return payload if full_error else payload['error']
    return call
def sign(who):
    email=who+identity.SUFFIX
    c=session()
    assert c('code',email=email)=={}
    c('code',bad=True,email=email)
    first=c('login',email=email,code=inbox[email],role='admin')
    if first['needsPassword']:
        assert c('state')['needsPassword']
        c('wall',bad=True)
        c('set-password',password='test-only-'+who)
    session()('login',bad=True,email=email,code=inbox[email])
    return c

def check_codes():
    email='fresh@dlmu.edu.cn'
    with patch('identity.time.time',return_value=time.time()) as clock:
        c=sign('fresh')
        clock.return_value+=59
        assert '60' in c('code',bad=True,email=email)
        clock.return_value+=1
        assert c('code',email=email)=={}
        clock.return_value+=300
        assert '重新获取' in session()('login',bad=True,email=email,code=inbox[email])
        assert c('code',email=email)=={}
        clock.return_value+=299
        session()('login',email=email,code=inbox[email])
    with patch('identity.smtplib.SMTP_SSL',side_effect=TimeoutError()):
        assert '超时' in c('code',bad=True,email='timeout@dlmu.edu.cn')
        assert 'timeout@dlmu.edu.cn' not in identity.pending

def check_setup(a):
    state=a('state')
    assert 'models' in state
    assert state['setup']==dict(mailConfigured=True,teacherCount=2,classCount=2)
    with patch.dict(os.environ,QQ_SMTP_CODE=' '):
        assert a('state')['setup']['mailConfigured'] is False

def check_input(a,t):
    with patch.object(server,'CLASSES',[]):
        assert a('state')['setup']['classCount']==0
        assert '尚未配置班级' in t('publish',bad=True,title='未配置',grade='A',qs=QUESTIONS[:1])
        assert '尚未配置班级' in a('assign',bad=True,id='one@dlmu.edu.cn',grade='A')
    assert '班级' in a('assign',bad=True,id='one@dlmu.edu.cn',grade='')
    assert '班级' in t('publish',bad=True,title='无班级',qs=QUESTIONS[:1])
    assert '时间' in t('publish',bad=True,title='无效时间',grade='A',start=None,qs=QUESTIONS[:1])
    header=','.join(server.TEMPLATE)+'\n'
    assert '第 2 行' in t('import',bad=True,csv=header+'"未闭合')
    assert '第 2 行' in t('import',bad=True,csv=header+'加法,1+1,1,2,3,4,E,相加')
    assert t('import',csv=header+'加法,1+1,1,2,3,4,B,相加')['qs'][0]['answer']==1

def check_exam(a,t,s,b):
    other,waiting=sign('other'),sign('waiting')
    a('assign',id='waiting@dlmu.edu.cn',grade='A')
    for client in (s,t):client('assign',bad=True,id='waiting@dlmu.edu.cn',grade='B')
    qs=[dict(tag='加法',title='2 + 3 = ?',options=['5','6','7','8'],answer=0,why='相加得五'),
        dict(tag='减法',title='9 - 4 = ?',options=['3','5','6','7'],answer=1,why='相减得五'),
        dict(tag='乘法',title='3 × 4 = ?',options=['6','7','12','15'],answer=2,why='三个四是十二')]
    answers=[0,1,3]
    start=int(time.time())+60
    pid=t('publish',qs=qs,title='算术小测',grade='A',start=start)['id']
    with patch('server.time.time',return_value=start-1) as clock:
        state=s('state')
        assert state['papers'][0]['start']==start and start-state['now']==1
        s('paper',bad=True,id=pid)
        s('submit',bad=True,id=pid,revision=0,answers=answers)
        assert not b('state')['papers'] and not other('state')['papers']
        clock.return_value=start
        paper=s('paper',id=pid)
        assert len(paper['qs'])==3 and all('answer' not in q and 'why' not in q for q in paper['qs'])
        b('paper',bad=True,id=pid)
        b('submit',bad=True,id=pid,revision=0,answers=answers)
        other('paper',bad=True,id=pid)
        other('analysis',bad=True,id=pid)
        s('analysis',bad=True,id=pid)
        s('submit',bad=True,id=pid,revision=0,answers=[0,1])
        s('submit',id=pid,revision=0,answers=answers)
        s('submit',bad=True,id=pid,revision=0,answers=[0,1,2])
        assert s('paper',id=pid)['score']==67
        stats=t('analysis',id=pid)
        assert t('state')['papers'][0]['submitted']==1
        assert stats['counts']==[1,1,0] and stats['qs']==qs
        assert [r['score'] for r in stats['rows']]==[67,None]
        assert stats['rows'][0]['answers']==answers
        assert not waiting('study')['groups'] and not b('study')['groups']
        groups=s('study')['groups']
        assert [g['tag'] for g in groups]==['乘法']
        assert [item['number'] for item in groups[0]['items']]==[3]
        s('record',items=[dict(tag='乘法',correct=True)])
        assert s('study')['history']['乘法']['correct']==1
        assert s('paper',id=pid)['score']==67 and not waiting('study')['history']
        waiting('submit',id=pid,revision=0,answers=[1,1,2])
        assert [g['tag'] for g in waiting('study')['groups']]==['加法']
        assert s('study')['groups']==groups and t('analysis',id=pid)['counts']==[1,2,1]
    s('post',message='什么时候复习？')
    post=s('wall')['posts'][0]['id']
    for who in (s,t):who('reply',bad=True,id=post,message='明天')
    a('reply',id=post,message='明天')
    assert s('wall')['posts'][0]['reply']=='明天'
    assert s('inbox')['items'][0]['kind']=='回音壁有新回复'
    assert not any(n['kind']=='回音壁有新回复' for n in t('inbox')['items'])

def run():
    with tempfile.TemporaryDirectory() as td,patch('identity.smtplib.SMTP_SSL',SMTP),patch('agents.remote',fake_api):
        server.DB=td+'/data.db'
        server.init()
        srv=server.ThreadingHTTPServer(('127.0.0.1',server.PORT),server.Handler)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        try:
            session()('code',bad=True,email='aaa@dlmu.edu.cn.qq.com')
            a=session()
            with patch.dict(os.environ,ADMIN_PASSWORD_HASH=''):
                assert '配置' in a('admin-login',bad=True,username='test-manager',password=admin_password)
            a('admin-login',bad=True,username='test-manager',password='invalid')
            a('admin-login',username='test-manager',password=admin_password)
            assert a('state')['role']=='admin' and not inbox
            check_codes()
            check_setup(a)
            assert sign('admin')('state')['role']=='student'  # 旧邮箱名单不能授予管理员权限
            t,s,b=map(sign,['t','one','two'])
            assert s('state')['role']=='student' and s('state')['grade']=='待分班'
            assert t('state')['role']=='teacher'
            assert all('setup' not in client('state') for client in (t,s))
            for user,role in [('one','student'),('t','teacher')]:
                address=user+identity.SUFFIX
                login=session()
                login('password-login',bad=True,email=address,password='wrong-pass')
                assert not login('password-login',email=address,password='test-only-'+user)['needsPassword']
                login('set-password',bad=True,password='replace-me')
                assert login('state')['role']==role
            check_input(a,t)
            for who,grade in [('one','A'),('two','B')]:a('assign',id=who+identity.SUFFIX,grade=grade)
            check_exam(a,t,s,b)
            print('SCHOOL FLOW PASS: codes, setup, input, exam')
            future=t('publish',qs=QUESTIONS[:2],title='定时测试',grade='A',start=int(time.time())+2)['id']
            s('paper',bad=True,id=future)
            assert not b('state')['papers']
            b('paper',bad=True,id=future)
            with patch('server.time.time',return_value=time.time()+2):
                s('submit',revision=0,answers=[0,0],id=future)
            assert t('analysis',id=future)['counts']==[0,1]
            tag=QUESTIONS[0]['tag']
            assert s('lesson',tag=tag,ai=True)['lesson']['lecture']=='讲义'
            assert s('practice',tag=tag,ai=True)['qs'][0]['tag']==tag
            assert s('video',tag=tag,confirmed=True)['status']=='submitted'
            assert s('video',tag=tag)['status']=='succeeded'
            assert s('video',tag=tag)['status']=='succeeded'
            assert sum(n['kind']=='视频已生成' for n in s('inbox')['items'])==1
            assert s('tutor',tag=tag,message='讲解')['text']=='数字人模拟'
            assert t('generate',topic='根据场景出题',n=1)['qs'][0]['title']==QUESTIONS[2]['title']
            b('lesson',tag=tag,bad=True)
            qs=[dict(QUESTIONS[0],title='取整测试 '+str(i),answer=0) for i in range(8)]
            rounding=t('publish',grade='A',title='百分制取整',qs=qs)['id']
            s('submit',id=rounding,revision=0,answers=[0]*5+[1]*3)
            assert s('paper',id=rounding)['score']==63
            assert t('analysis',id=rounding)['rows'][0]['score']==63
            a('toggle',id='one@dlmu.edu.cn')
            assert s('state')['login']
            a('toggle',id='one@dlmu.edu.cn')
            assert s('state')['login']
            print('SCHOOL PASS')
        finally:
            srv.shutdown()
            srv.server_close()

if __name__=="__main__":
    run()

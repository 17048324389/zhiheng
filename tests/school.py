"""校园版离线契约测试。使用临时数据库和虚构收件箱，禁止真实外部调用。"""
import os,sys,tempfile,pathlib,threading,urllib.request,urllib.error,http.cookiejar,re,json,time
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
os.environ.update(ZH_MODE='school',EXAM_PORT='18766',QQ_EMAIL='fake@qq.com',QQ_SMTP_CODE='fake',
    TEACHER_EMAILS='t@dlmu.edu.cn',ADMIN_EMAILS='admin@dlmu.edu.cn',CLASS_NAMES='A,B',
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
    def call(op,bad=False,**args):
        req=urllib.request.Request('http://127.0.0.1:18766/'+op,json.dumps(args).encode(),{'Content-Type':'application/json'})
        try:
            r=json.load(client.open(req))
            assert not bad,(op,r)
            return r
        except urllib.error.HTTPError as e:
            assert bad and e.code==400,(op,e.read())
    return call
def sign(who):
    email=who+identity.SUFFIX
    c=session()
    assert c('code',email=email)=={}
    c('code',bad=True,email=email)
    c('login',email=email,code=inbox[email],role='admin')
    session()('login',bad=True,email=email,code=inbox[email])
    return c

with tempfile.TemporaryDirectory() as td,patch('identity.smtplib.SMTP_SSL',SMTP),patch('agents.remote',fake_api):
    server.DB=td+'/data.db'
    server.init()
    srv=server.ThreadingHTTPServer(('127.0.0.1',server.PORT),server.Handler)
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    try:
        session()('code',bad=True,email='aaa@dlmu.edu.cn.qq.com')
        a=session()
        a('admin-login',bad=True,username='test-manager',password='invalid')
        a('admin-login',username='test-manager',password=admin_password)
        assert a('state')['role']=='admin' and not inbox
        assert sign('admin')('state')['role']=='student'  # 旧邮箱名单不能授予管理员权限
        t,s,b=map(sign,['t','one','two'])
        assert s('state')['role']=='student'
        for who,grade in [('one','A'),('two','B')]:a('assign',id=who+identity.SUFFIX,grade=grade)
        future=t('publish',qs=QUESTIONS[:2],title='定时测试',grade='A',start=int(time.time())+2)['id']
        s('paper',bad=True,id=future)
        assert not b('state')['papers']
        b('paper',bad=True,id=future)
        time.sleep(2)
        s('submit',answers=[0,0],id=future)
        assert t('analysis',id=future)['counts']==[0,1]
        tag=QUESTIONS[0]['tag']
        assert s('lesson',tag=tag,ai=True)['lesson']['lecture']=='讲义'
        assert s('practice',tag=tag,ai=True)['qs'][0]['tag']==tag
        assert s('video',tag=tag,confirmed=True)['status']=='submitted'
        assert s('video',tag=tag)['status']=='succeeded'
        assert s('tutor',tag=tag,message='讲解')['text']=='数字人模拟'
        assert t('generate',topic='根据场景出题',n=1)['qs'][0]['title']==QUESTIONS[2]['title']
        b('lesson',tag=tag,bad=True)
        a('toggle',id='one@dlmu.edu.cn')
        assert s('state')['login']
        print('SCHOOL PASS')
    finally:
        srv.shutdown()
        srv.server_close()

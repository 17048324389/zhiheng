from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from contextlib import closing
from http.cookies import SimpleCookie
import re, sqlite3, json, os, secrets, time, webbrowser, sys, io, csv
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parent
if '--demo' in sys.argv: os.environ['ZH_MODE']='demo'
if os.getenv('ZH_SKIP_DOTENV')!='1' and os.getenv('ZH_MODE')!='demo' and (ROOT/'.env').exists():
    for line in (ROOT/'.env').read_text('utf-8-sig').splitlines():
        if '=' in line and not line.startswith('#'):
            k,v=line.split('=',1)
            os.environ.setdefault(k.strip(),v.strip())
import agents, learning, identity, exam, coach, threading, random
from identity import DEMO, SUFFIX, require
from bank import QUESTIONS

if DEMO:
    for k in ('CHAT_KEY','ARK_KEY','AVATAR_KEY'):os.environ.pop(k,None)
DB=os.getenv('EXAM_DB',str(ROOT/('zh-demo.db' if DEMO else 'zh-school.db')))
PORT=int(os.getenv('EXAM_PORT','8765'))
class_names=os.getenv('CLASS_NAMES','软件工程一班,软件工程二班' if DEMO else '')
CLASSES=list(dict.fromkeys(s.strip() for s in class_names.split(',') if s.strip() and s.strip()!='待分班'))
if DEMO and not CLASSES:CLASSES=['默认班']
sessions={}
gateway=None
dump=lambda obj:json.dumps(obj,ensure_ascii=False)
TEMPLATE=['知识点','题干','选项A','选项B','选项C','选项D','正确答案','解析']

def percentage(correct,total):
    """非负百分制成绩统一四舍五入，避免 Python 与前端在半分时取整不同。"""
    return (200 * correct + total) // (2 * total)

def seed(db):
    # 演示数据完全独立，首个学生留有三个不同的错题知识点。
    for role,name in [('student','林小满'),('teacher','陈老师'),('admin','周管理员')]:
        db.execute('INSERT INTO people(email,role,name,grade) VALUES(?,?,?,?)',(role+SUFFIX,role,name,CLASSES[0] if role=='student' else ''))
    for n in range(1,24):
        db.execute("INSERT INTO people(email,role,name,grade) VALUES(?,'student',?,?)",(f'demo{n}'+SUFFIX,f'同学 {n:02}',CLASSES[0]))
    for i,(title,qs,start) in enumerate([('移动开发 · 阶段测验',QUESTIONS,0),('布局与交互小测',QUESTIONS[3:6],0),
          ('Android 开发基础',QUESTIONS[:5],0),('Android 综合模拟考试',QUESTIONS,int(time.time())+86400)]):
        db.execute('INSERT INTO papers(title,qs,owner,grade,start) VALUES(?,?,?,?,?)',(title,dump(qs),'teacher'+SUFFIX,CLASSES[0],start))
    for n in range(22):
        user=('student' if not n else f'demo{n}')+SUFFIX
        mistakes=3 if n==0 else [0,1,1,2,3,4,5][n%7]
        ans=[(q['answer']+int((j+n*3)%8<mistakes))%4 for j,q in enumerate(QUESTIONS)]
        db.execute('INSERT INTO results(paper,user,answers,score) VALUES(1,?,?,?)',(user,dump(ans),percentage(8-mistakes,8)))
    db.execute("INSERT INTO posts(author,message) VALUES(?,?)",('student'+SUFFIX,'希望考试结束后可以按知识点重做错题。'))

def init():
    with closing(sqlite3.connect(DB)) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY,user TEXT,kind TEXT,body TEXT,stamp TEXT DEFAULT(datetime('now','localtime')),seen INTEGER DEFAULT 0,event TEXT,UNIQUE(user,event));
        CREATE INDEX IF NOT EXISTS inbox_user ON notices(user,id);
        CREATE TABLE IF NOT EXISTS video_checks(user TEXT,task TEXT,checked INTEGER,PRIMARY KEY(user,task));
        CREATE TABLE IF NOT EXISTS people(email TEXT PRIMARY KEY,role TEXT,name TEXT,grade TEXT,enabled INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS credentials(email TEXT PRIMARY KEY, password_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS papers(id INTEGER PRIMARY KEY,title TEXT,qs TEXT,owner TEXT,grade TEXT,start INTEGER,active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS results(paper INTEGER,user TEXT,answers TEXT,score INTEGER,stamp TEXT DEFAULT(datetime('now','localtime')),PRIMARY KEY(paper,user));
        CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY,author TEXT,message TEXT,stamp TEXT DEFAULT(datetime('now','localtime')),reply TEXT,replytime TEXT);
        CREATE TABLE IF NOT EXISTS practice(user TEXT,tag TEXT,attempts INTEGER,correct INTEGER,PRIMARY KEY(user,tag));
        CREATE TABLE IF NOT EXISTS resources(user TEXT,tag TEXT,lesson TEXT,task TEXT,PRIMARY KEY(user,tag));
        CREATE TABLE IF NOT EXISTS video_creations(
            user TEXT NOT NULL,tag TEXT NOT NULL,attempt TEXT NOT NULL,started INTEGER NOT NULL,
            state TEXT NOT NULL,PRIMARY KEY(user,tag));
        """)
        exam.migrate(db)
        if DEMO and not db.execute('SELECT COUNT(*) FROM people').fetchone()[0]:seed(db)
        if not DEMO:
            for email,role in db.execute('SELECT email,role FROM people').fetchall():
                new=identity.role_of(email)
                if new!=role:db.execute('UPDATE people SET role=?, grade=? WHERE email=?',(new,'' if new!='student' else '待分班',email))

def selected_class(data):
    require(CLASSES,'尚未配置班级，请在知衡配置工具填写班级名称并重启服务')
    grade=data.get('grade')
    require(grade in CLASSES,'请选择已配置的班级，配置变更后请刷新页面')
    return grade

def csv_rows(text):
    require(isinstance(text,str),'请上传 UTF-8 CSV 文件')
    rows=csv.reader(io.StringIO(text.lstrip('\ufeff')),strict=True)
    try:
        require(next(rows,[])==TEMPLATE,'请使用下载的 UTF-8 CSV 模板，保留首行列名和顺序')
        for row in rows:
            yield rows.line_num,row
    except csv.Error:
        raise ValueError(f'CSV 第 {rows.line_num} 行附近格式错误，请检查引号、换行和字段长度') from None

def parse_csv(text):
    qs=[]
    for n,row in csv_rows(text):
        if not any(row):continue
        row=[v.strip() for v in row]
        require(len(row)==8 and row[6].upper() in list('ABCD'),f'第 {n} 行需有 8 列且正确答案应为 A 至 D')
        q=dict(tag=row[0],title=row[1],options=row[2:6],answer='ABCD'.index(row[6].upper()),why=row[7])
        try:agents.check([q])
        except ValueError as e:raise ValueError(f'第 {n} 行：{e}') from None
        qs.append(q)
    return agents.check(qs)

def history(sql,u):
    return {r['tag']:dict(r) for r in sql('SELECT tag,attempts,correct FROM practice WHERE user=?',(u,))}

def text_field(d,key,limit):
    item=d.get(key)
    require(isinstance(item,str) and 0<len(item.strip())<=limit,f'请输入 1 到 {limit} 字')
    return item.strip()


# 创建中的记录不充当供应商任务号。进程中断后仅转为待核实，绝不因超时自动重发收费请求。
VIDEO_PENDING_SECONDS = 150


def uncertain_video():
    return dict(status='unknown',code='VIDEO_CREATE_UNKNOWN',
                message='视频创建结果不确定，请联系管理员核实，勿重复创建')


def notify(sql,user,kind,body,event=None):
    sql("INSERT OR IGNORE INTO notices(user,kind,body,event) VALUES(?,?,?,?)",(user,kind,body,event))

def check_video_later(db,user):
    # 仅查询已提交的任务，跨标签页限频。外部请求不占用消息接口的数据库事务。
    if DEMO or not agents.ready()['video']:return
    row=db.execute("""SELECT r.tag,r.task FROM resources r
        LEFT JOIN video_checks c ON c.user=r.user AND c.task=r.task
        WHERE r.user=? AND r.task IS NOT NULL AND r.task!=''
        AND NOT EXISTS(SELECT 1 FROM notices WHERE user=r.user AND event='video:'||r.task)
        AND COALESCE(c.checked,0)<? ORDER BY c.checked LIMIT 1""",(user,int(time.time())-60)).fetchone()
    if not row:return
    tag,task=row
    db.execute('INSERT OR REPLACE INTO video_checks VALUES(?,?,?)',(user,task,int(time.time())))
    path=DB
    def check():
        with closing(sqlite3.connect(path,timeout=12)) as conn,conn:
            query_video(conn,user,tag,task)
    threading.Thread(target=check,daemon=True).start()

def query_video(db, user, tag, task):
    try:
        result = agents.video('',task)
    except (ValueError, OSError, TypeError, AttributeError, KeyError):
        return dict(status='unavailable',url='',message='暂时无法查询，请稍后查询原任务')
    status = result.get('status') if isinstance(result,dict) else None
    if status=='succeeded' and result.get('url'):
        notify(db.execute,user,'视频已生成','「'+tag+'」讲解视频已就绪，前往学习空间查看。','video:'+task)
    if status in ('failed','expired','cancelled','canceled'):
        db.execute('UPDATE resources SET task=NULL WHERE user=? AND tag=? AND task=?',(user,tag,task))
    elif status not in ('submitted','queued','running','succeeded','unavailable'):
        return dict(status='unavailable',url='')
    return result


def video_request(db, user, tag, items, confirmed):
    key = (user,tag)
    sql = db.execute
    # 第一段短事务：重新读取任务号并原子占位，同一学生、同一知识点至多一个创建者。
    with db:
        sql('BEGIN IMMEDIATE')
        row = sql('SELECT task,lesson FROM resources WHERE user=? AND tag=?',key).fetchone()
        task = row['task'] if row else None
        if not task:
            pending = sql('SELECT state,started FROM video_creations WHERE user=? AND tag=?',key).fetchone()
            now = int(time.time())
            if pending:
                if pending['state']=='creating' and now-pending['started'] < VIDEO_PENDING_SECONDS:
                    return dict(status='creating')
                sql("UPDATE video_creations SET state='unknown' WHERE user=? AND tag=?",key)
                return uncertain_video()
            require(confirmed is True,'请确认生成视频')
            require(agents.ready()['video'],'请先配置 Seedance')
            lesson = json.loads(row['lesson']) if row and row['lesson'] else learning.local_lesson(tag,items)
            script = lesson['script']
            attempt = secrets.token_hex(16)
            sql("INSERT INTO video_creations(user,tag,attempt,started,state) VALUES(?,?,?,?,'creating')",
                (*key,attempt,now))

    # 退出 with 时已提交；查询、创建都不持有 SQLite 写锁。
    if task:
        return query_video(db,user,tag,task)
    try:
        task = agents.video(script)
        if not isinstance(task,str) or not re.fullmatch(r'[a-zA-Z0-9_-]+',task):
            raise ValueError('无有效任务编号')
    except Exception as exc:
        # 兼容旧接口的 HTTP 明确拒绝和新版模型层错误码。不能将网络异常视作未扣费。
        rejected = (getattr(exc,'code',None)=='VIDEO_CREATE_FAILED' or
                    isinstance(exc,HTTPError) and exc.code in (400,401,402,403,404,422,429))
        with db:
            if rejected:
                sql('DELETE FROM video_creations WHERE user=? AND tag=? AND attempt=?',(*key,attempt))
                return dict(status='failed',code='VIDEO_CREATE_FAILED',message='视频创建被拒绝，请检查配置或额度后重新确认')
            sql("UPDATE video_creations SET state='unknown' WHERE user=? AND tag=? AND attempt=?",(*key,attempt))
        return uncertain_video()

    # 第二段短事务：保存真实任务号与移除占位必须同时成功，避免覆盖其他批次。
    with db:
        removed = sql('DELETE FROM video_creations WHERE user=? AND tag=? AND attempt=?',(*key,attempt))
        if not removed.rowcount:
            return uncertain_video()
        sql("""INSERT INTO resources(user,tag,task) VALUES(?,?,?)
            ON CONFLICT(user,tag) DO UPDATE SET task=excluded.task""",(*key,task))
    return dict(status='submitted')


class Handler(BaseHTTPRequestHandler):
    def reply(self,data,kind='application/json',code=200):
        raw=data if isinstance(data,bytes) else dump(data).encode()
        self.send_response(code)
        if getattr(self,'cookie',None):
            self.send_header('Set-Cookie','sid='+self.cookie+'; Path=/; HttpOnly; SameSite=Strict')
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        p=self.path.split('?')[0]
        if p=='/template.csv':
            out=io.StringIO()
            writer=csv.writer(out)
            writer.writerow(TEMPLATE)
            q=QUESTIONS[0]
            writer.writerow([q['tag'],q['title'],*q['options'],'ABCD'[q['answer']],q['why']])
            return self.reply(out.getvalue().encode('utf-8-sig'),'text/csv')
        if p=='/mode':return self.reply(dict(demo=DEMO))
        if p in ('/','/app.js','/studio.js','/study.js','/motion.js','/style.css',
                 '/avatar.js','/hub.js','/face.png','/mentor.html','/vendor/three.module.min.js'):
            file=ROOT/'web'/('index.html' if p=='/' else p[1:])
            self.reply(file.read_bytes(),{'/face.png':'image/png','/':'text/html','/mentor.html':'text/html','/style.css':'text/css'}.get(p,'text/javascript'))
        else:self.reply({},code=404)

    def do_POST(self):
        try:
            require(self.headers.get('Host')==f'127.0.0.1:{PORT}' and self.headers.get_content_type()=='application/json')
            size=int(self.headers['Content-Length'])
            require(0<size<=500000,'请求大小异常')
            data=json.loads(self.rfile.read(size))
            require(isinstance(data,dict),'请求格式不正确')
            with closing(sqlite3.connect(DB,timeout=12)) as db, db:
                db.row_factory=sqlite3.Row
                result=self.route(db,self.path[1:],data)
            if isinstance(result,dict) and result.get('requestId') and result.get('error'):
                status=result.get('status')
                return self.reply(result,code=status if isinstance(status,int) and 400<=status<=599 else 502)
            self.reply(result)
        except exam.ExamError as e:
            self.reply(e.response,code=400)
        except (ValueError,sqlite3.IntegrityError,csv.Error) as e:
            self.reply(dict(error=str(e) if type(e)==ValueError else '数据格式异常或已交卷，请检查后再试'),code=400)
        except Exception as e:
            print(type(e).__name__,flush=True)
            self.reply(dict(error='请求失败，请检查模型配置、网络或数据格式'),code=502)

    def route(self,db,op,d):
        c=SimpleCookie(self.headers.get('Cookie',''))
        sid=c['sid'].value if 'sid' in c else ''
        sql=db.execute
        if op=='logout':
            sessions.pop(sid,None)
            self.cookie='expired'
            return {}
        if op in ('code','login','admin-login','password-login'):
            if op=='admin-login':
                identity.verify_admin(d.get('username'),d.get('password'))
                email,role,name=identity.ADMIN_ID,'admin','管理员'
            else:
                email=identity.normalize(d.get('email'))
                if op=='code':return identity.send_code(email)
                if op=='password-login':
                    require(not DEMO)
                    cred=sql('SELECT password_hash FROM credentials WHERE email=?',(email,)).fetchone()
                    identity.check_password(email,cred[0] if cred else None,d.get('password'))
                else:
                    identity.verify(email,d.get('code'))
                role=identity.role_of(email)
                name=str(d.get('name','')).strip()[:20] or email.split('@')[0][:20]
            sql('INSERT OR IGNORE INTO people(email,role,name,grade) VALUES(?,?,?,?)',(email,role,name,'待分班' if role=='student' else ''))
            require(sql('SELECT enabled FROM people WHERE email=?',(email,)).fetchone()[0],'账号已停用')
            sessions.pop(sid,None)
            self.cookie=secrets.token_urlsafe(32)
            needs=not DEMO and role!='admin' and not sql('SELECT 1 FROM credentials WHERE email=?',(email,)).fetchone()
            ua=getattr(self,'headers',{}).get('User-Agent','')
            device=next((x for x in ('iPhone','iPad','Android','Windows','Macintosh','Linux') if x in ua),'浏览器')
            parallel=any(who==email and end>time.time() for who,end in list(sessions.values()))
            notify(sql,email,'登录成功',device+' · 已登录知衡')
            if parallel:notify(sql,email,'安全提醒','检测到其他有效登录会话，本次来自 '+device+'。可能是另一浏览器或设备。如非本人，请在消息中心退出其他会话。')
            sessions[self.cookie]=email,time.time()+(600 if needs else 28800)
            return dict(user=email,needsPassword=needs)
        u,expiry=sessions.get(sid,('',0))
        if not u:return dict(login=True,demo=DEMO)
        # 先取得事务，再读取班级、权限与时钟；与关卷、分班、交卷串行化。
        timed=op in ('state','paper','analysis','study','draft','submit','switch')
        if timed or op=='publish':
            sql('BEGIN IMMEDIATE')
        me=sql('SELECT * FROM people WHERE email=? AND enabled=1',(u,)).fetchone()
        stamp=time.time()
        if expiry<stamp or not me:return dict(login=True,demo=DEMO)
        role=me['role']
        # 验证邮箱后只允许首次设密。凭据独立存放，不进入管理员的用户列表。
        if not DEMO and role!='admin' and not sql('SELECT 1 FROM credentials WHERE email=?',(u,)).fetchone():
            if op=='state':return dict(user=u,demo=False,needsPassword=True)
            require(op=='set-password','请先设置登录密码')
            password=d.get('password')
            require(isinstance(password,str) and 8<=len(password)<=128 and password.strip(),'密码应为 8 至 128 位，不能全为空格')
            record=identity.hash_password(password)
            require(sql('INSERT OR IGNORE INTO credentials VALUES(?,?)',(u,record)).rowcount,'已设置密码，请重新登录')
            for key,(who,_) in list(sessions.items()):
                if who==u:sessions.pop(key,None)
            self.cookie=secrets.token_urlsafe(32)
            sessions[self.cookie]=u,time.time()+28800
            return dict(user=u)
        require(op!='set-password','密码已设置')
        student,teacher,admin=role=='student',role=='teacher',role=='admin'
        if op=='link-tutor':
            require(student and gateway is not None)
            if d.get('check') is True:return gateway.check(u)
            return gateway.link(u,d.get('code'))
        now=int(stamp)
        if timed:
            settled=exam.settle_due(db,now,percentage)
            if not settled:return self.exam_route(db,op,d,me,now)
            # 拒绝迟交等业务错误时，保留该请求触发的结算；不提交其他操作。
            sql('SAVEPOINT after_settlement')
            try:
                return self.exam_route(db,op,d,me,now)
            except ValueError:
                sql('ROLLBACK TO after_settlement')
                db.commit()
                raise
        if op=='inbox':
            check_video_later(db,u)
            return dict(items=[dict(r) for r in sql('SELECT id,kind,body,stamp,seen FROM notices WHERE user=? ORDER BY id DESC LIMIT 80',(u,))],
                        unread=sql('SELECT COUNT(*) FROM notices WHERE user=? AND seen=0',(u,)).fetchone()[0])
        if op=='read-inbox':
            sql('UPDATE notices SET seen=1 WHERE user=? AND id<=?',(u,int(d['until'])))
            return {}
        if op=='end-others':
            for key,(who,_) in list(sessions.items()):
                if who==u and key!=sid:sessions.pop(key,None)
            return {}
        if op=='profile':
            sql('UPDATE people SET name=? WHERE email=?',(text_field(d,'name',20),u))
            return {}
        if op=='wall':
            return dict(posts=[dict(r) for r in sql('''SELECT a.id,a.message,a.stamp,a.reply,a.replytime,b.name,b.role
                FROM posts a JOIN people b ON a.author=b.email ORDER BY a.id DESC''')])
        if op=='post':
            sql('INSERT INTO posts(author,message) VALUES(?,?)',(u,text_field(d,'message',500)))
            return {}
        if op=='reply':
            require(admin)
            require(sql("UPDATE posts SET reply=?,replytime=datetime('now','localtime') WHERE id=?",(text_field(d,'message',600),int(d['id']))).rowcount,'帖子不存在')
            author=sql('SELECT author FROM posts WHERE id=?',(int(d['id']),)).fetchone()[0]
            notify(sql,author,'回音壁有新回复',d['message'][:180])
            return {}
        if op in ('toggle','assign'):
            require(admin and u!=d['id'])
            if op=='assign':
                grade=selected_class(d)
                require(sql("UPDATE people SET grade=? WHERE email=? AND role='student'",(grade,d['id'])).rowcount)
            else:
                require(sql("UPDATE people SET enabled=1-enabled WHERE email=? AND role!='admin'",(d['id'],)).rowcount)
                for key,(who,_) in list(sessions.items()):
                    if who==d['id']:sessions.pop(key,None)
            return {}
        if op in ('generate','audit','publish','import'):
            require(teacher)
            if op=='import':return dict(qs=parse_csv(d.get('csv')))
            if op=='generate':
                n=int(d['n'])
                require(1<=n<=8,'请检查题量')
                return dict(qs=agents.check(agents.generate(text_field(d,'topic',600),n)))
            qs=agents.check(d['qs'])
            if op=='audit':return dict(report=agents.audit(qs))
            grade=selected_class(d)
            start=d.get('start',0)
            if isinstance(start,str) and start.isdecimal() and len(start)<=10:start=int(start)
            require(type(start)==int and 0<=start<4102444800,'开考时间应为 Unix 秒，立即开考请填 0')
            title=text_field(d,'title',60)
            end=exam.deadline(start,d.get('durationMinutes'),now)
            row=sql('INSERT INTO papers(title,qs,owner,grade,start,end_at) VALUES(?,?,?,?,?,?)',
                    (title,dump(qs),u,grade,start,end))
            return dict(id=row.lastrowid,endAt=end,now=now)
        if op=='remix':
            require(student)
            title,items=coach.scope(sql,u,d.get('paper'),text_field(d,'tag',200) if d.get('tag') else '')
            require(items,'暂无可练习的错题')
            qs=[a['q'] for a in items[:30]]
            random.SystemRandom().shuffle(qs)
            return dict(qs=qs,title=title+' · 错题重练')
        if op in ('lesson','video','tutor','practice','record'):
            require(student)
            tag=d.get('tag','')
            if op=='tutor':
                msg=text_field(d,'message',500)
                require(isinstance(tag,str),'无效知识点')
                pid=d.get('paper')
                tool=coach.study_tool(sql,u,pid,tag,msg)
                if tool:return tool
                ref=''
                if pid is not None:
                    title,items=coach.scope(sql,u,pid)
                    ref=coach.explain(title,items,msg)
                groups=learning.mistakes(sql,u) if tag and pid is None else {}
                return learning.tutor(msg,groups,tag,d.get('history',[]),ref,user=u)
            groups=learning.mistakes(sql,u)
            if op=='practice':
                return dict(qs=learning.practice(groups,tag,bool(d.get('ai')),history(sql,u)))
            if op=='record':
                require(1<=len(d['items'])<=300)
                for a in d['items']:
                    require(a['tag'] in groups and type(a['correct'])==bool)
                    sql('''INSERT INTO practice VALUES(?,?,1,?) ON CONFLICT(user,tag)
                        DO UPDATE SET attempts=attempts+1,correct=correct+excluded.correct''',(u,a['tag'],int(a['correct'])))
                return {}
            require(tag in groups,'该知识点暂无错题')
            if op=='video':
                return video_request(db,u,tag,groups[tag],d.get('confirmed'))
            if d.get('ai'):
                require(agents.ready()['chat'],'请先配置文本模型')
                lesson=learning.create_lesson(tag,groups[tag])
                sql("""INSERT INTO resources(user,tag,lesson) VALUES(?,?,?)
                    ON CONFLICT(user,tag) DO UPDATE SET lesson=excluded.lesson""",(u,tag,dump(lesson)))
            # 同一个快照检查真实任务与创建占位，避免创建完成瞬间误报无任务。
            row=sql("""SELECT r.lesson,r.task,v.state FROM (SELECT ? AS user,? AS tag) AS target
                       LEFT JOIN resources AS r USING(user,tag)
                       LEFT JOIN video_creations AS v USING(user,tag)""",(u,tag)).fetchone()
            lesson=json.loads(row['lesson']) if row['lesson'] else learning.local_lesson(tag,groups[tag])
            return dict(lesson=lesson,hasTask=bool(row['task'] or row['state']))
        raise ValueError('功能不可用')

    def exam_route(self,db,op,d,me,now):
        sql=db.execute
        u,role=me['email'],me['role']
        student,teacher,admin=role=='student',role=='teacher',role=='admin'
        if op=='study':
            require(student)
            groups=learning.mistakes(sql,u)
            return dict(groups=[dict(tag=k,items=v) for k,v in groups.items()],history=history(sql,u))
        if op=='state':
            papers=[]
            for p in sql('SELECT * FROM papers ORDER BY id DESC'):
                if teacher and p['owner']!=u:continue
                r=sql('SELECT score,stamp FROM results WHERE paper=? AND user=?',(p['id'],u)).fetchone()
                if student and not r and p['grade']!=me['grade']:continue
                papers.append(dict(id=p['id'],title=p['title'],**exam.timing(p,now),start=p['start'],grade=p['grade'],
                    count=len(json.loads(p['qs'])),result=dict(r) if r else None,
                    submitted=0 if student else sql('SELECT COUNT(*) FROM results WHERE paper=?',(p['id'],)).fetchone()[0]))
            state=dict(user=u,role=role,name=me['name'],grade=me['grade'],classes=CLASSES,papers=papers,demo=DEMO,now=now,
                models=dict(**agents.ready(),avatar=bool(os.getenv('AVATAR_URL') and os.getenv('AVATAR_KEY')),
                            mobile=gateway is not None,online=bool(gateway and gateway.active(u))),
                users=[dict(r) for r in sql('SELECT * FROM people ORDER BY rowid DESC')] if admin else [])
            if admin and not DEMO:
                state['setup']=dict(mailConfigured=all(os.getenv(k,'').strip() for k in ('QQ_EMAIL','QQ_SMTP_CODE')),
                    teacherCount=len(identity.teacher_emails()),classCount=len(CLASSES))
            return state
        raw_id=d.get('id')
        if isinstance(raw_id,str) and raw_id.isdecimal() and len(raw_id)<=18:raw_id=int(raw_id)
        require(type(raw_id)==int and 0<raw_id<2**63,'试卷编号不正确')
        pid=raw_id
        p=sql('SELECT * FROM papers WHERE id=?',(pid,)).fetchone()
        require(p,'试卷不存在')
        require(student or admin or p['owner']==u)
        timing=exam.timing(p,now)
        if op=='switch':
            require(not student)
            if timing['expired']:
                raise exam.ExamError('EXAM_EXPIRED','考试已截止，不能再次开放',**timing)
            sql('UPDATE papers SET active=1-active WHERE id=?',(pid,))
            return {}
        qs=json.loads(p['qs'])
        if op=='analysis':
            require(not student)
            rows=[dict(r) for r in sql('''SELECT a.name,r.score,r.stamp,r.answers FROM people a
                LEFT JOIN results r ON a.email=r.user AND r.paper=? WHERE
                (a.grade=? AND a.role='student' AND a.enabled=1) OR r.score IS NOT NULL ORDER BY r.score DESC''',(pid,p['grade']))]
            stats=exam.question_counts(qs,rows)
            return dict(rows=rows,qs=qs,**stats,**timing)
        r=sql('SELECT * FROM results WHERE paper=? AND user=?',(pid,u)).fetchone()
        if student and not r:
            require(p['grade']==me['grade'],'考试未开放')
            exam.check_open(p,timing)
        if op=='paper':
            if not student:return dict(qs=qs,**timing)
            if not r:
                return dict(qs=[dict(title=q['title'],options=q['options']) for q in qs],
                            draft=exam.open_draft(db,p,u,len(qs),now),**timing)
            a=json.loads(r['answers'])
            return dict(qs=qs,answers=a,score=r['score'],**timing,**agents.review(qs,a))
        if op in ('submit','draft'):
            require(student,'无权提交')
            if r:
                raise exam.ExamError('ALREADY_SUBMITTED','已交卷或无权提交',**timing)
            answers=d.get('answers')
            exam.validate(answers,len(qs))
            revision=exam.check_revision(db,pid,u,d.get('revision'))
            if op=='draft':
                return dict(**exam.save_draft(db,pid,u,answers,revision,now),**timing)
            exam.finish(db,pid,u,qs,answers,percentage)
            return {}
        raise ValueError('功能不可用')

if __name__=='__main__':
    init()
    url=f'http://127.0.0.1:{PORT}/'
    try:
        server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    except OSError:
        with urlopen(url+'mode',timeout=2) as r:
            if json.load(r)['demo']!=DEMO:
                sys.exit('Please stop the other mode first.')
        if '--open' in sys.argv:webbrowser.open(url)
        sys.exit()
    print(url,'demo' if DEMO else 'school',flush=True)
    if PORT==8765:
        (ROOT/'build').mkdir(exist_ok=True)
        (ROOT/'build/server.pid').write_text(str(os.getpid()))
    if '--open' in sys.argv:webbrowser.open(url)
    server.serve_forever()

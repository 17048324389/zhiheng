"""真实回环 HTTP + 临时 SQLite；邮件、外部服务、考试时钟均隔离。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from school import SMTP, QUESTIONS, admin_password, identity, server, session, sign


class SchoolCase(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        folder = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.object(server, 'DB', folder + '/exam.db'))
        stack.enter_context(patch.object(server, 'sessions', {}))
        stack.enter_context(patch.object(identity, 'recent', []))
        stack.enter_context(patch.object(identity, 'pending', {}))
        stack.enter_context(patch('identity.smtplib.SMTP_SSL', SMTP))
        stack.enter_context(patch('agents.remote', side_effect=AssertionError('unexpected model call')))
        self.start = int(time.time())
        self.clock = stack.enter_context(patch('server.time.time', return_value=self.start))
        server.init()
        srv = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        stack.enter_context(patch.object(server, 'PORT', srv.server_port))
        stack.enter_context(patch.object(server.Handler, 'log_message', lambda *args: None))
        thread = threading.Thread(target=srv.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        stack.callback(srv.server_close)
        stack.callback(srv.shutdown)
        self.admin = session()
        self.admin('admin-login', username='test-manager', password=admin_password)
        self.t, self.a, self.b, self.c = map(sign, ('t','first','second','third'))
        for name, grade in [('first','A'),('second','A'),('third','B')]:
            self.admin('assign', id=name + identity.SUFFIX, grade=grade)
        self.qs = [dict(q, answer=0) for q in QUESTIONS[:3]]

    def publish(self, **kw):
        return self.t('publish', title='考试', grade='A', qs=self.qs, **kw)['id']


class ExamTest(SchoolCase):
    def test_legacy_migration(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('CREATE TABLE papers(id INTEGER PRIMARY KEY,start INTEGER,active INTEGER)')
            db.execute('INSERT INTO papers VALUES(1,0,1)')
            server.exam.migrate(db)
            server.exam.migrate(db)
            self.assertEqual(db.execute('SELECT * FROM papers').fetchone(), (1,0,1,None))
        for duration in (None, ''):
            pid = self.publish(durationMinutes=duration)
            paper = self.a('paper',id=pid)
            self.assertIsNone(paper['endAt'])
            self.assertIsNone(paper['draft'])
        pid = self.publish()
        self.clock.return_value += 3600
        self.a('submit',id=pid,revision=0,answers=[0,0,1])
        self.assertEqual(self.a('paper',id=pid)['score'],67)

    def test_schedule_and_isolation(self):
        for invalid in (False,0,-1,1.5,10081,'abc'):
            self.assertIn('时长', self.t('publish',bad=True,grade='A',qs=self.qs,title='考试',durationMinutes=invalid))
        pid = self.publish(start=self.start+10,durationMinutes=1)
        state = self.a('state')['papers'][0]
        self.assertEqual((state['now'],state['endAt'],state['active']), (self.start,self.start+70,1))
        self.a('draft',bad=True,id=pid,revision=0,answers=[0,None,None])
        self.clock.return_value += 10
        for client in (self.c,self.t,self.admin):
            client('draft',bad=True,id=pid,revision=0,answers=[0,None,None])
        for invalid in ([True,0,None],[4,None,None],[0],None):
            self.a('draft',bad=True,id=pid,revision=0,answers=invalid)
        d = self.a('draft',id=pid,answers=[0,None,None],revision=0)
        self.assertEqual(d['revision'],1)
        self.a('draft',bad=True,id=pid,answers=[0,0,0],revision=0)
        self.assertIsNone(self.b('state')['papers'][0]['result'])
        self.assertNotIn('draft',self.t('paper',id=pid))
        self.clock.return_value += 60
        self.assertEqual(self.a('state')['papers'][0]['result']['score'],33)
        self.assertIsNone(self.b('state')['papers'][0]['result'])
        self.assertIn('截止',self.b('paper',bad=True,id=pid))

    def test_partial_submit_and_review(self):
        qs = [dict(self.qs[0], title='题目 '+str(i)) for i in range(10)]
        pid = self.t('publish', title='未答计分', grade='A', qs=qs)['id']
        answers = [0]*6 + [1,3,None,None]
        self.a('submit',id=pid,revision=0,answers=answers)
        self.a('submit',bad=True,id=pid,revision=0,answers=[0]*10)
        with closing(sqlite3.connect(server.DB)) as db:
            raw, score = db.execute('SELECT answers,score FROM results WHERE paper=?',(pid,)).fetchone()
        self.assertEqual((json.loads(raw),score),(answers,60))
        paper = self.a('paper',id=pid)
        self.assertEqual((paper['answers'],paper['score']),(answers,60))
        items = {i['number']:i['choice'] for g in self.a('study')['groups'] for i in g['items']}
        self.assertEqual(items,{7:1,8:3,9:None,10:None})
        self.assertEqual(self.b('study')['groups'],[])

    def test_strict_answers(self):
        pid = self.publish(durationMinutes=1)
        invalid = [None,{},'012',[],[0,1],[0,1,2,3]]
        invalid.extend([0,None,v] for v in (True,False,'1',1.0,-1,4,[],{}))
        for answers in invalid:
            for op in ('draft','submit'):
                with self.subTest(op=op, answers=answers):
                    self.assertIn('答案数量',self.a(op,bad=True,id=pid,revision=0,answers=answers))
        self.clock.return_value += 60
        self.assertEqual(self.t('state')['papers'][0]['submitted'],0)

    def test_blank_submit_and_question_counts(self):
        pid = self.publish(durationMinutes=1)
        self.a('draft',id=pid,revision=0,answers=[0,0,0])
        self.a('submit',id=pid,revision=1,answers=[None]*3)
        self.assertEqual(self.a('paper',id=pid)['score'],0)
        stats = self.t('analysis',id=pid)
        self.assertEqual([r['score'] for r in stats['rows']],[0,None])
        self.assertNotIn('answers',stats['rows'][1])
        self.assertEqual(stats['unansweredCounts'],[1,1,1])
        self.b('submit',id=pid,revision=0,answers=[0,2,None])
        self.clock.return_value += 60
        for client in (self.t,self.admin):
            stats = client('analysis',id=pid)
            self.assertEqual(stats['counts'],[1,0,0])
            self.assertEqual(stats['wrongCounts'],[0,1,0])
            self.assertEqual(stats['unansweredCounts'],[1,1,2])
            self.assertEqual([r['answers'] for r in stats['rows']],[[0,2,None],[None]*3])

    def test_open_without_selecting_vs_absent(self):
        pid = self.publish(start=self.start+1,durationMinutes=1)
        self.b('paper',bad=True,id=pid)
        self.clock.return_value += 1
        self.b('state')
        self.t('switch',id=pid)
        self.b('paper',bad=True,id=pid)
        self.t('switch',id=pid)
        self.c('paper',bad=True,id=pid)
        draft = self.a('paper',id=pid)['draft']
        self.assertEqual((draft['revision'],draft['answers']),(0,[None]*3))
        self.assertEqual(self.t('state')['papers'][0]['submitted'],0)
        self.clock.return_value += 60
        self.b('paper',bad=True,id=pid)
        stats = self.t('analysis',id=pid)
        self.assertEqual([r['score'] for r in stats['rows']],[0,None])
        self.assertEqual(stats['unansweredCounts'],[1,1,1])
        self.assertEqual(self.t('state')['papers'][0]['submitted'],1)

    def test_open_preserves_draft_and_version(self):
        pid = self.publish(durationMinutes=1)
        self.a('paper',id=pid)
        self.a('draft',id=pid,answers=[0,2,None],revision=0)
        self.clock.return_value += 5
        draft = self.a('paper',id=pid)['draft']
        self.assertEqual(draft,dict(answers=[0,2,None],revision=1,updatedAt=self.start))
        self.assertEqual(self.b('paper',id=pid)['draft']['answers'],[None]*3)
        self.clock.return_value += 55
        self.a('submit',bad=True,id=pid,revision=1,answers=[0,0,None])
        stats = self.t('analysis',id=pid)
        self.assertEqual([r['score'] for r in stats['rows']],[33,0])
        self.assertEqual(stats['wrongCounts'],[0,1,0])
        self.assertEqual(stats['unansweredCounts'],[1,1,2])

    def test_pause_reopen_login_and_restart(self):
        pid = self.publish(durationMinutes=3)
        self.a('draft',id=pid,revision=0,answers=[0,0,None])
        self.t('switch',id=pid)
        self.assertFalse(self.a('state')['papers'][0]['active'])
        for op in ('draft','submit','paper'):
            self.assertIn('暂时关闭',self.a(op,bad=True,id=pid,revision=1,answers=[0,0,0]))
        self.a('logout')
        self.clock.return_value += 61
        server.init()
        client = sign('first')
        self.t('switch',id=pid)
        paper = client('paper',id=pid)
        self.assertEqual(paper['draft']['answers'],[0,0,None])
        self.assertEqual(paper['endAt'],self.start+180)
        client('draft',id=pid,answers=[0,1,None],revision=1)
        self.t('switch',id=pid)
        self.clock.return_value = self.start+180
        stats = self.t('analysis',id=pid)
        self.assertEqual([r['score'] for r in stats['rows']],[33,None])
        self.t('switch',bad=True,id=pid)
        self.assertEqual(client('paper',id=pid)['score'],33)

    def test_late_write_preserves_cutoff_and_review(self):
        pid = self.publish(durationMinutes=1)
        self.clock.return_value += 59
        self.a('draft',id=pid,revision=0,answers=[0,None,0])
        self.clock.return_value += 1
        late = self.a('submit',bad=True,full_error=True,id=pid,revision=1,answers=[0,0,0])
        self.assertEqual((late['code'],late['expired']),('ALREADY_SUBMITTED',True))
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(db.execute('SELECT score FROM results').fetchall(),[(67,)])
            self.assertEqual(db.execute('SELECT count(*) FROM exam_drafts').fetchone()[0],0)
        self.a('draft',bad=True,id=pid,revision=1,answers=[0,0,0])
        self.assertEqual(self.a('paper',id=pid)['answers'],[0,None,0])
        self.assertEqual(self.t('analysis',id=pid)['counts'],[1,0,1])
        group = self.a('study')['groups'][0]
        self.assertIsNone(group['items'][0]['choice'])
        self.a('record',items=[dict(tag=group['tag'],correct=True)])
        self.assertEqual(self.a('paper',id=pid)['score'],67)

    def test_paper_triggers_settlement(self):
        pid = self.publish(durationMinutes=1)
        self.a('draft',id=pid,revision=0,answers=[None,None,None])
        self.clock.return_value += 60
        self.assertEqual(self.a('paper',id=pid)['score'],0)
        self.assertEqual([r['score'] for r in self.t('analysis',id=pid)['rows']],[0,None])

    def race(self, *calls):
        gate = threading.Barrier(len(calls),timeout=10)
        def start(fn):
            gate.wait()
            return fn()
        with ThreadPoolExecutor(max_workers=len(calls)) as pool:
            return list(pool.map(start,calls))

    def test_revision_required_for_both_writes(self):
        pid = self.publish()
        for op in ('draft','submit'):
            for fields in [{}] + [dict(revision=v) for v in (None,True,False,0.0,'0',-1,[],{})]:
                with self.subTest(op=op, fields=fields):
                    err = self.a(op,bad=True,full_error=True,id=pid,answers=[0]*3,**fields)
                    self.assertEqual(err['code'],'INVALID_REVISION')
            err = self.a(op,bad=True,full_error=True,id=pid,answers=[0]*3,revision=1)
            self.assertEqual((err['code'],err['revision']),('DRAFT_CONFLICT',0))
        self.assertIsNone(self.a('paper',id=pid)['draft'])
        self.assertIsNone(self.a('state')['papers'][0]['result'])

    def test_two_devices_conflict_then_confirm(self):
        self.clock.return_value += 61
        other = sign('first')
        pid = self.publish(durationMinutes=1)
        stale = self.a('paper',id=pid)['draft']
        saved = other('draft',id=pid,revision=0,answers=[0]*3)
        for op in ('submit','draft'):
            err = self.a(op,bad=True,full_error=True,id=pid,revision=stale['revision'],answers=stale['answers'])
            self.assertEqual((err['code'],err['revision']),('DRAFT_CONFLICT',saved['revision']))
            self.assertIn('草稿已更新',err['error'])
            self.assertNotIn('answers',err)
        self.assertEqual(self.t('state')['papers'][0]['submitted'],0)
        current = self.a('paper',id=pid)['draft']
        self.assertEqual((current['answers'],current['revision']),([0]*3,1))
        self.a('submit',id=pid,revision=current['revision'],answers=current['answers'])
        self.assertEqual(other('paper',id=pid)['score'],100)

    def test_simultaneous_sync_and_submit(self):
        self.clock.return_value += 61
        other = sign('first')
        pid = self.publish(durationMinutes=1)
        self.a('paper',id=pid)
        args = dict(id=pid,revision=0,allow_rejection=True,full_error=True)
        saved, submitted = self.race(lambda:other('draft',answers=[0]*3,**args),
                                     lambda:self.a('submit',answers=[1]*3,**args))
        paper = self.a('paper',id=pid)
        if saved.get('saved'):
            self.assertEqual(submitted['code'],'DRAFT_CONFLICT')
            self.assertEqual(paper['draft']['answers'],[0]*3)
            self.assertNotIn('score',paper)
        else:
            self.assertEqual(saved['code'],'ALREADY_SUBMITTED')
            self.assertEqual(submitted,{})
            self.assertEqual((paper['answers'],paper['score']),([1]*3,0))

    def test_exam_codes_and_resume(self):
        pid = self.publish(start=self.start+1,durationMinutes=1)
        def rejected(op, client=None):
            return (client or self.a)(op,id=pid,bad=True,full_error=True,answers=[0]*3,revision=1)
        self.assertEqual(rejected('paper')['code'],'EXAM_NOT_STARTED')
        self.clock.return_value += 1
        self.a('draft',id=pid,revision=0,answers=[0,None,None])
        self.t('switch',id=pid)
        for op in ('paper','draft','submit'):
            err = rejected(op)
            self.assertEqual((err['code'],err['active'],err['expired']),('EXAM_PAUSED',0,False))
            self.assertNotIn('code',rejected(op,self.c))  # 其他班级不能探知暂停状态
        self.clock.return_value += 10
        self.t('switch',id=pid)
        paper = self.a('paper',id=pid)
        self.assertEqual((paper['draft']['revision'],paper['endAt']),(1,self.start+61))
        self.a('submit',id=pid,revision=1,answers=paper['draft']['answers'])
        for op in ('draft','submit'):
            self.assertEqual(rejected(op)['code'],'ALREADY_SUBMITTED')
        self.clock.return_value += 50
        self.assertEqual(rejected('submit',self.b)['code'],'EXAM_EXPIRED')
        self.assertEqual(rejected('switch',self.t)['code'],'EXAM_EXPIRED')
        self.assertEqual(self.a('paper',id=pid)['score'],33)

    def test_same_user_simultaneous_submit(self):
        # 两次独立的校园登录，两个 HTTP 连接同时为同一用户交卷。
        self.clock.return_value += 61
        other = sign('first')
        pid = self.publish(durationMinutes=1)
        def submit(client):
            return client('submit', id=pid, revision=0,answers=[0,1,0], allow_rejection=True)
        replies = self.race(lambda:submit(self.a),lambda:submit(other))
        self.assertCountEqual(replies, [{},'已交卷或无权提交'])
        self.assertEqual(self.t('state')['papers'][0]['submitted'],1)
        self.assertEqual(other('paper',id=pid)['score'],67)

    def test_independent_papers_and_study_trigger(self):
        early = self.publish(durationMinutes=1)
        later = self.publish(durationMinutes=2)
        for pid in (early, later):
            self.a('draft',id=pid,revision=0,answers=[0,0,None])
        self.clock.return_value += 60
        self.assertEqual(self.a('study')['groups'][0]['items'][0]['paper'],early)
        self.assertEqual(self.a('paper',id=later)['draft']['revision'],1)
        self.b('submit',bad=True,id=early,revision=0,answers=[0,0,0])
        self.assertIsNone(self.t('analysis',id=early)['rows'][1]['score'])

    def test_two_students_and_manual_deadline_race(self):
        pid = self.publish(durationMinutes=1)
        self.a('draft',id=pid,revision=0,answers=[0,None,None])
        self.clock.return_value += 59
        self.race(lambda:self.a('submit',id=pid,revision=1,answers=[0,0,0]),
                  lambda:self.b('submit',id=pid,revision=0,answers=[1,1,1]))
        self.clock.return_value += 1
        self.a('submit',bad=True,id=pid,revision=1,answers=[1,1,1])
        self.assertEqual([r['score'] for r in self.t('analysis',id=pid)['rows']],[100,0])
        pid = self.publish(durationMinutes=1)
        self.a('draft',id=pid,revision=0,answers=[0,None,None])
        self.clock.return_value += 60
        self.race(lambda:self.a('submit',bad=True,id=pid,revision=1,answers=[0,0,0]),
                  lambda:self.t('analysis',id=pid), lambda:self.admin('state'))
        with closing(sqlite3.connect(server.DB)) as db:
            self.assertEqual(db.execute('SELECT score FROM results WHERE paper=?',(pid,)).fetchall(),[(33,)])


class VideoTest(SchoolCase):
    def setUp(self):
        super().setUp()
        self.pid = self.publish(durationMinutes=3)
        self.a('submit',id=self.pid,revision=0,answers=[1]*3)
        self.tag = self.qs[0]['tag']

    def video(self, **fields):
        return self.a('video',tag=self.tag,**fields)

    def test_slow_creation_does_not_block_submit_or_duplicate(self):
        self.clock.return_value += 61
        other = sign('first')
        entered, release = threading.Event(), threading.Event()
        def slow(script):
            entered.set()
            if not release.wait(10):
                raise TimeoutError()
            return 'mock-video-1'
        with patch('agents.video',side_effect=slow) as api, ThreadPoolExecutor(3) as pool:
            creating = pool.submit(self.video,confirmed=True)
            try:
                self.assertTrue(entered.wait(5))
                # 不用耗时阈值猜测：模型还未放行时，另一学生必须已经交卷成功。
                submit = pool.submit(self.b,'submit',id=self.pid,answers=[0]*3,revision=0)
                duplicate = pool.submit(other,'video',tag=self.tag,confirmed=True)
                self.assertEqual(submit.result(timeout=4),{})
                self.assertEqual(duplicate.result(timeout=4)['status'],'creating')
                self.assertFalse(creating.done())
                self.assertTrue(other('lesson',tag=self.tag)['hasTask'])
                self.assertEqual(self.b('paper',id=self.pid)['score'],100)
            finally:
                release.set()
            self.assertEqual(creating.result()['status'],'submitted')
            api.assert_called_once()
        with patch('agents.video',return_value={'status':'running','url':''}) as query:
            self.assertEqual(self.video(confirmed=True)['status'],'running')
            query.assert_called_once_with('','mock-video-1')

    def test_unknown_creation_survives_restart(self):
        for failure in (TimeoutError(),KeyError('id'),'',None,'invalid id'):
            with self.subTest(failure=failure), patch('agents.video') as api:
                if isinstance(failure,Exception):
                    api.side_effect = failure
                else:
                    api.return_value = failure
                reply = self.video(confirmed=True)
                self.assertEqual((reply['code'],reply['status']),('VIDEO_CREATE_UNKNOWN','unknown'))
                server.init()
                self.assertTrue(self.a('lesson',tag=self.tag)['hasTask'])
                self.assertEqual(self.video()['status'],'unknown')
                self.assertEqual(self.video(confirmed=True)['status'],'unknown')
                api.assert_called_once()
                # 新场景使用独立的临时占位；真实环境须先人工核对供应商记录。
                with closing(sqlite3.connect(server.DB)) as db, db:
                    db.execute('DELETE FROM video_creations')

    def test_interrupted_creation_never_retries(self):
        with closing(sqlite3.connect(server.DB)) as db, db:
            db.execute("INSERT INTO video_creations VALUES(?,?,?,?,'creating')",
                       ('first'+identity.SUFFIX,self.tag,'interrupted',self.start))
        self.clock.return_value += server.VIDEO_PENDING_SECONDS
        server.init()
        with patch('agents.video') as api:
            self.assertEqual(self.video(confirmed=True)['status'],'unknown')
            self.assertEqual(self.video()['status'],'unknown')
            api.assert_not_called()

    def test_rejected_creation_requires_new_confirmation(self):
        class Rejected(ValueError):
            code = 'VIDEO_CREATE_FAILED'
        with patch('agents.video',side_effect=[Rejected(),'mock-retry']) as api:
            reply = self.video(confirmed=True)
            self.assertEqual((reply['status'],reply['code']),('failed','VIDEO_CREATE_FAILED'))
            self.assertFalse(self.a('lesson',tag=self.tag)['hasTask'])
            self.assertIn('确认',self.video(bad=True))
            self.assertEqual(self.video(confirmed=True)['status'],'submitted')
            self.assertEqual(api.call_count,2)

    def test_query_failure_keeps_task_until_terminal_status(self):
        with patch('agents.video',return_value='old-task'):
            self.video(confirmed=True)
        with patch('agents.video',side_effect=[TimeoutError(),{'status':'unexpected'},
                                               {'status':'unavailable','url':''},{'status':'failed'}]) as api:
            for expected in ('unavailable','unavailable','unavailable','failed'):
                self.assertEqual(self.video(confirmed=True)['status'],expected)
                api.assert_called_with('','old-task')
            self.assertIn('确认',self.video(bad=True))
            self.assertEqual(api.call_count,4)


if __name__ == '__main__':
    unittest.main(verbosity=2)

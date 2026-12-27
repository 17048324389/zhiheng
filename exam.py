"""限时考试：由调用者在同一 SQLite 事务中检查时间、保存草稿或生成成绩。"""
import json

from identity import require


class ExamError(ValueError):
    """保留 ValueError 的结算保存点语义，同时提供稳定的前端错误码。"""
    def __init__(self, code, message, **fields):
        super().__init__(message)
        self.response = dict(code=code, error=message, **fields)


def check_open(paper, timing):
    if timing['expired']:
        raise ExamError('EXAM_EXPIRED', '考试已截止，未交卷', **timing)
    if not paper['active']:
        raise ExamError('EXAM_PAUSED', '教师已暂时关闭考试，已同步草稿保留', **timing)
    if timing['now'] < paper['start']:
        raise ExamError('EXAM_NOT_STARTED', '还没到开考时间', start=paper['start'], **timing)


def migrate(db):
    # 旧卷没有截止时间；只加可空列，历史答卷及其分数不做重算。
    if 'end_at' not in {row[1] for row in db.execute('PRAGMA table_info(papers)')}:
        db.execute('ALTER TABLE papers ADD COLUMN end_at INTEGER')
    db.execute("""CREATE TABLE IF NOT EXISTS exam_drafts(
        paper INTEGER NOT NULL, user TEXT NOT NULL, answers TEXT NOT NULL,
        updated_at INTEGER NOT NULL, revision INTEGER NOT NULL,
        PRIMARY KEY(paper,user))""")
    db.execute('CREATE INDEX IF NOT EXISTS papers_deadlines ON papers(end_at) WHERE end_at IS NOT NULL')


def deadline(start, duration, now):
    if duration is None or duration == '':
        return None
    if isinstance(duration, str) and duration.isdecimal() and len(duration) <= 5:
        duration = int(duration)
    require(type(duration) is int and 1 <= duration <= 10080, '考试时长请输入 1 至 10080 的整数分钟，留空不限时')
    end = (start or now) + duration * 60
    require(end > now, '考试截止时间已过，请重新设置开考时间')
    return end


def timing(paper, now):
    end = paper['end_at']
    expired = end is not None and now >= end
    return dict(now=now, endAt=end, expired=expired, active=int(paper['active'] and not expired))


def validate(answers, size):
    valid = (isinstance(answers, list) and len(answers) == size and
             all(a is None or (type(a) is int and 0 <= a <= 3) for a in answers))
    require(valid, '答案数量须与题数一致，每题只能是整数 0 至 3 或 null')


def question_counts(qs, rows):
    correct, wrong, unanswered = ([0] * len(qs) for _ in range(3))
    for rec in rows:
        raw = rec.pop('answers')
        if raw is None:  # 未交卷不属于任何一道题的未答人数。
            continue
        rec['answers'] = json.loads(raw)
        for i, choice in enumerate(rec['answers']):
            if choice is None:
                unanswered[i] += 1
            elif choice == qs[i]['answer']:
                correct[i] += 1
            else:
                wrong[i] += 1
    return dict(counts=correct, wrongCounts=wrong, unansweredCounts=unanswered)


def load_draft(db, pid, user):
    row = db.execute('SELECT * FROM exam_drafts WHERE paper=? AND user=?', (pid, user)).fetchone()
    if row is None:
        return None
    return dict(answers=json.loads(row['answers']), revision=row['revision'], updatedAt=row['updated_at'])


def open_draft(db, paper, user, size, now):
    # 限时卷首次取题即记为参加。版本 0 供首次同步使用，重进不覆盖已保存的选择。
    if paper['end_at'] is not None:
        db.execute('''INSERT INTO exam_drafts(paper,user,answers,updated_at,revision)
            VALUES(?,?,?,?,0) ON CONFLICT(paper,user) DO NOTHING''',
            (paper['id'], user, json.dumps([None] * size), now))
    return load_draft(db, paper['id'], user)


def check_revision(db, pid, user, expected):
    # 调用方已持有写锁，检查与后续保存/正式交卷之间不能插入另一设备的写入。
    if type(expected) is not int or expected < 0:
        raise ExamError('INVALID_REVISION', '请提供非负整数草稿版本号')
    row = db.execute('SELECT revision FROM exam_drafts WHERE paper=? AND user=?', (pid, user)).fetchone()
    current = row[0] if row else 0
    if expected != current:
        raise ExamError('DRAFT_CONFLICT', '草稿已更新，请重新获取试卷后同步', revision=current)
    return current


def save_draft(db, pid, user, answers, revision, now):
    db.execute("""INSERT INTO exam_drafts(paper,user,answers,updated_at,revision) VALUES(?,?,?,?,?)
        ON CONFLICT(paper,user) DO UPDATE SET answers=excluded.answers,
        updated_at=excluded.updated_at, revision=excluded.revision""",
        (pid, user, json.dumps(answers), now, revision + 1))
    return dict(saved=True, revision=revision + 1, updatedAt=now)


def finish(db, pid, user, qs, answers, percentage):
    # 未答 null 永远不等于合法选项编号。分母包含所有题，复用同一计分函数。
    correct = sum(q['answer'] == a for q, a in zip(qs, answers))
    db.execute("""INSERT INTO results(paper,user,answers,score) VALUES(?,?,?,?)
        ON CONFLICT(paper,user) DO NOTHING""",
        (pid, user, json.dumps(answers), percentage(correct, len(qs))))
    db.execute('DELETE FROM exam_drafts WHERE paper=? AND user=?', (pid, user))


def settle_due(db, now, percentage):
    # 不依赖浏览器在线。暂时关闭只禁止新写入，不延长截止时间。
    rows = db.execute("""SELECT d.paper,d.user,d.answers,p.qs FROM papers p
        JOIN exam_drafts d ON d.paper=p.id
        WHERE p.end_at <= ? AND d.updated_at >= p.start AND d.updated_at < p.end_at""", (now,)).fetchall()
    for row in rows:
        finish(db, row['paper'], row['user'], json.loads(row['qs']), json.loads(row['answers']), percentage)
    return bool(rows)

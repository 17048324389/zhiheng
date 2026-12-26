"""限时考试：由调用者在同一 SQLite 事务中检查时间、保存草稿或生成成绩。"""
import json

from identity import require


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


def validate(answers, size, partial=False):
    valid = (isinstance(answers, list) and len(answers) == size and
             all((partial and a is None) or (type(a) is int and 0 <= a <= 3) for a in answers))
    require(valid, '草稿需逐题填写 0 至 3 或 null' if partial else '请完成全部题目')


def load_draft(db, pid, user):
    row = db.execute('SELECT * FROM exam_drafts WHERE paper=? AND user=?', (pid, user)).fetchone()
    if row is None:
        return None
    return dict(answers=json.loads(row['answers']), revision=row['revision'], updatedAt=row['updated_at'])


def save_draft(db, pid, user, data, size, now):
    answers = data.get('answers')
    validate(answers, size, partial=True)
    previous = load_draft(db, pid, user)
    revision = previous['revision'] if previous else 0
    # 客户端可带最近读取的版本，避免断网重试覆盖另一设备的新选择。
    expected = data.get('revision', revision)
    require(type(expected) is int and expected == revision, '草稿已更新，请重新获取试卷后同步')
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

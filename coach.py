"""仅从本人已交答卷构建学衡的考试上下文和重练集合。"""
import json
import re
from collections import Counter
from identity import require

def scope(sql,user,pid=None,tag=''):
    require(pid is None or type(pid) is int and 0<pid<2**63,'无效试卷')
    rows=sql("""SELECT p.id,p.title,p.qs,r.answers,r.score FROM results r
        JOIN papers p ON p.id=r.paper WHERE r.user=? AND (? IS NULL OR r.paper=?)
        ORDER BY r.stamp DESC,r.rowid DESC LIMIT 5""",(user,pid,pid)).fetchall()
    require(pid is None or rows,'找不到本人已交的答卷')
    items=[]
    for row in rows:
        for i,(q,a) in enumerate(zip(json.loads(row['qs']),json.loads(row['answers'])),1):
            if tag and q['tag'].strip()!=tag:continue
            if a!=q['answer']:
                items.append(dict(q=q,choice=a,number=i,paper=row['id'],exam=row['title']))
    heading=f"《{rows[0]['title']}》 · {rows[0]['score']} 分" if pid else f'最近 {len(rows)} 场考试'
    if tag:heading+=' · '+tag
    return heading,items

def detail(a):
    q=a['q']
    ans=lambda n:'未作答' if n is None else 'ABCD'[n]+' '+q['options'][n]
    return f"第{a['number']}题 · {q['tag']}\n{q['title']}\n你的答案：{ans(a['choice'])}\n正确答案：{ans(q['answer'])}\n解析：{q['why']}"

def summary(title,items):
    if not items:return title+'。没有可重练的错题。'
    counts=Counter(a['q']['tag'] for a in items)
    topics='\n'.join(f'- {k} · {v} 题' for k,v in counts.most_common(8))
    return (f"{title}\n\n共 {len(items)} 道错题，其中 {sum(a['choice'] is None for a in items)} 道未作答。\n\n"
            +topics+f"\n\n建议先复习「{counts.most_common(1)[0][0]}」，再合上解析独立重做。\n\n"+detail(items[0]))

def explain(title,items,message):
    match=re.search(r'第\s*([0-9一二三四五六七八九十]+)\s*(道|题)',message)
    if match:
        raw=match[1]
        number=int(raw) if raw.isdecimal() else '〇一二三四五六七八九十'.find(raw)
        items=[a for a in items if a['number']==number]
        if not items:return title+'。该题不在本卷错题中，请核对题号。'
    return (title+'\n\n'+'\n\n'.join(map(detail,items)))[:12000] if items else title+'。本卷没有错题。'

def study_tool(sql,user,pid,tag,message):
    recent=bool(re.search('最近|近期|所有考试|近几',message))
    if recent:pid,tag=None,''
    if re.search(r'第.{1,5}(题|道)',message) and not re.search('练习|重做',message):return None
    if re.search(r'组.{0,6}卷|出.{0,5}卷|重练|重做|生成.{0,6}试卷|来.{0,5}卷|再练|给我练习|我要练习|错题练习|练习卷|练习一下|刷题',message) or (
        re.search('错题|错因|做错|答错|选错|我错|错了几|错在哪',message) and re.search('汇总|总结|整理|梳理|统计|哪些|多少|复盘|最近|本次|这套|这次',message)):
        title,items=scope(sql,user,pid,tag)
        result=dict(text=summary(title,items))
        if items:result['practice']=dict(paper=pid,tag=tag,count=min(30,len(items)))
        return result
    return None

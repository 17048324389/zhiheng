import os, subprocess, sys, tempfile, time, pathlib, urllib.request
from playwright.sync_api import sync_playwright
os.chdir(pathlib.Path(__file__).resolve().parents[1])
pathlib.Path('preview').mkdir(exist_ok=True)
url='http://127.0.0.1:18765'
with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
    proc=subprocess.Popen([sys.executable,'server.py','--demo'],env=dict(os.environ,EXAM_DB=td+'/tmp.db',EXAM_PORT='18765'),stderr=subprocess.DEVNULL)
    try:
        browser=pw.chromium.launch(channel="msedge")
        p=browser.new_page(viewport=dict(width=1280,height=800))
        p.set_default_timeout(4000)
        errors=[]
        p.on('pageerror',lambda e:(print(e),errors.append(e)))
        p.on('dialog',lambda d:d.accept())
        p.goto(url)
        def click(s):p.get_by_text(s,exact=True).first.click()
        def shot(s):
            p.wait_for_timeout(170)
            assert p.evaluate('document.body.scrollWidth<=innerWidth'),s
            p.screenshot(path='preview/'+s+'.png',full_page=s=='login')
        def login(s):
            click(s)
            assert p.locator('#email').input_value()==p.locator('.sample-list [aria-pressed=true] span').inner_text()
            click('获取验证码')
            p.wait_for_function("document.getElementById('otp').value.length==6")
            p.locator('#signin').click()
            p.wait_for_selector('.hero')
        def out():
            click('我的')
            click('退出登录')
        p.wait_for_selector('.form')
        assert p.locator('.sample-list span').all_text_contents()==[r+'@dlmu.edu.cn' for r in ('student','teacher','admin')]
        assert not p.locator('#email').is_visible()
        shot('login')
        p.set_viewport_size(dict(width=390,height=844))
        shot('mobile')
        req=p.request
        def post(op,**data):return req.post(url+'/'+op,data=data)
        assert post('code',email='aa@qq.com').status==400
        assert post('login',user='admin',password='123456').status==400
        login('教师')
        click('考情分析')
        p.wait_for_selector('.ring')
        p.wait_for_timeout(1100)
        shot('teacher')
        click('60–69')
        click('出题')
        with p.expect_download() as file:click('下载 CSV 模板')
        p.locator('#csv').set_input_files(dict(name='安卓开发 · 基础测验.csv',mimeType='text/csv',buffer=pathlib.Path(file.value.path()).read_bytes()))
        p.wait_for_selector('text=单选题 1')
        click('题库选题')
        click('审题助手 · 本地检查')
        p.wait_for_selector('#audit.note')
        click('确认并发布 · 3 题')
        p.wait_for_selector('.paper')
        out()
        login('学生')
        shot('student')
        assert post('publish',title='X',qs=[]).status==400
        assert post('reply',id=1,message='no').status==400
        assert post('paper',id=4).status==400
        assert 'answer' not in post('paper',id=5).json()['qs'][0]
        click('成绩复盘')
        p.wait_for_selector('.node')
        shot('map')
        b=p.locator('.node').first.bounding_box()
        p.mouse.move(b['x']+25,b['y']+25)
        p.mouse.down()
        p.mouse.move(b['x']+70,b['y']+25,steps=6)
        p.mouse.up()
        assert p.locator('.node').first.bounding_box()['x']>b['x']+15
        click('错题重做')
        for i in range(3):
            p.locator('.choice').first.click()
            click('下一题 →' if i<2 else '提交练习')
        p.wait_for_selector('text=练习记录独立保存',state='attached')
        click('学习空间')
        p.locator('.topicCard').first.click()
        click('思维导图')
        p.locator('.node').nth(1).click()
        shot('branch')
        click('讲解视频')
        click('问学衡')
        click('复习计划')
        p.wait_for_selector('text=今天先复习')
        shot('avatar')
        click('考试大厅')
        click('进入考试')
        p.wait_for_selector('.choice')
        shot('exam')
        p.locator('.choice').first.click()
        click('下一题 →')
        p.reload()
        click('进入考试')
        p.wait_for_selector('.choice')
        assert '2 / 3' in p.inner_text('body')
        p.locator('.choice').first.click()
        click('下一题 →')
        p.locator('.choice').nth(2).click()
        click('提交试卷')
        p.wait_for_selector('text=67 分')
        assert post('submit',id=5,answers=[1,0,2]).status==400
        shot('review')
        click('我的')
        p.locator('.menu').nth(1).click()
        p.locator('#message').fill('建议增加考试提醒')
        click('发布反馈')
        p.wait_for_selector('text=建议增加考试提醒')
        out()
        login('管理员')
        click('回音壁')
        click('回复')
        p.locator('#reply2').fill('已记录')
        click('提交回复')
        p.wait_for_selector('text=管理员回复')
        shot('admin')
        click('账号管理')
        p.wait_for_selector('text=同学 23')
        assert not errors
        print('PASS')
        browser.close()
    except Exception:
        print(p.inner_text('body')[:500])
        raise
    finally:
        proc.terminate()
        proc.wait()

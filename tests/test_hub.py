"""学衡工具端到端回归，临时独立数据库与浏览器，语音使用桩。"""
import os, sys, subprocess, tempfile, pathlib
from playwright.sync_api import sync_playwright

def main():
    os.chdir(pathlib.Path(__file__).resolve().parents[1])
    url='http://127.0.0.1:18769'
    with tempfile.TemporaryDirectory() as td,sync_playwright() as pw:
        proc=subprocess.Popen([sys.executable,'server.py','--demo'],env=dict(os.environ,EXAM_DB=td+'/tmp.db',EXAM_PORT='18769'),stderr=subprocess.DEVNULL)
        try:
            b=pw.chromium.launch(channel='msedge')
            p=b.new_page(viewport=dict(width=390,height=844))
            p.set_default_timeout(5000)
            errors=[]
            p.on('pageerror',lambda e:errors.append(e))
            p.add_init_script("""
            window.reads=[]
            Object.defineProperty(window,'speechSynthesis',{value:{speak(line){reads.push(line.text);this.speaking=true;line.onstart()},cancel(){this.speaking=false}}})
            window.SpeechRecognition=class{start(){this.onresult({results:[Object.assign([{transcript:'你是谁'}],{isFinal:true})]})} abort(){}}
            """)
            def shot(name):
                dest=os.environ.get('ZH_ARTIFACT_DIR')
                if dest:p.screenshot(path=dest+'/'+name+'.png')
            def click(s):p.locator(s).first.click()
            def send(q):
                p.fill('#prompt',q)
                click('#askBtn')
                p.wait_for_function("!askPending && !!document.querySelector('#response.bubble')")
            def post(op,**data):return p.request.post(url+'/'+op,data=data)
            p.goto(url)
            click('#request');p.wait_for_function("document.querySelector('#otp').value.length===6")
            click('#signin');p.wait_for_selector('.hero')
            shot('hall')
            click('.recent-card .primary');p.wait_for_selector('.topic-tag-chip')
            send('帮我总结这套卷子的错题')
            assert p.evaluate('reads.length')==1
            assert '第' in p.inner_text('#response')
            assert post('tutor',paper=999999,message='错题总结').status==400
            click('.fold-portrait');assert not p.evaluate('speechSynthesis.speaking')
            click('.topic-tag-remove')
            for question in ('特朗普是谁','最近天气不错吧'):
                send(question)
                assert '本地模式' in p.inner_text('#response')
                assert '错题' not in p.inner_text('#response')
            send('学衡 给我总结一下我最近的错题 重组一套卷子我要练习')
            assert p.evaluate('reads.length')==1
            shot('paper')
            click('#responseTools .drill');p.wait_for_selector('.choice')
            assert not p.locator('#faceDock').count()
            p.evaluate('go(0)')
            click('#faceDock');p.wait_for_selector('.voice-mode canvas');p.wait_for_timeout(450)
            shot('talk')
            click('#mic');p.wait_for_function("document.querySelector('#response').textContent.includes('我是学衡')")
            click('#enlarge')
            p.fill('#prompt','学衡，给我跳转到学习空间');click('#askBtn')
            p.wait_for_selector('h1:text-is("学习空间")')
            click('#customize');click('button:text-is("松石绿")');click('button:text-is("左侧")')
            assert p.evaluate("document.body.dataset.side")=='left'
            click('button[aria-label="考试大厅向右移动"]')
            assert p.evaluate("document.querySelector('nav button').style.order")=='1'
            shot('theme')
            click('button:text-is("重看使用引导")');click('#tour button:text-is("下一步")')
            shot('tour')
            click('#tour button:text-is("跳过")')
            click('#inbox');p.wait_for_selector('.notice')
            assert '登录成功' in p.inner_text('#hubDialog')
            click('#hubDialog button:text-is("全部已读")')
            p.wait_for_selector('#unread',state='hidden')
            assert not errors,errors
            print('HUB PASS')
            b.close()
        finally:
            proc.terminate();proc.wait()
if __name__=='__main__':main()

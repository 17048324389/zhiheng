"""Prepare isolated Gradle tree; copy only allowlisted app files."""
import shutil,sys
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parent.parent
out=Path(sys.argv[1])
app=out/'app'
src=app/'src/main'
java=src/'java/cn/examlab/app'
py=src/'python'
web=py/'web'
web.mkdir(parents=True,exist_ok=True)
shutil.copytree(root/'android/app/src/main',src,dirs_exist_ok=True)
shutil.copy(here/'settings.gradle',out)
shutil.copy(here/'team.gradle',app/'build.gradle')
shutil.copy(here/'TeamServer.java',java)
shutil.copy(here/'teamhost.py',py)
shutil.copy(here/'mobile_gateway.py',py)
for m in 'server identity learning agents coach bank exam'.split():shutil.copy(root/(m+'.py'),py)
(web/'vendor').mkdir(exist_ok=True)
(web/'__init__.py').write_text('')
for f in 'index.html style.css app.js study.js studio.js hub.js avatar.js motion.js face.png mentor.html vendor/three.module.min.js vendor/three.LICENSE.txt'.split():
    shutil.copy(root/'web'/f,web/f)
def patch(path,before,after):
    text=path.read_text('utf8')
    assert before in text,before
    path.write_text(text.replace(before,after,1),'utf8')
patch(java/'LoginActivity.java','static final String BASE = "http://127.0.0.1:8765";','static volatile String BASE;')
patch(java/'WorkspaceActivity.java','        web.loadUrl(LoginActivity.BASE + path());','''        android.widget.TextView status = new android.widget.TextView(this);
        status.setText("知衡  ·  正在准备学习空间…");
        status.setGravity(android.view.Gravity.CENTER);
        status.setTextSize(18);
        status.setTextColor(0xff2454e8);
        status.setBackgroundColor(0xfff2f6fd);
        root.addView(status, new FrameLayout.LayoutParams(-1, -1));
        new Thread(() -> {
            try {
                LoginActivity.BASE = TeamServer.start(getApplicationContext());
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    root.removeView(status);
                    web.loadUrl(LoginActivity.BASE + path());
                });
            } catch (Throwable error) {
                android.util.Log.e("Zhiheng", "Startup failed",error);
                runOnUiThread(() -> {
                    status.setText("启动失败，请确认存储空间充足，点此重试");
                    status.setOnClickListener(v -> recreate());
                });
            }
        }, "TeamStartup").start();''')
patch(java/'WorkspaceActivity.java','页面加载失败，请确认本机服务已启动并检查连接','页面加载失败，请重新打开应用')
patch(src/'res/values/strings.xml','>知衡<','>知衡·体验版<')
patch(web/'app.js','使用真实邮箱？请在电脑上停止体验版，再打开「启动知衡校园版.cmd」。','数据仅保存在本机。可在「我的」退出后切换身份。')
patch(web/'hub.js',"if(!demo&&active===0","if(active===0")
patch(py/'server.py',"webbrowser, sys","sys")
patch(py/'server.py',"if '--demo' in sys.argv:", "if '--demo' in (sys.argv or []):")
patch(py/'server.py',"if '--open' in sys.argv:webbrowser.open(url)","if '--open' in sys.argv:pass")
patch(py/'server.py',"if '--open' in sys.argv:webbrowser.open(url)","if '--open' in sys.argv:pass")

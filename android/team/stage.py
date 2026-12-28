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
shutil.copy(here/'Voice.java',java)
from voice_assets import prepare
prepare(root/'build/voice',app)
shutil.copy(here/'teamhost.py',py)
shutil.copy(here/'campus_host.py',py)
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
patch(src/'res/values/strings.xml','>知衡<','>知衡·校园版<')
patch(src/'AndroidManifest.xml','<application ','''<uses-permission android:name="android.permission.RECORD_AUDIO"/>
 <uses-feature android:name="android.hardware.microphone" android:required="false"/>
 <application ''')
workspace=java/'WorkspaceActivity.java'
patch(workspace,'private WebView web;', 'private WebView web;\n    private Voice voice;')
patch(workspace,'web = new WebView(this);','''web = new WebView(this);
        if (getClass() == WorkspaceActivity.class) voice = new Voice(this,web);''')
patch(workspace,'web.setWebViewClient(new WebViewClient() {','''web.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView w, String url) {
                if (voice != null) voice.connect(url);
            }''')
patch(workspace,'    protected void onDestroy() {','''    protected void onPause() {
        if (voice != null) voice.pause();
        super.onPause();
    }
    @Override public void onRequestPermissionsResult(int request,String[] names,int[] results) {
        super.onRequestPermissionsResult(request,names,results);
        if (voice != null && request == Voice.MIC) voice.permission(results);
    }
    @Override protected void onDestroy() {
        if (voice != null) voice.close();''')
patch(web/'app.js','使用真实邮箱？请在电脑上停止体验版，再打开「启动知衡校园版.cmd」。','数据仅保存在本机。可在「我的」退出后切换身份。')
import os,re
from urllib.parse import urlparse
endpoint=os.environ.get('CAMPUS_ENDPOINT','').strip().rstrip('/')
parsed=urlparse(endpoint)
host=parsed.hostname or ''
valid_host=bool(re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}',host))
assert parsed.scheme=='https' and valid_host and parsed.path in ('','/') and not parsed.query and not parsed.fragment, 'CAMPUS_ENDPOINT 必须是合法的 https 域名（如 https://<name>.workers.dev 或已配置的自定义受信域名），不能是 http、IP 或带路径参数'
patch(py/'campus_host.py','CAMPUS_ENDPOINT',endpoint)
if os.getenv('ZH_PC_CERT'):
    cert=Path(os.environ['ZH_PC_CERT']).read_text('ascii')
    assert cert.startswith('-----BEGIN CERTIFICATE-----') and 'PRIVATE' not in cert
    patch(py/'campus_host.py',"PC_CERT=''","PC_CERT="+repr(cert))
    patch(web/'app.js','if(typeof classroom===', 'campusSwitch();if(typeof classroom===')
patch(web/'app.js','验证码登录</button>','注册 / 验证码</button>')
patch(web/'app.js','</div></form></div>`','</div><button type="button" id="localEntry" class="link wide" onclick="deviceLogin()">本机练习 · 离线注册与登录</button></form></div>`')
with (web/'app.js').open('a',encoding='utf8') as f:f.write('\n'+(here/'device.js').read_text('utf8'))
patch(web/'app.js','无法连接本地服务','暂时无法连接')
patch(web/'app.js',"${btn('重试','boot()','primary')}","${btn('重试','boot()','primary')+btn('返回登录','login()','link')}")
learning=py/'learning.py'
source=learning.read_text('utf8')
source=source[:source.index('gateway=None')]+'gateway=None\n\n'+source[source.index('def local_tutor('):]
source=source[:source.index('        if gateway is not None:')]+"        return dict(text='请选择要复习的知识点。')\n"+source[source.index("    if '练' in message",source.index('def local_tutor(')):]
learning.write_text(source,'utf8')
patch(web/'study.js','分两步生成学习资料','生成讲义、导图与分镜')
patch(py/'server.py',"webbrowser, sys","sys")
patch(py/'server.py',"if '--demo' in sys.argv:", "if '--demo' in (sys.argv or []):")
patch(py/'server.py',"if '--open' in sys.argv:webbrowser.open(url)","if '--open' in sys.argv:pass")
patch(py/'server.py',"if '--open' in sys.argv:webbrowser.open(url)","if '--open' in sys.argv:pass")

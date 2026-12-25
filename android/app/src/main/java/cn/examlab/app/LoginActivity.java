package cn.examlab.app;

// 校园邮箱验证与浏览器共享同一页面，身份由服务端会话决定。
public class LoginActivity extends WorkspaceActivity {
    static final String BASE="http://127.0.0.1:8765";
    @Override protected String path(){return "/?native=1&login=1";}
}

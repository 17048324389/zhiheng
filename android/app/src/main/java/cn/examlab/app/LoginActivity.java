package cn.examlab.app;

/**
 * 登录入口 Activity（三 Activity 跳转链路第 1 步：LoginActivity → WorkspaceActivity → PaperActivity）。
 * <p>
 * 继承 {@link WorkspaceActivity} 复用 WebView 容器、窗口安全区适配与 {@code examapp://} 协议路由。
 * 校园邮箱验证码登录与浏览器共享同一页面，登录成功后网页触发 {@code examapp://workspace}，
 * 由父类通过 {@link android.content.Intent} 跳转至 {@link WorkspaceActivity} 并结束当前页面。
 */
public class LoginActivity extends WorkspaceActivity {
    /** 本机后端服务基准地址，真机或模拟器通过 adb reverse tcp:8765 tcp:8765 转发。 */
    static final String BASE = "http://127.0.0.1:8765";

    @Override
    protected String path() {
        return "/?native=1&login=1";
    }
}

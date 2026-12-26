package cn.examlab.app;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.DownloadListener;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URL;

/**
 * 工作台容器 Activity（三 Activity 跳转链路第 2 步：LoginActivity → WorkspaceActivity → PaperActivity）。
 * <p>
 * <ul>
 *   <li>原生控件：承载核心 {@link WebView}，并通过 {@link Toast} 提供轻量状态提示。</li>
 *   <li>Intent 参数传递：通过 {@code putExtra("paper", id)} 启动 {@link PaperActivity}；
 *       返回时通过 {@link #onActivityResult} 读取 {@code getIntExtra("tab", 0)} 恢复对应标签页。</li>
 *   <li>事件处理：统一注册 {@link WebViewClient}（自定义协议 {@code examapp://} 路由与主框架错误提示）、
 *       {@link WebChromeClient}（加载进度回调与文件选择）、{@link DownloadListener}（CSV 模板导出）。</li>
 * </ul>
 */
public class WorkspaceActivity extends Activity {
    private WebView web;
    private ValueCallback<Uri[]> pending;
    private static final int SELECT_CSV = 12, SAVE_CSV = 13, EXAM = 14;

    protected String path() {
        return "/?native=1";
    }

    /** 子类可覆盖此方法，在 WebView 外层包裹原生工具栏与进度条等控件。 */
    protected View content(WebView page) {
        return page;
    }

    /** 子类可覆盖此方法，接收 {@link WebChromeClient#onProgressChanged} 上报的加载百分比。 */
    protected void loading(int percent) {}

    /** 若 WebView 存在可回退历史则执行回退并返回 true，供子类重写系统返回键时复用。 */
    protected boolean goBackIfPossible() {
        if (web != null && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return false;
    }

    @Override
    public void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        // 外层 FrameLayout 承载系统栏与软键盘安全区（避免直接对 WebView 设置 padding 在 API 35 边到边模式下失效）
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xfff5f8ff);
        View screen = content(web);
        root.addView(screen, new FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        // 适配全面屏系统栏、刘海与软键盘（API 30+ 使用 WindowInsets API，兼容 Android 15 边到边显示）
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                Insets bars = insets.getInsets(
                    WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return WindowInsets.CONSUMED;
            }
            v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });

        // 浅色背景配深色状态栏/导航栏图标，防止 Android 15 白字浅底看不清
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            WindowInsetsController ctrl = getWindow().getInsetsController();
            if (ctrl != null) {
                int mask = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                    | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                ctrl.setSystemBarsAppearance(mask, mask);
            }
        }

        // 仅开启业务必需的 JS 与本地 DOM 存储，禁用本地文件直读以保障安全
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);

        // 事件处理 1：WebChromeClient —— 监听加载进度与系统文件选择器（导入 CSV 题库）
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView page, int percent) {
                loading(percent);
            }

            @Override
            public boolean onShowFileChooser(WebView w, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (pending != null) pending.onReceiveValue(null);
                pending = cb;
                Intent choose = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .setType("*/*")
                    .addCategory(Intent.CATEGORY_OPENABLE);
                startActivityForResult(choose, SELECT_CSV);
                return true;
            }
        });

        // 事件处理 2：DownloadListener —— 拦截模板下载并走系统 SAF 文档创建器保存
        web.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String ua, String cd, String mime, long len) {
                if (url.equals(LoginActivity.BASE + "/template.csv")) saveTemplate();
            }
        });

        // 事件处理 3：WebViewClient —— 路由 examapp:// 协议并处理主框架加载异常
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest req) {
                Uri uri = req.getUrl();
                if (uri.toString().equals(LoginActivity.BASE + "/template.csv")) saveTemplate();
                if ("examapp".equals(uri.getScheme()) && req.isForMainFrame()) {
                    if ("workspace".equals(uri.getHost()) && WorkspaceActivity.this instanceof LoginActivity) {
                        // 登录完成：进入工作台并销毁登录页
                        startActivity(new Intent(WorkspaceActivity.this, WorkspaceActivity.class));
                        finish();
                    } else if ("paper".equals(uri.getHost()) && uri.getPath() != null && uri.getPath().matches("/[0-9]{1,9}")) {
                        // 进入考试/复盘：通过 Intent.putExtra("paper", id) 传递试卷编号
                        startActivityForResult(new Intent(WorkspaceActivity.this, PaperActivity.class)
                            .putExtra("paper", Integer.parseInt(uri.getLastPathSegment())), EXAM);
                    } else if ("logout".equals(uri.getHost())) {
                        // 退出登录：清空任务栈并返回登录页
                        startActivity(new Intent(WorkspaceActivity.this, LoginActivity.class)
                            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TASK | Intent.FLAG_ACTIVITY_NEW_TASK));
                    } else if ("home".equals(uri.getHost()) && WorkspaceActivity.this instanceof PaperActivity) {
                        // 返回工作台：通过 setResult(RESULT_OK, Intent.putExtra("tab", index)) 回传目标标签页
                        String tab = uri.getLastPathSegment();
                        int index = tab != null && tab.matches("[0-4]") ? Integer.parseInt(tab) : 0;
                        setResult(RESULT_OK, new Intent().putExtra("tab", index));
                        finish();
                    }
                }
                return true;
            }

            @Override
            public void onReceivedError(WebView w, WebResourceRequest req, WebResourceError error) {
                super.onReceivedError(w, req, error);
                // 仅对非 examapp:// 的主框架请求给出友好提示，避免干扰自定义协议路由
                if (req != null && req.isForMainFrame() && req.getUrl() != null
                        && !"examapp".equals(req.getUrl().getScheme())) {
                    hint("页面加载失败，请确认本机服务已启动并检查连接");
                }
            }
        });

        setContentView(root);
        root.requestApplyInsets();
        web.loadUrl(LoginActivity.BASE + path());
    }

    private void saveTemplate() {
        Intent save = new Intent(Intent.ACTION_CREATE_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("text/csv")
            .putExtra(Intent.EXTRA_TITLE, "知衡试题模板.csv");
        startActivityForResult(save, SAVE_CSV);
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        Uri dest = result == RESULT_OK && data != null ? data.getData() : null;
        if (request == EXAM) {
            // 接收 PaperActivity 回传的 tab 索引并刷新对应标签页
            int tab = data == null ? 0 : data.getIntExtra("tab", 0);
            web.loadUrl(LoginActivity.BASE + path() + "&tab=" + tab);
        } else if (request == SELECT_CSV && pending != null) {
            pending.onReceiveValue(dest != null && "content".equals(dest.getScheme()) ? new Uri[]{dest} : null);
            pending = null;
        } else if (request == SAVE_CSV && dest != null) {
            new Thread(() -> {
                try (InputStream src = new URL(LoginActivity.BASE + "/template.csv").openStream();
                     OutputStream out = getContentResolver().openOutputStream(dest)) {
                    byte[] buffer = new byte[2048];
                    int n;
                    while ((n = src.read(buffer)) != -1) out.write(buffer, 0, n);
                    hint("模板已保存");
                } catch (Exception e) {
                    hint("保存失败，请检查连接后重试");
                }
            }).start();
        }
    }

    private void hint(String text) {
        runOnUiThread(() -> Toast.makeText(this, text, Toast.LENGTH_SHORT).show());
    }

    @Override
    protected void onDestroy() {
        if (pending != null) pending.onReceiveValue(null);
        web.destroy();
        super.onDestroy();
    }
}

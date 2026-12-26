package cn.examlab.app;

import android.content.Intent;
import android.content.SharedPreferences;
import android.view.Gravity;
import android.view.MenuItem;
import android.view.View;
import android.webkit.WebView;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.PopupMenu;
import android.widget.ProgressBar;
import android.widget.TextView;

/**
 * 独立的考试与复盘阅读页（三 Activity 跳转链路第 3 步：LoginActivity → WorkspaceActivity → PaperActivity）。
 * <p>
 * <ul>
 *   <li>原生控件：{@link LinearLayout}（页面与工具栏容器）、{@link TextView}（标题）、
 *       {@link Button}（字号下拉触发器）、{@link ProgressBar}（水平加载进度条）、
 *       {@link PopupMenu}（字号菜单）、{@link WebView}（由父类创建并注入）。</li>
 *   <li>Intent 参数传递：入口通过 {@code getIntExtra("paper", 0)} 接收试卷编号；
 *       系统返回键与 {@code examapp://home/<tab>} 均通过 {@code setResult(RESULT_OK, Intent().putExtra("tab", ...))} 回传。</li>
 *   <li>数据存储：使用 {@link SharedPreferences}（名称 {@code "reading"}，模式 {@code MODE_PRIVATE}）
 *       <b>仅保存</b>字号缩放比例 {@code scale}（白名单 {@code {100, 115, 130}}），不保存个人信息、凭据或答题内容。</li>
 *   <li>事件处理：通过 {@link PopupMenu.OnMenuItemClickListener} 即时调整 WebView {@code textZoom} 并异步落盘。</li>
 * </ul>
 */
public class PaperActivity extends WorkspaceActivity {
    private static final String PREFS_NAME = "reading";
    private static final String KEY_SCALE = "scale";
    private static final int DEFAULT_SCALE = 100;

    private ProgressBar progress;

    /** 白名单校验：只允许 {100, 115, 130}，非法或损坏值回退到 100%。 */
    private static int sanitizeScale(int raw) {
        return (raw == 100 || raw == 115 || raw == 130) ? raw : DEFAULT_SCALE;
    }

    /** 构建原生阅读工具栏（标题 + 字号按钮 + 水平进度条 + WebView），并恢复本地字号偏好。 */
    @Override
    protected View content(WebView page) {
        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);
        int dp = Math.round(getResources().getDisplayMetrics().density * 16);

        // 根布局：垂直 LinearLayout（顶部原生栏 + 进度条 + WebView）
        LinearLayout screen = new LinearLayout(this);
        screen.setOrientation(LinearLayout.VERTICAL);
        screen.setBackgroundColor(0xfff5f8ff);

        // 顶部原生工具栏：TextView 标题 + Button 字号菜单触发器
        LinearLayout bar = new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp, 0, dp / 2, 0);

        TextView title = new TextView(this);
        title.setText("知衡  ·  试卷阅读");
        title.setTextColor(0xff20345d);
        title.setTextSize(15);
        bar.addView(title, new LinearLayout.LayoutParams(0, -2, 1));

        Button font = new Button(this, null, android.R.attr.borderlessButtonStyle);
        font.setTextColor(0xff284fd2);
        bar.addView(font);
        screen.addView(bar, -1, -2);

        // 水平 ProgressBar：随 WebChromeClient.onProgressChanged 实时刷新，100% 时隐藏
        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        screen.addView(progress, -1, Math.max(2, dp / 6));

        // 核心 WebView 占满剩余空间
        screen.addView(page, new LinearLayout.LayoutParams(-1, 0, 1));

        // 读取并白名单校验本地字号缩放比例，避免异常值导致排版失控
        int normal = page.getSettings().getTextZoom();
        int savedScale = sanitizeScale(prefs.getInt(KEY_SCALE, DEFAULT_SCALE));
        applyZoom(page, font, normal, savedScale);

        // 点击字号按钮弹出原生 PopupMenu，选定后立即缩放并写入 SharedPreferences
        font.setOnClickListener(v -> {
            PopupMenu menu = new PopupMenu(this, v);
            menu.getMenu().add(0, 100, 0, "跟随系统");
            menu.getMenu().add(0, 115, 1, "放大 15%");
            menu.getMenu().add(0, 130, 2, "放大 30%");
            menu.setOnMenuItemClickListener(new PopupMenu.OnMenuItemClickListener() {
                @Override
                public boolean onMenuItemClick(MenuItem item) {
                    int scale = sanitizeScale(item.getItemId());
                    applyZoom(page, font, normal, scale);
                    prefs.edit().putInt(KEY_SCALE, scale).apply();
                    return true;
                }
            });
            menu.show();
        });
        return screen;
    }

    private void applyZoom(WebView page, Button font, int normal, int scale) {
        page.getSettings().setTextZoom(Math.round(normal * scale / 100f));
        font.setText("字号 " + scale + "% ▾");
    }

    @Override
    protected void loading(int percent) {
        progress.setProgress(percent);
        progress.setVisibility(percent == 100 ? View.INVISIBLE : View.VISIBLE);
    }

    /** 读取工作台通过 Intent.putExtra("paper", id) 传入的试卷编号。 */
    @Override
    protected String path() {
        return super.path() + "&paper=" + getIntent().getIntExtra("paper", 0);
    }

    /** 系统返回键：WebView 无法回退时，规范回传 RESULT_OK 与默认标签 tab=0 给工作台。 */
    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (!goBackIfPossible()) {
            setResult(RESULT_OK, new Intent().putExtra("tab", 0));
            finish();
        }
    }
}

"""移动端 UI 与前端契约回归测试（隔离临时服务 + 零外网请求 + 高清截图）。"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.chdir(ROOT)

PREVIEW_DIR = ROOT / "preview"
PREVIEW_DIR.mkdir(exist_ok=True)
_env_artifact = os.environ.get("ZH_ARTIFACT_DIR", "").strip()
ARTIFACT_DIR = pathlib.Path(_env_artifact) if _env_artifact else None
if ARTIFACT_DIR:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

PORT = 18767
URL = f"http://127.0.0.1:{PORT}"
XSS_PAYLOAD = '<img src=x onerror="window.__xss=1">'
VIEWPORTS = [(360, 800), (390, 844), (430, 932)]
LANDSCAPE_VIEWPORTS = [(667, 375), (844, 390)]


def check_zoom_130(page, label, viewports=((360, 800), (390, 844))):
    orig = page.viewport_size
    page.evaluate("() => { document.documentElement.style.fontSize = '130%'; }")
    try:
        for w, h in viewports:
            page.set_viewport_size({"width": w, "height": h})
            wait_overflow_free(page, f"{label}@zoom130@{w}x{h}")
    finally:
        page.evaluate("() => { document.documentElement.style.fontSize = ''; }")
        if orig:
            page.set_viewport_size(orig)
            page.wait_for_timeout(100)

LONG_STEM_QS = [
    {
        "tag": "超长生命周期状态切换与进程重建知识点",
        "title": (
            "在 Android 移动应用开发场景中，当用户正在填写一份包含多道复杂表单项的在线测验页面，"
            "此时系统由于后台内存紧张触发配置变更与进程重建，并在恢复后重新绑定 ViewModel 与 "
            "SavedStateHandle。下列哪项关于生命周期回调顺序与状态持久化策略的描述最为准确？"
        ),
        "options": [
            "系统在销毁前会依次调用 onPause、onStop、onSaveInstanceState 与 onDestroy，重建后可通过 Bundle 恢复轻量级 UI 状态",
            "系统会直接跳过 onSaveInstanceState，仅在主线程中通过 static 全局变量保存所有 Activity 引用与表单草稿",
            "系统在任何屏幕旋转场景下均不会触发 Activity 重建，也不需要区分临时界面状态与持久化业务数据",
            "只要在清单文件中添加 INTERNET 权限，系统就会自动把全部页面输入框内容同步保存到本地 SQLite 数据库",
        ],
        "answer": 0,
        "why": "onSaveInstanceState 适合保存可序列化的轻量 UI 状态，配合重建时的恢复流程可避免表单进度丢失。",
    },
    {
        "tag": "跨页面 Intent 参数校验与安全导航",
        "title": (
            "从课程考试大厅跳转至具体试卷作答页时，如果目标 Activity 需要校验传入的试卷编号、"
            "用户会话状态以及是否来自原生 WebView 容器，下列哪种参数传递与校验方式最稳妥？"
        ),
        "options": [
            "使用显式 Intent 与 putExtra 传递受控编号，并在目标页校验范围、权限及默认值后再加载数据",
            "把明文密码与全部试题标准答案直接拼接到 URL 查询字符串里，通过隐式 Intent 广播给全系统",
            "依赖静态可变字段在页面之间传值，不对空值、越界编号或未登录状态做任何容错判断",
            "在 UI 点击事件回调中直接执行同步阻塞网络请求，等服务器返回后再构造页面布局",
        ],
        "answer": 0,
        "why": "显式 Intent 配合受控参数校验可以避免非法编号、越权访问和空值崩溃。",
    },
    {
        "tag": "网络线程切换与移动端离线容错",
        "title": (
            "在移动考场弱网或断网环境下，客户端请求服务端提交答案时可能出现超时、重复点击或"
            "非 JSON 错误响应。为了保证交互可靠性与零重复交卷，下列哪组做法最合理？"
        ),
        "options": [
            "禁用提交按钮并加在途锁、在本地保留草稿直到确认成功、对网络异常给出可读提示与重试入口",
            "允许用户在等待期间反复触发提交请求，无论是否收到成功响应都立即清空本地草稿",
            "把所有 HTTP 错误静默吞掉并在界面上伪造提交成功提示，避免打断当前操作流程",
            "直接在主线程使用无限循环阻塞等待网络恢复，直到拿到 JSON 响应才刷新按钮状态",
        ],
        "answer": 0,
        "why": "在途锁、草稿保留与真实错误提示能防止重复交卷并避免丢失用户作答。",
    },
]


def wait_server(timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{URL}/mode", timeout=1) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.15)
    raise RuntimeError("测试服务启动超时")


def wait_overflow_free(page, label):
    page.wait_for_timeout(140)
    sw, iw = page.evaluate("() => [document.body.scrollWidth, window.innerWidth]")
    assert sw <= iw, f"[{label}] 出现横向溢出: scrollWidth={sw} > innerWidth={iw}"


def check_viewports(page, label, viewports=VIEWPORTS):
    orig = page.viewport_size
    for w, h in viewports:
        page.set_viewport_size({"width": w, "height": h})
        wait_overflow_free(page, f"{label}@{w}x{h}")
    if orig:
        page.set_viewport_size(orig)
        page.wait_for_timeout(100)


def save_shot(page, filename):
    page.wait_for_timeout(200)
    assert page.evaluate("document.body.scrollWidth <= innerWidth"), f"截图前横向溢出: {filename}"
    p1 = PREVIEW_DIR / filename
    page.screenshot(path=str(p1), full_page=False, animations="allow")
    if ARTIFACT_DIR:
        (ARTIFACT_DIR / filename).write_bytes(p1.read_bytes())


def click_text(page, text):
    page.get_by_text(text, exact=True).first.click()


def login_demo(page, role_label):
    page.wait_for_selector(".form")
    click_text(page, role_label)
    click_text(page, "获取验证码")
    page.wait_for_function("document.getElementById('otp').value.length === 6")
    page.locator("#signin").click()
    page.wait_for_selector(".hero")


def logout_demo(page):
    click_text(page, "我的")
    click_text(page, "退出登录")
    page.wait_for_selector(".form")


def assert_no_xss(page, label):
    xss = page.evaluate("() => window.__xss")
    assert xss is None, f"[{label}] 检测到 XSS 执行: window.__xss={xss!r}"
    bad_img = page.locator("img[src='x']").count()
    assert bad_img == 0, f"[{label}] 检测到未转义的 <img> 标签"


def main():
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        env = dict(os.environ, EXAM_DB=os.path.join(td, "mobile.db"), EXAM_PORT=str(PORT))
        proc = subprocess.Popen(
            [sys.executable, "server.py", "--demo"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            wait_server()
            browser = pw.chromium.launch(channel="msedge")
            context = browser.new_context(
                viewport={"width": 390, "height": 844},
                device_scale_factor=2,
            )
            # 拦截所有非本机外部网络请求，确保零外网调用
            def guard_external(route):
                url = route.request.url
                if url.startswith("http://127.0.0.1:") or url.startswith("data:") or url.startswith("blob:"):
                    route.continue_()
                else:
                    route.abort()

            context.route("**/*", guard_external)

            page = context.new_page()
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            dialog_messages = []
            page.on("dialog", lambda d: (dialog_messages.append(d.message), d.accept()))

            # --- 1. 登录页多视口检查 ---
            page.goto(URL)
            page.wait_for_selector(".form")
            check_viewports(page, "login")

            # --- 2. 教师发布一份含超长题干/选项的试卷，并验收考情分析 ---
            login_demo(page, "教师")
            check_viewports(page, "teacher-hall")

            long_paper_res = page.evaluate(
                """async (qs) => {
                    const r = await fetch('/publish', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            title: '移动端超长题干与防重交卷验收测验',
                            grade: '软件工程一班',
                            start: 0,
                            qs
                        })
                    });
                    return {status: r.status, body: await r.json()};
                }""",
                LONG_STEM_QS,
            )
            assert long_paper_res["status"] == 200, f"发布长题干试卷失败: {long_paper_res}"
            long_paper_id = long_paper_res["body"]["id"]

            # Mock /analysis 验证 score === null 不计入平均分和 0-59 分段、未交卷筛选、知识点汇总与逐题正确率、null 作答
            def mock_analysis(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "rows": [
                                {"name": "演示学生甲", "score": 100, "stamp": "2026-12-26 10:00:00", "answers": [0, 0, 0]},
                                {"name": "演示学生乙", "score": 33, "stamp": "2026-12-26 10:05:00", "answers": [0, 1, None]},
                                {"name": "未交卷同学A", "score": None, "stamp": None},
                                {"name": "未交卷同学B", "score": None, "stamp": None},
                            ],
                            "qs": [
                                {
                                    "tag": "Activity 生命周期",
                                    "title": "这是一段用于验收教师端窄屏换行的较长题干文本，验证选项和正确率在 360px 宽度下不会横向溢出。",
                                    "options": ["选项一：保存轻量状态", "选项二：跳过保存", "选项三：清空数据", "选项四：忽略生命周期"],
                                    "answer": 0,
                                    "why": "只按已交卷人数统计平均分与正确率。",
                                },
                                {
                                    "tag": "Activity 生命周期",
                                    "title": "页面失去焦点即将暂停交互时，先进入哪个回调？",
                                    "options": ["onPause()", "onCreate()", "onRestart()", "onDestroy()"],
                                    "answer": 0,
                                    "why": "失去焦点时会先进入 onPause()。",
                                },
                                {
                                    "tag": "Intent 参数校验",
                                    "title": "跳转试卷页面时应如何校验传入编号？",
                                    "options": ["显式 Intent 并校验", "忽略校验", "写入 URL 密码", "直接阻塞主线程"],
                                    "answer": 0,
                                    "why": "校验编号与权限可防止越权访问。",
                                },
                            ],
                            "counts": [2, 1, 1],
                            "wrongCounts": [0, 1, 0],
                            "unansweredCounts": [0, 0, 1],
                            "endAt": int(time.time()) + 1800,
                            "expired": False,
                        },
                        ensure_ascii=False,
                    ),
                )

            page.route("**/analysis", mock_analysis)
            click_text(page, "考情分析")
            page.wait_for_selector(".ring")
            page.wait_for_timeout(1200)
            check_viewports(page, "teacher-analysis")
            check_viewports(page, "teacher-analysis-landscape", LANDSCAPE_VIEWPORTS)
            check_zoom_130(page, "teacher-analysis")

            body_teacher = page.inner_text("body")
            assert "知识点汇总" in body_teacher, "教师分析缺少知识点汇总区域"
            assert "逐题正确率" in body_teacher, "教师分析缺少逐题正确率标题"
            # 校验 wrongCounts / unansweredCounts 统计展示与逐题未作答行
            breakdowns = page.locator(".q-breakdown")
            assert breakdowns.count() == 3, f"逐题正确率应有 3 条 .q-breakdown，实际: {breakdowns.count()}"
            assert "正确 1 · 答错 0 · 未作答 1" in breakdowns.nth(2).inner_text(), (
                f"第 3 题正确/答错/未作答汇总不正确: {breakdowns.nth(2).inner_text()!r}"
            )
            page.locator("details", has_text="第 3 题").locator("summary").click()
            page.wait_for_timeout(100)
            unans_row = page.locator("details", has_text="第 3 题").locator(".q-unanswered-row")
            assert unans_row.count() == 1 and "未作答" in unans_row.inner_text() and "1人" in unans_row.inner_text(), (
                f"第 3 题缺少未作答统计行: {unans_row.inner_text() if unans_row.count() else 'MISSING'!r}"
            )
            topic_rows = page.locator(".topic-summary-row")
            assert topic_rows.count() == 2, f"知识点汇总应按 tag 去重为 2 行，实际: {topic_rows.count()}"
            assert "Activity 生命周期" in topic_rows.first.inner_text() and "2 题" in topic_rows.first.inner_text(), (
                f"Activity 生命周期汇总应显示 2 题，实际: {topic_rows.first.inner_text()!r}"
            )
            save_shot(page, "mobile-v2-analysis-390.png")

            dash_text = page.locator(".dash").inner_text()
            assert "67" in dash_text, f"平均分应严格为已交卷均值 67 分，实际: {dash_text!r}"
            assert "2 / 4" in dash_text, f"交卷/应考应为 2 / 4，实际: {dash_text!r}"
            band_0_59 = page.locator(".bars button").first.inner_text()
            assert band_0_59.strip().startswith("1"), f"0–59 分段不应包含未交卷学生(应为 1)，实际: {band_0_59!r}"

            # 校验教师名单中 answers[2] === null 显示“未作答”而非 undefined
            page.locator("#roster details", has_text="演示学生乙").locator("summary").click()
            page.wait_for_timeout(100)
            stu_b_text = page.locator("#roster details", has_text="演示学生乙").inner_text()
            assert "未作答" in stu_b_text and "undefined" not in stu_b_text, f"教师名单 null 作答显示异常: {stu_b_text!r}"

            # 点击“未交卷”筛选，验证只显示 2 名未交卷同学
            unsub_btn = page.get_by_role("button", name="未交卷").first
            if unsub_btn.count() == 0:
                unsub_btn = page.locator(".roster-chip", has_text="未交卷").first
            unsub_btn.click()
            page.wait_for_timeout(120)
            roster_text = page.locator("#roster").inner_text()
            assert "未交卷同学A" in roster_text and "未交卷同学B" in roster_text, f"未交卷筛选缺少学生: {roster_text!r}"
            assert "演示学生甲" not in roster_text and "演示学生乙" not in roster_text, f"未交卷筛选误含已交卷学生: {roster_text!r}"
            save_shot(page, "mobile-teacher-390.png")

            page.unroute("**/analysis", mock_analysis)

            # 教师 durationMinutes 发布校验：非法值拦截、留空省略字段、合法值携带 durationMinutes
            click_text(page, "出题")
            page.wait_for_selector("#duration")
            page.locator("#title").fill("时长校验测试卷")
            page.locator("#title").dispatch_event("input")
            click_text(page, "＋ 手动添加")
            page.wait_for_selector("text=单选题 1")
            page.evaluate(
                """() => {
                    draft[0] = {tag:'测试', title:'时长校验题', options:['A1','B1','C1','D1'], answer:0, why:'解析说明'};
                    editor();
                }"""
            )
            publish_calls = []

            def intercept_publish(route):
                publish_calls.append(route.request.post_data_json)
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps({"id": 999, "now": int(time.time()), "endAt": None}),
                )

            page.route("**/publish", intercept_publish)
            for bad_dur in ["0", "20000"]:
                page.locator("#duration").fill(bad_dur)
                page.locator("#duration").dispatch_event("input")
                click_text(page, "确认并发布 · 1 题")
                page.wait_for_timeout(120)
                assert len(publish_calls) == 0, f"非法时长 {bad_dur} 不应发出 POST /publish"

            # 留空发布：不应带 durationMinutes
            page.locator("#duration").fill("")
            page.locator("#duration").dispatch_event("input")
            click_text(page, "确认并发布 · 1 题")
            page.wait_for_timeout(200)
            assert len(publish_calls) == 1, f"留空时长发布失败: {publish_calls}"
            assert "durationMinutes" not in publish_calls[0] or publish_calls[0]["durationMinutes"] in (None, ""), (
                f"留空时长不应携带 durationMinutes: {publish_calls[0]}"
            )

            # 填合法值 45 发布：必须携带 durationMinutes=45
            click_text(page, "出题")
            page.wait_for_selector("#duration")
            page.evaluate(
                """() => {
                    paperTitle = '限时 45 分钟测试卷';
                    draft = [{tag:'测试', title:'限时题', options:['A1','B1','C1','D1'], answer:0, why:'解析说明'}];
                    editor();
                }"""
            )
            page.locator("#duration").fill("45")
            page.locator("#duration").dispatch_event("input")
            click_text(page, "确认并发布 · 1 题")
            page.wait_for_timeout(200)
            assert len(publish_calls) == 2 and publish_calls[1].get("durationMinutes") == 45, (
                f"合法时长应携带 durationMinutes=45: {publish_calls}"
            )
            page.unroute("**/publish", intercept_publish)
            logout_demo(page)

            # --- 3. 管理员 /state.setup 显示与隐藏契约 ---
            def make_setup_route(include_setup):
                def _handler(route):
                    resp = route.fetch()
                    data = resp.json()
                    if include_setup:
                        data["setup"] = {
                            "mailConfigured": True,
                            "teacherCount": 2,
                            "classCount": 2,
                        }
                    else:
                        data.pop("setup", None)
                    route.fulfill(
                        status=resp.status,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps(data, ensure_ascii=False),
                    )
                return _handler

            setup_on = make_setup_route(True)
            page.route("**/state", setup_on)
            login_demo(page, "管理员")
            check_viewports(page, "admin-setup")
            admin_body = page.inner_text("body")
            assert "未实测收信" in admin_body, f"管理员端应显示“未实测收信”提示: {admin_body[:400]!r}"
            assert "2" in admin_body and page.locator(".setup-grid").count() > 0, "管理员配置状态卡片未渲染"
            page.locator(".setup-grid").scroll_into_view_if_needed()
            page.wait_for_timeout(150)
            save_shot(page, "mobile-admin-setup-390.png")

            # 省略 setup 时必须彻底隐藏该卡片
            page.unroute("**/state", setup_on)
            setup_off = make_setup_route(False)
            page.route("**/state", setup_off)
            click_text(page, "刷新")
            page.wait_for_timeout(200)
            assert page.locator(".setup-grid").count() == 0, "未返回 setup 时应隐藏配置状态卡片"
            assert "未实测收信" not in page.inner_text("body"), "未返回 setup 时不应显示未实测收信文案"
            page.unroute("**/state", setup_off)
            logout_demo(page)

            # --- 4. 学生考试流程：超长题干换行、答题卡跳转、草稿恢复、隐藏底栏、防双击重复交卷 ---
            login_demo(page, "学生")
            check_viewports(page, "student-hall")

            # 打开刚刚发布的超长题干试卷
            page.evaluate(f"openPaper({long_paper_id}, true)")
            page.wait_for_selector(".choice")
            assert page.locator("nav:visible").count() == 0, "考试期间必须隐藏底部导航栏"
            check_viewports(page, "exam-long-stem")

            # 选择第 1 题答案，使用答题卡跳转到第 3 题，再跳回第 2 题
            page.locator(".choice").first.click()
            page.locator(".answer-btn", has_text="3").first.click()
            page.wait_for_timeout(120)
            assert "3 / 3" in page.inner_text("body"), "答题卡跳转第 3 题失败"
            page.locator(".answer-btn", has_text="2").first.click()
            page.wait_for_timeout(120)
            assert "2 / 3" in page.inner_text("body"), "答题卡跳转第 2 题失败"

            # 刷新页面验证草稿恢复（第 1 题已答，自动回到第 2 题）
            page.reload()
            page.wait_for_selector(".hero")
            page.evaluate(f"openPaper({long_paper_id}, true)")
            page.wait_for_selector(".choice")
            assert "2 / 3" in page.inner_text("body"), "刷新后草稿未能恢复至第 2 题"
            assert page.locator(".draft-banner").count() > 0, "草稿恢复后应显示草稿提示条 .draft-banner"
            save_shot(page, "mobile-exam-390.png")

            # 作答第 2、3 题并测试双击提交保护（拦截 POST /submit 并计数）
            page.locator(".choice").first.click()
            click_text(page, "下一题 →")
            page.locator(".choice").first.click()

            submit_count = []

            def intercept_submit(route):
                submit_count.append(route.request.url)
                time.sleep(0.35)
                resp = route.fetch()
                route.fulfill(
                    status=resp.status,
                    content_type="application/json; charset=utf-8",
                    body=resp.body(),
                )

            page.route("**/submit", intercept_submit)
            submit_btn = page.get_by_text("提交试卷", exact=True).first
            submit_btn.evaluate("el => { el.click(); el.click(); }")
            page.wait_for_selector("text=100 分")
            assert len(submit_count) == 1, f"防双击提交失败: POST /submit 实际发送 {len(submit_count)} 次"
            page.unroute("**/submit", intercept_submit)

            # --- 5. 知识图谱：拖拽不误触、长名称边界/不遮挡中心、刷新持久化、账号隔离、重置位置 ---
            click_text(page, "成绩复盘")
            page.wait_for_selector("#graph .node")
            check_viewports(page, "student-graph")

            # 记录初始焦点标题与非当前选中节点（第 2 个 node）
            node_idx = 1 if page.locator("#graph .node").count() > 1 else 0
            initial_focus = page.locator("#focus h3").inner_text().strip()
            target_node = page.locator("#graph .node").nth(node_idx)
            node_label = target_node.get_attribute("title") or target_node.inner_text().strip()
            assert node_label != initial_focus, "需要选取非当前焦点的节点验证拖拽不误触"

            b0 = target_node.bounding_box()
            sx, sy = b0["x"] + b0["width"] / 2, b0["y"] + b0["height"] / 2
            dx_move = -35 if sx > 220 else 45
            dy_move = 24
            page.mouse.move(sx, sy)
            page.mouse.down()
            page.mouse.move(sx + dx_move, sy + dy_move, steps=8)
            page.mouse.up()
            page.wait_for_timeout(150)

            b1 = target_node.bounding_box()
            moved_dist = ((b1["x"] - b0["x"]) ** 2 + (b1["y"] - b0["y"]) ** 2) ** 0.5
            assert moved_dist > 15, f"拖拽节点后位置变化过小: {moved_dist:.1f}px"
            after_drag_focus = page.locator("#focus h3").inner_text().strip()
            assert after_drag_focus == initial_focus, f"拖拽后误触切换了焦点: {initial_focus!r} -> {after_drag_focus!r}"

            # 验证从“学习此知识点”返回“成绩复盘”后，节点位置与焦点稳定无漂移
            click_text(page, "学习此知识点")
            page.wait_for_selector("text=复习讲义")
            click_text(page, "成绩复盘")
            page.wait_for_selector("#graph .node")
            b_return = page.locator("#graph .node").nth(node_idx).bounding_box()
            assert abs(b_return["x"] - b1["x"]) < 8 and abs(b_return["y"] - b1["y"]) < 8, (
                f"从学习空间返回复盘后图谱节点漂移: before={b1}, after={b_return}"
            )

            # 刷新页面验证位置持久化
            page.reload()
            page.wait_for_selector(".hero")
            click_text(page, "成绩复盘")
            page.wait_for_selector("#graph .node")
            b_reload = page.locator("#graph .node").nth(node_idx).bounding_box()
            assert abs(b_reload["x"] - b1["x"]) < 8 and abs(b_reload["y"] - b1["y"]) < 8, (
                f"刷新后图谱节点位置未持久化: before={b1}, after={b_reload}"
            )

            # 点击“重置位置”验证回到初始位置附近
            click_text(page, "重置位置")
            page.wait_for_timeout(160)
            b_reset = page.locator("#graph .node").nth(node_idx).bounding_box()
            assert abs(b_reset["x"] - b0["x"]) < 10 and abs(b_reset["y"] - b0["y"]) < 10, (
                f"重置位置后未回到初始坐标附近: orig={b0}, reset={b_reset}"
            )

            # 再次拖拽并切换到另一个学生账号验证隔离
            b_before_iso = page.locator("#graph .node").nth(node_idx).bounding_box()
            ix, iy = b_before_iso["x"] + b_before_iso["width"] / 2, b_before_iso["y"] + b_before_iso["height"] / 2
            page.mouse.move(ix, iy)
            page.mouse.down()
            page.mouse.move(ix + (45 if ix < 220 else -45), iy + 18, steps=8)
            page.mouse.up()
            page.wait_for_timeout(120)
            b_dragged_iso = page.locator("#graph .node").nth(node_idx).bounding_box()

            # 切换为另一位学生身份（mock /state.user，避免演示模式白名单限制），验证不继承前一账号的位置
            def mock_other_student(route):
                resp = route.fetch()
                data = resp.json()
                data["user"] = "demo1@dlmu.edu.cn"
                data["name"] = "同学 01"
                route.fulfill(
                    status=resp.status,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(data, ensure_ascii=False),
                )

            page.route("**/state", mock_other_student)
            page.reload()
            page.wait_for_selector(".hero")
            click_text(page, "成绩复盘")
            page.wait_for_selector("#graph .node")
            b_other = page.locator("#graph .node").nth(node_idx).bounding_box()
            assert abs(b_other["x"] - b0["x"]) < 10 and abs(b_other["y"] - b0["y"]) < 10, (
                f"切换学生账号后不应继承上一账号图谱位置: default={b0}, other={b_other}"
            )
            assert abs(b_other["x"] - b_dragged_iso["x"]) > 15 or abs(b_other["y"] - b_dragged_iso["y"]) > 10, (
                f"切换学生账号后位置仍停留在前一账号拖拽位置: dragged={b_dragged_iso}, other={b_other}"
            )
            graph_keys = page.evaluate(
                "() => Object.keys(localStorage).filter(k => k.startsWith('zh-graph-v1:'))"
            )
            assert any("student@dlmu.edu.cn" in k for k in graph_keys), f"缺少 student 图谱位置 key: {graph_keys}"
            assert not any("demo1@dlmu.edu.cn" in k for k in graph_keys), f"demo1 不应继承图谱位置 key: {graph_keys}"
            page.unroute("**/state", mock_other_student)
            page.reload()
            page.wait_for_selector(".hero")
            long_topics = [
                "Android Activity 生命周期与进程重建状态恢复",
                "Intent 显式隐式传参与跨组件安全校验策略",
                "SQLite 本地数据持久化与事务并发控制机制",
                "LinearLayout 与 ConstraintLayout 复杂嵌套排版",
                "移动端弱网重试与异步线程池调度优化",
                "WebView 原生桥接协议与前端 XSS 防护实践",
            ]

            def mock_long_study(route):
                groups = [
                    {
                        "tag": tag,
                        "items": [
                            {
                                "paper": 1,
                                "exam": "阶段测验",
                                "number": i + 1,
                                "choice": 1,
                                "q": {
                                    "tag": tag,
                                    "title": "模拟错题",
                                    "options": ["A", "B", "C", "D"],
                                    "answer": 0,
                                    "why": "演示长知识点名称防重叠与边界约束。",
                                },
                            }
                        ],
                    }
                    for i, tag in enumerate(long_topics)
                ]
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps({"groups": groups, "history": {}}, ensure_ascii=False),
                )

            page.route("**/study", mock_long_study)
            click_text(page, "成绩复盘")
            page.wait_for_selector("#graph .node")
            check_viewports(page, "graph-long-topics")

            # 在 390×844 下断言所有节点都在 #graph 容器边界内且不重叠中心 hub
            geometry = page.evaluate(
                """() => {
                    const g = document.getElementById('graph').getBoundingClientRect();
                    const hub = document.querySelector('#graph .hub').getBoundingClientRect();
                    const nodes = [...document.querySelectorAll('#graph .node')].map(el => {
                        const r = el.getBoundingClientRect();
                        return {
                            label: el.title,
                            left: r.left - g.left,
                            right: r.right - g.left,
                            top: r.top - g.top,
                            bottom: r.bottom - g.top,
                            gw: g.width,
                            gh: g.height,
                            distHub: Math.hypot((r.left + r.width/2) - (hub.left + hub.width/2), (r.top + r.height/2) - (hub.top + hub.height/2)),
                            minHubDist: (r.width + hub.width) / 2 * 0.85,
                        };
                    });
                    return nodes;
                }"""
            )
            for item in geometry:
                assert item["left"] >= -2 and item["right"] <= item["gw"] + 2, f"节点横向越界: {item}"
                assert item["top"] >= -2 and item["bottom"] <= item["gh"] + 2, f"节点纵向越界: {item}"
                assert item["distHub"] >= item["minHubDist"], f"节点遮挡中心枢纽: {item}"
            save_shot(page, "mobile-graph-390.png")
            page.unroute("**/study", mock_long_study)

            # --- 6. 学习空间 /lesson 错误重试、AI source 显示、XSS 防护 ---
            lesson_calls = []

            def mock_lesson(route):
                lesson_calls.append(route.request.post_data_json)
                if len(lesson_calls) == 1:
                    route.fulfill(
                        status=502,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps({"error": "模拟模型服务暂时不可用"}, ensure_ascii=False),
                    )
                else:
                    route.fulfill(
                        status=200,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps(
                            {
                                "lesson": {
                                    "lecture": f"这是讲义正文，含 XSS 测试 {XSS_PAYLOAD}",
                                    "diagnosis": f"诊断说明 {XSS_PAYLOAD}",
                                    "script": "开场｜复习重点分镜脚本",
                                    "source": "AI 生成 · 请核对",
                                    "branches": [
                                        {"label": "核心概念", "detail": f"分支详情 {XSS_PAYLOAD}"},
                                        {"label": "易错点", "detail": "注意区分生命周期回调顺序。"},
                                    ],
                                },
                                "hasTask": False,
                            },
                            ensure_ascii=False,
                        ),
                    )

            page.route("**/lesson", mock_lesson)
            click_text(page, "学习空间")
            page.locator(".topicCard").first.click()
            page.wait_for_selector(".status-error")
            assert "模拟模型服务暂时不可用" in page.inner_text("body"), "学习空间未展示真实后端错误"
            click_text(page, "重试")
            page.wait_for_selector("text=AI 生成 · 请核对")
            assert_no_xss(page, "lesson-xss")
            page.unroute("**/lesson", mock_lesson)

            # --- 7. 讲解视频 tab：首次创建需 confirm，查询不重建，全状态展示与仅 https:// video ---
            # 启用 models.video 以便展示视频按钮
            def mock_state_video(route):
                resp = route.fetch()
                data = resp.json()
                data["models"]["video"] = True
                route.fulfill(
                    status=resp.status,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(data, ensure_ascii=False),
                )

            page.route("**/state", mock_state_video)
            click_text(page, "学习空间")
            page.wait_for_selector(".topicCard")
            # 刷新 state 获取 models.video = true
            page.evaluate("refresh()")
            page.wait_for_timeout(120)

            def mock_lesson_for_video(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "lesson": {
                                "lecture": "讲义内容",
                                "script": "镜头 1｜回顾重点",
                                "source": "本地整理",
                                "branches": [{"label": "分支1", "detail": "说明1"}],
                            },
                            "hasTask": False,
                        },
                        ensure_ascii=False,
                    ),
                )

            page.route("**/lesson", mock_lesson_for_video)
            page.locator(".topicCard").first.click()
            page.wait_for_selector("text=讲解视频")
            click_text(page, "讲解视频")

            video_seq = [
                {"status": "submitted"},
                {"status": "queued"},
                {"status": "running"},
                {"status": "succeeded", "url": "http://insecure.local/bad.mp4"},
                {"status": "failed"},
                {"status": "expired"},
                {"status": "cancelled"},
                {"status": "succeeded", "url": "https://invalid.local/ok.mp4"},
            ]
            video_payloads = []

            def mock_video(route):
                body = route.request.post_data_json
                video_payloads.append(body)
                idx = min(len(video_payloads) - 1, len(video_seq) - 1)
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(video_seq[idx], ensure_ascii=False),
                )

            page.route("**/video", mock_video)
            dialog_messages.clear()

            # 第 1 次点击创建：必须弹 confirm 且 confirmed === true
            click_text(page, "使用 Seedance 生成视频")
            page.wait_for_selector("#movie")
            page.wait_for_timeout(100)
            assert any("火山方舟" in m or "费用" in m for m in dialog_messages), f"首次生成视频缺少费用确认框: {dialog_messages}"
            assert video_payloads[0].get("confirmed") is True, f"首次创建应传 confirmed:true: {video_payloads[0]}"
            assert "已提交" in page.locator("#movie").inner_text(), f"submitted 状态文案缺失: {page.locator('#movie').inner_text()!r}"

            # 后续查询：queued, running（必须 confirmed === false，且不弹 confirm）
            for expected_text in ["排队中", "生成中"]:
                d_before = len(dialog_messages)
                click_text(page, "查询视频进度")
                page.wait_for_timeout(100)
                assert len(dialog_messages) == d_before, "查询进度不应再次弹出确认框"
                assert video_payloads[-1].get("confirmed") is False, f"查询进度不应重建任务: {video_payloads[-1]}"
                assert expected_text in page.locator("#movie").inner_text(), f"状态文案缺失: {expected_text}"

            # http:// 不安全链接绝不能渲染 <video>
            click_text(page, "查询视频进度")
            page.wait_for_timeout(100)
            assert page.locator("#movie video").count() == 0, "非 https:// 的视频地址禁止渲染 <video>"

            # 重新模拟 hasTask=true 的状态流转校验 failed / expired / cancelled
            for expected_label in ["失败", "已过期", "取消"]:
                page.evaluate("resource.hasTask = true; material(1)")
                click_text(page, "查询视频进度")
                page.wait_for_timeout(100)
                movie_txt = page.locator("#movie").inner_text()
                assert expected_label in movie_txt, f"视频状态缺失 {expected_label!r}, 实际: {movie_txt!r}"

            # succeeded + https:// 渲染 <video>（通过 MutationObserver 在离线 onerror 替换前捕获实际挂载的 src）
            page.evaluate(
                """() => {
                    window.__mountedVideoSrcs = [];
                    const obs = new MutationObserver(muts => {
                        for (const m of muts) {
                            for (const node of m.addedNodes) {
                                if (node && node.tagName === 'VIDEO') {
                                    window.__mountedVideoSrcs.push(node.getAttribute('src') || node.src);
                                }
                            }
                        }
                    });
                    obs.observe(document.body, { childList: true, subtree: true });
                    window.__videoObs = obs;
                    resource.hasTask = true;
                    material(1);
                }"""
            )
            click_text(page, "查询视频进度")
            page.wait_for_function("window.__mountedVideoSrcs.length > 0")
            mounted_srcs = page.evaluate("() => { window.__videoObs.disconnect(); return window.__mountedVideoSrcs; }")
            assert mounted_srcs == ["https://invalid.local/ok.mp4"], f"video src 不匹配: {mounted_srcs!r}"
            # 验证离线视频加载失败时 onerror 能平滑降级显示错误卡片
            page.wait_for_selector("#movie .status-error")

            page.unroute("**/video", mock_video)
            page.unroute("**/lesson", mock_lesson_for_video)
            page.unroute("**/state", mock_state_video)

            # --- 8. 学衡 /tutor：loading / error / retry、XSS、speechSynthesis 缺失降级 ---
            tutor_calls = []

            def mock_tutor(route):
                tutor_calls.append(route.request.post_data_json)
                if len(tutor_calls) == 1:
                    route.fulfill(
                        status=502,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps({"error": "学衡接口模拟失败"}, ensure_ascii=False),
                    )
                else:
                    route.fulfill(
                        status=200,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps(
                            {"text": f"学衡解答正文 {XSS_PAYLOAD}"},
                            ensure_ascii=False,
                        ),
                    )

            page.route("**/tutor", mock_tutor)
            click_text(page, "学衡")
            page.wait_for_selector("#prompt")
            page.evaluate(
                """() => {
                    window.__sawActorThinking = false;
                    window.__sawTutorLoading = false;
                    const actor = document.getElementById('actor');
                    const resp = document.getElementById('response');
                    const obsA = new MutationObserver(() => {
                        if (actor.classList.contains('actor-thinking')) window.__sawActorThinking = true;
                    });
                    const obsR = new MutationObserver(() => {
                        if (resp.querySelector('.status-loading')) window.__sawTutorLoading = true;
                    });
                    obsA.observe(actor, { attributes: true, attributeFilter: ['class'] });
                    obsR.observe(resp, { childList: true, subtree: true });
                    window.__tutorObs = [obsA, obsR];
                }"""
            )
            page.locator("#prompt").fill("请说明 onCreate 与 onStart 的区别")
            page.locator("#askBtn").click()
            page.wait_for_selector("#response .status-error")
            saw_thinking, saw_loading = page.evaluate(
                "() => { window.__tutorObs.forEach(o => o.disconnect()); return [window.__sawActorThinking, window.__sawTutorLoading]; }"
            )
            assert saw_thinking, "请求 /tutor 期间应添加 .actor-thinking"
            assert saw_loading, "请求 /tutor 期间应展示 .status-loading 状态"
            assert "学衡接口模拟失败" in page.locator("#response").inner_text(), "学衡错误文案未显示"
            # 重试并校验重复相同问题及 XSS
            page.locator("#response").get_by_text("重试", exact=True).click()
            page.wait_for_selector("text=学衡解答正文")
            assert len(tutor_calls) == 2 and tutor_calls[1].get("message") == tutor_calls[0].get("message"), (
                f"重试未携带相同问题: {tutor_calls}"
            )
            assert_no_xss(page, "tutor-xss")
            page.locator("#prompt").fill("再举个例子")
            page.locator("#askBtn").click()
            page.wait_for_selector("#response.tutor-msg")
            assert tutor_calls[-1]["history"] == [[tutor_calls[0]["message"], f"学衡解答正文 {XSS_PAYLOAD}"]]
            assert page.locator(".student-msg:visible").count() == 2
            assert_no_xss(page, "tutor-history")

            # 移除 speechSynthesis，验证点击朗读降级且文本完整保留
            page.evaluate("delete window.speechSynthesis")
            click_text(page, "朗读 / 停止")
            page.wait_for_timeout(120)
            assert "学衡解答正文" in page.locator("#response").inner_text(), "缺少 speechSynthesis 时正文必须保留"
            page.unroute("**/tutor", mock_tutor)

            # --- 9. Android WebView native=1 协议链接跳转验证 ---
            native_page = context.new_page()
            native_page.set_default_timeout(5000)
            native_urls = []
            cdp = context.new_cdp_session(native_page)
            cdp.send("Page.enable")
            cdp.send("Network.enable")

            def record_nav(event):
                u = event.get("url") or event.get("request", {}).get("url", "")
                if u.startswith("examapp://"):
                    native_urls.append(u)

            cdp.on("Page.frameRequestedNavigation", record_nav)
            cdp.on("Network.requestWillBeSent", record_nav)
            native_page.on(
                "requestfailed",
                lambda req: native_urls.append(req.url) if req.url.startswith("examapp://") else None,
            )

            # 1) examapp://paper/<id>
            native_page.goto(f"{URL}/?native=1")
            native_page.wait_for_selector(".hero")
            native_page.evaluate(f"openPaper({long_paper_id})")
            native_page.wait_for_timeout(200)
            assert any(u == f"examapp://paper/{long_paper_id}" for u in native_urls), (
                f"未检测到 examapp://paper/{long_paper_id}，捕获到: {native_urls}"
            )

            # 2) examapp://home/0 (inPaper=true)
            native_page.goto(f"{URL}/?native=1&paper={long_paper_id}")
            native_page.wait_for_selector(".card")
            native_page.evaluate("go(0)")
            native_page.wait_for_timeout(200)
            assert any(u == "examapp://home/0" for u in native_urls), (
                f"未检测到 examapp://home/0，捕获到: {native_urls}"
            )

            # 3) examapp://logout
            native_page.goto(f"{URL}/?native=1")
            native_page.wait_for_selector(".hero")
            native_page.evaluate("login()")
            native_page.wait_for_timeout(200)
            assert any(u == "examapp://logout" for u in native_urls), (
                f"未检测到 examapp://logout，捕获到: {native_urls}"
            )
            native_page.close()

            # --- 10. Round 2 (feat/exam-v2) 契约验证：限时倒计时、/draft 同步/离线/锁定/截止、/submit 失败保草稿、null 作答 ---
            v2_page = context.new_page()
            v2_page.set_default_timeout(5000)
            v2_page.on("pageerror", lambda e: errors.append(f"v2 pageerror: {e}"))
            v2_page.on("dialog", lambda d: d.accept())
            v2_page.goto(URL)
            v2_page.wait_for_selector(".hero")

            # 10a) endAt 缺省/null 保持原不限时界面（无 .exam-timer）
            def mock_paper_untimed(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "qs": [
                                {"title": "不限时回归题", "options": ["选项A", "选项B", "选项C", "选项D"]},
                            ],
                            "now": int(time.time()),
                            "endAt": None,
                            "active": 1,
                            "expired": False,
                            "draft": None,
                        },
                        ensure_ascii=False,
                    ),
                )

            v2_page.route("**/paper", mock_paper_untimed)
            v2_page.evaluate("openPaper(901, true)")
            v2_page.wait_for_selector(".choice")
            assert v2_page.locator(".exam-timer").count() == 0, "endAt 为 null 时不应显示限时倒计时"
            v2_page.unroute("**/paper", mock_paper_untimed)

            # 10b) 限时考试 + /draft 已同步 -> 离线未同步 + 立即同步 -> /submit 失败不清除本机草稿
            timed_end = int(time.time()) + 240
            def mock_paper_timed(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "qs": [
                                {"title": "限时同步测试题 1（验证倒计时与草稿状态条在窄屏与 130% 字号下不溢出）", "options": ["正确选项 A", "选项 B", "选项 C", "选项 D"]},
                                {"title": "限时同步测试题 2", "options": ["选项 A", "选项 B", "选项 C", "选项 D"]},
                            ],
                            "now": int(time.time()),
                            "endAt": timed_end,
                            "active": 1,
                            "expired": False,
                            "draft": None,
                        },
                        ensure_ascii=False,
                    ),
                )

            draft_mode = {"ok": True, "calls": 0}
            def mock_draft(route):
                draft_mode["calls"] += 1
                if draft_mode["ok"]:
                    route.fulfill(
                        status=200,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps(
                            {
                                "saved": True,
                                "revision": draft_mode["calls"],
                                "updatedAt": int(time.time()),
                                "now": int(time.time()),
                                "endAt": timed_end,
                                "active": 1,
                                "expired": False,
                            },
                            ensure_ascii=False,
                        ),
                    )
                else:
                    route.fulfill(
                        status=502,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps({"error": "模拟离线保存失败"}, ensure_ascii=False),
                    )

            def mock_submit_fail(route):
                route.fulfill(
                    status=502,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps({"error": "交卷请求超时，请稍后查询最终状态"}, ensure_ascii=False),
                )

            v2_page.route("**/paper", mock_paper_timed)
            v2_page.route("**/draft", mock_draft)
            v2_page.route("**/submit", mock_submit_fail)

            v2_page.evaluate("openPaper(902, true)")
            v2_page.wait_for_selector(".exam-timer")
            check_viewports(v2_page, "exam-v2-timed")
            check_viewports(v2_page, "exam-v2-timed-landscape", LANDSCAPE_VIEWPORTS)
            check_zoom_130(v2_page, "exam-v2-timed")

            # 选择第 1 题 -> 等待防抖 /draft 返回已同步
            v2_page.locator(".choice").first.click()
            v2_page.wait_for_selector(".sync-ok")
            assert "已同步" in v2_page.locator(".sync-bar").inner_text(), "draft 返回 saved:true 后应显示已同步"
            save_shot(v2_page, "mobile-v2-timed-390.png")

            # 模拟离线失败 -> 显示未同步与“立即同步”重试按钮
            draft_mode["ok"] = False
            click_text(v2_page, "下一题 →")
            v2_page.wait_for_selector(".choice")
            v2_page.locator(".choice").first.click()
            v2_page.wait_for_selector(".sync-offline")
            assert "未同步" in v2_page.locator(".sync-bar").inner_text(), "draft 失败后应显示未同步"
            assert v2_page.get_by_text("立即同步", exact=True).count() >= 1, "draft 失败后应提供“立即同步”重试按钮"

            # 提交失败 -> localStorage 草稿绝不能清除
            draft_key_before = v2_page.evaluate("() => key()")
            local_before = v2_page.evaluate("(k) => localStorage.getItem(k)", draft_key_before)
            assert local_before is not None, "提交前应存在本机草稿"
            click_text(v2_page, "提交试卷")
            v2_page.wait_for_timeout(400)
            local_after = v2_page.evaluate("(k) => localStorage.getItem(k)", draft_key_before)
            assert local_after == local_before, "POST /submit 失败后禁止清除本机草稿"
            v2_page.unroute("**/submit", mock_submit_fail)
            v2_page.unroute("**/draft", mock_draft)
            v2_page.unroute("**/paper", mock_paper_timed)

            # 10c) active: 0, expired: false -> 临时关闭锁卷提示且禁用选项
            def mock_paper_closed(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "qs": [{"title": "临时关闭试卷", "options": ["A", "B", "C", "D"]}],
                            "now": int(time.time()),
                            "endAt": int(time.time()) + 600,
                            "active": 0,
                            "expired": False,
                            "draft": None,
                        },
                        ensure_ascii=False,
                    ),
                )

            v2_page.route("**/paper", mock_paper_closed)
            v2_page.evaluate("openPaper(903, true)")
            v2_page.wait_for_selector(".paused-card")
            assert "考试已暂停" in v2_page.inner_text("body"), "临时关闭试卷应显示专用考试已暂停页"
            assert "试卷加载失败" not in v2_page.inner_text("body"), "临时关闭试卷不应显示试卷加载失败"
            v2_page.unroute("**/paper", mock_paper_closed)

            # 10d-1) 已截止试卷打开时直接锁定且不死循环轮询
            expired_calls_static = []
            def mock_paper_already_expired(route):
                expired_calls_static.append(route.request.post_data_json)
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "qs": [{"tag": "生命周期", "title": "已截止试题", "options": ["A1", "B1", "C1", "D1"]}],
                            "now": int(time.time()),
                            "endAt": int(time.time()) - 10,
                            "active": 1,
                            "expired": True,
                            "draft": None,
                        },
                        ensure_ascii=False,
                    ),
                )

            v2_page.route("**/paper", mock_paper_already_expired)
            v2_page.evaluate("openPaper(904, true)")
            v2_page.wait_for_selector(".paused-card")
            assert "已截止" in v2_page.inner_text("body"), "已截止试卷应显示专用已截止页面"
            v2_page.wait_for_timeout(1200)
            assert len(expired_calls_static) == 1, f"已截止试卷不应死循环轮询 /paper: {len(expired_calls_static)}"
            v2_page.unroute("**/paper", mock_paper_already_expired)

            # 10d-2) 倒计时到点自动向服务端查询最终结果并展示 null 作答为“未作答”
            expired_calls = []
            def mock_paper_expired(route):
                expired_calls.append(route.request.post_data_json)
                if len(expired_calls) == 1:
                    route.fulfill(
                        status=200,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps(
                            {
                                "qs": [{"tag": "生命周期", "title": "即将截止试题", "options": ["A1", "B1", "C1", "D1"]}],
                                "now": int(time.time()),
                                "endAt": int(time.time()) + 2,
                                "active": 1,
                                "expired": False,
                                "draft": None,
                            },
                            ensure_ascii=False,
                        ),
                    )
                else:
                    route.fulfill(
                        status=200,
                        content_type="application/json; charset=utf-8",
                        body=json.dumps(
                            {
                                "qs": [{"tag": "生命周期", "title": "即将截止试题", "options": ["A1", "B1", "C1", "D1"], "answer": 0, "why": "解析"}],
                                "answers": [None],
                                "score": 0,
                                "wrong": 1,
                                "script": "",
                                "points": [],
                            },
                            ensure_ascii=False,
                        ),
                    )

            v2_page.route("**/paper", mock_paper_expired)
            v2_page.evaluate("openPaper(905, true)")
            v2_page.wait_for_selector("text=未作答", timeout=6000)
            review_txt = v2_page.inner_text("body")
            assert "未作答" in review_txt and "undefined" not in review_txt, f"学生复盘 null 作答显示异常: {review_txt[:300]!r}"
            assert len(expired_calls) >= 2, f"倒计时到点后应重新查询服务端最终结果，实际调用: {len(expired_calls)}"
            v2_page.unroute("**/paper", mock_paper_expired)

            # 10e) 学习空间关联错题 choice: null 显示“未作答”
            def mock_study_null_choice(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "groups": [
                                {
                                    "tag": "未作答测试知识点",
                                    "items": [
                                        {
                                            "paper": 1,
                                            "exam": "限时测验",
                                            "number": 1,
                                            "choice": None,
                                            "q": {"tag": "未作答测试知识点", "title": "漏做题目", "options": ["A1", "B1", "C1", "D1"], "answer": 0, "why": "演示 null choice"},
                                        }
                                    ],
                                }
                            ],
                            "history": {},
                        },
                        ensure_ascii=False,
                    ),
                )

            def mock_lesson_null_choice(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "lesson": {
                                "lecture": "复习讲义示例",
                                "script": "分镜脚本示例",
                                "source": "本地整理",
                                "branches": [{"label": "分支1", "detail": "说明1"}],
                            },
                            "hasTask": False,
                        },
                        ensure_ascii=False,
                    ),
                )

            v2_page.route("**/study", mock_study_null_choice)
            v2_page.route("**/lesson", mock_lesson_null_choice)
            click_text(v2_page, "学习空间")
            v2_page.locator(".topicCard").first.click()
            v2_page.wait_for_selector("text=复习讲义")
            v2_page.locator("details summary").first.click()
            v2_page.wait_for_timeout(100)
            space_txt = v2_page.inner_text("body")
            assert "作答\u3000未作答" in space_txt, f"学习空间 null choice 应显示“作答　未作答”: {space_txt[:400]!r}"
            assert "误选\u3000未作答" not in space_txt, f"学习空间 null choice 不应显示“误选　未作答”: {space_txt[:400]!r}"
            assert "undefined" not in space_txt, f"学习空间 null choice 出现 undefined: {space_txt[:300]!r}"
            v2_page.unroute("**/lesson", mock_lesson_null_choice)
            v2_page.unroute("**/study", mock_study_null_choice)

            # 10f) Round 2.1 对齐：首次限时全 null revision:0 草稿提示 + 不覆盖本地草稿 + 允许含 null/全 null 正式交卷
            v2_dialogs = []
            # 新开独立页面以便精确捕获 confirm 文案
            v21_page = context.new_page()
            v21_page.set_default_timeout(5000)
            v21_page.on("pageerror", lambda e: errors.append(f"v21 pageerror: {e}"))
            v21_page.on("dialog", lambda d: (v2_dialogs.append(d.message), d.accept()))
            v21_page.goto(URL)
            v21_page.wait_for_selector(".hero")

            timed_end_21 = int(time.time()) + 600
            def mock_paper_auto_null_draft(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps(
                        {
                            "qs": [
                                {"title": "对齐题 1（全空草稿与未答交卷）", "options": ["选项 A", "选项 B", "选项 C", "选项 D"]},
                                {"title": "对齐题 2（允许部分或全部未作答交卷）", "options": ["选项 A", "选项 B", "选项 C", "选项 D"]},
                            ],
                            "now": int(time.time()),
                            "endAt": timed_end_21,
                            "active": 1,
                            "expired": False,
                            "draft": {"answers": [None, None], "revision": 0, "updatedAt": int(time.time())},
                        },
                        ensure_ascii=False,
                    ),
                )

            submitted_payloads = []
            def mock_submit_capture(route):
                submitted_payloads.append(route.request.post_data_json)
                route.fulfill(status=200, content_type="application/json; charset=utf-8", body="{}")

            v21_page.route("**/paper", mock_paper_auto_null_draft)
            v21_page.evaluate("openPaper(910, true)")
            v21_page.wait_for_selector(".sync-bar")
            sync_txt = v21_page.locator(".sync-bar").inner_text()
            assert "已进入限时作答，选择后自动同步" in sync_txt, f"全 null revision:0 草稿提示异常: {sync_txt!r}"
            assert "已从云端恢复草稿" not in sync_txt and "已与云端保持同步" not in sync_txt, (
                f"全 null revision:0 草稿不应误报已恢复/已同步: {sync_txt!r}"
            )
            check_viewports(v21_page, "exam-v21-auto-draft")
            check_viewports(v21_page, "exam-v21-auto-draft-landscape", LANDSCAPE_VIEWPORTS)
            check_zoom_130(v21_page, "exam-v21-auto-draft")

            # 验证全 null revision:0 不会覆盖非空本地草稿
            v21_page.evaluate(
                """() => {
                    const k = key();
                    localStorage.setItem(k, JSON.stringify([1, null]));
                }"""
            )
            v21_page.evaluate("openPaper(910, true)")
            v21_page.wait_for_selector(".choice")
            kept_local = v21_page.evaluate("() => A")
            assert kept_local == [1, None], f"全 null revision:0 不应覆盖非空本地草稿: {kept_local!r}"

            # 1) 部分未作答（1 题未答）交卷：确认文案含“还有 1 道题未作答，未答题不得分”，请求含 null
            v21_page.route("**/submit", mock_submit_capture)
            v21_page.evaluate("index = 1; question()")
            v21_page.wait_for_selector("text=提交试卷")
            v2_dialogs.clear()
            click_text(v21_page, "提交试卷")
            v21_page.wait_for_timeout(350)
            assert any("还有 1 道题未作答，未答题不得分" in m for m in v2_dialogs), (
                f"部分未作答交卷缺少确认提示: {v2_dialogs!r}"
            )
            assert len(submitted_payloads) == 1 and submitted_payloads[0].get("answers") == [1, None], (
                f"部分未作答 POST /submit 载荷不符: {submitted_payloads!r}"
            )
            assert type(submitted_payloads[0].get("revision")) is int and submitted_payloads[0]["revision"] >= 0, (
                f"POST /submit 缺少非负整数 revision: {submitted_payloads[0]!r}"
            )

            # 2) 全部未作答（[null, null]）正式交卷：确认文案含“还有 2 道题未作答，未答题不得分”，请求允许全 null
            v21_page.evaluate("openPaper(911, true)")
            v21_page.wait_for_selector(".choice")
            v21_page.evaluate("index = 1; question()")
            v21_page.wait_for_selector("text=提交试卷")
            v2_dialogs.clear()
            click_text(v21_page, "提交试卷")
            v21_page.wait_for_timeout(350)
            assert any("还有 2 道题未作答，未答题不得分" in m for m in v2_dialogs), (
                f"全空交卷缺少确认提示: {v2_dialogs!r}"
            )
            assert len(submitted_payloads) == 2 and submitted_payloads[1].get("answers") == [None, None], (
                f"全空正式交卷 POST /submit 载荷不符: {submitted_payloads!r}"
            )
            assert type(submitted_payloads[1].get("revision")) is int and submitted_payloads[1]["revision"] >= 0, (
                f"全空 POST /submit 缺少非负整数 revision: {submitted_payloads[1]!r}"
            )
            v21_page.unroute("**/submit", mock_submit_capture)
            v21_page.unroute("**/paper", mock_paper_auto_null_draft)
            v21_page.close()
            v2_page.close()

            # --- 11. Round 3 联调修复验证：revision、跨设备 DRAFT_CONFLICT、在途等待、EXAM_PAUSED、四项复盘、视频 creating/unknown/failed ---
            r3_page = context.new_page()
            r3_page.set_default_timeout(5000)
            r3_page.on("pageerror", lambda e: errors.append(f"r3 pageerror: {e}"))
            r3_dialogs = []
            r3_dialog_accept = {"val": True}
            r3_page.on("dialog", lambda d: (r3_dialogs.append(d.message), d.accept() if r3_dialog_accept["val"] else d.dismiss()))
            r3_page.goto(URL)
            r3_page.wait_for_selector(".hero")

            # 11a) 在途 /draft + 立即交卷等待同步完成并携带最新 revision
            r3_end = int(time.time()) + 600
            r3_submit_payloads = []
            def mock_r3_paper_inflight(route):
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps({
                        "qs": [{"title": "在途同步题", "options": ["A", "B", "C", "D"]}],
                        "now": int(time.time()), "endAt": r3_end, "active": 1, "expired": False,
                        "draft": {"answers": [None], "revision": 0, "updatedAt": int(time.time())},
                    }, ensure_ascii=False),
                )
            def mock_r3_submit_ok(route):
                r3_submit_payloads.append(route.request.post_data_json)
                route.fulfill(status=200, content_type="application/json; charset=utf-8", body="{}")

            r3_page.route("**/paper", mock_r3_paper_inflight)
            r3_page.route("**/submit", mock_r3_submit_ok)
            r3_page.evaluate("openPaper(930, true)")
            r3_page.wait_for_selector(".choice")
            # 在浏览器端注入一次 250ms 异步延迟的 fetch('/draft')，验证 submitExam 等待在途 Promise 并提交 revision=3
            r3_page.evaluate("""() => {
                const origFetch = window.fetch.bind(window);
                window.__draftReqRevs = [];
                window.fetch = async (url, init) => {
                    if (String(url).endsWith('/draft')) {
                        const body = JSON.parse(init.body || '{}');
                        window.__draftReqRevs.push(body.revision);
                        await new Promise(r => setTimeout(r, 250));
                        return new Response(JSON.stringify({
                            saved: true, revision: 3, updatedAt: Math.floor(Date.now()/1000),
                            now: Math.floor(Date.now()/1000), endAt: R.endAt, active: 1, expired: false
                        }), {status: 200, headers: {'Content-Type': 'application/json'}});
                    }
                    return origFetch(url, init);
                };
                window.__restoreFetch = () => { window.fetch = origFetch; };
            }""")
            r3_page.locator(".choice").nth(1).click()
            r3_page.evaluate("submitExam($('submitExamBtn'))")
            r3_page.wait_for_timeout(550)
            assert len(r3_submit_payloads) == 1, f"在途等待交卷应发送 1 次 POST /submit: {r3_submit_payloads}"
            assert r3_submit_payloads[0].get("revision") == 3, (
                f"submitExam 未等待在途 /draft 确认后的 revision=3: {r3_submit_payloads[0]}"
            )
            r3_page.evaluate("window.__restoreFetch && window.__restoreFetch()")
            r3_page.unroute("**/submit", mock_r3_submit_ok)
            r3_page.unroute("**/paper", mock_r3_paper_inflight)

            # 11b) 跨设备 DRAFT_CONFLICT（/draft + /submit）：差异展开/收起、禁止交卷、使用云端答案、保留本机需 confirm
            r3_cloud_ans = [2, 0]
            r3_draft_calls = []
            def mock_r3_paper_conflict(route):
                call_idx = getattr(mock_r3_paper_conflict, "n", 0)
                mock_r3_paper_conflict.n = call_idx + 1
                cloud_rev = 0 if call_idx == 0 else 2
                cloud_a = [None, None] if call_idx == 0 else r3_cloud_ans
                route.fulfill(
                    status=200, content_type="application/json; charset=utf-8",
                    body=json.dumps({
                        "qs": [
                            {"title": "冲突测试题 1", "options": ["A1", "B1", "C1", "D1"]},
                            {"title": "冲突测试题 2", "options": ["A2", "B2", "C2", "D2"]},
                        ],
                        "now": int(time.time()), "endAt": r3_end, "active": 1, "expired": False,
                        "draft": {"answers": cloud_a, "revision": cloud_rev, "updatedAt": int(time.time())},
                    }, ensure_ascii=False),
                )
            def mock_r3_draft_conflict(route):
                body = route.request.post_data_json
                r3_draft_calls.append(body)
                if body.get("revision") == 2:
                    route.fulfill(
                        status=200, content_type="application/json; charset=utf-8",
                        body=json.dumps({
                            "saved": True, "revision": 3, "updatedAt": int(time.time()),
                            "now": int(time.time()), "endAt": r3_end, "active": 1, "expired": False,
                        }, ensure_ascii=False),
                    )
                else:
                    route.fulfill(
                        status=400, content_type="application/json; charset=utf-8",
                        body=json.dumps({"error": "草稿已在其他设备更新，请核对差异", "code": "DRAFT_CONFLICT", "revision": 2}, ensure_ascii=False),
                    )

            r3_page.route("**/paper", mock_r3_paper_conflict)
            r3_page.route("**/draft", mock_r3_draft_conflict)
            r3_page.evaluate("openPaper(931, true)")
            r3_page.wait_for_selector(".choice")
            r3_page.locator(".choice").first.click()
            r3_page.wait_for_selector("#conflictCard")
            # 重新打开同一试卷时，必须先处理两份不同的草稿，禁止静默覆盖。
            before_reopen = len(r3_draft_calls)
            r3_page.evaluate("openPaper(931, true)")
            r3_page.wait_for_selector("#conflictCard")
            r3_page.evaluate("submitExam()")
            assert len(r3_draft_calls) == before_reopen
            assert r3_page.evaluate("draftConflict.cloudAnswers") == r3_cloud_ans
            check_viewports(r3_page, "conflict-card")
            check_viewports(r3_page, "conflict-card-landscape", LANDSCAPE_VIEWPORTS)
            check_zoom_130(r3_page, "conflict-card")

            assert r3_page.locator(".conflict-diff").count() == 1, "冲突卡片应默认展示差异"
            click_text(r3_page, "收起差异")
            r3_page.wait_for_timeout(80)
            assert r3_page.locator(".conflict-diff").count() == 0, "收起差异后应隐藏 .conflict-diff"
            click_text(r3_page, "查看差异")
            r3_page.wait_for_selector(".conflict-diff")
            r3_page.evaluate("index = 1; question()")
            r3_page.wait_for_selector("#submitExamBtn")
            assert r3_page.locator("#submitExamBtn").is_disabled(), "未解决冲突时交卷按钮必须禁用"

            # 测试“保留本机并覆盖云端”：取消 confirm 不得发起覆盖请求；确认后携带 cloudRevision=2 覆盖
            r3_dialogs.clear()
            r3_dialog_accept["val"] = False
            calls_before_keep = len(r3_draft_calls)
            click_text(r3_page, "保留本机并覆盖云端")
            r3_page.wait_for_timeout(150)
            assert any("覆盖" in m for m in r3_dialogs), f"保留本机覆盖云端缺少确认弹窗: {r3_dialogs}"
            assert len(r3_draft_calls) == calls_before_keep, "取消 confirm 后不得静默覆盖云端草稿"

            r3_dialog_accept["val"] = True
            click_text(r3_page, "保留本机并覆盖云端")
            r3_page.wait_for_timeout(200)
            assert r3_page.locator("#conflictCard").count() == 0, "确认覆盖成功后应退出冲突卡片"
            assert r3_draft_calls[-1].get("revision") == 2, f"覆盖请求应携带 cloudRevision=2: {r3_draft_calls[-1]}"

            # 再测“/submit 返回 DRAFT_CONFLICT -> 使用云端答案 -> 更新 revision -> 交卷成功”
            r3_sub_conflict = []
            def mock_r3_submit_conflict(route):
                body = route.request.post_data_json
                r3_sub_conflict.append(body)
                if len(r3_sub_conflict) == 1:
                    route.fulfill(
                        status=400, content_type="application/json; charset=utf-8",
                        body=json.dumps({"error": "交卷时检测到草稿冲突", "code": "DRAFT_CONFLICT", "revision": 2}, ensure_ascii=False),
                    )
                else:
                    route.fulfill(status=200, content_type="application/json; charset=utf-8", body="{}")

            r3_page.route("**/submit", mock_r3_submit_conflict)
            r3_page.evaluate("index = 1; question()")
            click_text(r3_page, "提交试卷")
            r3_page.wait_for_selector("#conflictCard")
            click_text(r3_page, "使用云端答案")
            r3_page.wait_for_timeout(150)
            assert r3_page.evaluate("() => A") == r3_cloud_ans, "使用云端答案后未采用云端作答"
            assert r3_page.evaluate("() => draftRevision") == 2, "使用云端答案后未同步 cloudRevision"
            r3_page.evaluate("index = 1; question()")
            click_text(r3_page, "提交试卷")
            r3_page.wait_for_timeout(250)
            assert len(r3_sub_conflict) == 2 and r3_sub_conflict[1].get("revision") == 2, (
                f"采用云端后交卷应携带 revision=2: {r3_sub_conflict}"
            )
            r3_page.unroute("**/submit", mock_r3_submit_conflict)
            r3_page.unroute("**/draft", mock_r3_draft_conflict)
            r3_page.unroute("**/paper", mock_r3_paper_conflict)

            # 11c) EXAM_PAUSED：打开返回暂停状态码 -> 专用“考试已暂停”页（非“试卷加载失败”），点击“查询最新状态”恢复
            paused_state = {"active": 0}
            def mock_r3_paper_paused(route):
                if not paused_state["active"]:
                    route.fulfill(
                        status=400, content_type="application/json; charset=utf-8",
                        body=json.dumps({"error": "考试已暂停", "code": "EXAM_PAUSED", "endAt": r3_end, "now": int(time.time())}, ensure_ascii=False),
                    )
                else:
                    route.fulfill(
                        status=200, content_type="application/json; charset=utf-8",
                        body=json.dumps({
                            "qs": [{"title": "恢复后的试题", "options": ["A", "B", "C", "D"]}],
                            "now": int(time.time()), "endAt": r3_end, "active": 1, "expired": False,
                            "draft": {"answers": [1], "revision": 4, "updatedAt": int(time.time())},
                        }, ensure_ascii=False),
                    )
            state_checks = []
            def mock_r3_state_paused(route):
                resp = route.fetch()
                data = resp.json()
                state_checks.append(1)
                data["papers"] = [
                    {"id": 932, "title": "暂停恢复测验", "active": paused_state["active"], "start": 0, "endAt": r3_end, "expired": False, "grade": "软件工程一班", "count": 1, "result": None, "submitted": 0}
                ]
                route.fulfill(status=resp.status, content_type="application/json; charset=utf-8", body=json.dumps(data, ensure_ascii=False))

            r3_page.route("**/paper", mock_r3_paper_paused)
            r3_page.route("**/state", mock_r3_state_paused)
            r3_page.evaluate("openPaper(932, true)")
            r3_page.wait_for_selector(".paused-card")
            paused_txt = r3_page.inner_text("body")
            assert "考试已暂停" in paused_txt and "试卷加载失败" not in paused_txt, f"暂停页面文案异常: {paused_txt[:300]!r}"
            check_viewports(r3_page, "paused-card")
            check_viewports(r3_page, "paused-card-landscape", LANDSCAPE_VIEWPORTS)
            check_zoom_130(r3_page, "paused-card")

            paused_state["active"] = 1
            click_text(r3_page, "查询最新状态")
            r3_page.wait_for_selector(".choice")
            assert len(state_checks) >= 1, "查询最新状态应调用 POST /state"
            assert r3_page.evaluate("() => A") == [1], "恢复后应还原云端草稿答案"
            r3_page.unroute("**/state", mock_r3_state_paused)
            r3_page.unroute("**/paper", mock_r3_paper_paused)

            # 11d) 学生复盘 4 项独立统计（1 正确、1 错误、2 未作答）
            def mock_r3_review_4stats(route):
                route.fulfill(
                    status=200, content_type="application/json; charset=utf-8",
                    body=json.dumps({
                        "qs": [
                            {"tag": "T1", "title": "题1", "options": ["A", "B", "C", "D"], "answer": 0, "why": "解析1"},
                            {"tag": "T2", "title": "题2", "options": ["A", "B", "C", "D"], "answer": 1, "why": "解析2"},
                            {"tag": "T3", "title": "题3", "options": ["A", "B", "C", "D"], "answer": 2, "why": "解析3"},
                            {"tag": "T4", "title": "题4", "options": ["A", "B", "C", "D"], "answer": 3, "why": "解析4"},
                        ],
                        "answers": [0, 0, None, None],
                        "score": 25,
                        "wrong": 3,
                        "script": "", "points": [],
                    }, ensure_ascii=False),
                )
            r3_page.route("**/paper", mock_r3_review_4stats)
            r3_page.evaluate("openPaper(933, true)")
            r3_page.wait_for_selector(".stats.stats-4")
            check_viewports(r3_page, "review-stats-4")
            check_zoom_130(r3_page, "review-stats-4")
            stats_txt = r3_page.locator(".stats.stats-4").inner_text()
            for token in ["成绩", "25 分", "正确", "1 题", "错误", "未作答", "2 题"]:
                assert token in stats_txt, f"四项复盘统计缺少 {token!r}: {stats_txt!r}"
            assert r3_page.get_by_text("重做本次错题", exact=True).count() == 1, "含错误与未作答时应保留重做本次错题按钮"
            r3_page.unroute("**/paper", mock_r3_review_4stats)

            # 11e) 视频状态 creating / unknown (VIDEO_CREATE_UNKNOWN 禁用按钮) / failed (VIDEO_CREATE_FAILED 允许重试)
            def mock_r3_state_vid(route):
                resp = route.fetch()
                data = resp.json()
                data["models"]["video"] = True
                route.fulfill(status=resp.status, content_type="application/json; charset=utf-8", body=json.dumps(data, ensure_ascii=False))
            def mock_r3_lesson_vid(route):
                route.fulfill(
                    status=200, content_type="application/json; charset=utf-8",
                    body=json.dumps({
                        "lesson": {"lecture": "讲义", "script": "脚本", "source": "本地整理", "branches": [{"label": "分支", "detail": "说明"}]},
                        "hasTask": False,
                    }, ensure_ascii=False),
                )
            r3_vid_seq = [
                (200, {"status": "creating", "message": "任务创建中，请稍候"}),
                (502, {"status": "unknown", "code": "VIDEO_CREATE_UNKNOWN", "message": "创建结果不确定，禁止重复创建以免重复计费"}),
                (502, {"status": "failed", "code": "VIDEO_CREATE_FAILED", "message": "任务创建明确失败，可重新确认"}),
            ]
            r3_vid_idx = {"i": 0}
            def mock_r3_video(route):
                code, payload = r3_vid_seq[min(r3_vid_idx["i"], len(r3_vid_seq) - 1)]
                r3_vid_idx["i"] += 1
                route.fulfill(status=code, content_type="application/json; charset=utf-8", body=json.dumps(payload, ensure_ascii=False))

            r3_page.route("**/state", mock_r3_state_vid)
            r3_page.route("**/lesson", mock_r3_lesson_vid)
            r3_page.route("**/video", mock_r3_video)
            r3_page.evaluate("refresh()")
            r3_page.wait_for_timeout(120)
            click_text(r3_page, "学习空间")
            r3_page.locator(".topicCard").first.click()
            r3_page.wait_for_selector("text=讲解视频")
            click_text(r3_page, "讲解视频")

            # creating
            click_text(r3_page, "使用 Seedance 生成视频")
            r3_page.wait_for_selector("#movie")
            assert "查询创建进度" in r3_page.locator("#movieBtn").inner_text(), "creating 状态按钮应提示查询创建进度"
            # unknown -> VIDEO_CREATE_UNKNOWN 展示 warning 并禁用重复创建按钮
            r3_page.locator("#movieBtn").click()
            r3_page.wait_for_selector(".video-warn-box")
            assert r3_page.locator("#movieBtn").is_disabled(), "unknown/VIDEO_CREATE_UNKNOWN 时必须禁用重复创建按钮"
            # failed -> 通过真实 /video 返回 VIDEO_CREATE_FAILED 验证允许重新发起确认
            r3_page.evaluate("resource.hasTask=false; resource.taskStatus=''; videoState=null; material(1);")
            click_text(r3_page, "使用 Seedance 生成视频")
            r3_page.wait_for_selector("#movie")
            r3_page.wait_for_timeout(120)
            assert "使用 Seedance 生成视频" in r3_page.locator("#movieBtn").inner_text(), "VIDEO_CREATE_FAILED 后按钮应恢复为重新生成"
            assert not r3_page.locator("#movieBtn").is_disabled(), "VIDEO_CREATE_FAILED 后应允许重新点击确认生成"

            r3_page.unroute("**/video", mock_r3_video)
            r3_page.unroute("**/lesson", mock_r3_lesson_vid)
            r3_page.unroute("**/state", mock_r3_state_vid)
            r3_page.close()

            # 12. Round 4 (`feat/yang-ui-v3`): /mentor.html、首页重构、学衡多会话聊天/Markdown/Abort/重生成/滚底/跨账号隔离、媒体截图与录屏
            # 12a) /mentor.html 独立 3D 动作预览页
            mentor_page = context.new_page()
            mentor_page.set_default_timeout(5000)
            mentor_page.on("pageerror", lambda e: errors.append(f"mentor pageerror: {e}"))
            mentor_page.goto(f"{URL}/mentor.html")
            mentor_page.wait_for_selector("#actor")
            mentor_page.wait_for_timeout(500)
            mentor_btns = mentor_page.locator("nav button")
            assert mentor_btns.count() == 4, f"/mentor.html 应有 4 个动作按钮，实际: {mentor_btns.count()}"
            for idx_b in range(4):
                mentor_btns.nth(idx_b).click()
                mentor_page.wait_for_timeout(120)
                assert mentor_btns.nth(idx_b).get_attribute("aria-pressed") == "true", f"/mentor.html 按钮 {idx_b} 未切换 aria-pressed"
            mentor_btns.nth(0).click()
            mentor_page.wait_for_timeout(180)
            check_viewports(mentor_page, "mentor-preview", [(360, 800), (390, 844), (430, 932), (1280, 800)])
            mentor_page.set_viewport_size({"width": 390, "height": 844})
            mentor_page.wait_for_timeout(200)
            save_shot(mentor_page, "v3-mentor-preview.png")
            mentor_page.close()

            # 12b) 考试大厅首页重构（首屏 .hero-focus、唯一主按钮、草稿继续作答徽章、.recent-card 快捷复盘）
            hall_page = context.new_page()
            hall_page.set_default_timeout(5000)
            hall_page.on("pageerror", lambda e: errors.append(f"hall pageerror: {e}"))
            hall_page.on("dialog", lambda d: d.accept())
            hall_page.goto(URL)
            hall_page.wait_for_selector(".hero.hero-focus")
            check_viewports(hall_page, "v3-hall", [(360, 800), (390, 844), (430, 932), (667, 375), (844, 390), (1280, 800)])
            check_zoom_130(hall_page, "v3-hall")
            assert hall_page.locator(".hero-focus .hero-cta").count() == 1, "首页 .hero-focus 应突出显示唯一主按钮"
            assert hall_page.locator(".recent-card").count() == 1, "已有已交卷记录时首页应显示 .recent-card 最近成绩快捷复盘"
            assert "复盘错题" in hall_page.locator(".recent-card").inner_text() and "问学衡" in hall_page.locator(".recent-card").inner_text(), (
                "最近成绩快捷卡缺少复盘错题/问学衡入口"
            )
            hall_page.set_viewport_size({"width": 390, "height": 844})
            hall_page.wait_for_timeout(200)
            save_shot(hall_page, "v3-mobile-hall-390.png")
            hall_page.set_viewport_size({"width": 1280, "height": 800})
            hall_page.wait_for_timeout(200)
            save_shot(hall_page, "v3-desktop-hall-1280.png")

            # 验证存在本地草稿时，首页自动提示“继续作答”与草稿徽章
            hall_page.set_viewport_size({"width": 390, "height": 844})
            hall_page.evaluate(
                """() => {
                    const p = S.papers.find(x => !x.result && x.active && x.start <= now());
                    if (p) localStorage.setItem(`exam-${S.demo}-${S.user}-${p.id}-["draft-check"]`, JSON.stringify([0, null, null]));
                }"""
            )
            click_text(hall_page, "刷新")
            hall_page.wait_for_selector(".hero.hero-focus")
            hall_txt = hall_page.locator(".hero.hero-focus").inner_text()
            assert "继续作答" in hall_txt, f"存在本地草稿时首页主按钮应提示继续作答: {hall_txt!r}"

            # 12c) 学衡多轮对话：真实演示服务验收路径（先清空本机旧会话以校验空白页 starter cards）
            hall_page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('zh-chat-sessions-v1:')).forEach(k => localStorage.removeItem(k))")
            click_text(hall_page, "学衡")
            hall_page.wait_for_selector("#tutorShell")
            # 空白页展示 3 张 starter cards
            starter_txts = hall_page.locator(".starter-card").all_inner_texts()
            joined_starters = " ".join(starter_txts)
            for s_label in ["分析这道错题", "换一种解释", "出一道变式题"]:
                assert s_label in joined_starters, f"学衡空白页缺少启动卡片 {s_label!r}: {starter_txts!r}"

            check_viewports(hall_page, "v3-chat", [(360, 800), (390, 844), (430, 932), (667, 375), (844, 390), (1280, 800)])
            check_zoom_130(hall_page, "v3-chat")

            # 验收：关联 Intent 聊天 -> 你是谁 -> 海水为什么是咸的（不强行讲上一道题）
            hall_page.set_viewport_size({"width": 390, "height": 844})
            if hall_page.locator("#topicPick").count():
                opts = hall_page.locator("#topicPick option").all_text_contents()
                intent_idx = next((i - 1 for i, t in enumerate(opts) if i > 0 and "Intent" in t), -1)
                if intent_idx >= 0:
                    hall_page.locator("#topicPick").select_option(str(intent_idx))
                    hall_page.wait_for_timeout(150)

            def ask_real(msg):
                hall_page.locator("#prompt").fill(msg)
                hall_page.locator("#askBtn").click()
                hall_page.wait_for_selector("#response.tutor-msg")
                hall_page.wait_for_timeout(120)
                return hall_page.locator("#response").inner_text()

            ask_real("Intent 传参怎么用？")
            who_ans = ask_real("你是谁")
            assert "学衡" in who_ans, f"「你是谁」应介绍学衡: {who_ans!r}"
            sea_ans = ask_real("海水为什么是咸的")
            assert "Intent.putExtra" not in sea_ans and "这道错题" not in sea_ans, (
                f"自由提问「海水为什么是咸的」不应强行套用上一道错题: {sea_ans!r}"
            )

            # 从错题详情点击“问学衡”进入并连续追问
            click_text(hall_page, "学习空间")
            hall_page.locator(".topicCard").first.click()
            hall_page.wait_for_selector("text=复习讲义")
            click_text(hall_page, "问学衡")
            hall_page.wait_for_selector("#tutorShell")
            wrong_ans = ask_real("我哪里选错了")
            assert wrong_ans.strip(), "错题追问「我哪里选错了」应返回有效回复"
            ex_ans = ask_real("换个例子呢")
            assert ex_ans.strip(), "错题追问「换个例子呢」应返回有效回复"

            # 12d) 多会话：新建独立会话、切换保留旧记录、重命名、删除、移除标签发 tag=""
            dialog_mode = {"prompt_text": "我的定制会话"}
            chat_page = context.new_page()
            chat_page.set_default_timeout(5000)
            chat_page.on("pageerror", lambda e: errors.append(f"chat pageerror: {e}"))
            chat_page.on("dialog", lambda d: d.accept(dialog_mode["prompt_text"]) if d.type == "prompt" else d.accept())
            chat_page.goto(URL)
            chat_page.wait_for_selector(".hero")
            click_text(chat_page, "学衡")
            chat_page.wait_for_selector("#tutorShell")

            # 创建独立新对话并验证切换会话保留旧记录
            chat_page.set_viewport_size({"width": 1280, "height": 800})
            chat_page.locator("#prompt").fill("会话A的问题")
            chat_page.locator("#askBtn").click()
            chat_page.wait_for_selector("#response.tutor-msg")
            click_text(chat_page, "＋ 新对话")
            chat_page.wait_for_timeout(150)
            assert chat_page.locator(".session-item").count() >= 2, "新建独立会话后侧栏应至少有 2 个会话"
            # 重命名当前会话
            chat_page.locator(".session-item.active .session-btn[aria-label='重命名会话']").click()
            chat_page.wait_for_timeout(100)
            assert "我的定制会话" in chat_page.locator("#chatSessionTitle").inner_text(), "重命名会话未生效"
            # 验证移动端抽屉打开/关闭与收起形象零横向溢出
            chat_page.set_viewport_size({"width": 390, "height": 844})
            chat_page.locator("button[aria-label='展开会话列表']").click()
            chat_page.wait_for_timeout(120)
            wait_overflow_free(chat_page, "v3-chat-drawer-open@390")
            chat_page.locator(".chat-drawer-backdrop").click(position={"x": 360, "y": 400})
            chat_page.wait_for_timeout(100)
            click_text(chat_page, "收起形象")
            chat_page.wait_for_timeout(100)
            wait_overflow_free(chat_page, "v3-chat-folded@390")
            click_text(chat_page, "展开形象")

            # 安全 Markdown + 代码块 + 复制 + XSS 中和
            md_calls = []
            def mock_md_tutor(route):
                md_calls.append(route.request.post_data_json)
                route.fulfill(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    body=json.dumps({
                        "text": (
                            f"### 示例解析\n\n这是 **加粗重点** 与行内 `onCreate()`，以及攻击载荷：{XSS_PAYLOAD}\n\n"
                            "```java\nIntent i = new Intent(this, PaperActivity.class);\n```\n"
                        )
                    }, ensure_ascii=False),
                )
            chat_page.route("**/tutor", mock_md_tutor)
            # 先关联一个知识点，再点 × 移除标签确认后续请求发送 tag: ""
            if chat_page.locator("#topicPick").count():
                chat_page.locator("#topicPick").select_option("0")
                chat_page.wait_for_timeout(100)
                assert chat_page.locator(".topic-tag-chip").count() == 1, "选择知识点后应展示可移除标签"
                chat_page.locator(".topic-tag-remove").click()
                chat_page.wait_for_timeout(100)
                assert chat_page.locator(".topic-tag-chip").count() == 0, "点击 × 后应移除关联错题标签"

            chat_page.locator("#prompt").fill("给我看一段 Intent 代码")
            chat_page.locator("#askBtn").click()
            chat_page.wait_for_selector(".code-block")
            assert md_calls[-1].get("tag") == "", f"移除关联错题标签后 /tutor 应发送 tag='': {md_calls[-1]}"
            assert chat_page.locator(".code-copy-btn").count() >= 1, "代码块缺少复制按钮"
            assert_no_xss(chat_page, "v3-markdown-xss")

            # 截图：手机 & 桌面多会话聊天页（含 Markdown 代码块与会话侧栏）
            chat_page.set_viewport_size({"width": 390, "height": 844})
            chat_page.wait_for_timeout(200)
            save_shot(chat_page, "v3-mobile-chat-390.png")
            chat_page.set_viewport_size({"width": 1280, "height": 800})
            chat_page.wait_for_timeout(200)
            save_shot(chat_page, "v3-desktop-chat-1280.png")

            # 重新生成：确认不会重复累加同一条历史问答
            chat_page.locator("#responseTools").get_by_text("重新生成", exact=True).click()
            chat_page.wait_for_timeout(180)
            assert len(md_calls) == 2 and md_calls[1].get("message") == "给我看一段 Intent 代码", f"重新生成请求不符: {md_calls}"
            assert len(md_calls[1].get("history", [])) == 0, f"重新生成不应重复携带上一轮自身记录: {md_calls[1]}"

            # 上翻阅读 > 48px 显示“回到最新”，点击滚动到底部
            chat_page.evaluate(
                """() => {
                    const c = document.getElementById('conversation');
                    for (let i = 0; i < 12; i++) {
                        const d = document.createElement('div');
                        d.style.height = '80px';
                        d.textContent = '历史行 ' + i;
                        document.getElementById('turns').appendChild(d);
                    }
                    c.scrollTop = 0;
                    onChatScroll();
                }"""
            )
            chat_page.wait_for_selector("#jumpBottomBtn:not([hidden])")
            chat_page.locator("#jumpBottomBtn").click()
            chat_page.wait_for_timeout(120)
            dist_bottom = chat_page.evaluate("() => { const c = document.getElementById('conversation'); return c.scrollHeight - c.scrollTop - c.clientHeight; }")
            assert dist_bottom <= 10, f"点击回到最新后未滚至底部: dist={dist_bottom}"

            # 停止生成（AbortController）：中断延迟请求且无旧回复覆盖
            chat_page.unroute("**/tutor", mock_md_tutor)
            chat_page.evaluate(
                """() => {
                    const origFetch = window.fetch.bind(window);
                    window.__abortedTutor = false;
                    window.fetch = async (url, init) => {
                        if (String(url).endsWith('/tutor')) {
                            return await new Promise((resolve, reject) => {
                                const t = setTimeout(() => resolve(new Response(JSON.stringify({text: 'SHOULD_NOT_APPEAR'}), {status:200, headers:{'Content-Type':'application/json'}})), 800);
                                init?.signal?.addEventListener('abort', () => {
                                    clearTimeout(t);
                                    window.__abortedTutor = true;
                                    reject(new DOMException('Aborted', 'AbortError'));
                                });
                            });
                        }
                        return origFetch(url, init);
                    };
                    window.__restoreV3Fetch = () => { window.fetch = origFetch; };
                }"""
            )
            chat_page.locator("#prompt").fill("将被中断的长请求")
            chat_page.locator("#askBtn").click()
            chat_page.wait_for_selector("#stopBtn:not([hidden])")
            chat_page.locator("#stopBtn").click()
            chat_page.wait_for_timeout(250)
            assert chat_page.evaluate("() => window.__abortedTutor") is True, "点击停止生成应触发 AbortController.abort()"
            chat_page.wait_for_timeout(750)
            assert "SHOULD_NOT_APPEAR" not in chat_page.locator("#conversation").inner_text(), "已中止请求不应覆写消息区"
            chat_page.evaluate("window.__restoreV3Fetch && window.__restoreV3Fetch()")

            # 删除会话
            before_del = chat_page.locator(".session-item").count()
            chat_page.locator(".session-item.active .session-btn[aria-label='删除会话']").click()
            chat_page.wait_for_timeout(120)
            assert chat_page.locator(".session-item").count() == max(1, before_del - 1), "删除会话未生效"

            # 退出登录后 clearTutorSession 清空内存会话
            logout_demo(chat_page)
            assert chat_page.evaluate("() => chatSessions.length") == 0, "退出登录应清空内存 chatSessions"
            chat_page.close()
            hall_page.close()

            # 12e) 录制手机端“成绩复盘 -> 错题详情 -> 问学衡 -> 多轮追问 -> 移除标签/新建会话”短视频
            vid_ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                record_video_dir=td,
                record_video_size={"width": 390, "height": 844},
            )
            vid_ctx.route("**/*", guard_external)
            vp = vid_ctx.new_page()
            vp.set_default_timeout(5000)
            vp.on("dialog", lambda d: d.accept())
            vp.goto(URL)
            login_demo(vp, "学生")
            vp.wait_for_timeout(350)
            click_text(vp, "成绩复盘")
            vp.wait_for_selector("#graph .node")
            vp.wait_for_timeout(450)
            click_text(vp, "学习此知识点")
            vp.wait_for_selector("text=复习讲义")
            vp.wait_for_timeout(450)
            click_text(vp, "问学衡")
            vp.wait_for_selector("#tutorShell")
            vp.wait_for_timeout(450)
            vp.locator("#prompt").fill("我哪里选错了？")
            vp.locator("#askBtn").click()
            vp.wait_for_selector("#response.tutor-msg")
            vp.wait_for_timeout(500)
            vp.locator("#prompt").fill("换个例子再讲一遍")
            vp.locator("#askBtn").click()
            vp.wait_for_selector("#response.tutor-msg")
            vp.wait_for_timeout(500)
            if vp.locator(".topic-tag-remove").count():
                vp.locator(".topic-tag-remove").click()
                vp.wait_for_timeout(350)
            vp.locator("button[aria-label='展开会话列表']").click()
            vp.wait_for_timeout(350)
            click_text(vp, "＋ 新对话")
            vp.wait_for_timeout(450)
            video_obj = vp.video
            vp.close()
            vid_ctx.close()
            if video_obj:
                v_dest = PREVIEW_DIR / "v3-review-to-chat.webm"
                v_dest.write_bytes(pathlib.Path(video_obj.path()).read_bytes())

            assert not errors, f"检测到未捕获前端错误: {errors}"
            print("MOBILE UI PASS")
            browser.close()
        finally:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    main()

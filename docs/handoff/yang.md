# 交接文档：`yang`（Round 4：`feat/yang-ui-v3` 学衡多轮聊天与考试大厅重构）

- 分支：`feat/yang-ui-v3`（基线 `8be7ad2`，源自 PR #6 `feat/xueheng-3d`）
- 仓库工作副本：`zhiheng-ui-v3`
- 集成状态：**仅推送 `origin/feat/yang-ui-v3`，暂未向 `main` 发起 PR**（PR #6 仍为 `OPEN`）
- 责任代号：`yang`
- 允许改动文件（共 9 个，无后端 / 数据库 / 依赖 / Android 原生改动）：
  - `web/index.html`、`web/style.css`、`web/app.js`、`web/studio.js`、`web/study.js`、`web/avatar.js`、`web/mentor.html`
  - `tests/test_mobile_ui.py`、`docs/handoff/yang.md`

---

## 1. 变更摘要

### 1.1 学衡多会话连续对话（`web/study.js`、`web/style.css`）
- **按账号隔离的多会话存储**：`localStorage` 键 `zh-chat-sessions-v1:${S.demo}:${S.user}`（最多 20 个会话、单会话最多 24 轮）；`clearTutorSession()` 退出时立即中止在途请求（`AbortController`）、递增 `chatEpoch`、释放 3D 形象、停止朗读并清空内存态，彻底杜绝串话、旧回复覆写与持续说话表情。
- **桌面侧栏 + 手机抽屉**：支持按 `updatedAt` 倒序展示会话、`＋ 新对话` 新建独立会话（不删除旧记录）、切换、重命名（`prompt()`）与删除（`confirm()`）；首轮提问自动生成标题（~18 字）。桌面端（`≥960px`）自动隐藏移动端 `☰ 会话` 按钮，侧栏标题与 `✎`/`×` 操作同行紧凑对齐。
- **可移除错题上下文标签**：`.topic-tag-chip` 的 `×` 一键解除关联（`tag: ""`），后续 `/tutor` 不再携带上一道错题；提供 `#topicPick` 随时重新关联知识点及「重做错题 / 看讲义」快捷入口。
- **空白启动卡 + 安全 Markdown / 代码块**：空白会话展示 `分析这道错题`、`换一种解释`、`出一道变式题` 三张启动卡片（保留 `讲讲错因`/`复习计划`/`给我练习` 快捷按钮）；`renderMarkdown()` 先通过 `esc()` 全量转义 HTML，再提取 fenced 代码块（带语言标与 `复制代码` 按钮）、行内代码、加粗、标题、列表与段落，彻底中和 `<img src=x onerror=...>` 等 XSS 载荷。
- **消息操作与输入体验**：每条回复支持 `复制`、`朗读`，最新一条支持 `重新生成`（先移出末轮再重问，不重复叠加历史）；请求期间提供 `停止生成`（`.stop-btn`，触发 `AbortController.abort()`）；上翻超过 `48px` 时停止自动滚底并显示 `↓ 回到最新`；自适应高度 `<textarea id="prompt">`（`44–120px`）并联动 `visualViewport` 应对软键盘弹出；`speechSynthesis` 绑定 `chatEpoch` 防止状态卡死。
- **保留既有全部契约**：原生 `confirm()`、`POST /draft` 与 `POST /submit` 的 `revision`、`DRAFT_CONFLICT` 冲突卡、`EXAM_PAUSED` 暂停页、四项独立复盘统计、视频 `creating`/`unknown`/`unavailable`/`failed` 状态、`formatAnswerLetter`/`formatOptionText` 均完整保留。

### 1.2 考试大厅首页与全局视觉体系（`web/index.html`、`web/app.js`、`web/studio.js`、`web/style.css`）
- **全局 M3 视觉语言**：Academic Indigo（`#2454e8`）+ Crisp Teal（`#08a99a`）+ 柔和浅蓝画布（`#f2f6fd`），统一圆角/阴影/字号/焦点环/渐变进度条/悬浮 M3 底栏（含高亮选中胶囊与中心 `学衡` 球形入口），覆盖 `360×800`、`390×844`（含 130% 字号缩放）、`430×932`、`667×375`/`844×390` 横屏与 `1280×800` 桌面端零横向溢出。
- **学生首页 `.hero.hero-focus`**：首屏直接回答「下一场考什么、何时开考、现在能做什么」，按优先级展示：进行中含本地草稿（`继续作答 →`）→ 进行中（`开始考试 →`）→ 即将开考（实时 `距开考` 倒计时）→ 仅暂停 → 无待考（`去成绩复盘 →`）；保留唯一主按钮。
- **进度卡与最近成绩快捷复盘**：已有交卷记录时展示 `.progress-card`（完成度与均分）与 `.recent-card`（体验版与校园版均显示），支持一键 `复盘错题` 与 `问学衡`。
- **`api(op, d={}, opts={})`**：支持传入 `AbortSignal`；`AbortError` 抛出 `code='ABORTED'` / `aborted=true` 并在全局 `onunhandledrejection` 静默忽略。
- **教师出题页轻量对齐**：`web/studio.js` 顶部补充 `{draft.length} / 30 题` 徽章，完整保留 `durationMinutes`、`知识点汇总`、`逐题正确率`、`wrongCounts`/`unansweredCounts` 与 `未交卷` 筛选。

### 1.3 3D 形象与预览页优化（`web/avatar.js`、`web/mentor.html`）
- `web/avatar.js`：`<500px` 或 `≤4` 核设备自动将 `pixelRatio` 限制为 `1.5`（否则 `2`）；页面隐藏/元素尺寸为 0/收起形象时暂停渲染；平滑眨眼/点头/下颌阻尼，预留 `host.__setViseme` 扩展口型钩子（`destroy()` 自动清理）；补齐 WebGL 初始化与上下文丢失降级。
- `web/mentor.html`：配色统一为 v3 Academic Indigo / Crisp Teal，补充安全区与 `focus-visible` 焦点环，强化无语音时的无声口型降级；保留 `待机`/`思考`/`说话`/`朗读` 四个模式按钮。

---

## 2. 全部 5 套测试实测结果

在 `zhiheng-ui-v3`（分支 `feat/yang-ui-v3`，基线 `8be7ad2`）执行，退出码全部为 `0`：

| 测试命令 | 实测输出 |
|---|---|
| `.\.venv\Scripts\python.exe tests/demo.py` | `PASS` |
| `.\.venv\Scripts\python.exe tests/school.py` | `SCHOOL FLOW PASS: codes, setup, input, exam` / `SCHOOL PASS` |
| `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_models.py"` | `Ran 101 tests in 0.238s` / `OK` |
| `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_exam.py"` | `Ran 22 tests in 66.289s` / `OK` |
| `.\.venv\Scripts\python.exe tests/test_mobile_ui.py` | `MOBILE UI PASS` |

`tests/test_mobile_ui.py` Round 4 新增覆盖：
- `/mentor.html` 零 `pageerror`、`#actor` 渲染、4 个动作按钮 `aria-pressed` 切换。
- 考试大厅 `.hero-focus` 唯一主按钮、本地草稿 `继续作答` 徽章、`.recent-card`（`复盘错题`/`问学衡`）。
- 空白会话 3 张启动卡片（`分析这道错题`/`换一种解释`/`出一道变式题`）。
- `docs/mentor-ui.md` 验收路径：`Intent` → `你是谁` → `海水为什么是咸的`（未强行套用上一题）→ 错题详情 `问学衡` → `我哪里选错了` → `换个例子呢`。
- 多会话：`＋ 新对话`、切换保留历史、重命名、删除、移除关联标签发送 `tag: ""`、抽屉展开/收起、收起/展开形象。
- Markdown + fenced 代码块 + `复制代码` + `<img src=x onerror="window.__xss=1">` XSS 中和、`重新生成` 不重复历史、`↓ 回到最新` 滚底、`停止生成` AbortController 中断无旧回复覆写、退出登录清空内存 `chatSessions`。
- `360×800`、`390×844`（常规 + 130% 字号）、`430×932`、`667×375`/`844×390` 横屏、`1280×800` 桌面端零横向溢出与零 `pageerror`。

---

## 3. 媒体验收产物（`preview/`，已 `.gitignore`，脱敏演示数据）

- `preview/v3-mobile-hall-390.png`（`515618` B，390×844 @ 2x）— 手机端考试大厅首页
- `preview/v3-mobile-chat-390.png`（`296356` B，390×844 @ 2x）— 手机端学衡多轮对话 + 代码块 + 3D 形象
- `preview/v3-desktop-hall-1280.png`（`1293314` B，1280×800 @ 2x）— 桌面端考试大厅首页
- `preview/v3-desktop-chat-1280.png`（`582769` B，1280×800 @ 2x）— 桌面端多会话侧栏 + 3D 形象 + 代码块
- `preview/v3-mentor-preview.png`（`457781` B，390×844 @ 2x）— `/mentor.html` 3D 动作预览
- `preview/v3-review-to-chat.webm`（`922915` B，390×844）— 成绩复盘 → 错题详情 → 问学衡 → 多轮追问 → 移除标签 → 新建独立会话 演示录屏

---

## 4. 真机待检清单（WebGL / Safari / Android WebView）

以下项已在桌面 Edge（Chromium 内核）完成验收，合并后建议在真机复测：

1. **Android WebView**：3D WebGL 帧率与发热、`touch-action` 拖动转头与页面滚动冲突、软键盘弹出时 `#prompt` 避让、中文语音包 `speechSynthesis` 与停止朗读状态同步。
2. **iPhone Safari**：`visualViewport` 键盘收缩、`env(safe-area-inset-bottom)` 悬浮底栏留白、`16px` 输入框防自动放大、WebGL 上下文后台回收与切回重绘。
3. **真实校园版模型联调**：接入文本模型后核对 Markdown 代码块/长回复流式外体验、`AbortController` 断流表现与 6 轮上下文隔离。
4. **已知分支状态**：PR #6（`feat/xueheng-3d`）仍为 `OPEN`，本分支 `feat/yang-ui-v3` **暂未向 `main` 提 PR**，请等待 PR #6 合并后统一集成。

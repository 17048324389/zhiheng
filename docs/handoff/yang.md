# 交接文档：`yang`（第二轮：移动交互收口与 Android 15 验收）

- 分支：`feat/mobile-v2`（基线 `d437e83`，仓库工作副本 `zhiheng-mobile-v2`）
- 集成状态：**仅推送 `origin/feat/mobile-v2`，暂未向 `main` 发起 PR**（等待 PR #4 `integration/grade-review` 合并 `main` 后再统一集成）
- 责任代号：`yang`
- 变更文件（共 11 个）：
  - Android：`android/app/src/main/AndroidManifest.xml`、`android/app/src/main/java/cn/examlab/app/LoginActivity.java`、`android/app/src/main/java/cn/examlab/app/WorkspaceActivity.java`、`android/app/src/main/java/cn/examlab/app/PaperActivity.java`
  - Web：`web/style.css`、`web/app.js`、`web/studio.js`、`web/study.js`、`web/motion.js`
  - 测试与文档：`tests/test_mobile_ui.py`、`docs/handoff/yang.md`

---

## 1. 变更摘要

### 1.1 Web 端（第二轮收口）
- **`web/app.js`**：新增 `syncClock(data)` 并在 `api()`/`refresh()`/`boot()` 自动校准服务端时钟偏移；新增 `isPaperExpired(p)` 与扩展 `startCountdownTimer()` 同时驱动开考倒计时（`[data-countdown]`）与剩余时间倒计时（`[data-end-countdown]`）；`endAt` 缺省/`null` 保持「不限时」；截止试卷展示「已截止」并禁用重开按钮（保留「已关闭」筛选标签）；补充关键函数中文注释。
- **`web/studio.js`**：出题页新增可选时长输入框 `#duration`（`durationMinutes`，整数 `1–10080`，留空不限时），前端拦截非法值并仅在填写时写入 `POST /publish`；考情分析新增 **`知识点汇总`** 卡片（按 `q.tag` 去重聚合题数与正确率），逐题明细标题改为 **`逐题正确率`**，展示限时截止/过期徽章，`roster()` 对 `null`/`undefined` 作答统一显示「未作答」。
- **`web/study.js`**：实现基于服务端时钟的 `.exam-timer`（`warn ≤ 300s` / `urgent ≤ 60s` / `ended ≤ 0`）与锁卷态 `.exam-locked-banner`；已截止打开不死循环轮询，倒计时归零自动向服务端查询最终结果；实现 `POST /draft` 防抖（300ms）同步状态机（仅 `{saved: true}` 显示 `已同步`，离线显示 `未同步` + `立即同步`，HTTP 404 静默降级为本地保存，HTTP 400 版本冲突刷新 revision，`online` 自动重试）；`POST /submit` 失败绝不清除本机草稿并提供「查询最终状态」；新增 `formatAnswerLetter()`/`formatOptionText()` 在复盘、笔记与学习空间错题中对 `null` 作答统一显示「未作答」；保留 `VIDEO_STATUS.unavailable` 与全部既有按钮文案。
- **`web/motion.js`**：补充坐标持久化、视觉宽度两行截断、返回复盘零漂移与拖拽防误触中文注释。
- **`web/style.css`**：定义 `.exam-timer*`、`.sync-bar`/`.sync-badge`/`.sync-ok`/`.sync-pending`/`.sync-offline`/`.sync-conflict`、`.exam-locked-banner`、`.topic-summary-*`；加固 `360px`/`390px` 下 130% 字号缩放零横向溢出；新增横屏媒体查询 `@media (max-height: 480px) and (orientation: landscape)` 与 `scroll-padding-top/bottom`。

### 1.2 Android 原生壳（第二轮加固与注释）
- 三个 Activity 均配置 `android:configChanges="orientation|screenSize|keyboardHidden"` 与 `android:windowSoftInputMode="adjustResize"`，横竖屏旋转不重载 WebView、软键盘不遮挡输入框。
- `PaperActivity.java` 对 `SharedPreferences("reading", MODE_PRIVATE)` 中的 `scale` 执行白名单校验 `{100, 115, 130}`（非法回退 `100`）；重写 `onBackPressed()`，在 WebView 无法回退时返回 `RESULT_OK` 与 `tab=0`。
- `WorkspaceActivity.java` 统一在外层 `FrameLayout` 消费 Android 15 edge-to-edge 安全区（系统栏/刘海/IME）并开启浅色背景深色状态栏图标；增加主框架 `onReceivedError` 友好 Toast（跳过 `examapp://` 自定义协议）。

---

## 2. PPT 第 7 页验收对照表（精确源码行号）

| 评审维度 | 实现位置（`android/app/src/main/`） | 说明 |
|---|---|---|
| **三 Activity 跳转链路** | `java/cn/examlab/app/LoginActivity.java:10,12,15`；`WorkspaceActivity.java:36`；`PaperActivity.java:29` | `LoginActivity`（继承 `WorkspaceActivity`，`BASE="http://127.0.0.1:8765"`）→ `WorkspaceActivity` → `PaperActivity` |
| **清单与横竖屏/键盘配置** | `AndroidManifest.xml:10-11,13-14,16-17` | 3 个 Activity 均配置 `configChanges="orientation\|screenSize\|keyboardHidden"` 与 `windowSoftInputMode="adjustResize"` |
| **Intent 参数传递** | `WorkspaceActivity.java:140-142,151,183-184`；`PaperActivity.java:113,120-122` | `putExtra("paper", ...)` 传试卷编号；`setResult(RESULT_OK, Intent.putExtra("tab", index))` 回传返回标签；`onBackPressed()` 不可回退时默认回传 `tab=0` |
| **原生控件** | `PaperActivity.java:48-49,53,57,63,69,82`；`WorkspaceActivity.java:37,65,67-71` | `LinearLayout`、`TextView`（标题）、`Button`（字号菜单）、水平 `ProgressBar`、`PopupMenu`、`WebView`、`FrameLayout`（安全区容器） |
| **数据存储** | `PaperActivity.java:37,44,77,91` | `SharedPreferences("reading", MODE_PRIVATE)` **仅保存 `scale`**（白名单 `{100,115,130}`），不保存答案、账号、凭据或个人隐私 |
| **事件处理** | `WorkspaceActivity.java:102,104,109,121,129,131,159-160`；`PaperActivity.java:86-91` | `WebChromeClient`、`DownloadListener`、`WebViewClient`（含主框架 `onReceivedError` 友好提示）、`PopupMenu.OnMenuItemClickListener` |

---

## 3. Activity 与 Intent 跳转架构（Mermaid）

```mermaid
flowchart LR
  L["LoginActivity\n/?native=1&login=1"] -- "examapp://workspace" --> W["WorkspaceActivity\n/?native=1&tab=&lt;n&gt;"]
  W -- "examapp://logout\n(清栈回登录)" --> L
  W -- "examapp://paper/&lt;id&gt;\nIntent.putExtra('paper', id)" --> P["PaperActivity\n/?native=1&paper=&lt;id&gt;"]
  P -- "examapp://home/&lt;tab&gt;\n或 onBackPressed()\nsetResult(RESULT_OK, Intent('tab'))" --> W
  P <--> S["SharedPreferences('reading')\nscale ∈ {100, 115, 130}"]
```

高清架构图：`preview/activity-flow.png`（1440×860 @ 2x 无损 PNG）。

---

## 4. Android 15（API 35）模拟器实测证据

> **环境说明**：当前开发机无连接物理真机（`adb devices` 为空），以下实测全部基于本地 **`Zhiheng_API35` 模拟器**（Android 15 / SDK 35，1080×2400，420dpi，WHPX，通过 `adb reverse tcp:8765 tcp:8765` 连接本机演示服务）。

### 4.1 构建与签名校验
- 通过 `setup.ps1` 安装便携版工具链至 `%LOCALAPPDATA%\ExamLab`（JDK 17、android-35、build-tools 35.0.0、platform-tools），构建并生成 `Zhiheng-debug.apk`（`16859` bytes，已被 `.gitignore` 忽略，未入库）。
- `apksigner verify --verbose --print-certs Zhiheng-debug.apk`：
  - `Verifies` / `v2: true` / `v3: true`（`v1: false`，`Number of signers: 1`）
  - `Signer #1 certificate DN: CN=ExamLab Debug`（RSA 2048）

### 4.2 核心流程与持久化验收
- **启动与三页跳转**：`LoginActivity` 冷启动（修复重建后 `2710ms`），`dumpsys activity top` 确认 `LoginActivity` `mResumed=true` → 点击「获取验证码」/「验证并登录」进入 `WorkspaceActivity`（`pid=3807`）→ 点击「进入考试」进入 `PaperActivity`（`pid=3807`）。
- **原生字号菜单与 130% 缩放**：点击原生 `Button` 弹出 `PopupMenu`（`跟随系统` / `放大 15%` / `放大 30%`），选中后按钮变为 `字号 130% ▾`，题干与选项清晰放大且零横向溢出。
- **横竖屏切换**：`user_rotation 1` 后 `pidBefore=3807 pidAfter=3807`，仍停留 `PaperActivity`、`字号 130% ▾` 未崩溃未重载；已恢复竖屏 `user_rotation 0`。
- **返回工作台**：系统 Back（`onBackPressed`）与网页 `← 返回`（`examapp://home/0`）均回到 `WorkspaceActivity`（`mResumed=true`，`考试大厅`/`我的考试`/`进入考试` 可见；`← 返回` 实测 `pid=5710`）。
- **强停重启持久化**：执行 `am force-stop cn.examlab.app` 后重启（新进程 `pid=4663`）再进入 `PaperActivity`，UI dump 证实原生按钮仍显示 `字号 130% ▾`（`[802,128][1059,254]`）。清单未开启 `android:debuggable="true"`，`run-as` 按安全预期拒绝（`package not debuggable`），持久化已通过跨进程重启后的 UI 状态直接证实。
- 验收完毕已执行 `adb emu kill`，确认无残留模拟器进程。

### 4.3 截图与演示视频（位于 `preview/`，已 `.gitignore`）
- `preview/activity-flow.png`（`736984` B）— 三 Activity 跳转与原生控件架构图
- `preview/android-login.png`（`582548` B）— `LoginActivity` 登录页
- `preview/android-workspace.png`（`660364` B）— `WorkspaceActivity` 考试大厅
- `preview/android-font-menu.png`（`270081` B）— `PaperActivity` 原生 `PopupMenu` 字号菜单
- `preview/android-paper-font130.png`（`302198` B）— `PaperActivity` 字号 130% 实测
- `preview/android-paper-font100.png`（`275853` B）、`preview/android-paper-landscape.png`（`225733` B）— 辅助对比图
- `preview/android-demo.mp4`（`709959` B，22s，720×1600）— 登录 → 工作台 → 试卷 → 字号 130% → 返回 演示短视频
- `preview/mobile-v2-timed-390.png`（`232066` B）— 限时考试倒计时与 `已同步` 草稿状态条
- `preview/mobile-v2-analysis-390.png`（`478959` B）— 教师考情分析（含截止时间与未交卷排除统计）

---

## 5. `feat/exam-v2`（`xu`）接口对齐与离线验证

| 契约接口/场景 | 前端实现与验收结果 |
|---|---|
| `POST /publish` `durationMinutes` | 留空省略字段；非法值（`0`、`20000`）前端拦截不发请求；合法值（`45`）原样携带 |
| `POST /paper` `endAt` / `active` / `expired` | `endAt: null` 保持不限时 UI；`endAt > now` 显示 `.exam-timer`；`active: 0` 锁卷并显示 `.exam-locked-banner`；已截止打开不死循环轮询；倒计时归零自动重查 `/paper` 获取最终结果 |
| `POST /draft` 云端草稿同步 | `{saved: true, revision}` 才显示 `已同步`；失败显示 `未同步` + `立即同步` 重试按钮 |
| `POST /submit` 失败保护 | 提交失败时绝不清除 `localStorage` 草稿 |
| `answers[i]` / `choice` 为 `null` | 学生复盘、教师名单、学习空间关联错题全部渲染「未作答」，无 `undefined`/崩溃 |
| 教师考情 `知识点汇总` / `逐题正确率` | 重复 `tag`（`Activity 生命周期` × 2 题）去重聚合成 1 行显示 `2 题`，明细标题为 `逐题正确率` |

---

## 6. 全部 4 套测试实测结果

在 `zhiheng-mobile-v2`（`feat/mobile-v2`，提交前完整工作区）执行，退出码全部为 `0`：

| 测试命令 | 结果输出 |
|---|---|
| `.\.venv\Scripts\python.exe tests/demo.py` | `PASS` |
| `.\.venv\Scripts\python.exe tests/school.py` | `SCHOOL FLOW PASS: codes, setup, input, exam` / `SCHOOL PASS` |
| `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_models.py"` | `Ran 48 tests in 0.067s` / `OK` |
| `.\.venv\Scripts\python.exe tests/test_mobile_ui.py` | `MOBILE UI PASS` |

`tests/test_mobile_ui.py` 已涵盖：v1 全部回归 + `360×800`/`390×844` 130% 字号缩放零横向溢出 + `667×375`/`844×390` 横屏零横向溢出 + `durationMinutes` 校验 + `知识点汇总`/`逐题正确率` + 限时倒计时/草稿同步/离线重试/提交失败保草稿/临时关闭锁卷/已截止不轮询与到点查结果 + `null` 作答统一「未作答」+ 图谱跳转返回稳定性。

---

## 7. 实测发现并解决的典型问题

- **现象**：Android 15（`targetSdk 35`）强制启用 edge-to-edge 后，原代码直接在 `WebView` 上设置 `setOnApplyWindowInsetsListener`，导致顶部「知衡」标题与状态栏重叠，且状态栏时钟/图标为浅色难以辨识。
- **定位与解决**：在 `WorkspaceActivity.java:66-93` 改为在外层 `FrameLayout` 统一消费 `WindowInsets.Type.systemBars() | displayCutout() | ime()` 安全区，并通过 `WindowInsetsController.setSystemBarsAppearance` 开启 `APPEARANCE_LIGHT_STATUS_BARS | APPEARANCE_LIGHT_NAVIGATION_BARS`。重新构建签名并重装模拟器验收后，状态栏深色清晰，内容区域零遮挡。

---

## 8. 30 秒答辩讲稿

> 本次我负责知衡的移动端交互收口与 Android 壳层验收。客户端采用**三 Activity + WebView 混合架构**：`LoginActivity` 负责登录鉴权，成功后经 `examapp://workspace` 跳转 `WorkspaceActivity` 工作台；开考时通过 `examapp://paper/<id>` 与 `Intent.putExtra("paper", ...)` 启动独立阅读页 `PaperActivity`，返回时再由 `setResult(RESULT_OK, Intent("tab"))` 精准回切标签。原生层封装了 `PopupMenu` 字号菜单（100%/115%/130%），仅将字号偏好保存在 `SharedPreferences("reading")`（`MODE_PRIVATE`）中，不存账号与答案；同时修复了 Android 15 edge-to-edge 状态栏重叠问题，并通过了横竖屏不重载、强停重启保留 130% 字号及全部 4 套自动化测试验收。

---

## 9. Round 2.1 对齐更新（对齐 `feat/exam-v2` `efc5c5a` 与 `feat/models-v2` `2d7bbbe`）

- **`web/study.js`**：
  - `submitExam()`：保留练习模式未答拦截；正式考试允许部分或全部未作答（`null`）直接交卷，当 `unanswered > 0` 时弹出「还有 N 道题未作答，未答题不得分。确认现在交卷？提交后无法修改。」；提交失败仍保留 `localStorage` 草稿。
  - `openPaper()` + `renderSyncBarInner()`：首次限时考试返回全 `null` 的 `revision: 0` 自动草稿时，保持 `draftRevision`、`draftSyncState='idle'` 并显示「已进入限时作答，选择后自动同步」，不再误报「已从云端恢复草稿」/「已与云端保持同步」，且绝不覆盖非空本地草稿。
  - `material()` 关联错题：`!isValidAns(item.choice)` 时渲染 `<p class="muted">作答　未作答</p>`，真正答错时渲染 `<p class="bad">误选　...</p>`。
- **`web/studio.js` + `web/style.css`**：
  - `analysis()` 优先读取后端 `wrongCounts` 与 `unansweredCounts`（缺省时自动基于已交卷 `r.answers` 回退计算）。
  - `逐题正确率` 折叠项内展示 `.q-breakdown`（`正确 X · 答错 Y · 未作答 Z`），选项列表底部追加虚线分隔的 `.q-unanswered-row`（`未作答  Z人`），兼容 `360px`/`390px`、130% 字号与横屏零横向溢出。
- **Round 2.1 四套测试实测结果**（退出码均为 `0`）：
  - `tests/demo.py`：`PASS`
  - `tests/school.py`：`SCHOOL FLOW PASS: codes, setup, input, exam` / `SCHOOL PASS`
  - `tests/test_models.py`：`Ran 48 tests in 0.040s` / `OK`
  - `tests/test_mobile_ui.py`：`MOBILE UI PASS`（新增未作答/全空交卷确认与 `null` 载荷校验、`wrongCounts`/`unansweredCounts` 展示与 `.q-unanswered-row` 校验、首次限时全 `null` `revision: 0` 草稿提示与不覆盖本地草稿校验、学习空间 `作答　未作答` 校验）

---

## 10. Round 3 联调修复（12/27，真实后端 `origin/feat/exam-v2` `405aa82` / `999d0bb` 验收）

- **`web/app.js` + `web/style.css`**：
  - `api()` 保留结构化错误字段（`code`、`status`、`network`、`data`、`revision`），且抛错前仍先执行 `syncClock(x)` 对齐服务端时间。
  - `stats(a)` 支持 4 项统计布局（`.stats-4`：桌面 4 列 / 手机 2×2），修复第 4 项图标索引越界（`icon(i%4)`）。
  - 学生端考试大厅保留被教师临时暂停的试卷（`已暂停` 徽章 + `查看状态` 按钮），不再从大厅消失；教师端 `已关闭` 文案与筛选标签保持不变。
  - 新增 `.conflict-card`、`.conflict-diff`、`.conflict-row`、`.conflict-actions`、`.paused-card`、`.paused-meta`、`.video-warn-box`、`.ico.slate` 响应式样式。
- **`web/study.js`**：
  - `/draft` 与 `/submit` 均强制携带非负整数 `revision`；`submitExam()` 先等待在途 `draftSyncPromise` 完成并同步未保存的非空作答，再提交 `{id, answers, revision}`；按 `e.code` 路由 `DRAFT_CONFLICT`、`EXAM_PAUSED`、`EXAM_EXPIRED`、`ALREADY_SUBMITTED`、`EXAM_NOT_STARTED`、`INVALID_REVISION`，异常时绝不清除 `localStorage` 草稿。
  - 跨设备 `DRAFT_CONFLICT` 专用面板 `#conflictCard`：停止静默重试、拉取云端草稿对比差异（支持展开/收起）、冲突未解禁止交卷；提供「使用云端答案」「保留本机并覆盖云端」（需 `confirm` 二次确认）「取消交卷」三项操作。
  - 专用 `EXAM_PAUSED` / `EXAM_EXPIRED` / `EXAM_NOT_STARTED` 页面（`.paused-card`），绝不再显示「试卷加载失败」；新增轻量 `POST /state` 状态检查（`visibilitychange` / `focus` / `online` / 15s 定时器，退出即清理）。
  - 学生复盘扩展为 4 项独立统计：`成绩` / `正确` / `错误` / `未作答`（有错误或未作答时保留「重做本次错题」）。
  - 讲解视频新增 `creating` 与 `unknown`（`VIDEO_CREATE_UNKNOWN`）状态：不确定时展示 `.video-warn-box` 并锁定禁用 `#movieBtn` 防止重复计费；明确 `VIDEO_CREATE_FAILED` 允许重新确认创建。
- **Pass A — `zhiheng-mobile-v2` 独立回归（基线 `ce0252f`）**：
  - `tests/demo.py`：`PASS`
  - `tests/school.py`：`SCHOOL FLOW PASS: codes, setup, input, exam` / `SCHOOL PASS`
  - `tests/test_models.py`：`Ran 48 tests in 0.086s` / `OK`
  - `tests/test_mobile_ui.py`：`MOBILE UI PASS`（新增 `revision` 校验、在途 `/draft` 等待、`DRAFT_CONFLICT` 差异/确认/覆盖/采用云端、`EXAM_PAUSED` 暂停与恢复、4 项复盘统计、视频 `creating`/`unknown`/`VIDEO_CREATE_FAILED`）
- **Pass B — 隔离工作树真实联调（`origin/feat/exam-v2` `999d0bb`，含 `405aa82`）**：
  - `tests/demo.py`：`PASS`
  - `tests/school.py`：`SCHOOL FLOW PASS: codes, setup, input, exam` / `SCHOOL PASS`
  - `tests/test_exam.py`：`Ran 22 tests in 18.449s` / `OK`
  - `tests/test_mobile_ui.py`：`MOBILE UI PASS`
  - 真实双端 Playwright E2E（独立教师/设备 A/设备 B 上下文，直连真实 `server.py`）：
    - `E2E-1 DRAFT_CONFLICT PASS (rev_b=3, score=100)`（设备 B 保存 3 道正解 → 设备 A 旧 `rev=0` 交卷触发真实 `DRAFT_CONFLICT` → 拒绝静默覆盖 → 采用云端 → 实测得分 `100 分`）
    - `E2E-2 PAUSE_RESUME PASS`（教师暂停进行中试卷 → 学生轮询 `/state` 进入专用「考试已暂停」页 → 教师重开 → 学生点击「查询最新状态」恢复作答并保留 `[1]`）
  - 联调临时工作树已执行 `git worktree remove --force` 清理干净，未修改 `feat/mobile-v2` 后端文件。

---

## 11. 待办与集成注意事项

- 当前 PR #4（`integration/grade-review`）仍为 `OPEN`，本分支 `feat/mobile-v2` **暂未向 `main` 提 PR**；待 PR #4 合并后再统一变基/提 PR。
- 后续仍需补充：真实 Android 物理真机验收（含不同厂商挖孔屏/中文语音包/软键盘高度）、真实 QQ 邮箱 SMTP 收信联调及真实模型/视频接口联调。
- 注意：`Zhiheng-debug.apk`、`*.jks` 与 `preview/*` 均属本地验证产物，请勿提交进仓库。

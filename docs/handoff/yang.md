# 交接文档：`yang`（移动端体验与前端状态收口）

- 分支：`feat/yang-mobile`（基线 `74824a6`）
- 目标分支：`main`（仅提交 PR，未合并）
- 责任代号：`yang`
- 变更范围：`web/index.html`、`web/style.css`、`web/app.js`、`web/studio.js`、`web/study.js`、`web/motion.js`、`tests/test_mobile_ui.py`、`docs/handoff/yang.md`

---

## 1. 变更摘要

1. **移动端自适应与视觉体系（`web/index.html`、`web/style.css`）**
   - 保持零前端框架、零外部 CDN 的纯原生 HTML/CSS/JS/Canvas/SVG 架构，新增 `theme-color`、`color-scheme` 与 `#toast[aria-live="polite"]`。
   - 统一设计令牌与共享组件样式（加载/错误/空态卡片、重试区、状态徽章、考试进度/草稿条/答题卡、图谱工具栏、数字人思考态与朗读状态、倒计时标签、校园配置状态卡片、未交卷筛选与题干元信息排版）。
   - 适配 `360×800`、`390×844`、`430×932`、`1280×800` 四个视口：零横向溢出、安全区（`env(safe-area-inset-*)`）内边距、移动端触控目标 ≥44px、表单字号 16px（防止 iOS 自动缩放）、`focus-visible` 焦点环与 `prefers-reduced-motion` 动效降级。

2. **公共层与管理员配置状态（`web/app.js`）**
   - 保留三端导航结构、校园版独立管理员登录（`admin-login`）、师生 `@dlmu.edu.cn` 邮箱验证码登录、演示模式 3 角色切换及全部 `examapp://` 原生协议跳转。
   - 强化 `esc()`（含单引号转义）、`api()`（网络异常、非 JSON 与 HTTP 错误码统一转为可读中文错误）及 `busy()` 防双击锁定；为 `boot()`、`go()` 增加错误卡片与重试入口。
   - 新增基于服务端 `S.now` 校准的 `countdown()` 实时倒计时，在考试大厅与日程页每秒更新并在到点后自动刷新。
   - 管理员端仅在 `POST /state` 返回 `setup` 字段时展示「校园配置状态」卡片（含「发件配置：已填写（未实测收信）」「教师名单数」「配置班级数」及 `.setup-note` 免责说明）；未返回 `setup` 时完全隐藏。
   - `accounts()` 兼容空 `S.classes`，显示禁用的「请先配置班级」提示选项。

3. **教师出题与考情分析（`web/studio.js`）**
   - 为题库/AI 出题、CSV 导入（≤300KB 与行号错误展示）、审题与发布增加 `#studioStatus` 状态提示；保留 `#audit.note` 与全部既有按钮文案。
   - 空班级时展示空态提示并禁用发布按钮；发布前展示班级与开考时间确认摘要。
   - `analysis()` 严格区分已交卷（`score !== null`）与未交卷（`score === null`）：平均分、通过率、及 `0–59` 分段均排除未交卷记录；新增「未交卷」筛选按钮与 `.unsubmitted-tag` 标签，优化窄屏知识点正确率卡片换行。

4. **考试流程、学习空间与学衡助手（`web/study.js`）**
   - 考试与练习期间保持底栏隐藏；`openPaper()` 增加加载态与错误重试；`question()` 增加 `.exam-header`、进度条与完成度统计、本机草稿恢复提示条 `.draft-banner`、可跳转答题卡 `.answer-grid`；`submitExam()` 增加在途锁与禁用态防止双击重复请求。
   - 错题复盘与学习空间增加加载/空态/错误重试；`detail()` 在 AI 重新生成失败时保留已有本地讲义并展示后端真实错误；明确展示 `lesson.source` 徽章（如 `AI 生成 · 请核对` / `本地整理`）。
   - 讲解视频 tab：首次创建弹出费用确认并传 `confirmed: true`，查询已有任务严格传 `confirmed: false` 且不再弹窗；支持 `submitted`、`queued`、`running`、`succeeded`、`failed`、`expired`、`cancelled`、`canceled` 全状态徽章；仅在 `status === 'succeeded'` 且地址以 `https://` 开头时挂载 `<video>`，离线或播放失败由 `onerror` 降级为错误卡片。
   - 学衡 `/tutor`：请求期间添加 `.actor-thinking` 与 `.status-loading` 并禁用输入/发送/快捷提问；错误时展示 `.status-error` 及可重发相同问题的「重试」按钮；`r.video` 仅接受 `https://` 且加载失败自动恢复动画形象；`speak()` 兼容缺失或 `undefined` 的 `speechSynthesis`，失败时展示非阻塞 `.speech-status` 且完整保留文字内容。

5. **交互知识图谱与 3D 考场（`web/motion.js`）**
   - `graph()` 升级为 Pointer Events + `setPointerCapture` + `touch-action: none`，支持触屏与鼠标拖拽并严格抑制拖拽结束后的误触 `click`（覆盖 `e.detail` 为 `0` 或 `1` 的情况）。
   - `formatGraphLabel()` 基于视觉宽度（中文=2、ASCII=1、单行上限 8）并结合 camelCase 与分隔符拆分，保证 360/390px 圆球节点内最多 2 行均衡展示、不出现孤立第三行省略号；完整标题保留在 `title` 与 `aria-label`。
   - 初始化排版加入径向错位与排斥避碰，并将节点严格钳制在 `#graph` 安全边距内，避免遮挡中心枢纽或越界。
   - 按 `zh-graph-v1:${S.demo}:${S.user}:recap:${tags}` 与 `zh-graph-v1:${S.demo}:${S.user}:mindmap:${tag}` 隔离持久化位置，支持一键「重置位置」。
   - `classroom()` 动态响应 `prefers-reduced-motion`，静止状态下暂停待机微动，保留手动旋转与课桌点选。

---

## 2. 依赖

- 运行时：**无新增前端依赖**（纯浏览器原生能力，零 CDN）。
- 验证环境：仓库现有 `.venv`（Python 3.12、`playwright`、本机 Edge `channel="msedge"`），无需额外安装依赖。
- 后端改动：**无**（仅修改 `web/*`、新增 `tests/test_mobile_ui.py` 与本文档）。

---

## 3. 前端消费的接口与脱敏示例

| 接口 | 用途 | 关键字段与脱敏示例 |
|---|---|---|
| `POST /state` | 会话状态、试卷列表、可选校园配置 | `{"role":"admin","demo":true,"now":1766730000,"classes":["演示班级A"],"models":{"chat":false,"video":false,"avatar":false},"setup":{"mailConfigured":true,"teacherCount":2,"classCount":2}}`（`setup` 缺省时隐藏卡片） |
| `POST /analysis` | 教师考情分析 | `{"rows":[{"name":"演示学生甲","score":100,"stamp":"2026-12-26 10:00:00","answers":[0,0]},{"name":"未交卷同学A","score":null,"stamp":null}],"qs":[...],"counts":[2,1]}` |
| `POST /study` | 错题分组与重练记录 | `{"groups":[{"tag":"知识点示例","items":[...]}],"history":{}}` |
| `POST /lesson` | 获取或 AI 生成讲义与导图 | `{"lesson":{"lecture":"讲义文本","diagnosis":"诊断说明","script":"分镜脚本","source":"AI 生成 · 请核对","branches":[{"label":"分支","detail":"说明"}]},"hasTask":false}` |
| `POST /video` | 创建或查询视频任务 | 创建传 `{"tag":"...","confirmed":true}`；查询传 `{"tag":"...","confirmed":false}`。响应 `{"status":"succeeded","url":"https://invalid.local/ok.mp4"}` |
| `POST /tutor` | 学衡问答 | 请求 `{"tag":"...","message":"示例问题"}`；响应 `{"text":"解答文本","video":"https://invalid.local/clip.mp4"}` |
| 错误响应 | HTTP 400 / 502 异常提示 | `{"error":"模拟服务暂时不可用"}` |

---

## 4. 复现步骤

在仓库根目录执行（使用隔离临时端口与临时 SQLite，不修改本地业务库）：

```powershell
.\.venv\Scripts\python.exe tests/demo.py
.\.venv\Scripts\python.exe tests/school.py
.\.venv\Scripts\python.exe tests/test_mobile_ui.py
```

如需将高清截图（`device_scale_factor=2`）同步输出到指定目录，可先设置 `ZH_ARTIFACT_DIR` 环境变量；默认输出到 `preview/`：
- `preview/mobile-exam-390.png`
- `preview/mobile-graph-390.png`
- `preview/mobile-teacher-390.png`
- `preview/mobile-admin-setup-390.png`

---

## 5. 测试结果

全部 3 套测试在基线 `74824a6` 上执行本次变更后通过（退出码均为 `0`）：

| 测试脚本 | 命令输出 | 覆盖要点 |
|---|---|---|
| `tests/demo.py` | `PASS` | 桌面/移动端既有三端流程、选择器与按钮文案回归 |
| `tests/school.py` | `SCHOOL PASS` | 校园版离线契约、邮箱校验、定时开考、视频与数字人 mock |
| `tests/test_mobile_ui.py` | `MOBILE UI PASS` | 360/390/430 零横向溢出与零 `pageerror`；长题干换行、答题卡跳转、草稿恢复、隐藏底栏、防双击重复 `POST /submit`（断言仅 1 次）；图谱拖拽不误触、长名称防越界/不遮中心、刷新持久化、账号隔离（mock `/state.user`）、重置位置；管理员 `setup` 显示/隐藏；教师 `score: null` 排除均值与 `0–59` 并支持「未交卷」筛选；`/lesson` 错误重试与 `source`；`/video` 确认与 `confirmed: false` 查询、全状态与仅 `https://` 渲染、离线 `onerror` 降级；`/tutor` 加载/错误/重试与 `speechSynthesis` 缺失降级；XSS 转义（`window.__xss` 保持 `undefined`）；`native=1` 下 `examapp://paper/<id>`、`examapp://home/0`、`examapp://logout` 协议触发 |

---

## 6. 仅浏览器模拟项与真机风险清单

以下项目仅在 Playwright（Edge Chromium 内核）中通过 `page.route` 或协议监听完成模拟验收，**尚未**在真实外网接口或 Android 真机 WebView 中实测：

- **校园版 `setup` 状态与发件配置**：前端仅如实展示 `S.setup`，未真实连接 QQ 邮箱 SMTP 验证收信。
- **教师考情 `score: null` 边界、学习空间 `/lesson` 异常重试、视频 `/video` 全状态与 `https://` 地址播放、学衡 `/tutor` 异常重试与数字人视频**：均为离线 mock 契约验证，未调用真实火山方舟 / 文本模型 / 数字人服务。
- **多学生图谱位置隔离**：演示模式后端仅放行 3 个预设邮箱，因此跨学生切换在测试中通过 mock `POST /state` 返回不同 `user` 字段完成验证。
- **真机风险点**：
  1. Android WebView 实际拦截 `examapp://paper/<id>`、`examapp://home/<tab>`、`examapp://logout`、`examapp://workspace` 及返回键状态同步需在真机 APK 上验收。
  2. `speechSynthesis` 在部分定制安卓 WebView 中可能无中文语音包或触发权限报错，当前已做非阻塞文字降级。
  3. 刘海屏/挖孔屏/底部手势条的 `env(safe-area-inset-*)`、软键盘弹出顶起 `#prompt` 输入框与长图谱手势冲突，需在真机复测。
  4. 真实远程 MP4 的跨域/Range 播放、缓冲与弱网恢复需在真实 HTTPS 视频地址下复测。

---

## 7. 组长点击验收步骤

1. 启动演示模式，用浏览器开发者工具切换 `360×800`、`390×844`、`430×932` 手机视口。
2. **学生端**：进入考试大厅 → 开考任一试卷 → 确认底栏隐藏、题干选项正常换行 → 作答第 1 题后点答题卡跳题 → 刷新页面重进，确认出现草稿恢复提示条 → 快速双击「提交试卷」确认无重复交卷错误。
3. **知识图谱**：进入「成绩复盘」→ 按住任一非当前知识点球体拖动后松开，确认位置变化且下方焦点卡片未误切 → 刷新页面确认位置保留 → 点击「重置位置」确认复位。
4. **学习空间与学衡**：进入「学习空间」切换讲义 / 讲解视频 / 思维导图（确认有「重置位置」）；进入「学衡」点击「复习计划」确认响应正常、点击「朗读 / 停止」无崩溃。
5. **教师端**：进入「考情分析」，确认通过率圆环、平均分、分段与「未交卷」筛选按钮可用，窄屏下选项与正确率卡片无横向滚动条。
6. **管理员端**：若与返回 `setup` 的后端联调，确认展示「校园配置状态」及「未实测收信」提示；否则确认该卡片完全隐藏。

---

## 8. 下一棒 / 组长集成注意事项

- 本 PR **仅**修改前端与测试/交接文档，无后端、数据库迁移或 Android 原生改动。
- 合并 `main` 后，若校园版后端 PR 提供 `POST /state.setup`，前端会自动呈现「校园配置状态」卡片；字段名需保持 `{mailConfigured: boolean, teacherCount: number, classCount: number}`。
- 教师端 `POST /analysis` 若返回未交卷学生，请保持 `score: null`（切勿在后端补 `0`），前端即可正确排除统计并归入「未交卷」筛选。
- 若后续对 `web/motion.js` 或 `web/study.js` 调整图谱节点样式，请保持 `zh-graph-v1:` key 前缀以免丢失用户已保存位置，并重新运行 `tests/demo.py` 与 `tests/test_mobile_ui.py`。

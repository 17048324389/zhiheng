# 知衡 · 网上考试系统

**Android 校园版 0.5.0**　[注册故障与队友交接](docs/handoff/campus-050.md) · [安卓构建](android/team/README.md) · [Workers 与 D1](campus/README.md)。校园包已移除学衡在线自由问答和连接码，保留复习指令。下方旧版和桌面端说明不适用于校园包登录。

**学衡新版**　启动服务后打开 [3D 互动预览](http://127.0.0.1:8765/mentor.html)，无需登录即可拖动、点按和试用朗读。登录学生端后进入「学衡」连续追问。详见[前端改版与数字人接入指南](docs/mentor-ui.md)。

知衡是移动应用开发课程的小组项目。教师向班级发卷，学生交卷后能按知识点复盘和重练，管理员负责分班和反馈。当前版本包含 Android 客户端、可直接运行的网页端和 Python 服务端。

| 考试大厅 | 错题图谱 | 学衡助手 | 教师考情 |
| --- | --- | --- | --- |
| ![考试大厅](docs/images/student.png) | ![知识图谱](docs/images/map.png) | ![学衡](docs/images/avatar.png) | ![考情分析](docs/images/teacher.png) |

## 队友第一次打开

1. 在 GitHub 点击 **Code → Download ZIP**，完整解压到可写目录。要参与开发可直接克隆仓库。
2. **Windows 10 / 11 x64 双击 `start.cmd`**。脚本优先使用 Python 3.10 以上版本，缺少时从 python.org 获取并校验便携环境，只解压到项目内。离线包自带该环境。macOS 和 Linux 安装 Python 3.10 以上后在项目目录执行 `sh start.sh`。
3. 浏览器打开 [本机演示](http://127.0.0.1:8765/)。选「学生」→「获取验证码」→「验证并登录」。在「我的」退出后可以换教师或管理员。试用不需要真实邮箱、API 密钥或 Android SDK。关闭服务窗口或按 Ctrl+C 结束。

**先试这三件事**　学生点「成绩复盘」拖动知识点，再点「学习此知识点」。教师点「考情分析」查看模拟班级，切到「出题」上传 [CSV 模板](知衡试题模板.csv)。管理员点「回音壁」回复一条建议。

各人本地启动后拥有独立的数据副本。GitHub 同步代码，各台电脑上的试卷和成绩互相独立。若想演示一次完整发卷流程，在同一台电脑用普通窗口和隐私窗口分别登录教师、学生即可。

## 从哪里开始改

| 任务 | 文件入口 |
| --- | --- |
| 登录、导航、考试大厅和回音壁 | [app.js](web/app.js) · [style.css](web/style.css) |
| 动画、错题图谱和学衡页面 | [motion.js](web/motion.js) · [study.js](web/study.js) |
| 教师出题和考情分析 | [studio.js](web/studio.js) · [题库](bank.py) |
| 账号权限、分班、判卷和 SQLite | [identity.py](identity.py) · [server.py](server.py) |
| 学习资料、模型与视频 | [learning.py](learning.py) · [agents.py](agents.py) |
| Android 三个 Activity | [Java 源码](android/app/src/main/java/cn/examlab/app) |

用 VS Code 打开解压后的项目文件夹。改网页后刷新，改 Python 后重启。想提交修改的队友可以 Fork 仓库，在自己的分支开发，完成后发起 Pull Request。详见 [分工和学衡接口](协作与数字人接口.md)。当前已实现三端主流程，真实邮件、付费模型和外部数字人需要单独配置及联调。

> 仓库公开。切勿上传 .env、数据库、真实答卷、密钥或签名文件。本机服务仅用于课程开发和演示。

## 快速开始

在本机双击「启动知衡演示.cmd」，保持服务运行，打开 http://127.0.0.1:8765/ 。选择预设身份，点「获取验证码」自动填入模拟码，再点「验证并登录」。课堂演示使用单独的 zh-demo.db。系统预置 24 名模拟学生、22 份已交答卷、2 套可考试卷、1 套定时卷和 3 个错题知识点。演示模式不发邮件、不调用付费接口。试卷和进度会持续保存。

切换模式前双击「停止知衡.cmd」。校园版使用 zh-school.db。旧版账号和数据不会导入新版。

### 五分钟演示

1. 教师选择「出题」，下载 CSV 模板，用 Excel 或 WPS 替换示例题，保持首行列名及顺序，另存为 CSV UTF-8（逗号分隔）。每题有一个知识点、四个不同选项、一个正确字母和解析。支持 1–30 道单选题，文件小于 300 KB。
2. 上传后逐题修改，或手工录题、按主题选题。校园版配置文本模型后可输入自然语言要求，如「围绕 Activity 切换设计 3 道情境题，每题说明最容易混淆的回调」，同时选择数量。检查答案和解析再发布。选择软件工程一班，留空时间立即开考。定时卷会提前出现在安排栏，开考前服务端不发题。
3. 退出后换学生登录，或用独立浏览器窗口同时登录。点击刷新，进入考试。草稿保存在当前设备和浏览器。交卷后才能看答案，成绩按正确率换算百分制，提交后不能重复交卷。
4. 点「成绩复盘」，拖动小球，轻触查看知识点。青线表示同一份试卷中都出错的两个知识点，不代表先修关系。超过 6 个知识点时点下方标签可切换图谱分组。「错题重做」仅记录练习表现，不改变考试成绩。本地巩固题来自题库或解析回忆；AI 变式题优先选正确率低、错题较多的至多三个知识点。
5. 「学习空间」按错误题目的知识点聚合，点进查看讲义、分镜、可拖动的思维导图和关联题目。点「学衡」体验本地助手、语音朗读和错题跳转。语音可用性取决于浏览器及系统语音包。
6. 「我的」可修改姓名、看考试安排和发帖。回音壁内容对全体账号可见，仅管理员可回复或编辑官方回复，每帖一份官方答复。不要在帖子里填隐私信息。
7. 教师「考情分析」按试卷切换。点击分数段查看名单，点姓名看个人答卷，点知识点展开选项统计。通过率按交卷人数中得分至少 60 的比例计算。应考人数取当前启用的班级成员和已交卷人员的并集。正式使用建议在开考前锁定名册。

## 用手机体验

- iPhone 先打开个人热点，让电脑连接。保持电脑运行演示版服务，双击「苹果扫码.cmd」，用相机扫描新二维码。服务只监听当前 Wi-Fi 的 IPv4 地址，二维码有效 30 分钟。换网络后重新运行。校园网可能隔离设备。浏览器里保存的旧链接不能替代扫码。手机入口为 HTTP 局域网演示，勿在公共网络使用真实账号或提交敏感资料。
- Android 8.0 以上开启 USB 调试并允许自己的电脑连接。电脑先启动服务，再双击「连接安卓手机.cmd」，脚本用 ADB 反向映射端口并安装 Zhiheng-debug.apk。保持数据线连接。Android 使用三个 Java Activity 加 WebView，页面和浏览器共享，依赖电脑服务。APK 不能在 iPhone 上安装。
- 安卓真机需检查文件选择、CSV 导出、系统返回键、WebView 兼容性及音频播放。iPhone 需复测 Safari 权限、文件导入和下载。当前没有原生 iOS 安装包。

## 配置校园版

1. 从电脑打开「配置知衡.cmd」。输入完整 QQ 发件邮箱，在 QQ 邮箱网页版设置中开启 SMTP 服务并生成专用授权码。不要填 QQ 登录密码。系统用 smtp.qq.com 的 465 端口加密发送。授权码和 API Key 仅填本机，不发聊天。
2. 在配置工具设置独立管理员账号和密码，建议用长且唯一的密码。保存时密码转成带随机盐的哈希，之后密码框留空可保留已有密码。校园版登录页选择「管理员」即可直接登录，不依赖 SMTP。每台电脑独立配置，仓库没有通用密码。旧 ADMIN_EMAILS 名单不再授予管理员权限。演示版仍使用模拟身份。
3. 教师名单填真实 @dlmu.edu.cn 邮箱，多人使用逗号分隔，其余已验证邮箱默认为学生。班级按名称关联，启用后避免改名。点保存，双击「停止知衡.cmd」，再打开「启动知衡校园版.cmd」。校园版学生和教师首次使用邮件验证码登录后设置密码，后续可选密码或验证码登录。6 位验证码 5 分钟有效，单次使用，最多尝试 5 次。一个邮箱 60 秒内最多发送一次，全服务一小时最多 60 次。重启后原会话失效。
4. 学生第一次登录后默认待分班。管理员打开「账号管理」，在学生姓名下选择班级。学生刷新后即可看到教师发给本班的卷子。教师只能管理自己发布的试卷。
5. 配置以明文保存在本机 .env，已从版本控制和交付压缩包排除。使用受信任的个人电脑。公开部署前必须补 HTTPS、权限及费用审计、隐私同意、账号限流、发信队列、备份与数据删除机制。

## 模型怎么选

文本模型支持 OpenAI 兼容的 Chat Completions 接口，使用 Bearer 认证。一个文本服务就能覆盖出题、审题、变式题、讲义、图谱结构、视频脚本和学衡问答。模型仅返回内容和结构，交互图形由浏览器绘制，不需要图像生成 API。

| 供应商 | CHAT_URL 完整地址 | 模型与密钥 |
| --- | --- | --- |
| [火山方舟](https://console.volcengine.com/ark) | https://ark.cn-beijing.volces.com/api/v3/chat/completions | 在方舟控制台选择已开通的豆包文本模型或推理接入点，复制可调用 ID 和方舟 API Key |
| [阿里云百炼](https://bailian.console.aliyun.com/) | https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions | 北京地域的百炼 API Key 和可用的千问文本模型 ID，例如 qwen-plus |
| [DeepSeek](https://platform.deepseek.com/) | https://api.deepseek.com/chat/completions | DeepSeek API Key 和控制台当前支持的对话模型 ID |

地址为适配示例，须与账号地域和供应商最新文档核对。文本模型应能按要求输出 JSON。出题每次 1–8 道，发布前需人工复核。视频专用模型 ID 不能填作文本模型。开启真实模型会把相关题目、误选、知识点或输入内容发往该服务。请仅使用允许外发的练习资料。

**Seedance** 单独填写 ARK_KEY 和 SEEDANCE_MODEL。使用已开通文生视频的火山方舟模型 ID 或接入点 ID。视频接口为 https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks 。如果你买的是第三方中转服务，需要按其文档调整 agents.py。用真人数据前先用一条虚构题测试。学生从学习空间打开知识点，进入讲解视频，确认费用后提交，再点查询进度。每人每知识点保存一个任务号，失败后可重试，成功后播放供应商返回的临时地址。生成新讲义不会自动提交或替换视频。未实现永久视频存储。

**协作流程** 由用户触发。错题先按知识点分组，学情分析调用一次文本模型，第二次调用读取诊断并生成讲义、导图节点和视频分镜。学生确认后才调用视频模型。知识点页面的结果会保存，出现同一知识点的新错题后可重新生成。尚未实现后台自主规划和持久任务队列。

## 开发和测试

- VS Code 打开项目。Python 3.12 标准库运行主服务。页面位于 web，保存后刷新。Canvas 和原生 JavaScript 完成可旋转的教室、动态图谱、统计面板和角色动画，无 Node 服务依赖。修改服务端或配置后重启。
- 本机 Android 工具链位于 %LOCALAPPDATA%\ExamLab。双击 build.cmd 重新构建。换一台 Windows x64 电脑时先装 Python 3.12，运行 powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1 安装工具并构建。Java 源码在 android/app/src/main/java/cn/examlab/app。Android Studio 的 Gradle 同步未测试。
- 换电脑后运行 python -m venv .venv 和 .venv\Scripts\python.exe -m pip install -r requirements-dev.txt，安装扫码与 Edge 测试所需的依赖。日常只用网页时无需安装。
- .venv\Scripts\python.exe tests/demo.py 用独立临时库和 Edge 验证三端界面。python tests/school.py 用模拟 SMTP、文本、数字人和视频接口验证校园版业务，绝不真实发信或计费。
- 本项目是课程原型，尚无主观题、考试结束时间、自动收卷、防作弊、并发压测和正式线上部署。课程验收前请补真机演示和接口联调。数据库位于电脑服务端，安卓端通过 Intent 传送试卷编号并回传选项卡。
## 移动端验收与模型联调

- 用 Git 克隆最新 main，Windows 双击 start.cmd 启动离线演示。校园版需要单独配置，使用「配置知衡.cmd」填写个人电脑上的值，保存后重启校园版。不要使用旧发行包覆盖新版源码。
- Android 试卷页提供原生字号菜单。系统字号为基准，阅读比例保存在设备的 SharedPreferences。用 build.cmd 重新构建 APK，连接 USB 调试设备并使用「连接安卓手机.cmd」。检查登录、工作台、试卷、返回复盘、字号重启后保留。网页端不会出现原生菜单。
- 正式考试与练习均按百分制四舍五入，8 题答对 5 题得 63 分。已存历史成绩不重算。开考倒计时只用于等待开考，目前不支持限时自动收卷。
- 可选文本模型示例见 [硅基流动快速开始](https://docs.siliconflow.cn/cn/userguide/quickstart)。在本机同时填写 CHAT_URL 为 https://api.siliconflow.cn/v1/chat/completions 、CHAT_MODEL 为 Qwen/Qwen2.5-7B-Instruct 和自己的 CHAT_KEY，先核对官方价格。只用虚构试题验证，不提交凭据、个人资料或供应商响应原文。
- **推荐模型更新（实测）**：Qwen/Qwen2.5-7B-Instruct 在实测时段服务端持续读取超时，已改用 **THUDM/GLM-4-9B-0414**（接口地址与密钥不变，仅替换 CHAT_MODEL），响应稳定。模型异常统一以带错误码的 `ModelError` 返回，视频创建区分 VIDEO_CREATE_FAILED 与 VIDEO_CREATE_UNKNOWN；配置与错误码细节见 `docs/handoff/jing.md`，调用时序见 `docs/model-flow.md`。
- 视频接口状态 unavailable 表示尚无可播放地址，继续查询原任务。学衡服务连接失败时使用带标识的本地复习资料。模型测试均离线运行，不代表真实服务可用。
- 安装 requirements-dev.txt 中的依赖后，在有 Edge 的电脑运行以下命令。校验使用隔离数据，截图输出到 preview。

```text
python tests/school.py
python -m unittest discover -s tests -p test_models.py
python tests/demo.py
python tests/test_mobile_ui.py
```

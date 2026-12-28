# Android 0.5.0 校园注册故障交接

本次保留同学反馈时的安装包和业务逻辑，尚未解决部分手机获取验证码时出现的“无法连接校园服务”。普通网页可用不能说明具体原因。请先同步 main，再新建分支，提交 PR，不要覆盖其他人的工作。

## 给接手同学及其 AI 的任务

1. 使用 Android 校园包复现。入口依次是 web/app.js 的 requestCode、应用内回环服务、android/team/campus_host.py 的 CampusHandler.route 和 remote、campus/worker.mjs 的 code、campus/mail.mjs 的 send。旧 relay 和 mobile_gateway.py 不负责校园注册。PC 体验版不走这条路径。
2. 构建时 stage.py 将环境变量 CAMPUS_ENDPOINT 写入打包副本。0.5.0 公开服务地址为 https://zhiheng-campus-050.zhiheng-study-7d24.workers.dev 。请在故障手机浏览器打开该地址下的 /health，看能否拿到 campus 为 true、version 为 0.5.0 的 JSON。电脑端此次检查正常，不能代替故障手机验证。
3. 在 App 试填 invalid@example.org 点击获取验证码。这条请求预期由 Worker 返回仅限海大邮箱，不会发信。若此处也报连接失败，先查打包地址和 Android Python 的 HTTPS 请求。若能返回校验错误，再用本人海大邮箱检查发件链路。不要把他人的邮箱用于测试。
4. remote 的通用异常捕获把域名解析、TLS、超时和非 JSON 等归成一条提示。请区分异常类型并记录脱敏错误类别、耗时与状态码。检查验证码请求 25 秒客户端超时和 SMTP 18 秒超时。若仅特定域名不可达，评估使用可访问的自有 HTTPS 域名。保留证书校验，禁止写入凭据、Cookie、令牌、邮箱或验证码到日志。
5. 增加隔离测试覆盖上述情况。确认合法邮箱收码、首次设密、密码登录及本机练习均正常。PR 附复现环境、根因证据和回归结果。不要在未确认结果时自动重复发信，不要为排查擅自部署到正式库。

## 从源码开始

使用 Node 24 在根目录运行 node campus/test.mjs。此测试使用内存数据库。Android 构建见 android/team/README.md，云端见 campus/README.md。PowerShell 可设置以下非敏感变量。

    $env:CAMPUS_ENDPOINT = 'https://zhiheng-campus-050.zhiheng-study-7d24.workers.dev'
    python android/team/stage.py C:\dev\zhiheng050

使用新的空目录。测试用自己的调试签名和独立模拟器，正式签名由组长保管。不要卸载用户手机上已有的数据。无需向组长索取模型 Key 或发件授权码来排查客户端。

## 排查与修复记录（fix/jing-campus-otp）

### 已验证（电脑端网络，不能替代故障移动网络）

- `GET /health` 返回 `{"campus":true,"version":"0.5.0"}`。
- `POST /code` 使用非法邮箱返回 HTTP 400「仅支持 @dlmu.edu.cn 校园邮箱」，该校验在限流与发信之前，不触发真实邮件。
- 无令牌 `POST /state` 返回 HTTP 200 `{"login":true,"demo":false}`，说明 Worker、D1 会话查询与服务端配置在电脑端可用。
- 自动化：`node campus/test.mjs` 由 40 项增至 **44 项全部通过**；新增 `python -m unittest tests.test_campus_otp` **9 项全部通过**。

### 客户端异常分层（android/team/campus_host.py）

`remote()` 不再把所有异常合并为同一句提示，新增 `CampusRemoteError(code,status,request_id)`，并输出仅含 `op/code/http/耗时/rid` 的脱敏日志（不记录邮箱、验证码、令牌或请求体）。每次请求生成 12 位请求标识并通过 `X-Request-Id` 上送，用户提示末尾附带同一标识，便于和 logcat、Worker 日志对齐。

| code | 触发层级 | 处理方向 |
| --- | --- | --- |
| `CAMPUS_CONFIG` | 打包域名仍是占位符或非 HTTPS | 提示联系管理员，不发起请求 |
| `CAMPUS_DNS` | 域名解析失败 | 提示切换网络，可回本机练习 |
| `CAMPUS_TLS` | 证书校验/主机名失败 | 明确不会关闭证书校验，提示校时、换网或配置受信域名 |
| `CAMPUS_TIMEOUT` | 超过客户端超时 | 提示勿重复点击获取验证码，不自动重试 |
| `CAMPUS_CONNECTION` / `CAMPUS_NETWORK` | 连接中断、重置等 | 提示检查网络，可回本机练习 |
| `CAMPUS_BAD_RESPONSE` | 成功响应不是合法 JSON | 按网关/代理异常处理 |
| `CAMPUS_BAD_GATEWAY` / `CAMPUS_AUTH` / `CAMPUS_RATE_LIMIT` / `CAMPUS_HTTP_n` | 非 JSON 的 HTTP 错误页或状态码 | 按状态给出可理解提示；服务端 JSON 中的 `error` 与 `code` 原样透传 |

超时阈值本次**未调整**：验证码等请求 25 秒、学习类长请求 75 秒；`campus/mail.mjs` 的 SMTP 超时仍为 18 秒。验证码创建请求超时或结果不确定时**不做静默自动重试**，避免重复发信/重复计费。

### 自定义受信域名（android/team/stage.py）

构建期 `CAMPUS_ENDPOINT` 由“仅允许 `*.workers.dev`”放宽为“必须是合法 HTTPS 域名”，仍拒绝 HTTP、裸 IP、路径参数与查询串；`*.workers.dev` 继续可用。仅支持构建期注入，不做运行时自动故障转移，避免 `/code` 在备用域名重试造成重复发信。若故障网络对 `workers.dev` 的 SNI/DNS 不可达，由组长配置自有受信 HTTPS 域名（反代到同一 Worker、保留有效证书）后重新打包。

### 发码测试缝（campus/worker.mjs、campus/test.mjs）

`/code` 发信改为 `await (env.sendMail||send)(...)`，生产环境不配置 `sendMail` 时行为不变。测试用内存 SQLite 与注入发信覆盖：非法邮箱不发信、合法邮箱成功并落库、SMTP 失败时回滚验证码记录、60 秒内重复请求被拦截且不再次发信。

### 仍待真机与真实收件验证（无证据前不宣称全链路通过）

1. 在故障手机浏览器直接打开 `https://zhiheng-campus-050.zhiheng-study-7d24.workers.dev/health`，与同机 App 结果对比；复现时用 logcat 过滤 `campus_remote`，按 `code/rid` 确认是 DNS、TLS、超时还是网关错误页。
2. 经邮箱本人同意后，用其本人 `@dlmu.edu.cn` 邮箱实测：真实收件、验证码一次性使用、5 分钟过期、错误次数限制、首次设置密码、退出后密码登录。SMTP AUTH 成功不等于真实投递成功，需以收到邮件及 DATA 最终响应为准。
3. 若确认仅特定移动网络不可达，走自定义受信域名方案；正式 Worker 部署、Secrets 与正式签名由组长统一操作，本分支不写入任何密钥。
4. 测试 APK 使用独立模拟器与自有调试签名，不卸载、不清空同学原应用数据。

### 调试包构建与独立模拟器（不覆盖正式签名应用）

工程使用 Android Gradle Plugin 8.7.3、Chaquopy 16.1.0、compileSdk 35、Build-Tools 35.0.0，包含 `x86_64` ABI，可在模拟器运行。在装有 JDK 17 与 Android SDK 35 的机器上执行：

```powershell
$env:CAMPUS_ENDPOINT = 'https://zhiheng-campus-050.zhiheng-study-7d24.workers.dev'
python android/team/stage.py C:\dev\zhiheng050
gradle -p C:\dev\zhiheng050 :app:assembleDebug
```

`assembleDebug` 使用本机默认调试签名，产物通常在 `C:\dev\zhiheng050\app\build\outputs\apk\debug\app-debug.apk`（以构建实际输出为准）。applicationId 仍为 `cn.examlab.app.team`，**调试签名包不能覆盖已安装的正式签名 0.5.0**（签名不一致，强行覆盖只能卸载并清除本机数据）；请安装到独立模拟器或未安装正式版的测试机：`adb install -r <app-debug.apk>`。模拟器内用浏览器先验证 `/health`，再在 App 内复现，并通过 `adb logcat | findstr campus_remote` 查看脱敏错误码与请求标识。正式 release 签名与部署仍由组长负责。

### 真实发信与登录实测（2026-12-28，邮箱本人授权）

- 对授权校园邮箱发起的 `/code` 请求均返回 HTTP 200 `{}`，耗时约 1.9s、2.3s；其中一个邮箱确认实际收到验证码，证明 QQ SMTP 到校园邮箱的收件链路可用（不代表所有邮件网关、垃圾邮件策略与移动网络均无差异）。
- 使用收到的验证码首次 `POST /login`：HTTP 200，返回会话且 `needsPassword=true`，耗时约 0.59s。
- 同一验证码立即再次 `POST /login`：HTTP 400 `{"error":"验证码错误或已失效"}`，验证码一次性使用生效，耗时约 0.41s。
- 首次设置密码、错误密码拒绝与密码登录由 `campus/test.mjs` 自动化覆盖；真机 UI 上的首次设密与再次登录待在 App/模拟器补充截图。
- 5 分钟过期与连续错误次数锁定未做破坏性实测，避免额外发信与触发锁定；其逻辑由服务端 SQL 条件和自动化测试覆盖。
- 记录中不包含邮箱地址、验证码、会话令牌或任何 SMTP/模型密钥。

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

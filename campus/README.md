# 知衡 0.5.0 校园服务

Android 校园版以应用内回环服务为入口，远程业务由 Worker 和 D1 处理。保留原 PC 校园版及历史安装包。两套校园数据库相互独立，没有上传旧用户、答卷或旧数据库。本机练习另用 device50.db，邮箱字段只作本机标识。

## 运行与测试

- Node 24 运行 node campus/test.mjs，在内存 SQLite 中模拟 D1 的调用方式，使用隔离的测试身份，不连接真实邮箱、模型或线上库。
- 在 campus 目录用 Wrangler 部署。新账号先创建数据库，替换 wrangler.toml 的 database_id，远程执行 schema.sql。不要将 .env、.dev.vars、签名证书、凭据或管理员文件放入仓库。
- Worker Secrets 需要 QQ_EMAIL、QQ_SMTP_CODE、TEACHER_EMAILS、CLASS_NAMES、CHAT_KEY、CHAT_MODEL、ARK_KEY、SEEDANCE_MODEL、ADMIN_USERNAME、ADMIN_HASH、PEPPER。管理员凭据独立生成。管理员哈希由随机盐和 PBKDF2-HMAC-SHA256 生成，格式见 worker.mjs。更换 PEPPER 会影响全部密码，需事先制定迁移方案。
- 设置 CAMPUS_ENDPOINT 为部署后的 HTTPS workers.dev 域名，使用 android/team/stage.py 输出到全新的 Gradle 目录。发布版沿用原签名及包名，版本号 9。不要向他人分发本机私有目录。
- 登录状态最长 8 小时。学生首次登录后为待分班，管理员分班后才可查看对应试卷。通过教师邮箱白名单识别教师。在多次测试前留意邮箱、模型的限额。
- 手机需要能访问 workers.dev。SMTP 使用 465 端口的 TLS 连接。管理员的 mail-check 只进行 SMTP 身份验证，不发送邮件。校园邮箱实际投递仍须收件人确认。
- 学衡复习工具从本人的 study 读取已交错题，指令在手机本地处理。自由问答与连接码入口已从新版移除。没有改动旧版独立服务。模型仅用于用户确认的教学任务。视频创建限额每用户每天 2 次，整个服务每天 5 次，按 UTC 计，尝试也占用限额。任务状态无法确认时，先对照服务商记录，再处理占位，防止重复扣费。
- 课程实践小组用。首次上线正式使用前，应核实学校数据管理要求、云服务区域、发信投递及个人信息告知，限制试用范围。语音资源含 sherpa-onnx 和 Xiaoya 语音模型，保留模型卡并遵守非商用限制。

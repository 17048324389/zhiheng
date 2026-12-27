# 知衡 Android 独立体验版

0.4.2 支持可选的学衡联网问答。学生登录后打开学衡，在输入框上方点「连接在线问答」，粘贴组长私下分配的连接码。连接码仅用于问答，请勿公开。断开时点「在线设置 → 断开连接」。未连接仍能本地复习、考试和重练。

服务端在仓库的 relay 目录。使用 Wrangler 在该目录执行 `wrangler deploy`，再通过 `wrangler secret put CHAT_KEY` 配置硅基流动密钥，通过 `wrangler secret put INVITES` 配置以英文逗号分隔的随机凭证，每人使用不同的 40 位随机十六进制字符串。连接码格式为 `zh1:服务域名:个人凭证`，域名不带协议和斜杠。重新设置 INVITES 可撤销单个凭证。密钥和连接码不得写入仓库。每个凭证在单一 Cloudflare 边缘位置每分钟限制 12 次，部署前可执行 `node test.mjs` 自检。模型供应商可能单独计费。

在项目根目录执行 python android/team/stage.py <独立的空目录>。目录使用纯英文路径。用 JDK 17、Android SDK 35、Build Tools 35.0.0 和 Gradle 8.9 执行 gradle -p <该目录> :app:assembleRelease。用自己的 Android 发布证书对 app/build/outputs/apk/release/app-release-unsigned.apk 签名，使用 apksigner verify 检查。证书和密码必须在项目目录之外保存。

安装包的应用 ID 为 cn.examlab.app.team，可与原校园客户端共存。启动时由 Chaquopy 在应用进程内启动独立的本机服务，只绑定手机回环地址。只包含预置体验身份和本机数据，不会从项目中复制现有数据库或环境配置。请勿将真实试卷、个人资料或密钥用于体验版。各手机数据独立，卸载会清空。

# 知衡 Android 校园版 0.5.0

从同一证书签名的 0.4.4 覆盖安装。旧版本机记录留在原目录，校园版没有自动导入旧成绩和体验身份。请勿卸载后再装，以免清除本机数据。

## 使用

校园注册选择「注册 / 验证码」，使用 @dlmu.edu.cn 邮箱验证，首次登录设置密码。教师名单由服务端配置。学生登录后需等待管理员分班。管理员使用独立云端账号。网络不可达时可从登录页下方进入本机练习，该入口不验证邮箱归属，不连接班级。

学衡提供错题总结、重练与页面跳转，保留录音和朗读，已移除自由问答和连接码。麦克风权限按需申请。浏览器联调与手机原生录音需要分别测试。

## 构建

先按 ../../campus/README.md 配置云服务，在环境变量 CAMPUS_ENDPOINT 中写入完整的 HTTPS workers.dev 域名，不带末尾斜线。项目根目录运行 python android/team/stage.py <独立的空目录>。首次构建需要下载并校验语音资源。

用 JDK 17、Android SDK 35、Build Tools 35.0.0 和 Gradle 8.9 执行 gradle -p <该目录> :app:assembleRelease。用原有发布证书签名 app/build/outputs/apk/release/app-release-unsigned.apk 并通过 apksigner verify 核验签名。证书、密码和云端凭据必须在项目目录外保存。

应用 ID 为 cn.examlab.app.team。Chaquopy 在应用进程内启动服务，仅绑定手机回环地址。包内不包含正式数据库、QQ 授权码或模型密钥。语音模型仅用于非商业课程实践。

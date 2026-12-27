# 知衡 Android 独立体验版

在项目根目录执行 python android/team/stage.py <独立的空目录>。目录使用纯英文路径。用 JDK 17、Android SDK 35、Build Tools 35.0.0 和 Gradle 8.9 执行 gradle -p <该目录> :app:assembleRelease。用自己的 Android 发布证书对 app/build/outputs/apk/release/app-release-unsigned.apk 签名，使用 apksigner verify 检查。证书和密码必须在项目目录之外保存。

安装包的应用 ID 为 cn.examlab.app.team，可与原校园客户端共存。启动时由 Chaquopy 在应用进程内启动独立的本机服务，只绑定手机回环地址。只包含预置体验身份和本机数据，不会从项目中复制现有数据库或环境配置。请勿将真实试卷、个人资料或密钥用于体验版。各手机数据独立，卸载会清空。

# 知序 · 个人学习助手

1. 将压缩包完整解压到本机目录。
2. Windows 上准备 Python 3.13 和 Node.js（含 npm）。首次启动需要联网安装项目依赖。
3. 双击 start.bat，等待终端显示 Uvicorn running，然后打开 http://127.0.0.1:8000/ 。使用期间保持启动窗口开启。
4. 注册自己的账号，或用演示账号 demo_a、密码 StudyDemo123! 登录。
5. 默认是离线示例。真实问答可在右上角模型状态 → 配置服务和密钥中填写自己的密钥，并执行连接检查。

应用首次启动会在 extended/.runtime 中创建独立的本地 PostgreSQL 数据。原有账号、历史和用户上传文件未随源码包分发。内置数据库课程资料来自项目随附的教学资料。自定义 HTTPS 模型服务可通过 extended/.env 中的 STUDY_ALLOWED_AI_HOSTS 添加域名，保存后重启。

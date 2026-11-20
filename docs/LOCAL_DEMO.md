# Windows 新版独立演示

双击项目根目录 **启动新版演示.cmd**，等待终端显示启动完成后，打开 <http://127.0.0.1:8002>。

- 演示账号：`demo_a` 或 `demo_b`，密码：`StudyDemo123!`。
- 可在登录页点击“注册账号”自主创建新账号；注册后默认进入私有《数据库系统概论》，也可添加其他课程，数据按账号隔离。
- 首次运行创建专用本机演示数据库；以后保留课程、资料、问答和作答，初始化不会重复插入示例数据。
- AI 使用当前本机 `.env` / 进程环境中的模式、模型与密钥。登录后在 AI 信息中点击“检查连接”，可核验实际鉴权与模型可用性。示例历史会明确标记为示例记录。
- 右上角可切换五种回答方式；点击模型按钮可选择服务实际提供的模型，选择按账号保存。详见 [回答偏好与模型选择](ANSWER-PREFERENCES.md)。
- 保持网站终端运行。关闭终端或按 Ctrl+C 停止网站；再次双击可继续。不会把网站安装成后台服务。

## 环境与隔离

此入口适用于随项目保留了 `.venv-win` 和 `.runtime/review-20261118/postgres/pgsql` 的当前 Windows 环境。Python 环境缺失时先执行 `powershell -File scripts/setup.ps1`。便携 PostgreSQL 缺失时，入口给出具体提示；另一台电脑可按 README 配置自己的 PostgreSQL，再使用原 `启动知序.cmd`。

入口仅为子进程设置数据库地址，不修改真实 `.env`。它使用独立集群 `%LOCALAPPDATA%\ZhiXuDemo\postgres-data`、本机端口 `55433`、账户 `zhixu_demo` 和数据库 `study_assistant_demo`，只监听 `127.0.0.1`。它不会连接原配置中的学习库，也不会更改验收用 `55432` 服务。启动前核对服务的数据目录，端口被其他数据库占用时会退出。

集群仅用于本机演示，采用本机信任认证。数据库持久化在上述数据目录，课程上传文件仍位于项目 `.runtime/materials`。完整备份需同时备份两处。不要删除这些目录来“重新启动”。

seed 的 JSON 导出写入 `.runtime/local-demo-seed/data`，不改项目 `data/history_seed.json` 等已归档材料。迁移只作用于此入口固定的专用演示库。

## 命令行

```powershell
# 准备独立演示库并检查，不启动网站
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_local_demo.ps1 -CheckOnly

# 默认网站端口 8002；可指定其他未占用端口
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_local_demo.ps1 -Port 8002
```

专用数据库会在网站停止后继续运行，便于再次打开。需要停止它时，先关闭使用本入口的网站，再执行：

```powershell
& "$env:LOCALAPPDATA\ZhiXuDemo\pgsql\bin\pg_ctl.exe" -D "$env:LOCALAPPDATA\ZhiXuDemo\postgres-data" -m fast -w stop
```

此命令只停止本入口的专用集群，不删除数据。

# 课程资料的 Office 预览

课件名或「打开 PPTX」进入站内阅读页。桌面支持内嵌 PDF 时沿用浏览器的 PDF 阅读器，也可切换为逐页阅读。触屏和小屏默认使用同源 PDF.js，按可见页绘制，提供翻页、滚动、缩放和原件下载。支持 Fullscreen API 的浏览器显示全屏按钮。原生 PDF 资料仍走原来的 inline 接口。PDF 只保留静态页面，动画、视频及依赖特定字体的复杂版式需要用原件核对。

## 运行

Web 经课程归属校验，在本机 SQLite 队列登记资料 ID、原件路径及内容摘要后立即返回。后台进程使用独占文件锁，每次仅处理一个 Office 原件，先校验大小、SHA-256、容器结构和外部资源，再以独立的禁用宏配置调用 LibreOffice。写入完整 PDF 后原子发布，原件以只读方式打开。系统依赖为 LibreOffice Impress、Writer（原有 Word 支持）、Math、Fontconfig、中文和数学字体。前端随仓库提供 Mozilla PDF.js 5.6.205 legacy build 和 Apache-2.0 许可证。服务无需从 CDN 加载脚本，也无需 Node 构建或新的 Python 包。

默认保存位置为项目的 `.runtime/material_office_previews/`，需为本机文件系统，Web 与 worker 共享。缓存按格式、摘要及渲染版本命名。相同内容跨资料去重，访问和下载仍逐个校验权限。重命名沿用缓存；替换内容并登记新摘要时撤销旧引用；删除最后一个引用会删除 PDF。历史的预置文字副本通过原件元数据找到 PPTX，缺失的 Git LFS 原件须先恢复。此次使用 v2 缓存以重新渲染旧字体环境生成的 PDF。旧版缓存纳入容量淘汰。

默认最多 24 个等待或执行中的不同任务；压缩原件上限 50 MiB、解压总量 200 MiB、单个 PDF 上限 100 MiB，超时 240 秒。缓存按最近使用淘汰，总额 1 GiB，转换和发布前预留 512 MiB 加最大输出空间。重复打开失败任务显示原错误，点击重试才重新排队。worker 重启后继续队列，执行中断的任务最多自动重做一次；部分发布文件和临时目录会清理。上传端依旧区分自动整理（默认 20 MiB）和仅保存附件（默认 1 GiB，由 `MATERIAL_ATTACHMENT_MAX_BYTES` 配置）。代理还应限制整个 multipart 请求体并为边界和文件名留少量空间。转换上限与上传上限独立。

## Ubuntu 24.04 部署与回滚

1. 确认部署提交、Web 服务、运行用户、目录、磁盘及可用内存。检查代理的请求大小限制及临时目录。若部署目录与模板中的 `/opt/zhixu` 不同，修改 unit 中所有相应路径。若在 home 目录，还需为部署目录设置有针对性的只读和缓存读写挂载。
2. 部署前记下旧提交，备份 Web/代理配置及已有 worker unit。按站点原有方式制作 PostgreSQL 备份和原始上传文件快照，存放在有充足容量的独立位置，核验可读性。应用所需数据库版本以待部署提交中的 `alembic heads` 为准。
3. 从 Ubuntu 软件源安装依赖，重建字体索引，确认中文与数学字体匹配。若此前已装过 LibreOffice，保留原有 Writer、Impress 和版本兼容组件。

   ```sh
   sudo apt-get install --no-install-recommends libreoffice-impress libreoffice-writer libreoffice-math fontconfig fonts-noto-cjk fonts-liberation fonts-stix
   sudo fc-cache -f
   fc-match 'sans-serif:lang=zh-cn'
   fc-match 'serif:lang=zh-cn'
   soffice --headless --version
   ```

4. 按已有发布流程检出已合并的代码。以 Web 运行身份创建缓存目录，安装修改好路径和身份的 unit。示例假设应用在 `/opt/zhixu` 且 Web 以 `zhixu` 运行。生产环境须启用独立 worker。

   ```sh
   sudo install -d -m 0700 -o zhixu -g zhixu /opt/zhixu/.runtime/material_office_previews
   sudo install -m 0644 deploy/zhixu-office-preview.service /etc/systemd/system/
   sudo systemd-analyze verify /etc/systemd/system/zhixu-office-preview.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now zhixu-office-preview.service
   systemctl show zhixu-office-preview -p ActiveState -p MemoryMax -p CPUQuotaPerSecUSec
   ```

   模板为转换服务单独设置 65% 单核 CPU 配额、480 MiB 内存软阈值、640 MiB 硬限制、禁用该服务的 Swap、320 MiB 私有临时文件系统和 48 个任务上限。内存预算包含临时文件系统实际使用的页。这些是起始配额，必须结合站点实测余量确认。服务禁用网络，系统目录只读，仅缓存目录和私有临时盘可写，隐藏应用密钥文件。Web 和 PostgreSQL 应在其他 cgroup。若字体不合适，修正字体再更新渲染版本以重建缓存。
5. 按已有方式重载 Web。用测试课件和历史课件验证原件下载、页数、中文姓名、公式、图片及表格，再从两台设备同时打开同一份课件，验证只产生一个 PDF。用 `systemctl show zhixu-office-preview -p CPUUsageNSec -p MemoryCurrent -p MemoryPeak`、`journalctl -u zhixu-office-preview` 和 `df -h` 对照耗时、内存峰值及磁盘余量。检查 Web 健康接口及上传功能。可在 macOS/Windows 本地启动器中自动拉起 worker；独立运行时设置 `OFFICE_WORKER=external`，再用项目 Python 执行 `-m app.office_queue`。Linux 开发环境也可手动运行这一命令。
6. 回滚时先停用新 worker，按原部署机制切回记录的发布提交，恢复有改动的 unit 或代理配置，重载 Web 并复测 PDF、原件下载及上传。保留原始文件和数据库；队列及 v2 PDF 可先保留供诊断。旧版本只读取 v1 缓存。依赖和新缓存均可在回滚验收后单独处置。

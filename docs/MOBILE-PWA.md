# 知无不言移动端 PWA

## 本地运行

在独立分支目录执行以下命令。使用 Python 3.12 和已启动的 PostgreSQL 17。普通网页与 PWA 都从 FastAPI 根路径打开。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
createdb zhixu_pwa_demo
export DATABASE_URL=postgresql+psycopg2:///zhixu_pwa_demo
export AI_MODE=mock STUDY_WORKER=true COOKIE_SECURE=false OPENAI_API_KEY=
.venv/bin/python -m alembic upgrade head
.venv/bin/python - <<'PY'
from pathlib import Path
from scripts import seed

seed.ROOT = Path('.runtime/pwa-demo-seed')
(seed.ROOT / 'data').mkdir(parents=True, exist_ok=True)
seed.seed()
PY
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8840
```

打开 http://127.0.0.1:8840/，从注册入口创建账号，或使用 README 中的演示账号。Windows 可按 README 创建 `.venv-win` 后运行本地演示入口。`localhost` 和 `127.0.0.1` 在支持的浏览器中可作为本机安全上下文。手机通过局域网 IP 访问开发机时，安装验收需要手机信任的 HTTPS 测试地址。

## 实现

| 文件 | 用途 |
| --- | --- |
| `web/mobile.css`、`web/mobile.js` | 移动书房、底部导航、账号与设置、安全区和 Visual Viewport 键盘适配 |
| `web/app.js`、`web/courses.js`、`web/growth.js` | 复用现有业务视图和请求，增加问答抽屉、消息滚动和流式预览，修正成长图表在 CSP 下丢失样式的问题 |
| `web/math.js`、`web/vendor/` | 现有 Markdown 调用本地 KaTeX 0.19.1 生成 MathML，支持行内和独立公式。原始 HTML 继续转义，公式解析失败时显示原文。KaTeX 随附 MIT 许可。[官方选项](https://katex.org/docs/options.html) |
| `app/chat_stream.py`、`app/ai.py`、`app/main.py` | 移动问答和重试通过 `Accept: application/x-ndjson` 接收增量正文。沿用相同接口、会话权限、请求 ID、服务端校验和保存流程。 |
| `app/pwa.py`、`web/manifest.webmanifest`、`web/pwa/` | Manifest、标准图标、安卓 Maskable 图标、iOS 主屏幕图标，以及复用书房原图的移动封面 |
| `web/pwa.js`、`web/sw.js`、`web/offline.html` | 根作用域注册、系统安装引导、新版确认、公开静态资源缓存和断网提示 |
| `app/material_table_preview.py` | 支持手机在表格内部横向滚动，放大原文件下载入口的触控区 |
| `tests/test_pwa.py`、`tests/test_chat_stream.py` | 验证 PWA 端点、图标和内容版本，以及模型正文的增量解码和中断检测 |

PC 和手机都使用既有 `study_session` Cookie、FastAPI API、PostgreSQL、后台任务和附件存储。课程、问答、出题和作答按账号与课程读取。PWA 本身没有新增表。

移动端显示模型 `response.output_text.delta` 中可读的正文，完整回答仍由后端校验引用、标签及图形后保存。界面随后从 API 读取已保存结果，渲染 Markdown、公式、代码和表格。断开连接时，已经开始的服务端生成会继续运行，可从历史会话查看结果。桌面继续使用完整 JSON 响应。离线演示和本地绘图可直接返回最终结果。[OpenAI 流式事件](https://developers.openai.com/api/reference/resources/responses/streaming-events)。

### 缓存与更新

- `/sw.js` 由 FastAPI 生成，作用域为 `/`。版本来自首页、公开脚本和样式、安装资源、离线页及 worker 的内容摘要。常规发布重启应用进程即可得到新版 worker。
- 安装时只预缓存公开启动资源和离线页，合计约 0.82 MiB。首页和启动资源优先访问网络，离线启动显示公开提示。API、账号、问答、作答、附件、下载和带 Range 的预览直接走网络。
- 更新资源完整下载后进入等待状态。点「刷新到新版」会保存当前问答草稿并刷新当前窗口。关闭旧版窗口后，新 worker 也会自行激活。激活时只清理本站 PWA 的旧版本缓存。

## 手机安装

安装入口放在「账号与设置 → 安装到桌面」。从已安装窗口启动时会隐藏这个入口。

1. **iPhone**。在 Safari 打开已部署 PWA 的 HTTPS 地址，点「分享 → 添加到主屏幕」。出现「作为网页 App 打开」开关时，将其打开，再点「添加」。返回主屏幕点「知无不言」，按提示登录同一学习账号。[Apple 使用指南](https://support.apple.com/guide/iphone/open-as-web-app-iphea86e5236/27/ios/27)。
2. **Android**。在 Chrome 打开 HTTPS 地址，在站内选择「安装到桌面」，或从 Chrome 菜单选择「安装应用」或「添加到主屏幕」并确认。然后从手机桌面打开应用。[Chrome 使用指南](https://support.google.com/chrome/answer/9658361?hl=zh-Hans&co=GENIE.Platform%3DAndroid)。

## 服务器部署与 HTTPS

2026-12-02 公开探测结果

| 检查 | 观测 |
| --- | --- |
| HTTP 到 HTTPS | `http://38.60.206.26/` 返回 308 到同 IP 的 HTTPS |
| HTTPS 和证书 | 系统信任库验证通过，协商 TLS 1.3，SAN 包含该 IP。Let’s Encrypt YE1 签发，有效期截至 2026-12-07 21:31（北京时间） |
| 反向代理 | 响应标识为 `nginx/1.24.0 (Ubuntu)` |
| 资源 | HTTPS 首页、`/static/book-mark.svg`、`/api/v1/health` 返回 200。线上 `/manifest.webmanifest` 与 `/sw.js` 返回 404 |
| 主机内部 | 未读取 Nginx 实际配置、证书续期任务、CPU、内存、磁盘或 PostgreSQL 连接数 |

现有 IP 证书已覆盖 PWA 的 HTTPS 前提。优先保留这个地址、服务器和证书续期流程。Let’s Encrypt IP 证书有效期约 160 小时，续期后应重新加载 Nginx。若需要长期稳定域名或公网 IP 会变化，可以使用学校已有子域，或另行评估域名购买。当前上线无需改变公网入口。[Let’s Encrypt IP 证书](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability) · [Certbot 与 IP 自动续期](https://letsencrypt.org/2026/03/11/shorter-certs-certbot)。

得到上线授权后，在现有 HTTPS 虚拟主机中核对以下反代设置。`127.0.0.1:8000` 按实际 Uvicorn 监听地址替换。

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Host $http_host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 120s;
    proxy_cache off;
}
```

1. 沿用 HTTPS 证书路径、HTTP 跳转和 ACME 验证路径。检查现有续期定时器和续期后的 Nginx reload，查证书到期告警是否可用。保留应用使用的上传大小上限与超时。
2. 保持 `DATABASE_URL`、`APP_SECRET` 和附件目录指向既有环境，使用 `COOKIE_SECURE=true`。备份数据库和 `.runtime/materials` 等持久化目录。确认生产 Alembic 版本后，按已有上线流程应用主分支所需的迁移。分支基线的迁移头为 `024_merge_growth_textbook`。
3. 在同一发行目录发布静态文件和应用代码并重启服务。保证 `/sw.js` 直达 FastAPI，并保留其 JavaScript 类型和 `Cache-Control: no-cache`。`/manifest.webmanifest` 应返回 `application/manifest+json`，图标从 `/static/pwa/` 取得。
4. 校验 Nginx 接受流式响应的 `X-Accel-Buffering: no`。若配置忽略该头，只为问答发消息和重试路由关闭缓冲。上线前通过 `nginx -t`、GET 入口、健康检查、实际流式请求及小文件预览确认代理路径。[Nginx 代理配置](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)。
5. 在预发布环境或维护窗口观察现用服务器的 CPU、内存、磁盘余量、连接数及响应延迟。PWA 继续使用原数据库和服务，启动缓存由浏览器保存，移动封面约 82 KiB。实际并发容量和证书续期成功记录仍需主机侧确认。

## 测试与交接

后端回归使用名称以 `_test` 结尾的独立数据库。用本地运行步骤初始化相应空库后执行以下命令。

```sh
export TEST_DATABASE_URL=postgresql+psycopg2:///zhixu_pwa_test
.venv/bin/python -m pytest -q tests
node --test tests/test_frontend.js tests/test_registration_frontend.js
```

浏览器检查可用 Chromium DevTools 的 Application 面板和设备工具栏。登录后遍历书房、问答、题库与考察、资料、知识整理、学习记忆和成长中心。拖动问答宽表格与代码块，检查纵向仍保留在消息区。等待 worker 激活后断网并重新打开入口，恢复网络后点「重新连接」。用两个独立浏览器会话登录同一账号，可核对历史和新写入记录。

- 回归结果为 454 项后端测试通过、105 项前端测试通过。桌面以 1440 × 900px 对照主分支，校验登录、书房、问答和教材入口。
- 本地浏览器已实测 360、375、390、430、768px 的八个主要页面。Chrome 检查了 Manifest、图标、安装条件、缓存名单、离线入口和版本切换。WebKit iPhone 模拟检查了引导、会话抽屉和独立模式下隐藏引导的逻辑。
- 使用本地模型替身与独立 PostgreSQL 验证问答增量显示。连接中断后仍保存最终回答，重放同一请求 ID 沿用同一问答。用同一账号验证了双向问答同步，以及电脑端读取手机生成的考察与作答、上传的资料。已检查 CSV 预览、文件下载、题库导出界面和 SQL 编辑器。
- 待真机验证 iPhone 和 Android 的系统安装、桌面图标、独立窗口、刘海与底部手势区、输入法与长内容滚动。线上模型、生产反代下的流式时延、证书自动续期和并发容量尚待上线验收。Word/PPT 实际转档需在安装 LibreOffice 的环境复验。

本次改动通过独立分支向 main 发起 PR，由组员审核合并。浏览器截图位于本地 output/playwright/mobile-pwa/。[仓库协作说明](../CONTRIBUTING.md)。

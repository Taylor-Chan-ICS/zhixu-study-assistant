# 知无不言 · 个人课程学习助手

知无不言提供课程 AI 答疑和历史问答检索。历史记录支持按时间、正文关键词、课程术语和知识点组合检索，并可定位原消息。注册后进入私有的「数据库系统概论」课程，可以创建和切换其他课程。

## 运行方式

| 场景 | 入口 |
| --- | --- |
| Windows 独立演示 | 安装 Git、Git LFS 和 Python 3.12 x64，克隆仓库并执行 **git lfs pull**，双击 **双击启动_同学版.cmd**。步骤见 [Windows 同学运行说明](先看这里_同学运行说明.md) |
| Windows 已准备演示环境 | **启动新版演示.cmd** 使用独立演示库。首次安装请用同学版入口，已有演示库的位置和端口见[本机演示](docs/LOCAL_DEMO.md) |
| 自行管理 PostgreSQL 的 Windows 环境 | 按下文配置数据库和依赖，双击 **启动知序.cmd**，也可执行 PowerShell 启动命令 |
| macOS / Linux 开发 | 按下文创建环境后执行 **scripts/run.sh**。macOS 也可双击 **启动知序.command** |
| 服务器部署与手机访问 | FastAPI 与 PostgreSQL 运行在服务器端，通过 HTTPS 访问。详见[部署与 PWA 指南](docs/MOBILE-PWA.md) |

### 自行配置开发环境

需要 Python 3.12 和 PostgreSQL 17。前端由 FastAPI 直接提供，Node.js 22 用于运行前端测试。自行创建数据库，将 [.env.example](.env.example) 复制为 **.env** 并设置 **DATABASE_URL**。Windows 可运行以下命令。

~~~powershell
powershell -File scripts/setup.ps1
.\.venv-win\Scripts\python.exe -m alembic upgrade head
powershell -File scripts/run.ps1
~~~

macOS / Linux 在项目目录中执行以下命令。

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
sh scripts/run.sh
~~~

启动后访问终端给出的地址，例如 [http://127.0.0.1:8000](http://127.0.0.1:8000)。可在页面自助注册。需要演示数据时，在独立空演示库运行 **python -m scripts.seed**。已有学习库升级前请备份数据库及 **.runtime/materials/**。使用 Alembic 迁移时，**sql/schema.sql** 可作为关系结构的查阅材料。

健康检查路径为 **/api/v1/health**，接口文档路径为 **/docs**。

### 接入在线模型

在服务端环境变量或受限的 `.env` 中配置 `OPENAI_API_KEY`、`DEEPSEEK_API_KEY` 中的一项或两项，重启 Web 和学习任务进程。不要把密钥发给浏览器、写入日志或提交到仓库。`AI_MODE=auto` 优先沿用 OpenAI，仅配置 DeepSeek 时默认使用 Flash，均未配置时使用离线示例。`mock` 强制离线。`openai` 和 `deepseek` 设置默认服务商，已有的账号选择优先。

在桌面端顶部或手机端的「AI 设置」选择模型。系统只列出各家 `/models` 已确认且适配过的模型。检查连接只验证所选模型的目录权限，不生成回答。选择决定将问题、必要的课程片段及相关上下文发给哪家服务商，调用失败不会自动改投另一家。队列中的学习任务保留创建时的模型，再次手动提交失败任务时使用当前选择。

[DeepSeek Responses API](https://api-docs.deepseek.com/zh-cn/guides/responses_api/) 使用 `https://api.deepseek.com/responses`。Flash（`deepseek-flash`）支持文字和图片，Pro（`deepseek-v4-pro`）用于文字。两者均支持历史检索工具和 JSON 输出。推理项只用于本轮工具调用，不写入会话或发送给网页。

管理员可在已配置环境中运行 `python -m scripts.verify_live_ai --confirm-live --smoke --model deepseek-flash`，用合成问题检查目录鉴权、流式输出和 JSON 答案。该命令消耗少量 API 额度，不连接数据库。完整验收（不加 `--smoke`）只用于独立的 `_test` 测试库。

### AI 并发设置

每个 Web 进程内，所有问答、批改、学习任务和计划生成共用以下限制。多个进程的总容量会随进程数增加。原有 HTTP 入口限制仍生效。同时启用两家时，后台学习任务按服务商分别由一个线程领取，继续使用原有行锁和租约。

| 环境变量 | 默认值 | 用途 |
| --- | ---: | --- |
| `AI_GLOBAL_CONCURRENCY` | 10 | 同时生成的总数 |
| `OPENAI_CONCURRENCY` | 8 | OpenAI 名额 |
| `DEEPSEEK_CONCURRENCY` | 3 | 两个 DeepSeek 模型合计名额 |
| `AI_QUEUE_LIMIT` | 12 | 每家最多等待的请求数 |
| `AI_QUEUE_TIMEOUT` | 30 | 每轮生成最长排队秒数 |
| `DEEPSEEK_PRO_READ_TIMEOUT` | 100 | Pro 等待响应数据的秒数，可设 1 至 180，实际取与 `AI_TIMEOUT` 的较大值。连接超时及其他型号保持原设置 |

同一家按排队顺序处理。有空余名额的服务商按队首到达时间共享总额度。排队期间不占生成名额。调整配置后重启进程，先观察超时、限流和内存，再小幅调整。

## 功能与文档

| 模块 | 功能 |
| --- | --- |
| 学习问答 | 支持多轮追问、课程资料引用、附件与图形输出。陈氏 E-R 图可导出 SVG 或 PNG |
| 学习记忆 | 提供时间、关键词、知识点与问答类别组合检索，支持相关性和时间排序 |
| 课程资料与知识整理 | 支持批量上传和分类。自建课程优先按可用教材整理知识点，没有可用教材时使用其他资料。支持定位教材原页 |
| 题库练习 | 支持导入 CSV / JSON 题库、按历史或资料出题、回看作答、推荐专项练习和导出题目 |
| 个人成长与移动端 | 提供学习时段、待办、课程每日计划及移动端 PWA |

默认数据库课程读取 [254 项预置知识点](数据库系统概论_知识点清单.md)。原附件与文字提取版可在资料页查看。其他课程可通过[网页上传](数据准备与导入清单.md)补充资料。Word 和 PowerPoint 在线预览需要服务端安装 LibreOffice，部署步骤见 [Office 预览说明](docs/OFFICE_PREVIEW.md)。

数据库由 Alembic 管理。当前迁移头为 **029_assessment_topics**，包含 **28 张业务表**，其中 **growth_plans** 保留旧版用户计划。表结构见[数据库设计](docs/DATABASE.md)、[数据字典](docs/DATA_DICTIONARY.md)及[结构 SQL](sql/schema.sql)。

- [实验报告](docs/数据库大作业最终报告.md)与[接口说明](docs/API.md)
- [自动化测试与复现](docs/TESTING.md)与[模型人工评测](docs/AI_EVALUATION.md)
- [协作说明](CONTRIBUTING.md)与[历史版本资料](docs/archive/README.md)

## 目录

| 路径 | 内容 |
| --- | --- |
| **web/** | 页面、样式及浏览器端逻辑 |
| **app/** | FastAPI 接口、业务逻辑与 ORM 模型 |
| **migrations/**、**sql/** | Alembic 迁移、结构 SQL 和示例数据 |
| **data/**、**materials/** | 课程资源、预置索引和练习素材 |
| **tests/**、**.github/workflows/** | 自动测试和持续集成 |
| **scripts/**、**deploy/** | 运行、验证、构建脚本及部署模板 |
| **vendor/** | Windows 离线运行依赖及许可证 |

## 生成 Windows 分享包

在安装锁定依赖并执行 **git lfs pull** 后，运行 **python -m scripts.build_share_package --output <输出路径.zip>**。打包器从当前检出的 Git 版本构建，校验原附件，并生成带迁移版本、业务表数及校验和的说明。仓库中的旧版打包清单对应其归档日期。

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

将自有 OpenAI 项目密钥填入部署端 **.env** 的 **OPENAI_API_KEY**，保留 **AI_MODE=auto**，然后重启应用。有密钥时使用在线模式，无密钥时使用离线示例。也可通过 **openai** 或 **mock** 显式选择模式。默认模型及可选模型见[回答偏好与模型选择](docs/ANSWER-PREFERENCES.md)。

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

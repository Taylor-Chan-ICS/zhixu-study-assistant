# 知序 个人学习助手

## GitHub 共同开发

源码仓库：[Taylor-Chan-ICS/zhixu-study-assistant](https://github.com/Taylor-Chan-ICS/zhixu-study-assistant)。克隆后按本文配置开发环境，分支与Pull Request操作见[协作说明](CONTRIBUTING.md)。

需要完整Windows运行环境时，到[Releases](https://github.com/Taylor-Chan-ICS/zhixu-study-assistant/releases)下载完整版ZIP，包含31份原附件、便携PostgreSQL和Python离线依赖。Git仓库保留全部前后端、迁移、测试、预置文字和题库；这些大资源通过Release分发。Python解释器需安装3.12 x64，在线AI使用各自的本机密钥。

只克隆源码时可配置自己的PostgreSQL，按下方步骤启动；也可用`python scripts/import_share_bundle.py --archive 完整包路径.zip`把Release里的附件和运行依赖导入当前仓库，再用`powershell -File scripts/start_share.ps1`启动。导入只复制运行资源，不覆盖源码或已有数据库。

当前实现包含原附件、标准陈氏ER图与PNG/SVG导出、基于真实作答记忆的推荐练习。2026-11-19最新回归为270项后端、62项前端测试通过；下文及旧日期文档中的较早测试数字是历史批次。

默认以“数据库系统概论”为学习课程，提供 AI 答疑、问答保存及按时间、关键词、知识点检索历史。新账号自动获得独立的数据库课程和基础知识目录，进入课程时提供预置课件原附件及文字提取版，无需先创建课程或逐份上传；也可添加数据结构、英语等其他课程。资料整理与自主出题作为扩展功能，课程、资料、知识目录与作答按用户隔离。详细范围见 [PLAN.md](PLAN.md)。

## 本机查看

当前 Windows 环境可双击根目录 **`启动新版演示.cmd`**，打开 http://127.0.0.1:8002 。登录页点击“注册账号”可创建自己的账号，注册成功直接进入自己的“数据库系统概论”课程，不复制演示账号的聊天、资料、题库或作答。也可使用演示账号 `demo_a`、`demo_b`，密码均为 `StudyDemo123!`。账号之间的数据互相隔离。新版入口使用独立 PostgreSQL 演示库，不改原 `.env` 中的数据库连接，步骤与数据位置见 [本机演示](docs/LOCAL_DEMO.md)。

注册账号为3～32位字母、数字或下划线，以字母开头；密码至少8位，包含英文字母和数字。详细行为及接口见 [自主注册](docs/REGISTRATION.md)。

手动配置自己的 PostgreSQL 后，可使用原 `启动知序.cmd`（8000）；macOS 使用 `启动知序.command`。关闭运行服务的终端窗口会停止网站；未安装系统后台服务。迁移到新电脑时请按下方步骤准备依赖。

2026-11-18 已在独立验收库通过真实 `deepseek-flash` 的资料整理、带来源答疑、同会话追问、历史工具检索及出题作答链路。页面的 AI 信息按钮可实际检查鉴权与模型可用性；已配置密钥和验证成功分别显示。详情见 [AI 接入验收](docs/AI-INTEGRATION.md)。旧预置回答仍标记为示例。

没有密钥的新环境仍可使用明确标记的离线示例；离线内容只覆盖少量预设问题。题库导入、持久化、作答、筛选均使用 PostgreSQL。

## 从空环境启动

Windows 本轮验证：Python 3.12.4、PostgreSQL 17.7。运行网站不需要 Node.js 或前端构建；可选前端回归使用 Node 内置测试运行器。

### Windows

复制来的 `.venv` 是 macOS 环境，不能在 Windows 使用。保留原目录，新建 `.venv-win`：

```powershell
powershell -File scripts/setup.ps1
```

安装并启动 PostgreSQL 17，按本机账号创建独立演示库（命令不在 PATH 时用 PostgreSQL bin 目录的绝对路径）：

```powershell
createdb -h 127.0.0.1 -U postgres study_assistant
```

仅在本机 `.env` 设置连接地址，例如 `DATABASE_URL=postgresql+psycopg2://postgres:本机密码@127.0.0.1:5432/study_assistant`。用户名/密码中的特殊字符需 URL 编码。不要覆盖已有 `.env`。然后在项目根目录执行：

```powershell
.\.venv-win\Scripts\python.exe -m alembic upgrade head
# 只对独立空演示库执行下一条；已有学习数据不要重跑 seed
.\.venv-win\Scripts\python.exe -m scripts.seed
powershell -File scripts/run.ps1
```

Windows 启动入口只检查连接及迁移版本，再启动本地服务，不自动 seed、不自动迁移已有库。已有库升级前先备份，再手动执行 Alembic。`powershell -File scripts/run.ps1 -CheckOnly` 可只检查。

### macOS / Linux

在当前系统重建虚拟环境：

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
createdb study_assistant
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.seed
sh scripts/run.sh
```

如 PostgreSQL 需要用户名/密码，在本机 `.env` 中设置 `DATABASE_URL`；程序加载项目根目录 `.env`，已有进程环境变量优先。`.env.example` 提供不含密钥的配置说明。默认数据库地址 `postgresql+psycopg2:///study_assistant` 使用本机当前用户。

初始化仅用于独立演示数据库；已有 `demo_a` 时不重复插入，不清空数据库。示例历史以首次初始化当天的上一自然周计算，并导出固定时间戳至 `data/history_seed.json`。后续日期变化不会自动改写已有历史。

数据库结构使用 Alembic 迁移。`sql/schema.sql` 是面向课程展示的等效 SQL，只能用于空库，不能和迁移初始化叠加执行。`sql/seed.sql` 提供演示数据 SQL；含演示密码的安全哈希，不含 API 密钥。两种初始化方式择一：推荐上述 Alembic + Python seed。

## 接入 DeepSeek

服务端默认模型为 `deepseek-flash`。登录后可点击右上角模型按钮，在设置中选择当前服务实际提供的 `deepseek-flash` 或 `deepseek-v4-pro`；选择按账号保存，不自动切换或回退。根据官方 [首次调用](https://api-docs.deepseek.com/) 与 [工具调用](https://api-docs.deepseek.com/guides/tool_calls/)文档，实现 Chat Completions、非思考模式和 function tools。

由用户在本机创建或填写 `.env`（不要在聊天、仓库或截图中展示密钥）：

```dotenv
DEEPSEEK_API_KEY=在本机填写自己的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash
AI_MODE=deepseek
```

重启服务后生效。`AI_MODE=auto` 在有密钥时使用 DeepSeek；无密钥使用模拟模式。`AI_MODE=mock` 强制模拟。真实调用失败会显示失败并保留问题，**不会静默返回模拟答案**。API 消费由 DeepSeek 账户承担。

右上角“回答方式”提供基础讲解、简洁回答、详细讲解、逐步引导、考前复习五种偏好，自动保存到账号并用于后续问答。模型选择用于后续问答和新建的资料整理、出题任务；已经排队的任务保留创建时的模型。操作说明见 [回答偏好与模型选择](docs/ANSWER-PREFERENCES.md)。

服务只绑定 `127.0.0.1`，用于本地课程演示。需要对外部署时另行配置 HTTPS、`COOKIE_SECURE=true`、稳定 `APP_SECRET`、数据库权限与登录限流；本次未部署。

## 课程学习流程

1. 首次进入默认的“数据库系统概论”，自动收录教师课件、课堂练习和实验说明的文字提取版，可直接讨论 SQL、关系模式、范式等内容并回看来源；侧栏“添加其他课程”用于扩展到其他学科，其他课程的资料由用户自行上传。同一标签页刷新时继续所选课程，每门课程内可新建多个讨论。
2. 在“课程资料”查看、下载原始课件，PDF 可在浏览器打开，PPT/Word 下载后用对应软件阅读；文字提取版单独保留用于检索。上传支持“保存原文件并自动整理”（文本型 PDF、PPTX、DOCX、TXT、Markdown，默认20 MB）和“仅保存附件”（另支持 PPT、DOC，默认250 MB）。仅附件文件不参与问答和出题；扫描件需要先转文本才可检索。自动解析仍限制600页/片段、20万字符。
3. 在“知识整理”浏览知识点、持久化关键词和概要，查看原课件/聊天来源，修正或合并知识点。旧历史可点击“整理课程历史”补充梳理。
4. 在“学习问答”讨论课件和概念；聊天保存后自动排队整理。本课程内可跨会话检索历史；课件答疑附真实片段引用。
   可要求“画一个学生选课的陈氏 ER 图示例”，回答直接显示标准图形，支持查看大图、下载 SVG 和 PNG，刷新后仍可查看。支持范围与实现见 [陈氏图绘制](docs/CHEN-DIAGRAMS.md)。
5. 说“根据这门课的历史聊天考考我”，或在“考察练习”选择题量、难度和范围。AI 自主选择考点、生成新题，答案在提交后显示，历次作答自动保存。没有历史时可改选根据课件出题。
6. 单选和判断可按生成答案判定，简答保存为未评分并给出参考要点；AI 题目仍需结合教材核实。原有“我的题库”继续支持 CSV/JSON 导入及未评分练习。
7. 说“推荐做题”或在“考察练习”查看“近14天练习建议”，系统根据当前课程每题最近一次可评分作答优先安排错题相关主题，并说明题量、正确率和昨天的表现。可一键生成专项新题，后续答对后推荐会更新；样本不足及未评分题明确提示。详见 [学习记忆推荐](docs/LEARNING-RECOMMENDATIONS.md)。

自编上传示例在 [data/course_demo.md](data/course_demo.md)。旧实现记录中的验收课程属于当时环境，不保证新电脑数据库中存在。

## 预置数据库课程资料

本地整理目录中的知识性文件形成31个来源、1337个文本片段，共225271字符，包含第1—9章教师课件、课堂练习、4份实验说明及1份脱敏SQL模式示例。正式课件优先，预习版补入实质新增内容，关系代数练习采用更新答案。进入默认课程时自动按来源哈希去重收录，复用现有资料、片段和任务表，不新增数据库表，也不复制演示账号的学习记录。清单见 [课程资料整理清单](docs/课程资料整理清单.md)。

预置资料仅在本机进行文字提取和入库，状态标为“本地文字已收录”，没有执行批量AI整理。问答时从当前课程全部片段中按字面相关度选择最多4段，实际发送的资料上下文不超过14000字符；引用保留文件和幻灯片/段落位置。文字提取版与原附件分开下载，Git克隆版需从完整Release导入原附件缓存；原SQL仅提供脱敏文字。

其中3个片段的公式或否定符号提取存在歧义，保留供查看并暂停自动问答和出题引用；详情提示回看原PPT。当前自动使用范围为1334片段、224641字符，存储总量仍为1337片段、225271字符。

教材PDF正文为扫描图像，本轮未执行整本OCR，也未将教材全文纳入检索；PPT图片、E-R连线和复杂公式不能仅凭提取文字完整理解。详见 [教材读取说明](data/course_library/textbook_reading_notes.md)。管理、成绩、个人提交和配置文件不进入课程知识库；原有28题题库仅盘点，未重复导入。

## 后台与数据保留

Windows 启动脚本先只读检查数据库结构，再启动服务和后台线程；macOS/Linux 的原脚本会先执行迁移，运行前应先备份已有库。上传与生成返回任务状态，关闭网页不会取消后台处理；关闭服务后未完成任务可在重启、租约到期后恢复。失败时显示原因，保留完成批次供重试；不会悄悄改成模拟成功。

现有共享课程已按账号迁移成私有空间，原有聊天、题目与作答保留。迁移及恢复见 [docs/COURSE_MIGRATION.md](docs/COURSE_MIGRATION.md)。原文件位于 .runtime/materials；完整备份需要同时备份数据库和此目录。课程删除、公共题库、OCR和公网部署尚未纳入。

可选配置 MATERIAL_MAX_BYTES、MATERIAL_MAX_TEXT、MATERIAL_MAX_PARTS 控制单份课件处理上限；MATERIAL_MAX_COURSE_TEXT 控制资料出题时整门课的读取上限，默认200万字符，实际出题提示仍最多选用24000字符。STUDY_WORKER=false 可在独立测试环境关闭后台线程。用户上传的内容会交给当前配置的 AI 整理；系统仅检索当前账号当前课程。

## 接口与验证

- 交互接口文档：http://127.0.0.1:8000/docs ，机器格式 `/openapi.json`。
- 接口及分工：[docs/API.md](docs/API.md)；数据库设计：[docs/DATABASE.md](docs/DATABASE.md)。
- 测试及限制：[docs/TESTING.md](docs/TESTING.md)。

Windows自动测试方式见 [docs/TESTING.md](docs/TESTING.md)。测试必须连接名称以 `_test` 结尾的专用库，默认mock并逐例回滚。课程资料预置批次最终实测 **128项后端测试和31项前端回归通过**，证据位于 `.runtime/course-library-20261118/backend-full.xml` 和 `frontend-full.xml`。整库验证另核验31个来源哈希、存储与可用范围、重复安装及mock出题的23999字符实际来源预算，验证事务已回滚，未调用真实模型。此前默认课程119/28、注册114/24及更早数字为独立历史批次，不相加。本轮浏览器自动收录、来源定位、公式提示及桌面/手机检查见同目录 `browser-qa.json`。首次真实问答的范式反例错误已保留；修订后同题新会话的4个引用及3NF/BCNF判据和STJ例子通过单条人工抽查，见 `live-library-answer.json`，不代表整门课程知识正确。24题人工质量评测仍未完成，步骤见 [AI_EVALUATION.md](docs/AI_EVALUATION.md)。

完整课程报告见 [PDF 成稿](docs/数据库大作业最终报告.pdf) / [可编辑 Markdown](docs/数据库大作业最终报告.md)，配套 [AI 辅助设计过程记录](docs/AI辅助设计过程记录.md)、[查询性能实测](docs/PERFORMANCE.md) 和 [界面验收](docs/PREMIUM-QA-2026-11-18.md)。

最新版单线陈氏 E-R 图及 17 表数据字典见 [数据库设计](docs/DATABASE.md)。聊天草稿按账号、课程和会话保存在当前浏览器标签页，退出登录时清理。

可选环境变量 `AI_MAX_TOKENS` 默认 4096，用于限制每次模型输出；调高可能增加 API 用量。真实 `.env` 不应提交到代码仓库。

2026-11-13 课程空间更新已完成阶段验证，详情见 [docs/IMPLEMENTATION-2026-11-13.md](docs/IMPLEMENTATION-2026-11-13.md)。课程检索当前使用字面相关度排序与有限片段上下文；考察页面展示实际选用来源数量，不宣称覆盖完整课程。

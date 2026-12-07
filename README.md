# 知无不言 · 个人学习助手

## GitHub 共同开发

源码仓库：[Taylor-Chan-ICS/zhixu-study-assistant](https://github.com/Taylor-Chan-ICS/zhixu-study-assistant)。克隆后按本文配置开发环境，分支与Pull Request操作见[协作说明](CONTRIBUTING.md)。

手机端使用同一网站和学习账号。安装到桌面、HTTPS 部署与验收步骤见[移动端 PWA 指南](docs/MOBILE-PWA.md)。

仓库可直接浏览[前端](web/)、[后端](app/)、[31 份课程原附件](data/course_attachments/)、[便携 PostgreSQL](vendor/postgresql/pgsql/)和 [Windows Python 离线依赖](vendor/wheels-win-py312/)。扫描版教材通过 Git LFS 随克隆获取。

Windows 同学安装 Git（含 Git LFS）及 Python 3.12 x64，克隆后双击 **`双击启动_同学版.cmd`**。第一次运行会安装随仓库提供的依赖并初始化本机演示数据库。操作见[同学运行说明](先看这里_同学运行说明.md)。

当前实现包含原附件、标准陈氏 ER 图与 PNG/SVG 导出、基于作答记录的推荐练习。2026-11-22 验收通过 304 项后端和 77 项前端测试。校验范围与复现步骤见[测试记录](docs/TESTING.md)。

默认以“数据库系统概论”为学习课程，提供 AI 答疑、问答保存及按时间、关键词、知识点检索历史。学习记忆支持按问答正文片段及课程术语别名检索。可在检索结果上方切换时间排序方向，默认从近到远。可查看高亮片段，并叠加提问/回答、时间和知识点筛选。新账号自动获得独立的数据库课程和按[知识点清单](数据库系统概论_知识点清单.md)排列的 12 章、254 项预置目录，进入课程时提供预置课件原附件及文字提取版，无需先创建课程或逐份上传；也可添加数据结构、英语等其他课程。资料整理与自主出题作为扩展功能，课程、资料、知识目录与作答按用户隔离。详细范围见 [PLAN.md](PLAN.md)。

## 本机查看

团队日常测试统一登录 `public`，使用方式见[同学运行说明](先看这里_同学运行说明.md)。同学版启动时会自动准备账号。手动维护已有本机测试库时，可在项目根目录运行 `psql -d study_assistant -f sql/public_test_account.sql` 单独补建账号（库名按本机配置替换）。

当前 Windows 环境可双击根目录 **`启动新版演示.cmd`**，打开 http://127.0.0.1:8002 。登录页点击“注册账号”可创建自己的账号，注册成功直接进入自己的“数据库系统概论”课程，不复制演示账号的聊天、资料、题库或作答。也可使用演示账号 `demo_a`、`demo_b`，密码均为 `StudyDemo123!`。账号之间的数据互相隔离。新版入口使用独立 PostgreSQL 演示库，不改原 `.env` 中的数据库连接，步骤与数据位置见 [本机演示](docs/LOCAL_DEMO.md)。

注册账号为3～32位字母、数字或下划线，以字母开头；密码至少8位，包含英文字母和数字。详细行为及接口见 [自主注册](docs/REGISTRATION.md)。

手动配置自己的 PostgreSQL 后，可使用原 `启动知序.cmd`（8000）；macOS 使用 `启动知序.command`。关闭运行服务的终端窗口会停止网站；未安装系统后台服务。迁移到新电脑时请按下方步骤准备依赖。

已用真实 GPT-6.2 Astra 在独立验收库验证资料整理、课件引用、连续追问、历史检索、陈氏 ER 图和出题作答。[AI 接入验收](docs/AI-INTEGRATION.md)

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

## 接入 OpenAI 模型

在线模型默认使用 `gpt-6.2-astra`，课程问答、资料整理和出题按当前账号的模型选择运行。后端通过 Responses API 调用模型，并在本地执行受当前用户与课程约束的历史检索。[OpenAI 官方迁移指南](https://developers.openai.com/api/docs/guides/latest-model#migration-quickstart)

在项目根目录的 `.env` 中填写自己的 OpenAI 项目密钥，重启本地服务后生效。密钥仅由后端读取。

```dotenv
OPENAI_API_KEY=在本机填写自己的密钥
AI_MODE=auto
```

`auto` 在已配置 OpenAI 密钥时启用 Astra，未配置时进入离线演示。设置 `AI_MODE=openai` 可强制在线模式，缺少密钥或请求失败时页面显示原因。`AI_MODE=mock` 强制离线。升级前显式启用的旧在线模式会采用 OpenAI，原账号的回答风格和学习记录继续可用。

登录后点击右上角模型按钮可切换模型并检查连接。五种回答方式继续按账号保存。[回答偏好与模型信息](docs/ANSWER-PREFERENCES.md)

服务只绑定 `127.0.0.1`，用于本地课程演示。需要对外部署时另行配置 HTTPS、`COOKIE_SECURE=true`、稳定 `APP_SECRET`、数据库权限与登录限流；本次未部署。

## 课程学习流程

1. 首次进入默认的“数据库系统概论”，自动收录教师课件、课堂练习和实验说明的文字提取版，可直接讨论 SQL、关系模式、范式等内容并回看来源；侧栏“添加其他课程”用于扩展到其他学科，其他课程的资料由用户自行上传。同一标签页刷新时继续所选课程，每门课程内可新建多个讨论。
2. 在“课程资料”选择“打开 PDF”“打开 DOCX”等按钮，即可在新标签页查看文件。PDF、图片和纯文本直接打开，CSV 和 XLSX 按表格显示，Word 和 PowerPoint 由本机 LibreOffice 转为 PDF 预览，原文件可另行下载。上传时，“保存并整理正文”支持文本型 PDF、PPTX、DOCX、TXT 和 Markdown，默认正文整理上限 20 MiB。超过该上限的文件及 PPT、DOC、CSV、XLSX 和常见图片可作为原附件保存，默认单文件上限 1 GiB，可在本机通过 `MATERIAL_ATTACHMENT_MAX_BYTES` 调整。仅保存的附件可预览和下载，扫描件的文字检索需要先做 OCR。

《数据库系统概论》使用 254 项预置知识点，课件、问答和练习可关联清单中的条目。其他课程有可用教材时，知识整理使用教材。上传 PDF 并归入「教材」后，打开「知识整理」即可自动逐章提炼，完成的小节会陆续显示知识点和 PDF 原页链接。DOCX 教材选择「保存并整理正文」后可按正文整理。没有可用教材时，系统才从其他课程资料提炼知识点。教材启用后，课件原件和已提取正文仍可查阅，人工笔记继续显示。扫描 PDF 需有可定位的目录页码，通用原页渲染依赖 Poppler 的 `pdftoppm`。

   Word 和 PowerPoint 预览需要在运行后端的电脑上安装 [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/)。服务会查找系统安装，亦可在本机 `.env` 设置 `LIBREOFFICE_PATH` 为可执行文件的完整路径，再重启服务。转换在本机进行。Linux 服务端需启动独立的预览 worker，安装中文字体并设置资源配额，详见[部署与回滚说明](docs/OFFICE_PREVIEW.md)。
3. 在“知识整理”按章节浏览知识点。普通课程通过课件整理和手动添加收录知识点，支持修正或合并。默认数据库课程使用预置清单。
4. 在“学习问答”讨论课件和概念；问答可以关联已有知识点。本课程内可跨会话检索历史；课件答疑附真实片段引用。
   可要求“画一个学生选课的陈氏 ER 图示例”，回答直接显示标准图形，支持查看大图、下载 SVG 和 PNG，刷新后仍可查看。支持范围与实现见 [陈氏图绘制](docs/CHEN-DIAGRAMS.md)。
5. 说“根据这门课的历史聊天考考我”，或在“考察练习”选择题量、难度和范围。AI 自主选择考点、生成新题，答案在提交后显示，历次作答自动保存。没有历史时可改选根据课件出题。
6. 单选和判断可按生成答案判定，简答保存为未评分并给出参考要点；AI 题目仍需结合教材核实。原有“我的题库”继续支持 CSV/JSON 导入及未评分练习。
7. 说“推荐做题”或在“考察练习”查看“近14天练习建议”，系统根据当前课程每题最近一次可评分作答优先安排错题相关主题，并说明题量、正确率和昨天的表现。可一键生成专项新题，后续答对后推荐会更新；样本不足及未评分题明确提示。详见 [学习记忆推荐](docs/LEARNING-RECOMMENDATIONS.md)。

自编上传示例在 [data/course_demo.md](data/course_demo.md)。旧实现记录中的验收课程属于当时环境，不保证新电脑数据库中存在。

**SQL 代码题**：在「题库练习 → 自选练习」选择「本课程课件」和「代码题」，或在「我的题库 → 导入题库」点击「使用 SQL 示例题」并确认导入。电脑上左侧读题，右侧编辑；支持 SQL 高亮、行号、自动延续缩进和 Ctrl/⌘ + Enter 提交。AI 只做静态审阅，不执行 SQL；离线或模型不可用时保留作答，不给虚构分数。已有安装需要升级数据库到迁移 `011` 并重启后端。

## 预置数据库课程资料

本地整理目录中的知识性文件形成31个来源、1337个文本片段，共225271字符，包含第1—9章教师课件、课堂练习、4份实验说明及1份脱敏SQL模式示例。正式课件优先，预习版补入实质新增内容，关系代数练习采用更新答案。进入默认课程时自动按来源哈希去重收录，复用现有资料、片段和任务表，不新增数据库表，也不复制演示账号的学习记录。清单见 [课程资料整理清单](docs/课程资料整理清单.md)。

预置资料仅在本机进行文字提取和入库，状态标为“本地文字已收录”，没有执行批量AI整理。问答时从当前课程全部片段中按字面相关度选择最多4段，实际发送的资料上下文不超过14000字符；引用保留文件和幻灯片/段落位置。文字提取版与原附件分开下载，课件原件可在仓库的课程附件目录浏览。原SQL仅提供脱敏文字。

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

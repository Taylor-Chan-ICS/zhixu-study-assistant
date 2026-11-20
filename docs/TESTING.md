# 测试记录与限制

## 回答偏好与模型选择（2026-11-19）

独立 `study_assistant_preferences_test` 数据库完整回归：**161项后端通过**（70.63秒），**38项前端通过**，无失败或跳过；后端仅保留既有AnyIO弃用警告。JUnit及汇总位于 `.runtime/preferences-20261119/`。新增核验五种回答偏好、局部更新原子性、真实目录筛选及脱敏错误、账号隔离、请求实际模型编号、ContextVar并发隔离、任务模型快照和重试、前端失败回退及保存中关闭/重开设置。专用测试库另验证006→005→006迁移往返，原账号凭据及学习记录保持。

演示库升级前已备份，006升级保留原6个账号及64条消息。新增明确标记QA会话，用V4 Pro真实完成一次ACID问答与连接/偏好保存检查，耗时13.078秒；账号设置随后恢复。证据 `live-selection.json`，属于一次接入抽查，不能据此推导模型排名或知识准确率。桌面1440、手机390布局及网页保存/刷新/连接检查另行验收。此前各批次计数和真实错误保留为历史证据。

## 注册功能加入后的执行结果（2026-11-18）

完整后端 **114 passed**（45.36秒）；前端 **24项全部通过**。新增7项注册接口测试及6项注册界面测试，核验自动登录、密码原值及哈希、空空间与跨账号隔离、重名/大小写变体、非法参数、Origin/header、数据库唯一冲突恢复、确认密码、显示/隐藏密码和防重复提交。

后端 JUnit：`.runtime/registration-20261118/backend-full.xml`；前端 JUnit：`.runtime/registration-20261118/frontend-full.xml`；逐例摘要：[注册版本测试结果](registration-test-results-20261118.json)。桌面与手机实际注册验收见 [REGISTRATION.md](REGISTRATION.md)。本轮不调用真实 AI，上一版真实接入证据保留。

运行前端全套请使用 `node --test tests/test_frontend.js tests/test_registration_frontend.js`。下面保留升级前107＋18项基线；工作簿和原CSV/JSON对应这107项，新增注册7项单独记录于本节与新JSON，不冒称旧表包含114项。

## 注册功能加入前的基线（2026-11-18）

Windows x64、Python 3.12.4、PostgreSQL 17.7，依赖见 requirements.windows.lock.txt。独立测试库执行 **107 passed**（48.45 秒），无失败/跳过；另有 Node 内置运行器执行的 **18 项前端回归全部通过**。两组分开统计，工作簿只列 107 项后端用例。

后端 JUnit：.runtime/premium-20261118/tests-final.xml；前端 JUnit：.runtime/premium-20261118/frontend-final.xml。可随项目提交的逐例摘要：[JSON](test-results-20261118.json) 与 [CSV](../data/test_cases.csv)。系统测试用例表.xlsx 的 107 行与实际 pytest 节点一一对应；两个原工作表及原用例编号保留，汇总公式已扩展到新增记录。

Windows 启动脚本也已在独立 mock 测试库启动实际 HTTP 服务，首页、健康、OpenAPI、两份前端脚本和登录后 /me 均返回 200；完成后已停止临时服务。记录位于 .runtime/review-20261118/http-smoke.json。

唯一警告为 Starlette 测试客户端引用 AnyIO 弃用别名，本轮未因此失败。自动测试设置 AI_MODE=mock，真实协议分支通过 monkeypatch/受控 HTTP 响应验证，不消费生成额度。另行执行的少量真实 DeepSeek 接入验收已通过，详见下文；这两类证据均不代替人工质量评测。

## 覆盖范围

| 范围 | 验证内容 |
|---|---|
| 身份和归属 | 登录 cookie、写请求头/Origin、用户/课程隔离、越权、归属触发器 |
| 问答和历史 | 上下文、偏好、幂等、重试、生成互斥/租约、长问题、字面匹配、时间周界、组合筛选、分页、定位、引用清理 |
| 题库和练习 | JSON/CSV/BOM、格式/数量/大小、逐行错误、预览过期/归属/重验、确认幂等、整体回滚、参考与历次作答 |
| 课程闭环 | 课程创建/改名、上传解析、知识证据/关键词、人工修订保护、分批恢复、历史快照、出题、答案隐藏、客观判定、无效来源/答案/重复题拒绝 |
| 新增 6 项后端回归 | PPT 实际顺序及缺关系失败；资料零匹配排除、中文错位词命中、课程范围和英文相关度排序 |
| 新增 30 项 AI 后端回归 | 提供方错误分类与保密、有界限流重试、异常响应、课程数据指令边界、全局上下文预算、非法工具调用、实际来源预算、历史 JSON 协议及一次格式恢复、登录后连接诊断及失败反馈 |
| 18 项前端回归 | 6 项异步状态保护；4 项安全 Markdown、SQL 复制与模型标识；1 项课程创建；7 项真实连接诊断、状态区分、错误转义及弹窗迟到响应保护 |

前端测试用 Node VM 与延迟响应模拟执行真实页面函数，验证状态及 DOM 写入，不代替浏览器视觉/完整交互验收。浏览器验收单独记录于 [新版验收清单](PREMIUM-QA-2026-11-18.md)。性能实测见 [PERFORMANCE.md](PERFORMANCE.md)，没有进行公网容量或并发压测。

## Windows 复现

安装 Python 3.12、PostgreSQL 17，运行 powershell -File scripts/setup.ps1。手动创建专用空库 study_assistant_test，再执行：

```powershell
powershell -File scripts/test.ps1 -DatabaseUrl 'postgresql+psycopg2://postgres:本机密码@127.0.0.1:5432/study_assistant_test'
node --test tests/test_frontend.js
```

脚本拒绝库名不以 _test 结尾的地址，强制 mock、关闭 worker，再迁移并初始化测试数据。seed 导出写到 .runtime/test-seed，不覆盖 data/。每例用真实 PostgreSQL、事务和 savepoint 回滚；上传/预览文件为临时目录。Node 仅用于可选回归，网站不需 npm 构建。

macOS/Linux 在各自重建的 .venv 下设置 TEST_DATABASE_URL 后运行 pytest；迁移/seed 前还要把 DATABASE_URL 指向同一专用库，seed 导出亦应使用测试目录。复制来的 macOS 虚拟环境不能用于 Windows。

## 真实 AI 与历史记录

[24 题问答模板](../data/qa_cases.csv) 保持未完成状态。执行步骤见 [AI_EVALUATION.md](AI_EVALUATION.md)，需教材复核、实际执行、保存原始输出后再填结果。不能用接入可用性或自动协议测试换算回答正确率。

2026-11-18 在独立 `study_assistant_live_test` 验收库调用真实 `deepseek-flash`，完成模型目录鉴权、上传自编范式材料、知识整理、带真实课件来源的答疑、同会话追问、历史工具检索与引用、依据历史生成两题、作答前隐藏答案、提交后显示解析及保存历次作答。原始响应与每步耗时保存在 `.runtime/premium-20261118/live-ai-acceptance.json`，状态为 `passed`，共 15 个接口步骤；材料明确为自编验收内容，并非教材原文。

首次连续追问返回了普通文本，未通过结构校验，系统保留失败而没有返回模拟成功。修复历史助手消息的 JSON 封装，并加入至多一次的格式恢复后，原问题重试通过；格式恢复仍执行来源校验。该过程及自动回归已留档，不能据此宣称模型永不失败。

复现真实小样本接入验收需先使用同一独立 `_test` 数据库运行本地服务，再显式执行 `python -m scripts.verify_live_ai --confirm-live`。该命令会消费真实模型额度并新增明确命名的验收课程。已通过记录使用 `--resume` 时会拒绝再次付费重跑，不应将其作为普通 pytest 命令。

2026-11-11 的 34 项、2026-11-13 Review 的 46 项、课程扩展的 71 项、2026-11-18 初轮的 77 项及前端 6 项均为历史批次，不是当前总数。[旧实现记录](IMPLEMENTATION-2026-11-13.md) 不作为本轮重新验证真实 AI 或旧库迁移的证明。

## 当前限制

- 已支持文本 PDF/PPTX/DOCX/TXT/MD 资料解析与来源位置；扫描 OCR、旧 PPT/DOC、PDF/Word 题库识别未实现。
- AI 单选/判断按生成答案判定；简答与导入题库作答不自动评分。判定成功不等于参考答案经教材核验。
- 课件为有限候选的字面检索，没有语义向量检索；考察有来源预算和覆盖范围，不代表完整课程。
- 无流式回答、注册/找回密码、公共题库、课程删除；未验收公网容量或防滥用。
- 示例历史在首次 seed 的上一周生成，不随日期移动，不为演示修改真实记录日期。

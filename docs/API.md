# 接口说明

接口前缀 `/api/v1`。课程和账号数据接口需要登录 Cookie。注册、登录、登出和健康检查可在登录前使用。所有写请求带 `X-Requested-With: StudyAssistant`；浏览器发送的 Origin 必须与当前 Host 一致。常规业务接口成功返回 JSON，文件、预览和流式接口见对应条目。失败返回 `{"error":{"code":"...","message":"..."}}`，参数错误附 `details`。

身份和课程范围由后端确定，越权详情统一返回 404；未登录 401，校验失败 422，重复键冲突或状态冲突 409。列表返回 `items/total/page/page_size`；`knowledge_point_ids` 多选用重复查询参数。

## 账号、课程与检索

| 方法与路径 | 输入或行为 |
|---|---|
| POST `/auth/register` | `login_name,password`；账号3～32位，字母开头，字母/数字/下划线，转小写；密码8～200位且含字母与数字；201自动登录，并在同一事务中建立私有“数据库系统概论”及基础知识目录；同名409；详见 [自主注册](REGISTRATION.md) |
| POST `/auth/login` | `login_name,password`；设置 HttpOnly、SameSite=Strict cookie，24 小时有效；旧空账号幂等补建默认课程 |
| POST `/auth/logout` | 清除 cookie |
| GET `/me` | 当前账号与偏好；恢复会话时为仍无课程的账号幂等补建默认课程 |
| PATCH `/me/preferences` | 可选 `answer_style=basic/concise/detailed/guided/review`、`ai_model`；至少一项；全部验证后保存到当前账号，返回两项当前值；模型须由真实服务目录确认 |
| GET `/courses` | 仅返回当前用户拥有的课程 |
| GET `/knowledge-points` | `course_id`，返回名称、别名、章节 |
| GET/POST `/conversations` | 列表按时间倒序；新建 `title,course_id` |
| DELETE `/conversations/{id}` | 删除会话及消息关联；生成中禁止删除 |
| GET `/conversations/{id}/messages` | 按时间、编号升序，分页默认 50 |
| GET `/messages/{id}` | 消息详情，含状态、标签、引用与工具执行记录 |
| GET `/messages/{id}/diagram.svg` | 成功助手消息的教学图，检查归属。`download=true` 下载 SVG，缺图或结构无效返回 404 |
| GET `/history` | `course_id,keyword,role,sort,start_time,end_time,knowledge_point_ids,page,page_size` |
| GET `/question-banks` | 当前用户当前课程题库列表 |
| GET/DELETE `/question-banks/{id}` | 详情或删除；已有作答不可删除 |
| GET `/questions` | `course_id,bank_id,question_type,keyword,knowledge_point_ids,page,page_size` |
| GET `/questions/{id}` | 题目和选项，不返回参考答案 |
| GET `/questions/{id}/reference` | 上传文件中的 `answer,explanation`，缺失为 null |
| POST `/questions/{id}/attempts` | `submitted_answer,request_id`，重复请求不重复保存；不同作答应使用新请求编号 |
| GET `/questions/{id}/attempts` | 当前用户历次作答，按时间、编号倒序 |

`GET /history` 在当前账号和课程的成功问答正文中检索。用空白分隔多个词，每个词都须在同一条消息中匹配，顺序不限，英文字母忽略大小写。输入与课程目录中的知识点名称或别名唯一对应时，也可命中该点登记的其他写法。多词术语按完整短语识别，因此 `GROUP BY 聚合` 可以找到同时出现「分组查询」和「聚合」的消息。两个字及以上的中文片段还会查找包含该片段的课程术语，并用其已有别名搜正文，例如「范式」可命中 `3NF` 或 `BCNF`，「依赖」可命中 `FD`。历史记录无需补打标签。

`role=user|assistant` 可限定只搜提问或回答。`sort=recent` 按消息时间和编号降序，`sort=oldest` 按消息时间和编号升序。`sort=auto`（默认）和 `sort=relevance` 在有关键词时按相关性排序，优先匹配整段输入，其次按直接命中的词数，再按消息时间和编号降序。无关键词时，`auto` 和 `relevance` 使用 `recent`。响应的 `sort` 返回实际排序。关键词、消息类型、时间、知识点同时生效，多选知识点满足任意一个即可。

带关键词时，结果另外返回纯文本 `search_excerpt`（数组元素含 `text` 和布尔值 `match`），页面用它高亮原文中的命中片段。原文内容和定位信息仍可读取。零结果时，`suggested_keyword` 可返回输入句子中已登记的课程术语，点击后才重新检索。整个流程由服务端查询完成。

`GET /questions` 的 `keyword` 按题干里的完整字面子串匹配。两处均把 `%`、`_` 当作普通字符。学习记忆中，自动扩展的英文别名按完整术语匹配，例如 `COUNT` 不会在 `account` 中命中。

时间必须包含时区，如 `2026-11-02T00:00:00+08:00`，历史检索包含起止两个时刻，允许起止相同。学习记忆页面按北京时间选择到分钟，结束分钟内的记录均计入。查询参数应由 URL 编码工具生成，避免 `+` 被当空格。

## 问答与 AI

| 方法与路径 | 输入或行为 |
|---|---|
| POST `/question-banks/preview?course_id={id}` | multipart `file`；返回 `preview_id,valid_count,errors,items,expires_in` |
| POST `/question-banks/confirm` | `preview_id,name`；确认时重新校验目录并在事务中入库 |
| PUT `/messages/{id}/knowledge-points` | `knowledge_point_ids` 数组；可清空，只接受同课程标签，生成中不可修改 |
| POST `/conversations/{id}/messages` | `content`、`request_id`、可选 `attachment_ids`。问题先保存，重复提交返回同一问题及结果 |
| POST `/conversations/{id}/attachments` | 暂存本会话的文档、表格或图片。每条消息最多关联 5 份 |
| DELETE `/conversations/{id}/attachments/{aid}` | 删除本会话尚未提交的暂存附件 |
| GET `/chat-attachments/{aid}/file` | 下载本人会话的附件 |
| POST `/messages/{id}/retry` | 失败后复用原问题；完成后返回原结果，不再调用模型 |
| GET `/ai/status` | 登录后读取实际模式、当前账号的有效模型、服务域名、密钥配置布尔值和超时；不发起模型请求 |
| GET `/ai/models` | 读取真实服务目录与兼容模型清单的交集，返回 `models`（id/label/description）、`selected_model`、`default_model`；离线模式无在线可选模型，错误不伪装成功 |
| POST `/ai/check` | 实际请求服务端配置的 `/models`，校验鉴权与精确模型名；返回验证时间、耗时，不生成回答 |

发送与重试返回 `question,answer`。模型失败是一个已保存的业务状态，HTTP 200 且 `question.status=failed`、`answer=null`；前端必须检查状态并展示 `question.error`。正在生成的问题可查询其状态。生成租约到期后，发送或重试操作可以恢复该会话。

发送和重试支持 `Accept: application/x-ndjson`。流中的 `ready` 表示已开始，`preview` 提供增量正文，`result` 返回最终保存的问答，`error` 报告流读取失败。移动端使用流式方式，默认返回完整 JSON。

消息的 `diagram` 为 `null` 或包含 `kind`、`title`、`svg_url` 和 `download_url`。支持陈氏 E-R 图、经济模型图、二维坐标图与节点关系图。后端校验模型返回的图形结构并绘制 SVG，网页也可导出 PNG。[陈氏图说明](CHEN-DIAGRAMS.md)

注册、登录和 `/me` 返回账号所选模型。未选择或保留旧服务商偏好的账号使用默认模型 `gpt-6.2-astra`。模型与回答风格按账号保存。新建资料整理和考察任务在 `parameters.ai_model` 记录模型编号，跨服务商重试时更新任务模式与模型编号。已完成的历史任务保留创建时的记录。任务响应含 `ai_model`，本地预置文字入库任务为 null。

导入预览有效期 15 分钟，绑定用户，保存在 `.runtime/previews`；到期需重新上传。重复确认先查已入库记录，即使预览过期也返回原题库。单机文件预览适用于本地演示，多实例部署需共享存储。

## 题库文件约定

JSON 顶层为题目数组；CSV 一行一题，必须有表头。支持 UTF-8 与 UTF-8 BOM；不自动猜测 GBK。

| 字段 | 约定 |
|---|---|
| question_type | `single_choice/multiple_choice/true_false/short_answer/extended_answer/code` |
| stem | 必填文本，最长 12000 字符 |
| options | 选择题必填 JSON 对象，例如 `{"A":"原子性","B":"任意性"}`，2～10 个选项；其他题型留空 |
| answer | 代码题必须提供参考代码，其余题型可留空；无参考答案时只保存作答，不评分 |
| explanation | 可缺失的原始解析文本 |
| knowledge_points | JSON 数组，或 CSV 用 `|` 分隔；接受当前课程的名称、别名、编号 |

代码题（`code`）可导入，也可在自选练习中按课件或历史生成。数据库课程使用 SQL；输入代码沿用文本作答接口，以原始缩进和换行保存，不执行。在线 AI 根据题干和参考代码给出 0–100 分及修改建议；离线或模型失败只保存不计分。示例文件：`/samples/sql_code_sample.json`。

上限 5 MB、500 道题。有错误时返回题目序号（不是 CSV 物理行号），不生成可确认预览；全部合法后可确认。默认新建，不覆盖旧题库。

## AI 工具边界

`search_history(start_time?,end_time?,keyword?,knowledge_point_ids?,limit=20)`，`limit` 为 1～20 的整数。额外参数拒绝，最多两次工具调用；不允许 AI 传入 user_id、course_id、SQL。

模型最终回答为结构化 JSON，包含 `content`、`knowledge_point_ids`、`reference_ids`、`material_reference_ids`，可带 `diagram`。Markdown 放在 content 字符串内；历史助手消息也以同一 JSON 协议传递。无法解析时至多执行一次格式恢复，再按同样的模式和引用规则验证，仍不合规则失败。无效课程标签过滤；历史引用必须来自本轮工具实际返回且发给模型的消息集合，课件引用必须来自本轮实际发送的片段，再核验当前权限与记录存在性。不保存虚构引用。未找到记录明确显示，含糊条件先澄清。

课程名称、知识目录和资料属于用户数据，放在用户上下文而非系统指令中；总上下文有字符预算，完整保留本次问题。可重试的传输/服务端错误有上限与退避，401/402/403/404/429 等显示脱敏的具体原因。`/ai/status` 的已配置状态不代表连接可用；`/ai/check` 验证鉴权和模型目录，不代表回答质量通过，也不会返回密钥。

真实接口失败不降级到模拟。模拟模式通过规则和固定文本验证流程，不具有通用问答能力。

## 消息定位与重试

- GET `/knowledge-points` 新增 `history_count`：当前账号、当前课程、全部时间的成功消息数，与题目/练习数量不同。
- GET `/conversations/{id}/messages` 新增可选 `anchor_id`：权限验证后计算原消息所在页，响应的 `page` 是实际定位页；未知或其他会话消息返回 404。
- 消息响应新增 `retry_after_seconds`：pending 的剩余保护时间，完成或失败为 0；前端可先刷新状态再决定重试。
- 同会话重试检查其他活跃任务。发送、重试、删除操作会回收超时的生成状态，保留原问题，不在只读查询中改写数据。
- 默认输出上限 4096 Token，可用 `AI_MAX_TOKENS`（256～16384）配置；`finish_reason=length` 不视为成功，提示拆分问题。当前问题保留全文，较早上下文可截短并标记。

## 课程资料、知识点与考察

`GET /courses` 仅返回当前账号的私有课程。省略 `course_id` 的集合接口默认选择当前账号的首门课程，网页会显式传入当前课程编号。注册、登录或恢复会话时，为仍无课程的账号建立默认数据库课程，已有课程保留。编号由数据库分配，course_id=1不是业务假设。

| 方法与路径 | 行为 |
|---|---|
| POST /courses | name、description?，新建私有课程 |
| GET/PATCH /courses/{id} | 查看/改名；PATCH 为 name、description? |
| POST /courses/{id}/builtin-library | 为当前用户的“数据库系统概论”课程幂等收录预置文字和原附件；返回available、installed、version、source_count、chunk_count、attachment_count、attachment_installed、attachment_updated、notice；其他课程409，越权404 |
| POST /courses/{id}/materials | multipart `file`、`attachment_only`（默认 false）及可选 `display_name`、`category`。网页批量上传时每个文件独立提交，同课程相同内容去重 |
| GET /courses/{id}/materials | 分页资料列表，含处理和归档状态 |
| GET/PATCH/DELETE /materials/{id} | 查看原文片段及整理状态、重命名或删除资料 |
| PATCH /materials/{id}/category | 设置 `category`，选择具体分类或使用 `auto` 重新归档 |
| POST /materials/{id}/textbook-outline | 为 PDF 或 DOCX 教材创建或重试目录任务，按资料 ID 去重 |
| POST /materials/{id}/textbook-notes | 在线 AI 模式下，为已读取目录的 PDF 教材逐章创建或重试整理任务。`retry_failed=false` 仅创建尚未开始的章节。已完成章节和小节保留 |
| GET /materials/{id}/textbook-outline/page?page=N | 返回当前账号已整理的课程教材 PDF 原页图，`N` 从 1 开始，使用 PDF 的物理页码 |
| GET /materials/{id}/file | 受登录权限保护的下载；上传资料为原文件，系统预置资料为明确命名的文字提取版 |
| GET /materials/{id}/original | 当前账号的原附件下载。PDF 和图片支持 `inline=true`，文件响应支持 Range |
| GET /materials/{id}/preview | PDF 和图片内联打开，文本与表格分格式渲染，Office 进入阅读或转换 |
| POST /materials/{id}/preview/status | 查询、登记或重试 Office 预览任务 |
| GET /study-tasks/{id} | pending/running/success/failed、progress、error、覆盖来源、处理模式（含local文字收录） |
| POST /study-tasks/{id}/retry | 失败或租约过期可重试；已完成返回原任务，活跃任务409 |
| POST /courses/{id}/knowledge-points | 普通课程手动添加，填写 name、chapter、description。重名、已有别名或预置目录返回 409 |
| POST /courses/{id}/memory | 已停用，返回 410 |
| GET /courses/{id}/notebook | 返回知识点、关键词、教材目录和整理任务。`knowledge_source` 为 `preset`、`textbook` 或 `materials` |
| GET /knowledge-points/{id}/sources | 分页来源，含原文快照与消息或课件定位 |
| GET /knowledge-points/{id}/textbook | 知识点的教材解释及出处 |
| GET /knowledge-points/{id}/textbook/page | 对应教材 PDF 原页图 |
| PATCH /knowledge-points/{id} | name、chapter、description、merge_into?；人工修正或合并同课程知识点 |
| POST /courses/{id}/assessments | request_id、basis=history/materials、count=1..10（默认5）、difficulty=基础/适中/进阶，以及历史时间/知识点筛选 |
| GET /courses/{id}/recommendations | 只读近14天作答统计；每题最近一次在线客观判定，按知识主题返回题量、正确率、昨日计数、证据与推荐理由；不调用模型 |
| POST /courses/{id}/recommended-assessments | request_id、topic_key?、count=1..10、difficulty=基础/适中/进阶；依据当前建议创建专项任务，保留统计和来源快照，输入不符409，无建议/来源不足409 |
| GET /courses/{id}/assessments | 分页考察记录 |
| GET /assessments/{id}/questions | 有序题目与历次作答；未作答题不返回答案、解析或来源正文 |
| POST /assessment-questions/{id}/attempts | submitted_answer、request_id；幂等保存，提交后返回答案、解析与依据 |

推荐任务 `parameters.basis=recommendation`，顶层 `recommendation` 给出创建时的依据；内部教学来源和旧题题干不放入公开parameters。聊天“推荐做题/今天练什么/根据错题出题”复用同一服务，返回真实统计理由及 `assessment_task_id`；无数据时明确说明。`message.recommendation` 为所用推荐快照或null。请求解释既有推荐题时走普通问答，不另建练习。统计口径、样本门槛及评分边界见 [学习记忆推荐](LEARNING-RECOMMENDATIONS.md)。

支持文本型 PDF、PPTX、DOCX、UTF-8 TXT/Markdown。默认单文件 20 MiB、600页/片段、20万提取字符；可配置 MATERIAL_MAX_BYTES、MATERIAL_MAX_PARTS、MATERIAL_MAX_TEXT。超过限制明确失败，扫描件不做OCR。Office压缩包的解压体积与条目数也有上限。内容哈希按课程去重，不跨用户公开文件。

`attachment_only=true` 流式保存原文件，另支持旧版 PPT、DOC、表格和常见图片。默认单文件上限 1 GiB，可配置 `MATERIAL_ATTACHMENT_MAX_BYTES`。保存后创建本地完成任务，附件不产生可供问答和出题的文本片段。资料列表及详情包含 `display_name`、`original_file`（filename、size、available、download_url、preview_url）、`text_file_url`、`attachment_only`。缓存缺失时 available=false，下载返回 404。

资料分类为 `slides`（课件）、`classwork`（习题）、`lab`（实验）、`textbook`（教材）、`other`（其他）。传入具体分类会保存为手动分类。传入 `auto` 后，先按文件信息分类。名称含明确教材线索时直接归入教材，其余资料在在线模式下排队交给 AI。仅附件使用课程名及文件名，允许整理正文的资料可使用已提取的节选。省略 `category` 时按文件信息归档。资料返回 `category`、`category_source`（`manual`、`ai` 或 `rule`）和 `classification_pending`。

课程优先使用最新一份可用的上传教材。目录取自 PDF 书签、可读目录页或 DOCX 标题结构，王珊扫描版沿用已有的课程索引。`page` 为已定位的 PDF 页码，`printed_page` 为书中印刷页码，`source_page` 为目录原页。`page` 未确认时可回到目录原页。PDF 教材的 `textbook_outline.chapters` 提供各章的整理状态与按小节保存的知识点，`points[].pages` 是支持该知识点的 PDF 原页页码。正文可使用文字层或渲染后的扫描页。

有可用教材的自建课程按教材生成并展示知识点。PDF 使用逐章整理，DOCX 使用教材的正文整理任务。其余资料仍可提取可检索的正文，知识点整理延后到该课程没有可用教材时。既有课件知识点和来源保存在库中，人工维护的知识点仍可见。预置目录课程继续使用原有策略。

普通上传文件保留 `/file` 原件下载兼容性，其 `text_file_url=null`，提取文字在详情片段中查看；只有预置文字资料的 `text_file_url` 指向真实文字文件。同一普通文件先仅保存附件、后请求自动整理时，保留原资料ID和原件，新增解析任务；重复请求不重复排队。不支持直接转换的附件明确返回409，不伪报已开始解析。

`data/course_library/attachments.json` 为30份预置文字来源关联26份PPTX和4份DOCX原件，另提供1份仅附件扫描教材PDF。首次打开与再次进入默认课程均可幂等补齐附件，不替换原文字资料ID或片段。预置原附件可以从 `data/course_attachments` 读取，也兼容旧的 `.runtime/materials` 缓存。用户上传的原件位于 `.runtime/materials`，迁移或备份时需一同保存。原始SQL保留已脱敏文字入口，不提供未脱敏原件。

新版前端进入默认数据库课程时自动调用预置资料接口，无需逐份上传。当前本地目录包含31个来源、1337片段；资料内容、原文件SHA256和位置保存在`data/course_library/catalog.json`，安装复用现有资料、片段与任务表。预置任务`mode=local,status=success`表示文字已提取并保存，`parameters.builtin=true`保留来源标记，不能解释为AI已完成知识总结。教师文件中的操作步骤属于参考内容，不会成为模型系统指令。预置扫描教材通过目录和原页用于查阅。

提取有歧义的公式片段保留原文并在详情显示回看原PPT的提示，但排除在自动问答检索及材料出题来源之外。目前3个暂停片段为正式第6章理论1课件第69、72张及预习版第58张，自动可用1334片段、224641字符；存储总量为1337片段、225271字符。

答疑流式遍历当前私有课程全部资料片段，以英文词、中文重叠二元词和完整词组等字面相关度排序，结合片段首行匹配，去重并降低目录页噪声，排除零匹配，最多返回4段、14000字符，未使用向量检索。按资料出题时整门课读取上限由`MATERIAL_MAX_COURSE_TEXT`配置，默认200万字符；实际交给模型的出题来源仍受24000字符预算限制，界面显示实际选用范围。

任务创建返回202，客户端查询状态；进度表示已完成的整理批次，不是模型生成进度。后台单工作线程使用数据库租约，失败结果保留、完成批次可恢复。默认租约至少600秒，多进程靠行锁避免重复领取。STUDY_WORKER=false 仅用于关闭独立测试中的后台执行。

历史任务在创建时固定消息 ID 截止点，跨当前课程的会话读取成功消息。最多1000条、20万字符，超出须缩小范围；长消息分段并记录范围。考察最终提示最多选用2.4万字符，响应的 selected_sources/available_source_count 明确显示实际范围，不能声称覆盖整门课程。

消息可以关联已有课程知识点。“考考我”等明确意图会创建同一考察服务的任务，回答的 assessment_task_id 提供打开入口。命令消息本身不作为知识自动整理。课件检索仅在当前课程候选片段中按字面相关度排序，最多选4段，不是向量检索；message.material_references 返回实际验证过的引用。

AI 生成题与导入题分表保存。客观题（单选、多选、判断）按可识别的参考答案判定。在线主观题和代码题返回分数及反馈，代码题采用静态审阅。没有参考答案或模型不可用时，作答仍可保存。离线演示生成的考察题不评分。

## 题库工作台与成长中心

| 方法与路径 | 行为 |
| --- | --- |
| GET `/my-questions` | 汇总当前课程的导入题和生成题，可按题型、来源、作答状态、得分和知识点筛选 |
| DELETE `/my-questions/{source}/{id}` | 删除指定来源的题目及其作答 |
| POST `/my-questions/{source}/{id}/knowledge-points` | 调用在线模型为题目标注当前课程的知识点 |
| PUT `/my-questions/{source}/{id}/draft` | 暂存当前题的文字或作答附件，提交时携带草稿版本号 |
| POST `/question-export` | 按当前课程和选中题目返回导出内容 |
| POST `/question-export/pdf` | 返回试卷 PDF 或预览分页数据 |
| GET `/growth/summary`、`/growth/daily-summary` | 查询成长中心汇总及当日记录 |
| GET `/growth/activity-range`、`/growth/question-distribution` | 返回课程活动与题型分布 |
| GET/POST `/growth/todos` | 查看或新增待办 |
| PATCH/DELETE `/growth/todos/{id}` | 更新待办完成状态或删除 |
| POST `/growth/plan` | 按当前课程和北京时间日期维护每日计划 |

当前提交的请求字段与状态码可在运行实例的 `/docs` 和 `/openapi.json` 查看。

## 高峰时的请求处理

每个后端进程分别限制登录、普通 API 和聊天请求。登录单独使用 2 个名额，避免批量验证密码占满交卷通道。普通 API 最多同时处理 12 个，发送消息和重试回答合计最多同时处理 25 个。普通请求返回响应头后释放名额，下载文件不会一直占用名额。流式问答即使客户端断开，也会等后台生成结束再释放名额。等待模型时释放数据库连接，保存回答前重新校验任务归属。学习任务队列和出题线程数保持不变。

每组最多另有 128 个请求排队，登录等待上限为 45 秒，普通请求等待上限为 20 秒，问答为 120 秒。队列已满或等待超时，接口返回 HTTP 503，错误码为 `busy`，响应头包含 `Retry-After: 3`。该请求尚未进入业务处理，可保留原请求编号稍后重试。此时不应将答案标为已保存。

以上上限基于单进程的数据库连接池和工作线程数。增加进程数会同时增加连接、模型调用和内存占用。调整部署前应在 PostgreSQL 测试库验证。升级 FastAPI 时应核对请求依赖与响应头的清理顺序。

问答请求带随机的 `X-Chat-Ticket`，页面用相同票号和 Cookie 查询 `GET /api/v1/chat-queue`。返回值只含 `queued`，供单进程部署显示排队状态。非流式客户端需要等到生成结束才能收到响应头，建议对发送和重试接口设置 `proxy_read_timeout 480s;` 并关闭响应缓冲。附件问答也共用问答名额，百人文字测试不能推算附件内存峰值。

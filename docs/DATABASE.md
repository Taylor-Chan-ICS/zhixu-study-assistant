# 数据库设计与分析

迁移 `029_assessment_topics` 的 PostgreSQL 数据库共有 **28 张业务表**，其中 `growth_plans` 保存旧版用户计划。Alembic 另设版本表。应用模型位于 `app/models.py`，建库以 Alembic 迁移为准。根目录的同名 SQL 和模型文件保留了早期版本。现行表、键、约束和触发器见 [应用模型](../app/models.py)、[结构 SQL](../sql/schema.sql) 和[数据字典](DATA_DICTIONARY.md)。页面按 Asia/Shanghai 展示时间。

## 陈氏 E-R 概念图

以下四张图记录早期核心业务的概念模型。矩形为实体，菱形为联系，椭圆为主要属性，下划线为主键。1、M、N 为最大联系基数。同名实体在不同图中表示同一实体，消息自联系的端点附角色说明。

| 子图 | 矢量版 | 图片版 |
|---|---|---|
| 用户、课程与问答 | [SVG](ER-Chen-01-chat.svg) | [PNG](ER-Chen-01-chat.png) |
| 资料、任务与证据 | [SVG](ER-Chen-02-materials.svg) | [PNG](ER-Chen-02-materials.png) |
| 导入题库与练习 | [SVG](ER-Chen-03-banks.svg) | [PNG](ER-Chen-03-banks.png) |
| AI 考察与作答 | [SVG](ER-Chen-04-assessments.svg) | [PNG](ER-Chen-04-assessments.png) |

标签与引用以关系表存储。`message_knowledge_points`、`question_knowledge_points` 中的 `source` 对应图上的联系属性，当前的关联和字段见数据字典。

生成脚本：[draw_chen.py](../scripts/draw_chen.py)。旧 [ER.svg](ER.svg) 为首版历史图；[ER-courses.svg](ER-courses.svg) 为表结构概览，均不作为本版陈氏图使用。

## 关系模式与键

| 表 | 作用 | 主键及其他唯一性 |
|---|---|---|
| users | 用户、密码哈希、回答偏好及模型选择 | id；login_name 唯一 |
| courses | 用户私有课程 | id |
| conversations | 课程会话 | id |
| messages | 问答、生成状态、工具记录 | id；reply_to_id 非空时唯一；(conversation_id,request_id) 非空组合唯一 |
| knowledge_points | 知识目录、别名、编号及人工修订 | id；(course_id,name) 唯一；非空 (course_id,catalog_number) 唯一 |
| message_knowledge_points | 消息标签及来源 | (message_id,knowledge_point_id) |
| message_references | 回答引用历史消息 | (answer_message_id,source_message_id) |
| question_banks | 导入题库元数据，用户归属取自课程 | id |
| question_bank_imports | 用户级导入请求 | (user_id,request_id)，bank_id 唯一 |
| questions | 导入题目及参考答案 | id |
| question_knowledge_points | 导入题目标签及来源 | (question_id,knowledge_point_id) |
| answer_attempts | 导入题目作答 | id；(user_id,request_id) 唯一 |
| materials | 原始资料元数据 | id；storage_key 唯一；(course_id,checksum) 唯一 |
| material_chunks | 资料文本及位置 | id；(material_id,position) 唯一 |
| study_tasks | 整理、归档、考察与教材处理任务 | id；(course_id,request_id) 唯一 |
| study_task_materials | 任务关联的资料 | task_id |
| knowledge_evidence_sources | 任务产生的证据快照 | id |
| knowledge_evidence | 知识点与证据来源的关联及关键词 | id |
| assessment_questions | AI 考察题及参考、依据 | id；(task_id,position) 唯一 |
| assessment_question_topics | 生成题的有序知识点标注及名称快照 | (question_id,position) |
| assessment_attempts | AI 考察作答 | id；(question_id,request_id) 唯一 |
| preset_knowledge_contents | 多门私有课程共享的预置知识点内容 | id |
| chat_attachments | 上传后暂存于会话，发送后归入消息的附件 | id，storage_key 唯一 |
| removed_builtin_materials | 用户从课程移除的预置资料 | (course_id,source_id) |
| growth_intervals | 课程学习时段及未归入课程的旧时段 | id |
| growth_todos | 用户待办 | id，(user_id,request_id) 唯一 |
| growth_course_plans | 课程每日计划 | (course_id,day) |
| growth_plans | 旧版用户每日计划 | (user_id,day) |

可空 UNIQUE 允许多行 NULL，不能当作全表候选键。字段类型、默认值、外键删除行为、索引和 CHECK 见逐字段数据字典。

## 函数依赖与范式分析

多数实体由 `id` 决定其余属性。`users` 的 `login_name` 和 `knowledge_points` 的 `(course_id, name)` 也是候选键。题库知识点标注允许同一道题混合导入和人工来源，`source` 按题目和知识点的组合记录。引用表仅保存联系两端的编号。

第三范式要求每个非平凡函数依赖的决定因素为超键，或者被决定的属性属于某个候选键。迁移 028 消除了会话和题库中的 `course_id → user_id` 传递依赖。鉴权沿课程查找所有者。题库导入关系由 `(user_id,request_id)` 和 `bank_id` 两个候选键确定，仍能跨课程识别同一用户的重复导入请求。

- 任务与资料的关联独立保存，以任务 ID 为键。`study_tasks` 保留 `(course_id,request_id)`，继续按课程去重。
- 附件由暂存会话或所属消息确定归属。学习时段由课程或旧记录的直接用户确定归属。两组字段各有互斥约束。
- 预置目录按相同内容共享章节、说明和别名，每门课保留自己的知识点 ID、名称和目录编号。证据来源独立保存，同一任务和资料片段的相同快照可供多个知识点引用。
- 固定题型从任务设置读取，混合题型和旧版题型差异由各题保存。客观题界面从对错显示 0 或 100 分，主观题的实际分数仍随作答保存。
- `assessment_questions` 的候选键是 `id` 和 `(task_id, position)`。迁移 029 将知识点标注拆入 `assessment_question_topics`，每条标注由 `(question_id, position)` 决定。当前知识点 ID 与标注时的名称具有不同含义，同一知识点可以对应不同的历史名称。按已确认的整表函数依赖，这两张表满足 BCNF。
- `answer_attempts` 中 `question_id → user_id` 的右侧为候选键 `(user_id, request_id)` 的主属性，因此这条依赖符合 3NF。由于 `question_id` 无法唯一标识作答，这张表未达到 BCNF。用户级作答幂等使用该联合约束。

下列依赖需要结合业务规则说明。

| 关系 | 适用条件与判断 |
|---|---|
| `messages` | `CHECK` 固定角色与回复关系。将空值视为「无回复对象」时，`reply_to_id` 可推导非主属性 `role`，形成可推导的角色冗余。 |
| `message_knowledge_points` | 当前标注流程按消息整批写入同一种来源，形成 `message_id → source` 的部分依赖。数据库允许一条消息存在不同来源的标注。 |
| `materials`、`chat_attachments` | 把 SHA-256 理解为文件内容标识时，`checksum → size`。在资料表中校验和是候选键 `(course_id, checksum)` 的一部分，在附件表中它是非键字段。 |

本次按 SQL 列及现有业务规则评价范式，将选项、标签别名、历史评分详情、任务参数和考察来源的 JSONB 当作整体值。来源快照保留生成时的内容，用于回看历史考察和原始证据。

## 完整性、事务和删除

- 外键与 CHECK 限定角色、状态、来源、题型和基本内容。触发器检查跨用户和跨课程的标签、引用、作答、任务资料与证据。
- 回答指向同会话用户问题；每个问题最多一个回答。引用须属于本轮工具返回集合，且重新核验权限和存在性，该网络调用事实由应用校验。
- 考察题只能关联 quiz 任务。来源 JSONB 在模型输出入库前校验，不能单靠外键核实来源；作答前公开接口隐藏答案。
- 题库、题目和标签共用导入事务，失败整体回滚。唯一请求编号保证导入、作答、任务幂等。
- 用户问题先提交，再调用模型；保存前检查行锁和令牌。后台任务先领取租约，网络期间释放写锁，保存阶段和最终结果再次核验 token，支持失败重试和租约接管。
- 删除会话会级联清理消息、标签、引用和聊天附件。来源快照的消息引用置空，正文保留。已作答题目受 RESTRICT 保护。
- 考察题重标注和删除的最终写入，与知识点合并使用同一课程锁。重标注先调用模型，写入前重新读取课程目录。

## 索引、检索与备份

消息按会话、时间和编号索引。会话和题库按课程索引。知识点关联有反向索引，作答按用户、题目和时间索引，任务队列按状态和创建时间索引。

历史正文使用转义通配符的参数化子串匹配。课件检索在当前课程最近 1200 个候选片段中，按英文词和中文重叠二元词的匹配数排序，只返回分数大于零的前 4 条。它不等于语义检索，也不保证覆盖全部课件。普通 B-tree 不保证加速任意子串；小数据顺序扫描正常，不能编造性能提升比例。

旧课程迁移见 [COURSE_MIGRATION.md](COURSE_MIGRATION.md)。备份须同时包含数据库和 .runtime/materials 原文件。测试使用独立名称以 _test 结尾的库和临时上传/预览目录。


### 生成题知识点标注

每道题按序号保存零到多条标注。题库筛选、推荐优先采用同课程知识点 ID，试卷与导出按原顺序展示标注时的名称。改名保留快照，合并迁移关联，主动重新标注替换整组。未匹配的旧名称保留原文，正式名称优先于别名，多个知识点共用的别名不强行绑定。

迁移 029 需要暂停旧版读写，在事务内锁表、校验字符串数组、回填并核对每题的有序标签，校验失败回滚。回退至 028 时按序重建 JSONB 数组，空标注还原为 []。旧结构无法保存稳定 ID，回退前应保留备份。接口仍返回 knowledge_points 字符串数组。

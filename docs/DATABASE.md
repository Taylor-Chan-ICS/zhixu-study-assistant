# 数据库设计与分析

本文最初记录迁移 009 的 17 张业务表。题库、会话与考察题标注已按迁移 029 更新，完整结构以 Alembic 迁移、[schema.sql](../sql/schema.sql) 和 [逐字段数据字典](DATA_DICTIONARY.md) 为准。007 为默认课程增加知识点编号，008 增加大题和批改字段，009 恢复题型与选项格式的一致性约束。PostgreSQL 使用 UTF-8，时间列为 TIMESTAMP WITH TIME ZONE，页面按 Asia/Shanghai 展示。

## 陈氏 E-R 概念图

四张图共同表示当前模型。矩形为实体，菱形为联系，椭圆为主要属性，下划线为主键。全部使用黑白、单边框、单条连接线。1、M、N 为最大联系基数，可选参与和空值另在字典说明。同名实体在不同图中是同一实体；消息自联系的端点附角色说明。

| 子图 | 矢量版 | 图片版 |
|---|---|---|
| 用户、课程与问答 | [SVG](ER-Chen-01-chat.svg) | [PNG](ER-Chen-01-chat.png) |
| 资料、任务与证据 | [SVG](ER-Chen-02-materials.svg) | [PNG](ER-Chen-02-materials.png) |
| 导入题库与练习 | [SVG](ER-Chen-03-banks.svg) | [PNG](ER-Chen-03-banks.png) |
| AI 考察与作答 | [SVG](ER-Chen-04-assessments.svg) | [PNG](ER-Chen-04-assessments.png) |

图只展开主要属性，完整字段见数据字典。message_knowledge_points、question_knowledge_points、message_references 是多对多联系的关系表，因此不要求概念图出现 17 个矩形。标签关系表的 source 画为联系属性，外键表达的关系不重复画为外键属性。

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
| question_banks | 课程题库 | id |
| question_bank_imports | 一次成功导入对应的题库 | bank_id；(user_id,import_request_id) 也唯一且非空 |
| questions | 导入题目及参考答案 | id |
| question_knowledge_points | 导入题目标签及来源 | (question_id,knowledge_point_id) |
| answer_attempts | 导入题目作答 | id；(user_id,request_id) 唯一 |
| materials | 原始资料元数据 | id；storage_key 唯一；(course_id,checksum) 唯一 |
| material_chunks | 资料文本及位置 | id；(material_id,position) 唯一 |
| study_tasks | 整理/考察持久化任务 | id；(course_id,request_id) 唯一 |
| knowledge_evidence | 知识证据、关键词、快照 | id |
| assessment_questions | AI 考察题及参考、依据 | id；(task_id,position) 唯一 |
| assessment_question_topics | 考察题的有序知识点标注与原标签 | (question_id,position) |
| assessment_attempts | AI 考察作答 | id；(question_id,request_id) 唯一 |

可空 UNIQUE 允许多行 NULL，不能当作全表候选键。字段类型、默认值、外键删除行为、索引和 CHECK 见逐字段数据字典。

## 函数依赖与范式分析

一般实体存在 id → 其他字段；users 另有 login_name → id及其他字段，knowledge_points 另有 (course_id,name) → id及其他字段。两张知识点关联表的联合主键决定 source，没有 source 对部分主键的依赖；引用表仅包含联合主键。

题库元数据与题目分开，原始参考与历次作答分开，资料元数据与片段分开，减少重复更新和部分依赖。下表列出会话、题库以及作答如何处理用户归属。

| 表 | 业务函数依赖 | 取舍 |
|---|---|---|
| conversations | id → course_id, title, created_at | 用户由 courses.id → courses.user_id 确定。course_id 为非空外键，连接能唯一恢复原归属。按现有业务依赖，会话表满足 BCNF。 |
| question_banks | id → course_id, name, source_filename, created_at | 用户由所属课程确定。按当前业务依赖满足 BCNF。 |
| question_bank_imports | bank_id → user_id, import_request_id；(user_id,import_request_id) → bank_id | 两个决定因素均为候选码。预置题库可以没有导入记录，重复确认返回同一题库。 |
| answer_attempts | question_id → bank_id → course_id → user_id | user_id 属于候选键 (user_id,request_id)，是主属性。该依赖满足 3NF 的主属性条件，但决定因素不是超键，违反 BCNF。保留该列以约束用户级请求幂等 |

会话通过课程确定用户。触发器禁止跨账号移动会话，并校验题库和作答归属。归属不提供普通修改接口，课程所有者禁止修改。直接维护其他父表归属时仍需检查全部关联记录，写入时触发器不是任意父表更新的全局审计器。

考察题的知识点标注由独立关系 `assessment_question_topics(question_id, position, knowledge_point_id, label_snapshot)` 保存。候选码为题目编号与标注位置的组合。目录内的知识点通过外键关联，改名后仍可按同一编号筛题。每次标注同时保留当时的文字和顺序，因此旧试卷可以显示原标签。迁移时，课程内同名条目优先，其次使用能唯一对应的别名。无法可靠对应的文字保留，外键留空。来源 `sources` 作为出题时的引用快照继续保存。

**知识点别名。** “第三范式”和“3NF”都可用于找到同一个预置知识点。系统逐个匹配别名，并在合并知识点时一并处理这些名称。当前把别名列表随目录条目保存在 `knowledge_points.aliases`。代价是数据库无法用单个别名的行约束处理冲突，应用需要判断同名或重名别名。如果需要逐个维护别名、记录来源或按别名建立检索索引，可拆成 `knowledge_point_aliases(point_id, alias)`。

**证据关键词。** 一条证据可以带多个关键词，笔记页会逐词汇总其关联的知识点。当前把关键词随证据写入 `knowledge_evidence.keywords`，原文摘录单独保存在 `source_snapshot`。这一设计便于还原一次提取结果，但汇总要先展开列表。如果关键词检索和频率统计成为主要查询，可拆成 `knowledge_evidence_keywords(evidence_id, keyword)`，按关键词建立索引。

按课程中“单个可独立处理的业务值”为原子值的口径，别名和关键词仍是两个有意保留的多值属性。汇报时应说明用途和代价，不能仅凭 PostgreSQL 支持 JSONB 就把这两项计为严格满足逻辑 1NF，也不能仅凭考察题已拆出知识点就断言整张题表达到 BCNF。

## 完整性、事务和删除

- 外键与 CHECK 限定角色、状态、来源、题型及基本内容；触发器检查跨用户/跨课程的标签、引用、作答、任务资料和证据。
- 回答指向同会话用户问题；每个问题最多一个回答。引用须属于本轮工具返回集合，且重新核验权限和存在性，该网络调用事实由应用校验。
- 考察题只能关联 quiz 任务。来源 JSONB 在模型输出入库前校验，不能单靠外键核实来源；作答前公开接口隐藏答案。
- 题库、题目和标签共用导入事务，失败整体回滚。唯一请求编号保证导入、作答、任务幂等。
- 用户问题先提交，再调用模型；保存前检查行锁和令牌。后台任务先领取租约，网络期间释放写锁，保存阶段和最终结果再次核验 token，支持失败重试和租约接管。
- 删除会话级联清理消息、标签、引用；知识证据的消息引用置空，快照保留。已作答题目受 RESTRICT 保护，后端拒绝删题库。资料、持久化任务及考察目前不提供删除接口。

## 索引、检索与备份

消息有会话/时间/编号索引；会话索引按课程、创建时间和编号排列；题库列表也按课程、创建时间和编号建立索引；知识点关联有反向索引；作答有用户/题目/时间索引；资料、任务、证据和考察关联列有索引，任务队列有状态/创建时间索引。

历史正文使用转义通配符的参数化子串匹配。课件检索在当前课程最近 1200 个候选片段中，按英文词和中文重叠二元词的匹配数排序，只返回分数大于零的前 4 条。它不等于语义检索，也不保证覆盖全部课件。普通 B-tree 不保证加速任意子串；小数据顺序扫描正常，不能编造性能提升比例。

旧课程迁移见 [COURSE_MIGRATION.md](COURSE_MIGRATION.md)。备份须同时包含数据库和 .runtime/materials 原文件。测试使用独立名称以 _test 结尾的库和临时上传/预览目录。

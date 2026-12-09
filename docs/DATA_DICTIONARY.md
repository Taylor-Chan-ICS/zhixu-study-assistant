# 当前数据库数据字典

从执行迁移后的 PostgreSQL 结构读取表定义。共 28 张业务表，其中 growth_plans 保存旧版计划。字段类型、默认值、外键删除行为、唯一约束及 CHECK 如下。

模型中的 Python 默认值可能不等于数据库 DEFAULT；以下默认值只报告数据库实际定义。可空 UNIQUE 只保证非空组合唯一，不能直接当作全表候选键。

重建方式：在正确的 DATABASE_URL 下运行 `python -m scripts.export_data_dictionary`。触发器与归属规则见 [DATABASE.md](DATABASE.md) 和 现行 Alembic 迁移。

## answer_attempts：导入题目的历次作答

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('answer_attempts_id_seq'::regclass) |
| user_id | INTEGER | 否 | FK → users.id；删除 RESTRICT | — |
| question_id | INTEGER | 否 | FK → questions.id；删除 RESTRICT | — |
| submitted_answer | TEXT | 否 |  | — |
| is_correct | BOOLEAN | 是 |  | — |
| request_id | VARCHAR(80) | 否 |  | — |
| answered_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |
| grading | JSONB | 是 |  | — |

- UNIQUE：`user_id,request_id`。
- CHECK：`NOT grading @> jsonb_build_object('score_from_verdict', true) OR is_correct IS NOT NULL AND NOT grading ? 'score'::text`。
- 索引：`ix_attempt_history`，字段 `user_id,question_id,answered_at`。

## assessment_attempts：AI 考察题的历次作答

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('assessment_attempts_id_seq'::regclass) |
| question_id | INTEGER | 否 | FK → assessment_questions.id；删除 RESTRICT | — |
| submitted_answer | TEXT | 否 |  | — |
| is_correct | BOOLEAN | 是 |  | — |
| request_id | VARCHAR(80) | 否 |  | — |
| answered_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |
| grading | JSONB | 是 |  | — |

- UNIQUE：`question_id,request_id`。
- CHECK：`NOT grading @> jsonb_build_object('score_from_verdict', true) OR is_correct IS NOT NULL AND NOT grading ? 'score'::text`。
- 索引：`ix_assessment_attempts_question_id`，字段 `question_id`。

## assessment_question_topics：生成题的有序知识点标注及名称快照

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| question_id | INTEGER | 否 | PK，FK → assessment_questions.id，删除 CASCADE | — |
| position | INTEGER | 否 | PK | — |
| label_snapshot | TEXT | 否 |  | — |
| knowledge_point_id | INTEGER | 是 | FK → knowledge_points.id，删除 SET NULL | — |

- 序号必须大于 0。索引 `ix_assessment_topic_point` 覆盖 `knowledge_point_id,question_id`。

## assessment_questions：AI 生成考察题、答案及来源快照

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| practice_draft | JSONB | 是 |  | — |
| draft_file | BYTEA | 是 |  | — |
| id | INTEGER | 否 | PK | nextval('assessment_questions_id_seq'::regclass) |
| task_id | INTEGER | 否 | FK → study_tasks.id；删除 RESTRICT | — |
| position | INTEGER | 否 |  | — |
| question_type | VARCHAR(24) | 是 |  | — |
| stem | TEXT | 否 |  | — |
| options | JSONB | 是 |  | — |
| answer | TEXT | 否 |  | — |
| explanation | TEXT | 否 |  | — |
| sources | JSONB | 否 |  | — |

- UNIQUE：`task_id,position`。
- CHECK：`question_type::text = ANY (ARRAY['single_choice'::character varying, 'multiple_choice'::character varying, 'true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying, 'code'::character varying]::text[])`。
- 索引：`ix_assessment_questions_task_id`，字段 `task_id`。

## chat_attachments：暂存或已绑定消息的聊天附件

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('chat_attachments_id_seq'::regclass) |
| staged_conversation_id | INTEGER | 是 | FK → conversations.id；删除 CASCADE | — |
| message_id | INTEGER | 是 | FK → messages.id；删除 CASCADE | — |
| filename | VARCHAR(255) | 否 |  | — |
| storage_key | VARCHAR(80) | 否 |  | — |
| checksum | VARCHAR(64) | 否 |  | — |
| size | INTEGER | 否 |  | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |

- UNIQUE：`storage_key`。
- CHECK：`staged_conversation_id IS NULL) <> (message_id IS NULL`。
- CHECK：`size > 0`。
- 索引：`ix_chat_attachments_message_id`，字段 `message_id`。
- 索引：`ix_chat_attachments_staged_conversation_id`，字段 `staged_conversation_id`。

## conversations：课程内会话

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('conversations_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| title | VARCHAR(160) | 否 |  | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |

- 索引：`ix_conversations_course_id`，字段 `course_id`。

## courses：用户私有课程

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('courses_id_seq'::regclass) |
| name | VARCHAR(160) | 否 |  | — |
| description | TEXT | 否 |  | — |
| user_id | INTEGER | 否 | FK → users.id；删除 RESTRICT | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | now() |

- CHECK：`length(TRIM(BOTH FROM name)) > 0`。
- 索引：`ix_courses_user_id`，字段 `user_id`。

## growth_course_plans：课程每日计划

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| course_id | INTEGER | 否 | PK；FK → courses.id；删除 CASCADE | — |
| day | DATE | 否 | PK | — |
| generated_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |
| mode | VARCHAR(16) | 否 |  | — |
| items | JSONB | 否 |  | — |


## growth_intervals：课程学习时段与未归入课程的历史时段

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('growth_intervals_id_seq'::regclass) |
| course_id | INTEGER | 是 | FK → courses.id；删除 CASCADE | — |
| legacy_user_id | INTEGER | 是 | FK → users.id；删除 CASCADE | — |
| started_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |
| ended_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |

- CHECK：`ended_at > started_at`。
- CHECK：`legacy_user_id IS NULL) <> (course_id IS NULL`。
- 索引：`ix_growth_interval_course_end`，字段 `course_id,ended_at`。
- 索引：`ix_growth_interval_legacy_user_end`，字段 `legacy_user_id,ended_at`。

## growth_plans：旧版用户每日计划

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| user_id | INTEGER | 否 | PK；FK → users.id；删除 CASCADE | — |
| day | DATE | 否 | PK | — |
| generated_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |
| mode | VARCHAR(16) | 否 |  | — |
| items | JSONB | 否 |  | — |


## growth_todos：用户待办

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('growth_todos_id_seq'::regclass) |
| user_id | INTEGER | 否 | FK → users.id；删除 CASCADE | — |
| day | DATE | 否 |  | — |
| title | VARCHAR(140) | 否 |  | — |
| done | BOOLEAN | 否 |  | — |
| request_id | VARCHAR(80) | 否 |  | — |

- UNIQUE：`user_id,request_id`。
- 索引：`ix_growth_todo_day`，字段 `user_id,day`。

## knowledge_evidence：知识点的原始证据和快照

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('knowledge_evidence_id_seq'::regclass) |
| knowledge_point_id | INTEGER | 否 | FK → knowledge_points.id；删除 RESTRICT | — |
| keywords | JSONB | 否 |  | — |
| source_id | INTEGER | 否 | FK → knowledge_evidence_sources.id；删除 CASCADE | — |

- 索引：`ix_knowledge_evidence_knowledge_point_id`，字段 `knowledge_point_id`。
- 索引：`ix_knowledge_evidence_source_id`，字段 `source_id`。

## knowledge_evidence_sources：课件、教材与历史消息的证据快照

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('knowledge_evidence_sources_id_seq'::regclass) |
| task_id | INTEGER | 否 | FK → study_tasks.id；删除 RESTRICT | — |
| message_id | INTEGER | 是 | FK → messages.id；删除 SET NULL | — |
| chunk_id | INTEGER | 是 | FK → material_chunks.id；删除 RESTRICT | — |
| source_snapshot | TEXT | 否 |  | — |

- 索引：`ix_knowledge_evidence_sources_chunk_id`，字段 `chunk_id`。
- 索引：`ix_knowledge_evidence_sources_task_id`，字段 `task_id`。

## knowledge_points：课程知识目录及人工修订标记

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('knowledge_points_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| name | VARCHAR(100) | 否 |  | — |
| local_chapter | VARCHAR(100) | 是 |  | — |
| local_aliases | JSONB | 是 |  | — |
| local_description | TEXT | 是 |  | — |
| catalog_number | INTEGER | 是 |  | — |
| manually_edited | BOOLEAN | 否 |  | false |
| textbook_generated | BOOLEAN | 否 |  | false |
| preset_content_id | VARCHAR(64) | 是 | FK → preset_knowledge_contents.id；删除 RESTRICT | — |

- UNIQUE：`course_id,name`。
- UNIQUE：`course_id,catalog_number`。
- CHECK：`catalog_number IS NULL AND preset_content_id IS NULL AND local_chapter IS NOT NULL AND local_aliases IS NOT NULL AND local_description IS NOT NULL OR catalog_number IS NOT NULL AND preset_content_id IS NOT NULL AND local_chapter IS NULL AND local_aliases IS NULL AND local_description IS NULL`。

## material_chunks：按来源位置保存的资料文本

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('material_chunks_id_seq'::regclass) |
| material_id | INTEGER | 否 | FK → materials.id；删除 CASCADE | — |
| position | INTEGER | 否 |  | — |
| location | VARCHAR(120) | 否 |  | — |
| content | TEXT | 否 |  | — |

- UNIQUE：`material_id,position`。
- 索引：`ix_material_chunks_material_id`，字段 `material_id`。

## materials：课程原始资料元数据

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('materials_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| filename | VARCHAR(255) | 否 |  | — |
| storage_key | VARCHAR(80) | 否 |  | — |
| checksum | VARCHAR(64) | 否 |  | — |
| size | INTEGER | 否 |  | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |
| display_name | VARCHAR(255) | 是 |  | — |
| category | VARCHAR(16) | 是 |  | — |
| category_source | VARCHAR(16) | 否 |  | 'rule'::character varying |
| classification_request_id | VARCHAR(80) | 是 |  | — |

- UNIQUE：`course_id,checksum`。
- UNIQUE：`storage_key`。
- CHECK：`category::text = ANY (ARRAY['slides'::character varying, 'classwork'::character varying, 'lab'::character varying, 'textbook'::character varying, 'other'::character varying]::text[])`。
- CHECK：`category_source::text = ANY (ARRAY['rule'::character varying, 'ai'::character varying, 'manual'::character varying]::text[])) AND (category_source::text = 'rule'::text OR category IS NOT NULL`。
- 索引：`ix_materials_course_id`，字段 `course_id`。

## message_knowledge_points：消息与知识点多对多联系

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| message_id | INTEGER | 否 | PK；FK → messages.id；删除 CASCADE | — |
| knowledge_point_id | INTEGER | 否 | PK；FK → knowledge_points.id；删除 RESTRICT | — |
| source | VARCHAR(16) | 否 |  | — |

- CHECK：`source::text = ANY (ARRAY['ai'::character varying::text, 'manual'::character varying::text])`。
- 索引：`ix_message_kp`，字段 `knowledge_point_id,message_id`。

## message_references：回答引用历史消息的自联系

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| answer_message_id | INTEGER | 否 | PK；FK → messages.id；删除 CASCADE | — |
| source_message_id | INTEGER | 否 | PK；FK → messages.id；删除 CASCADE | — |

- CHECK：`answer_message_id <> source_message_id`。

## messages：原始问答、生成状态与工具记录

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('messages_id_seq'::regclass) |
| conversation_id | INTEGER | 否 | FK → conversations.id；删除 CASCADE | — |
| role | VARCHAR(16) | 否 |  | — |
| content | TEXT | 否 |  | — |
| status | VARCHAR(16) | 否 |  | — |
| reply_to_id | INTEGER | 是 | FK → messages.id；删除 CASCADE | — |
| request_id | VARCHAR(80) | 是 |  | — |
| generation_token | VARCHAR(64) | 是 |  | — |
| error | TEXT | 是 |  | — |
| mode | VARCHAR(16) | 是 |  | — |
| tool_trace | JSONB | 是 |  | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |
| updated_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |

- UNIQUE：`conversation_id,request_id`。
- UNIQUE：`reply_to_id`。
- CHECK：`length(TRIM(BOTH FROM content)) > 0`。
- CHECK：`role::text = 'user'::text AND reply_to_id IS NULL OR role::text = 'assistant'::text AND reply_to_id IS NOT NULL`。
- CHECK：`role::text = ANY (ARRAY['user'::character varying::text, 'assistant'::character varying::text])`。
- CHECK：`status::text = ANY (ARRAY['pending'::character varying::text, 'success'::character varying::text, 'failed'::character varying::text])`。
- 索引：`ix_message_time`，字段 `conversation_id,created_at,id`。

## preset_knowledge_contents：共享的预置知识点内容

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | VARCHAR(64) | 否 | PK | — |
| chapter | VARCHAR(100) | 否 |  | — |
| aliases | JSONB | 否 |  | — |
| description | TEXT | 否 |  | — |


## question_bank_imports：用户级题库导入请求与题库的对应关系

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| user_id | INTEGER | 否 | PK；FK → users.id；删除 RESTRICT | — |
| request_id | VARCHAR(80) | 否 | PK | — |
| bank_id | INTEGER | 否 | FK → question_banks.id；删除 CASCADE | — |

- UNIQUE：`bank_id`。

## question_banks：用户导入题库

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('question_banks_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| name | VARCHAR(160) | 否 |  | — |
| source_filename | VARCHAR(255) | 否 |  | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |

- 索引：`ix_question_banks_course_id`，字段 `course_id`。

## question_knowledge_points：导入题目与知识点多对多联系

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| question_id | INTEGER | 否 | PK；FK → questions.id；删除 CASCADE | — |
| knowledge_point_id | INTEGER | 否 | PK；FK → knowledge_points.id；删除 RESTRICT | — |
| source | VARCHAR(16) | 否 |  | — |

- CHECK：`source::text = ANY (ARRAY['upload'::character varying::text, 'manual'::character varying::text])`。
- 索引：`ix_question_kp`，字段 `knowledge_point_id,question_id`。

## questions：导入题目与原始参考答案

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| practice_draft | JSONB | 是 |  | — |
| draft_file | BYTEA | 是 |  | — |
| id | INTEGER | 否 | PK | nextval('questions_id_seq'::regclass) |
| bank_id | INTEGER | 否 | FK → question_banks.id；删除 CASCADE | — |
| question_type | VARCHAR(24) | 否 |  | — |
| stem | TEXT | 否 |  | — |
| options | JSONB | 是 |  | — |
| answer | TEXT | 是 |  | — |
| explanation | TEXT | 是 |  | — |

- CHECK：`question_type::text = ANY (ARRAY['single_choice'::character varying, 'multiple_choice'::character varying]::text[])) AND options IS NOT NULL AND jsonb_typeof(options) = 'object'::text OR (question_type::text = ANY (ARRAY['true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying, 'code'::character varying]::text[])) AND (options IS NULL OR options = 'null'::jsonb`。
- CHECK：`question_type::text = ANY (ARRAY['single_choice'::character varying, 'multiple_choice'::character varying, 'true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying, 'code'::character varying]::text[])`。
- CHECK：`length(TRIM(BOTH FROM stem)) > 0`。
- 索引：`ix_question_type`，字段 `bank_id,question_type`。

## removed_builtin_materials：已移除的预置资料

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| course_id | INTEGER | 否 | PK；FK → courses.id；删除 CASCADE | — |
| source_id | TEXT | 否 | PK | — |


## study_task_materials：学习任务关联的资料

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| task_id | INTEGER | 否 | PK；FK → study_tasks.id；删除 CASCADE | — |
| material_id | INTEGER | 否 | FK → materials.id；删除 RESTRICT | — |

- 索引：`ix_study_task_materials_material_id`，字段 `material_id`。

## study_tasks：持久化整理或考察任务、状态与覆盖范围

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('study_tasks_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| kind | VARCHAR(16) | 否 |  | — |
| status | VARCHAR(16) | 否 |  | — |
| request_id | VARCHAR(80) | 否 |  | — |
| parameters | JSONB | 否 |  | — |
| result | JSONB | 否 |  | — |
| progress | INTEGER | 否 |  | — |
| token | VARCHAR(64) | 是 |  | — |
| error | TEXT | 是 |  | — |
| mode | VARCHAR(16) | 否 |  | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |
| updated_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |

- UNIQUE：`course_id,request_id`。
- CHECK：`kind::text = ANY (ARRAY['material'::character varying, 'memory'::character varying, 'quiz'::character varying, 'classify'::character varying, 'book_outline'::character varying, 'book_notes'::character varying]::text[])`。
- CHECK：`status::text = ANY (ARRAY['pending'::character varying::text, 'running'::character varying::text, 'success'::character varying::text, 'failed'::character varying::text])`。
- 索引：`ix_study_tasks_course_id`，字段 `course_id`。
- 索引：`ix_task_queue`，字段 `status,created_at`。

## users：用户、回答偏好及模型选择

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('users_id_seq'::regclass) |
| login_name | VARCHAR(64) | 否 |  | — |
| password_hash | TEXT | 否 |  | — |
| answer_style | VARCHAR(16) | 否 |  | — |
| ai_model | VARCHAR(128) | 是 |  | — |

- UNIQUE：`login_name`。
- CHECK：`answer_style::text = ANY (ARRAY['basic'::character varying, 'concise'::character varying, 'detailed'::character varying, 'guided'::character varying, 'review'::character varying]::text[])`。

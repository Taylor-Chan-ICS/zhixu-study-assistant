# 当前数据库数据字典

从执行迁移后的 PostgreSQL 结构读取，不包含业务行数据。早期版本记录 17 张业务表。题库、会话和考察题标注条目已更新到 029，全部表以 sql/schema.sql 为准。字段类型、默认值、外键删除行为、唯一约束及 CHECK 如下。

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
- 索引：`ix_assessment_attempts_question_id`，字段 `question_id`。

## assessment_questions：AI 生成考察题、答案及来源快照

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('assessment_questions_id_seq'::regclass) |
| task_id | INTEGER | 否 | FK → study_tasks.id；删除 RESTRICT | — |
| position | INTEGER | 否 |  | — |
| question_type | VARCHAR(24) | 否 |  | — |
| stem | TEXT | 否 |  | — |
| options | JSONB | 是 |  | — |
| answer | TEXT | 否 |  | — |
| explanation | TEXT | 否 |  | — |
| sources | JSONB | 否 |  | — |

- UNIQUE：`task_id,position`。
- CHECK：`question_type::text = ANY (ARRAY['single_choice'::character varying, 'true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying]::text[])`。
- 索引：`ix_assessment_questions_task_id`，字段 `task_id`。

## assessment_question_topics：考察题的有序知识点标注

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 |
|---|---|---|---|
| question_id | INTEGER | 否 | 联合主键；外键引用 assessment_questions.id，删除题目级联清理 |
| position | INTEGER | 否 | 联合主键；从 1 开始 |
| label_snapshot | TEXT | 否 | 标注时的原始文字 |
| knowledge_point_id | INTEGER | 是 | 外键引用 knowledge_points.id，删除后置空并保留原标签 |

知识点编号与题目编号建有联合索引。触发器保证已匹配的知识点与题目属于同一课程。

## conversations：课程内会话

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('conversations_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| title | VARCHAR(160) | 否 |  | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |

- 索引：`ix_conversation_course_time`，字段 `course_id,created_at,id`。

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

## knowledge_evidence：知识点的原始证据和快照

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('knowledge_evidence_id_seq'::regclass) |
| knowledge_point_id | INTEGER | 否 | FK → knowledge_points.id；删除 RESTRICT | — |
| task_id | INTEGER | 否 | FK → study_tasks.id；删除 RESTRICT | — |
| message_id | INTEGER | 是 | FK → messages.id；删除 SET NULL | — |
| chunk_id | INTEGER | 是 | FK → material_chunks.id；删除 RESTRICT | — |
| source_snapshot | TEXT | 否 |  | — |
| keywords | JSONB | 否 |  | — |

- 索引：`ix_knowledge_evidence_knowledge_point_id`，字段 `knowledge_point_id`。
- 索引：`ix_knowledge_evidence_task_id`，字段 `task_id`。

## knowledge_points：课程知识目录及人工修订标记

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('knowledge_points_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| name | VARCHAR(100) | 否 |  | — |
| chapter | VARCHAR(100) | 否 |  | — |
| aliases | JSONB | 否 |  | — |
| description | TEXT | 否 |  | — |
| manually_edited | BOOLEAN | 否 |  | false |
| catalog_number | INTEGER | 是 |  | — |

- UNIQUE：`course_id,name`。
- UNIQUE：`course_id,catalog_number`。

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

- UNIQUE：`course_id,checksum`。
- UNIQUE：`storage_key`。
- 索引：`ix_materials_course_id`，字段 `course_id`。

## message_knowledge_points：消息与知识点多对多联系

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| message_id | INTEGER | 否 | PK；FK → messages.id；删除 CASCADE | — |
| knowledge_point_id | INTEGER | 否 | PK；FK → knowledge_points.id；删除 RESTRICT | — |
| source | VARCHAR(16) | 否 |  | — |

- CHECK：`source::text = ANY (ARRAY['ai'::character varying, 'manual'::character varying]::text[])`。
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
- CHECK：`role::text = ANY (ARRAY['user'::character varying, 'assistant'::character varying]::text[])`。
- CHECK：`status::text = ANY (ARRAY['pending'::character varying, 'success'::character varying, 'failed'::character varying]::text[])`。
- 索引：`ix_message_time`，字段 `conversation_id,created_at,id`。

## question_banks：课程题库

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('question_banks_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| name | VARCHAR(160) | 否 |  | — |
| source_filename | VARCHAR(255) | 否 |  | — |
| created_at | TIMESTAMP WITH TIME ZONE | 否 |  | — |

列表索引为 `ix_bank_course_time(course_id,created_at,id)`。

## question_bank_imports：账号导入请求与题库

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| bank_id | INTEGER | 否 | PK；FK → question_banks.id；删除 CASCADE | — |
| user_id | INTEGER | 否 | FK → users.id；删除 RESTRICT | — |
| import_request_id | VARCHAR(80) | 否 | 与 user_id 组成候选码 | — |

唯一约束为 `uq_bank_import_request(user_id,import_request_id)`。数据库核验导入用户与题库所属课程的用户一致。

## question_knowledge_points：导入题目与知识点多对多联系

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| question_id | INTEGER | 否 | PK；FK → questions.id；删除 CASCADE | — |
| knowledge_point_id | INTEGER | 否 | PK；FK → knowledge_points.id；删除 RESTRICT | — |
| source | VARCHAR(16) | 否 |  | — |

- CHECK：`source::text = ANY (ARRAY['upload'::character varying, 'manual'::character varying]::text[])`。
- 索引：`ix_question_kp`，字段 `knowledge_point_id,question_id`。

## questions：导入题目与原始参考答案

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('questions_id_seq'::regclass) |
| bank_id | INTEGER | 否 | FK → question_banks.id；删除 CASCADE | — |
| question_type | VARCHAR(24) | 否 |  | — |
| stem | TEXT | 否 |  | — |
| options | JSONB | 是 |  | — |
| answer | TEXT | 是 |  | — |
| explanation | TEXT | 是 |  | — |

- CHECK：`question_type::text = ANY (ARRAY['single_choice'::character varying, 'multiple_choice'::character varying]::text[])) AND options IS NOT NULL AND jsonb_typeof(options) = 'object'::text OR (question_type::text = ANY (ARRAY['true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying]::text[])) AND (options IS NULL OR options = 'null'::jsonb`。
- CHECK：`question_type::text = ANY (ARRAY['single_choice'::character varying, 'multiple_choice'::character varying, 'true_false'::character varying, 'short_answer'::character varying, 'extended_answer'::character varying]::text[])`。
- CHECK：`length(TRIM(BOTH FROM stem)) > 0`。
- 索引：`ix_question_type`，字段 `bank_id,question_type`。

## study_tasks：持久化整理或考察任务、状态与覆盖范围

| 字段 | PostgreSQL 类型 | 可空 | 键或引用 | 数据库默认值 |
|---|---|---|---|---|
| id | INTEGER | 否 | PK | nextval('study_tasks_id_seq'::regclass) |
| course_id | INTEGER | 否 | FK → courses.id；删除 RESTRICT | — |
| material_id | INTEGER | 是 | FK → materials.id；删除 RESTRICT | — |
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
- CHECK：`kind::text = ANY (ARRAY['material'::character varying, 'memory'::character varying, 'quiz'::character varying]::text[])`。
- CHECK：`status::text = ANY (ARRAY['pending'::character varying, 'running'::character varying, 'success'::character varying, 'failed'::character varying]::text[])`。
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

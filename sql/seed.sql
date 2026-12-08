--
-- PostgreSQL database dump
--

\restrict uxC4QFVtNYTejoMl9NhFofylz4YpsSGVjIxnbIe9ypleA4RiqeoC5zNJbp0mpqp

-- Dumped from database version 17.7
-- Dumped by pg_dump version 17.7

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.users (id, login_name, password_hash, answer_style, ai_model) FROM stdin;
1	demo_a	pbkdf2_sha256$600000$f49fbdd525bcf3a2468378556374abf9$0bfd71ff0bd99f72e50b3c75da098b79620de5b062d0039586e9c315608c3a9b	basic	\N
2	demo_b	pbkdf2_sha256$600000$b107664674a1505c8a835bb58d203183$a72b75e7b361f62f4c55e11744928ec2dc89f0412ebfcefdb303293c372b5f16	concise	\N
3	public	pbkdf2_sha256$600000$fcafa43fffc601bb7828575a693d6a7a$c8fce638a10231eb31d5dcd6886a8912a9ac06d5088e9afda7cec0017ef02427	basic	\N
\.


--
-- Data for Name: courses; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.courses (id, name, description, user_id, created_at) FROM stdin;
1	数据库系统概论	关系数据理论 · SQL · 事务管理	1	2026-11-13 20:02:24.881174+08
2	数据库系统概论	关系数据理论 · SQL · 事务管理	2	2026-11-13 20:02:25.081519+08
\.


--
-- Data for Name: question_banks; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.question_banks (id, course_id, name, source_filename, created_at) FROM stdin;
1	1	数据库基础 · 演示题库	question_bank_sample.json	2026-11-13 20:02:24.913261+08
2	2	数据库基础 · 演示题库	question_bank_sample.json	2026-11-13 20:02:25.098157+08
\.


--
-- Data for Name: questions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.questions (practice_draft, draft_file, id, bank_id, question_type, stem, options, answer, explanation) FROM stdin;
\N	\N	1	1	single_choice	以下哪项属于事务的 ACID 特性？	{"A": "原子性", "B": "任意性", "C": "重复性", "D": "可见性"}	A	ACID 包含原子性、一致性、隔离性、持久性。
\N	\N	2	1	multiple_choice	以下哪些可由数据库约束直接表达？	{"A": "主键唯一", "B": "外键引用有效", "C": "任意业务规则", "D": "字段非空"}	A,B,D	主键、外键和 NOT NULL 是常见完整性约束，任意业务规则未必能直接表达。
\N	\N	3	1	true_false	普通 B-tree 索引一定能加速任意子串匹配。	\N	错误	任意子串匹配通常不能直接利用普通 B-tree 范围定位。
\N	\N	4	1	short_answer	解释第三范式，并给出一个需要拆表的例子。	\N	对非平凡函数依赖 X → A，X 为超键或 A 为主属性。学生(学号,系号,系主任)存在不符合条件的传递依赖，可分解为学生与系。	判断范式须以明确的函数依赖和候选键为前提。
\N	\N	5	1	short_answer	什么是候选键？	\N	能够唯一标识元组且不包含多余属性的属性集合。	候选键满足唯一性与最小性。
\N	\N	6	1	short_answer	如何用 JOIN 关联学生表与院系表？	\N	SELECT s.name, d.name FROM students s JOIN departments d ON s.department_id = d.id;	ON 中明确关联条件。
\N	\N	7	1	true_false	尚未评分的作答应自动计为错误。	\N	错误	NULL 表示未知或未评分，不能当作 false。
\N	\N	8	1	short_answer	举例解释事务的原子性。	\N	转账的扣款与入账应全部成功或全部撤销。	不能只完成一半。
\N	\N	9	1	short_answer	说明 GROUP BY 与聚合函数的配合方式。	\N	GROUP BY 按指定列分组，COUNT、SUM 等对各组进行聚合。	可用 HAVING 过滤聚合后的分组。
\N	\N	10	1	short_answer	隔离性主要解决什么问题？	\N	控制并发事务相互影响，防止不符合所需隔离级别的读写异常。	不同隔离级别提供不同保证。
\N	\N	11	1	short_answer	对比脏读与不可重复读。	\N	脏读读到未提交数据；不可重复读是在同一事务中重复读取同一行而结果发生变化。	应结合数据库及隔离级别讨论。
\N	\N	12	1	short_answer	自行设计一个包含幻读现象的并发时间线。	\N	\N	\N
\N	\N	13	2	single_choice	以下哪项属于事务的 ACID 特性？	{"A": "原子性", "B": "任意性", "C": "重复性", "D": "可见性"}	A	ACID 包含原子性、一致性、隔离性、持久性。
\N	\N	14	2	multiple_choice	以下哪些可由数据库约束直接表达？	{"A": "主键唯一", "B": "外键引用有效", "C": "任意业务规则", "D": "字段非空"}	A,B,D	主键、外键和 NOT NULL 是常见完整性约束，任意业务规则未必能直接表达。
\N	\N	15	2	true_false	普通 B-tree 索引一定能加速任意子串匹配。	\N	错误	任意子串匹配通常不能直接利用普通 B-tree 范围定位。
\N	\N	16	2	short_answer	解释第三范式，并给出一个需要拆表的例子。	\N	对非平凡函数依赖 X → A，X 为超键或 A 为主属性。学生(学号,系号,系主任)存在不符合条件的传递依赖，可分解为学生与系。	判断范式须以明确的函数依赖和候选键为前提。
\N	\N	17	2	short_answer	什么是候选键？	\N	能够唯一标识元组且不包含多余属性的属性集合。	候选键满足唯一性与最小性。
\N	\N	18	2	short_answer	如何用 JOIN 关联学生表与院系表？	\N	SELECT s.name, d.name FROM students s JOIN departments d ON s.department_id = d.id;	ON 中明确关联条件。
\N	\N	19	2	true_false	尚未评分的作答应自动计为错误。	\N	错误	NULL 表示未知或未评分，不能当作 false。
\N	\N	20	2	short_answer	举例解释事务的原子性。	\N	转账的扣款与入账应全部成功或全部撤销。	不能只完成一半。
\N	\N	21	2	short_answer	说明 GROUP BY 与聚合函数的配合方式。	\N	GROUP BY 按指定列分组，COUNT、SUM 等对各组进行聚合。	可用 HAVING 过滤聚合后的分组。
\N	\N	22	2	short_answer	隔离性主要解决什么问题？	\N	控制并发事务相互影响，防止不符合所需隔离级别的读写异常。	不同隔离级别提供不同保证。
\N	\N	23	2	short_answer	对比脏读与不可重复读。	\N	脏读读到未提交数据；不可重复读是在同一事务中重复读取同一行而结果发生变化。	应结合数据库及隔离级别讨论。
\N	\N	24	2	short_answer	自行设计一个包含幻读现象的并发时间线。	\N	\N	\N
\.


--
-- Data for Name: answer_attempts; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.answer_attempts (id, user_id, question_id, submitted_answer, is_correct, request_id, answered_at, grading) FROM stdin;
1	1	1	演示作答 1	\N	seed-1-1-0	2026-11-03 10:00:00+08	\N
2	1	1	演示作答 2	\N	seed-1-1-1	2026-11-03 11:00:00+08	\N
3	1	2	演示作答 1	\N	seed-1-2-0	2026-11-03 10:00:00+08	\N
4	1	2	演示作答 2	\N	seed-1-2-1	2026-11-03 11:00:00+08	\N
5	2	13	演示作答 1	\N	seed-2-13-0	2026-11-03 10:00:00+08	\N
6	2	13	演示作答 2	\N	seed-2-13-1	2026-11-03 11:00:00+08	\N
7	2	14	演示作答 1	\N	seed-2-14-0	2026-11-03 10:00:00+08	\N
8	2	14	演示作答 2	\N	seed-2-14-1	2026-11-03 11:00:00+08	\N
\.


--
-- Data for Name: study_tasks; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.study_tasks (id, course_id, kind, status, request_id, parameters, result, progress, token, error, mode, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: assessment_questions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.assessment_questions (practice_draft, draft_file, id, task_id, "position", question_type, stem, options, answer, explanation, knowledge_points, sources) FROM stdin;
\.


--
-- Data for Name: assessment_attempts; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.assessment_attempts (id, question_id, submitted_answer, is_correct, request_id, answered_at, grading) FROM stdin;
\.


--
-- Data for Name: conversations; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.conversations (id, course_id, title, created_at) FROM stdin;
1	1	第三范式学习笔记	2026-11-02 10:00:00+08
2	1	SQL 与连接	2026-11-03 10:00:00+08
3	1	事务与并发	2026-11-04 10:00:00+08
4	1	范式复习	2026-11-05 10:00:00+08
5	1	索引的使用	2026-11-06 10:00:00+08
6	2	第三范式学习笔记	2026-11-02 10:00:00+08
7	2	SQL 与连接	2026-11-03 10:00:00+08
8	2	事务与并发	2026-11-04 10:00:00+08
9	2	范式复习	2026-11-05 10:00:00+08
10	2	索引的使用	2026-11-06 10:00:00+08
\.


--
-- Data for Name: messages; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.messages (id, conversation_id, role, content, status, reply_to_id, request_id, generation_token, error, mode, tool_trace, created_at, updated_at) FROM stdin;
1	1	user	第三范式是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-02 10:00:00+08	2026-11-02 10:00:00+08
2	1	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	1	\N	\N	\N	mock	\N	2026-11-02 10:01:00+08	2026-11-02 10:00:00+08
3	1	user	第三范式是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-02 10:02:00+08	2026-11-02 10:00:00+08
4	1	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	3	\N	\N	\N	mock	\N	2026-11-02 10:03:00+08	2026-11-02 10:00:00+08
5	1	user	第三范式是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-02 10:04:00+08	2026-11-02 10:00:00+08
6	1	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	5	\N	\N	\N	mock	\N	2026-11-02 10:05:00+08	2026-11-02 10:00:00+08
7	2	user	连接查询是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-03 10:00:00+08	2026-11-03 10:00:00+08
8	2	assistant	连接查询使用 JOIN 和 ON 按条件组合多张表。	success	7	\N	\N	\N	mock	\N	2026-11-03 10:01:00+08	2026-11-03 10:00:00+08
9	2	user	连接查询是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-03 10:02:00+08	2026-11-03 10:00:00+08
10	2	assistant	连接查询使用 JOIN 和 ON 按条件组合多张表。	success	9	\N	\N	\N	mock	\N	2026-11-03 10:03:00+08	2026-11-03 10:00:00+08
11	2	user	连接查询是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-03 10:04:00+08	2026-11-03 10:00:00+08
12	2	assistant	连接查询使用 JOIN 和 ON 按条件组合多张表。	success	11	\N	\N	\N	mock	\N	2026-11-03 10:05:00+08	2026-11-03 10:00:00+08
13	3	user	事务是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-04 10:00:00+08	2026-11-04 10:00:00+08
14	3	assistant	事务的 ACID 是原子性、一致性、隔离性和持久性。	success	13	\N	\N	\N	mock	\N	2026-11-04 10:01:00+08	2026-11-04 10:00:00+08
15	3	user	事务是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-04 10:02:00+08	2026-11-04 10:00:00+08
16	3	assistant	事务的 ACID 是原子性、一致性、隔离性和持久性。	success	15	\N	\N	\N	mock	\N	2026-11-04 10:03:00+08	2026-11-04 10:00:00+08
17	3	user	事务是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-04 10:04:00+08	2026-11-04 10:00:00+08
18	3	assistant	事务的 ACID 是原子性、一致性、隔离性和持久性。	success	17	\N	\N	\N	mock	\N	2026-11-04 10:05:00+08	2026-11-04 10:00:00+08
19	4	user	第三范式是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-05 10:00:00+08	2026-11-05 10:00:00+08
20	4	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	19	\N	\N	\N	mock	\N	2026-11-05 10:01:00+08	2026-11-05 10:00:00+08
21	4	user	第三范式是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-05 10:02:00+08	2026-11-05 10:00:00+08
22	4	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	21	\N	\N	\N	mock	\N	2026-11-05 10:03:00+08	2026-11-05 10:00:00+08
23	4	user	第三范式是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-05 10:04:00+08	2026-11-05 10:00:00+08
24	4	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	23	\N	\N	\N	mock	\N	2026-11-05 10:05:00+08	2026-11-05 10:00:00+08
25	5	user	索引是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-06 10:00:00+08	2026-11-06 10:00:00+08
26	5	assistant	索引可以帮助定位记录，但普通 B-tree 不保证加速任意子串匹配。	success	25	\N	\N	\N	mock	\N	2026-11-06 10:01:00+08	2026-11-06 10:00:00+08
27	5	user	索引是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-06 10:02:00+08	2026-11-06 10:00:00+08
28	5	assistant	索引可以帮助定位记录，但普通 B-tree 不保证加速任意子串匹配。	success	27	\N	\N	\N	mock	\N	2026-11-06 10:03:00+08	2026-11-06 10:00:00+08
29	5	user	索引是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-06 10:04:00+08	2026-11-06 10:00:00+08
30	5	assistant	索引可以帮助定位记录，但普通 B-tree 不保证加速任意子串匹配。	success	29	\N	\N	\N	mock	\N	2026-11-06 10:05:00+08	2026-11-06 10:00:00+08
31	6	user	第三范式是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-02 10:00:00+08	2026-11-02 10:00:00+08
32	6	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	31	\N	\N	\N	mock	\N	2026-11-02 10:01:00+08	2026-11-02 10:00:00+08
33	6	user	第三范式是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-02 10:02:00+08	2026-11-02 10:00:00+08
34	6	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	33	\N	\N	\N	mock	\N	2026-11-02 10:03:00+08	2026-11-02 10:00:00+08
35	6	user	第三范式是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-02 10:04:00+08	2026-11-02 10:00:00+08
36	6	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	35	\N	\N	\N	mock	\N	2026-11-02 10:05:00+08	2026-11-02 10:00:00+08
37	7	user	连接查询是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-03 10:00:00+08	2026-11-03 10:00:00+08
38	7	assistant	连接查询使用 JOIN 和 ON 按条件组合多张表。	success	37	\N	\N	\N	mock	\N	2026-11-03 10:01:00+08	2026-11-03 10:00:00+08
39	7	user	连接查询是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-03 10:02:00+08	2026-11-03 10:00:00+08
40	7	assistant	连接查询使用 JOIN 和 ON 按条件组合多张表。	success	39	\N	\N	\N	mock	\N	2026-11-03 10:03:00+08	2026-11-03 10:00:00+08
41	7	user	连接查询是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-03 10:04:00+08	2026-11-03 10:00:00+08
42	7	assistant	连接查询使用 JOIN 和 ON 按条件组合多张表。	success	41	\N	\N	\N	mock	\N	2026-11-03 10:05:00+08	2026-11-03 10:00:00+08
43	8	user	事务是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-04 10:00:00+08	2026-11-04 10:00:00+08
44	8	assistant	事务的 ACID 是原子性、一致性、隔离性和持久性。	success	43	\N	\N	\N	mock	\N	2026-11-04 10:01:00+08	2026-11-04 10:00:00+08
45	8	user	事务是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-04 10:02:00+08	2026-11-04 10:00:00+08
46	8	assistant	事务的 ACID 是原子性、一致性、隔离性和持久性。	success	45	\N	\N	\N	mock	\N	2026-11-04 10:03:00+08	2026-11-04 10:00:00+08
47	8	user	事务是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-04 10:04:00+08	2026-11-04 10:00:00+08
48	8	assistant	事务的 ACID 是原子性、一致性、隔离性和持久性。	success	47	\N	\N	\N	mock	\N	2026-11-04 10:05:00+08	2026-11-04 10:00:00+08
49	9	user	第三范式是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-05 10:00:00+08	2026-11-05 10:00:00+08
50	9	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	49	\N	\N	\N	mock	\N	2026-11-05 10:01:00+08	2026-11-05 10:00:00+08
51	9	user	第三范式是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-05 10:02:00+08	2026-11-05 10:00:00+08
52	9	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	51	\N	\N	\N	mock	\N	2026-11-05 10:03:00+08	2026-11-05 10:00:00+08
53	9	user	第三范式是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-05 10:04:00+08	2026-11-05 10:00:00+08
54	9	assistant	第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。	success	53	\N	\N	\N	mock	\N	2026-11-05 10:05:00+08	2026-11-05 10:00:00+08
55	10	user	索引是什么？请给出第 1 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-06 10:00:00+08	2026-11-06 10:00:00+08
56	10	assistant	索引可以帮助定位记录，但普通 B-tree 不保证加速任意子串匹配。	success	55	\N	\N	\N	mock	\N	2026-11-06 10:01:00+08	2026-11-06 10:00:00+08
57	10	user	索引是什么？请给出第 2 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-06 10:02:00+08	2026-11-06 10:00:00+08
58	10	assistant	索引可以帮助定位记录，但普通 B-tree 不保证加速任意子串匹配。	success	57	\N	\N	\N	mock	\N	2026-11-06 10:03:00+08	2026-11-06 10:00:00+08
59	10	user	索引是什么？请给出第 3 个例子。	success	\N	\N	\N	\N	\N	\N	2026-11-06 10:04:00+08	2026-11-06 10:00:00+08
60	10	assistant	索引可以帮助定位记录，但普通 B-tree 不保证加速任意子串匹配。	success	59	\N	\N	\N	mock	\N	2026-11-06 10:05:00+08	2026-11-06 10:00:00+08
\.


--
-- Data for Name: chat_attachments; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.chat_attachments (id, staged_conversation_id, message_id, filename, storage_key, checksum, size, created_at) FROM stdin;
\.


--
-- Data for Name: growth_course_plans; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.growth_course_plans (course_id, day, generated_at, mode, items) FROM stdin;
\.


--
-- Data for Name: growth_intervals; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.growth_intervals (id, course_id, legacy_user_id, started_at, ended_at) FROM stdin;
\.


--
-- Data for Name: growth_plans; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.growth_plans (user_id, day, generated_at, mode, items) FROM stdin;
\.


--
-- Data for Name: growth_todos; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.growth_todos (id, user_id, day, title, done, request_id) FROM stdin;
\.


--
-- Data for Name: materials; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.materials (id, course_id, filename, storage_key, checksum, size, created_at, display_name, category, category_source, classification_request_id) FROM stdin;
\.


--
-- Data for Name: material_chunks; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.material_chunks (id, material_id, "position", location, content) FROM stdin;
\.


--
-- Data for Name: knowledge_evidence_sources; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.knowledge_evidence_sources (id, task_id, message_id, chunk_id, source_snapshot) FROM stdin;
\.


--
-- Data for Name: preset_knowledge_contents; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.preset_knowledge_contents (id, chapter, aliases, description) FROM stdin;
d77d7d141f24782c3a65752aff10a952e14ff8c83ea03e009dd3a43d83f64b50	第7章 数据库设计	["数据库设计"]	数据库设计与应用 · 数据库设计概述
f1b3a28abcc51dfe8e462abd0b8cf19ab6d604c144080c4fa68c061f6e841d51	第11章 数据库恢复技术	["原子性", "隔离性", "持久性", "ACID"]	数据库管理系统原理 · 事务基本概念
9d683e38e7718fd425c02af3ba7f1efd34f10167398323b485bce0fd56e4b320	第8章 数据库编程	[]	数据库设计与应用 · 基于MVC框架的数据库应用开发
4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77	第8章 数据库编程	[]	数据库设计与应用 · 过程化SQL
1ee84f98cb4667a8992706f607cc49c1a6b680061eda2dc31884e7f97b5edf65	第1章 绪论	["三级模式"]	数据库系统基础 · 数据库系统的三级模式结构
923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37	第5章 数据库完整性	[]	数据库系统基础 · 用户定义的完整性
75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce	第1章 绪论	[]	数据库系统基础 · 数据库系统概述
70a83d888eae7db0a477a4e66f139f11709b60b21861801c79669e320bb199c2	第10章 关系查询处理与和询优化	[]	数据库管理系统原理 · RDBMS的查询处理
a9a3cd6cbdba3f5c3daa5586f6dd93f8bc07e7c74db156ba9e969541d692c913	第6章 关系数据理论	["第二范式", "2NF"]	数据库设计与应用 · 2NF、3NF和BCNF
dfc6b2bff4d4dc1d9ca1450b69427bea5baff058558809ae4d882b86f2e4fad9	第1章 绪论	[]	数据库系统基础 · 数据库系统的三级模式结构
5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89	第11章 数据库恢复技术	[]	数据库管理系统原理 · 恢复的实现技术和恢复策略
7531e95fbe2474dfe359661bf62b21132ff08a109b75bf94411d721c67116a2d	第6章 关系数据理论	["函数依赖", "FD"]	数据库设计与应用 · 函数依赖
69258ee7e39922820a702709e20aa18572bcd8014547d345380fb4461f53f9db	第3章 关系数据库标准语言SQL	["分组查询", "GROUP BY"]	数据库系统基础 · 数据查询
47aa2ed9810fcf42831b0b23a779c6e4193a1a83754f68332000690c86e86626	第3章 关系数据库标准语言SQL	[]	数据库系统基础 · 视图
dce69ac2f82da6654ac96b9fefc68032dce75526e507fbd539f4f663d9e3b8ac	第7章 数据库设计	[]	数据库设计与应用 · E-R模型
8c31a7417cfbd5ab7fb4da5cd0a60e6f7e55aa7b87219e720fa4947e5b1bc704	第6章 关系数据理论	["无损连接"]	数据库设计与应用 · 无损连接的模式分解
24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51	第4章 数据库安全性	[]	数据库系统基础 · 数据库安全性控制
fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43	第2章 关系模型	[]	数据库系统基础 · 关系的完整性
35ef5decc31cb475eb26decbd3af929baaf66c28a459b2af3cf627a838083f77	第9章 关系数据库存储管理	["存储管理"]	数据库管理系统原理 · 数据组织
6a73d0ba052b168e628c8ac5206803d034d790fa9ba9f8b85f6e3c3ea281dfad	第7章 数据库设计	[]	数据库设计与应用 · 用E-R图进行概念结构设计
86805ee19f69e3cb771d5619e255b2114d17ac6627e2afb273a02958833e2da5	第6章 关系数据理论	[]	数据库设计与应用 · 范式
9e681b289e0459106a6c7bab7f58ea0ee22ddfb96aecbc2361c4a1df05ec7068	第4章 数据库安全性	[]	数据库系统基础 · 数据库安全性概述
1bffc9d97d430f364027ce4691c73d60c974cd53489d379ed3230b1fee8ce2ce	第2章 关系模型	["关系代数"]	数据库系统基础 · 关系操作
a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b	第12章 并发控制	[]	数据库管理系统原理 · 时间戳排序协议
072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3	第6章 关系数据理论	[]	数据库设计与应用 · 模式分解算法
f7a162a1b51d1513ad49b0a736051c1d197cb0d571579761b0bdb415541edc47	第5章 数据库完整性	[]	数据库系统基础 · 参照完整性
8ba4cc0a2f9b871df63257a026341bf7dc7d71a8b4c6fbfa03ac92fa6303bcb0	第8章 数据库编程	[]	数据库设计与应用 · JDBC编程
01dc4584209f1cac1fab199ee9ecfb626ad29eaa6ccf0c3227c7e9b2345ef4a6	第12章 并发控制	[]	数据库管理系统原理 · 封锁的粒度
15b2ef8bb437b70f2f54304d9cccca70880c330fd04c4529e79ea59c3e3c3a76	第6章 关系数据理论	[]	数据库设计与应用 · 第一范式、数据依赖以及关系模式设计的问题
2263ee68717afade2d99725a507daa70a058dba2e216f6a6757741d73f65c6fb	第6章 关系数据理论	["BCNF", "巴斯范式"]	数据库设计与应用 · 2NF、3NF和BCNF
75d114fea431d41f6a2f859e59c32193c9e081de7f26df6300c4a0d1bcede084	第1章 绪论	["数据模型"]	数据库系统基础 · 数据模型
1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147	第3章 关系数据库标准语言SQL	[]	数据库系统基础 · 数据查询
457fb3349d4bea6f383296dd447b118fee189503cf6247ec8fb6a18e6a82d426	第5章 数据库完整性	[]	数据库系统基础 · 触发器
2915cd05320f700697d747823a1692f342b25777be34922146275cd7a81bcae4	第3章 关系数据库标准语言SQL	[]	数据库系统基础 · 数据更新
419071a0c4fd4719bb1d9dd0388e94ed1d5ff2041078d055c55d0c4555df4aa7	第7章 数据库设计	[]	数据库设计与应用 · 扩展E-R模型
604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7	第3章 关系数据库标准语言SQL	[]	数据库系统基础 · 数据定义
76bf99ff3caab93690ed6c76765f5df5d8aad7233bad400f46ce3f70593b2095	第8章 数据库编程	[]	数据库设计与应用 · 数据库编程概述
75cfdf4db434e9837a33d24bd785c255bc2f6a9776920f5c37b0ee1d11bc092a	第5章 数据库完整性	["完整性约束", "CHECK"]	数据库系统基础
c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242	第12章 并发控制	[]	数据库管理系统原理 · 封锁和封锁协议
c0c5d8258c30bf0b6a6c86588621b7cf6c082dde456d0823fc17b80f44f19829	第10章 关系查询处理与和询优化	[]	数据库管理系统原理 · 物理优化
b8b062ac30f7bccc3d39647a111571dc3062fa008c098b55f23d952a89f3aae4	第3章 关系数据库标准语言SQL	["子查询"]	数据库系统基础 · 数据查询
7d66bf885f641263360d24ca1ca0feb57ebb78f7e2ae5f548ad4dcd4f6ab4702	第12章 并发控制	["幻读"]	数据库管理系统原理 · 事务隔离级别
df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad	第10章 关系查询处理与和询优化	[]	数据库管理系统原理 · 代数优化
15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b	第7章 数据库设计	[]	数据库设计与应用 · 物理结构设计
013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4	第2章 关系模型	[]	数据库系统基础 · 关系代数
35185a01c6dfaa18a0980464d49d8cbbe580b3352a0a571a558fe0675077e6d8	第12章 并发控制	[]	数据库管理系统原理 · 事务隔离级别
8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d	第11章 数据库恢复技术	[]	数据库管理系统原理 · 恢复概述及故障种类
8e5073b70108afcc85ef5958f4083512169e3eec98eec7da8698dd82939c5765	第2章 关系模型	[]	数据库系统基础 · 关系演算
ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11	第12章 并发控制	[]	数据库管理系统原理 · 弱隔离级别下的并发控制技术
76c47207d48e65a91e9ff36b6ffc289e4d4687c294e6b6e7e37a687809688f0d	第9章 关系数据库存储管理	["B-tree"]	数据库管理系统原理 · 索引结构
5cade9e43e909942c553903c3e9242b476d933a15293ec84d116129382cebb72	第9章 关系数据库存储管理	[]	数据库管理系统原理 · 数据组织
0ebaae4d5ef7b75e9b3a664c32826adbd8cc8e09905c0393cb5660f2deedbc61	第10章 关系查询处理与和询优化	["查询优化"]	数据库管理系统原理 · 实现查询操作的算法
78cbfe09e971d83884d94dcaa4cdcef583183d8b706072e9e256b08b2603e689	第11章 数据库恢复技术	["事务"]	数据库管理系统原理 · 事务基本概念
d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a	第6章 关系数据理论	[]	数据库设计与应用 · Armstrong公理系统
0a4bd405df2608cb62706d4b4107e7dccf188d64dce8e4f67e8082e92c49d6c8	第2章 关系模型	[]	数据库系统基础 · 关系模型的数据结构及形式化定义
6cc34647bcd1ec720f5a61d1f6a0dd426b5a708fa463b470f4cedd13b5fb8ec0	第3章 关系数据库标准语言SQL	["索引"]	数据库系统基础 · 数据定义
0e6b06444c78ce4a46954af438cc86295229ca30cbfe89b545355c7d71b4d595	第6章 关系数据理论	["第三范式", "3NF"]	数据库设计与应用 · 2NF、3NF和BCNF
4c182297508d13d353fa3dc4a26f108520370d29c26963fffc2445dab1119728	第12章 并发控制	[]	数据库管理系统原理 · 并发控制概述
fbf09d6457e59168713323c478508b065e549b6b3acc6876506dacc1389e65ab	第8章 数据库编程	[]	数据库设计与应用 · 存储过程和存储函数
60036fb6fd036cf12e70c34db1fa21bef0207ccfc1ebdf877ab251895daf8d91	第10章 关系查询处理与和询优化	[]	数据库管理系统原理 · 查询计划的执行
ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905	第12章 并发控制	[]	数据库管理系统原理 · 并发调度的可串行性
836b7e0a924f121eee58851297d25fedbd543f44510965aa9104d81dcfbf5d33	第4章 数据库安全性	["数据库安全性"]	数据库系统基础 · 数据库安全性概述
92c9d52bbd22ad19a7c17056744abc3fc6e99a06312b7e4e88f05d81a6557c3d	第12章 并发控制	[]	数据库管理系统原理 · 乐观并发控制协议
72620739a7a90d013de3edef4c67c5aee3312db7c3ea2c37f1e11a7e0c5ff40d	第12章 并发控制	["脏读"]	数据库管理系统原理 · 事务隔离级别
e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a	第12章 并发控制	[]	数据库管理系统原理 · 活锁和死锁
39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c	第10章 关系查询处理与和询优化	[]	数据库管理系统原理 · 实现查询操作的算法
41af8c595bf811a0a945b1ac1d7c971d3ab7fc96662894822c71b4557339f5fa	第7章 数据库设计	[]	数据库设计与应用 · 需求分析
1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917	第1章 绪论	[]	数据库系统基础 · 数据模型
cab0ab266063288391779f5fd5c99d04f6a43a8c84427e3e59020d8f9b27bfe7	第7章 数据库设计	[]	数据库设计与应用 · 逻辑结构设计
5389325d9dfd885c5b0b25be7e3b64115a979a5c4066ef6f14b747be85386738	第3章 关系数据库标准语言SQL	["视图", "VIEW"]	数据库系统基础 · 视图
49e0b60dd031d99bd2e0c974e0ecc976956f9ace18bf8a3faa3798359dcf9970	第11章 数据库恢复技术	[]	数据库管理系统原理 · 事务基本概念
92ab3a4ba229ef56bdd1904eddf391dec17dd08159552376af738791921e5dd3	第12章 并发控制	["不可重复读"]	数据库管理系统原理 · 事务隔离级别
67b4016572c2c54f710f751ab78b69b2175e9ef64aee462616ee6a1425f2bd68	第6章 关系数据理论	[]	数据库设计与应用 · 码
3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5	第11章 数据库恢复技术	[]	数据库管理系统原理 · ARIES算法
e7fa4568d0700c14f9e6f288c51233eb98b0fdad7635248dae41c968fa5242ae	第10章 关系查询处理与和询优化	["SQL 数据更新"]	数据库管理系统原理 · RDBMS的查询处理
e64d485f95c7a05f1fc7d6e7c96ed74217ab9298ea9b032657ec16e2f51299e8	第3章 关系数据库标准语言SQL	["SELECT 查询", "SELECT"]	数据库系统基础 · 数据查询
3785edacd430cf31a7f782126bc27165ff030ee540a2a47e3d71e1321f499791	第1章 绪论	["三级模式与数据独立性"]	数据库系统基础 · 数据库系统的三级模式结构
5b280772a12c75c10dd7308fca318f2defccae0b06d840d605d867e783b768dd	第2章 关系模型	["主属性"]	数据库系统基础 · 关系模型的数据结构及形式化定义
f333dea7f4ab7073f2a3d01926b7dba615a8e6210266e6f491b0cdacec1173aa	第6章 关系数据理论	[]	数据库设计与应用 · 保持函数依赖的模式分解
e623be599c6b33521f7863ceee1a24ff4f55479e13d99a6a604243ec083ed847	第6章 关系数据理论	["第一范式", "1NF"]	数据库设计与应用 · 第一范式、数据依赖以及关系模式设计的问题
37a50e195c458681681de97b755e2264c7c85cc71fdcc34c0ca0a9735281354b	第5章 数据库完整性	[]	数据库系统基础 · 实体完整性
2311a74f5150dd9cc582bd1802a7e83f6425449d1a52c6a432abdb0a7b11db1c	第3章 关系数据库标准语言SQL	[]	数据库系统基础 · SQL概述
aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac	第9章 关系数据库存储管理	[]	数据库管理系统原理 · 索引结构
50d9f9cf846ca820f00f7807280f1fef302f8871b868805f8bb7781377d1c234	第3章 关系数据库标准语言SQL	["聚合函数", "COUNT", "SUM"]	数据库系统基础 · 数据查询
e4d79d84c1746015b5e12d762da199d7e73f39648beb085bbecca475977242f4	第7章 数据库设计	[]	数据库设计与应用 · 数据库设计概述
ac98d14ae8dc342d6e7c7cd9d3bb0a4981cdc8bc900f08ceda6250bdabbacae7	第3章 关系数据库标准语言SQL	["连接查询", "JOIN"]	数据库系统基础 · 数据查询
8aebe42f4c223db0cd73c84420d32510ed6b121c6c139dab2cf6e7438f1effda	第12章 并发控制	[]	数据库管理系统原理 · 两段锁协议
87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8	第6章 关系数据理论	[]	数据库设计与应用 · 函数依赖
c3f3035e68f984809366150d4392fc5b662b4b503860ca595d60fb1583b8e5af	第11章 数据库恢复技术	["数据库恢复"]	数据库管理系统原理 · 恢复概述及故障种类
8ba388da31415db0432246ac018e77a179f6c296d22ecaf0cda4b57dca5f0ce7	第2章 关系模型	[]	数据库系统基础 · 关系操作
86d3e1f60d30cd9c9f613ffd77b81e1262c110fb091dde493ac723788468b853	第7章 数据库设计	[]	数据库设计与应用 · 数据库实施与维护
4834c6de49eabde638bb9910a6ab3b06b8069b785b55cb474b3b29da0b7872e3	第6章 关系数据理论	["候选键", "候选码"]	数据库设计与应用 · 码
1bd5ea15834f392d452b781e519bfe1e45406f0d63d210fc04ebb773fd01ce91	第9章 关系数据库存储管理	[]	数据库管理系统原理 · 缓冲区
51a3f6d4c6147ec2c31a4c16231c6e76203f1a724696745794e59321324e2a5e	第6章 关系数据理论	[]	数据库设计与应用 · 无损连接的模式分解
3dcc716e92e2954082a68000a38e63338bd8e7b1ae6f534ec0b5d2e3be57bdaa	第3章 关系数据库标准语言SQL	["SQL 空值"]	数据库系统基础 · 数据更新
\.


--
-- Data for Name: knowledge_points; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.knowledge_points (id, course_id, name, local_chapter, local_aliases, local_description, catalog_number, manually_edited, textbook_generated, preset_content_id) FROM stdin;
1	1	数据	\N	\N	\N	1	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
74	1	存取控制	\N	\N	\N	74	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
187	1	归并连接	\N	\N	\N	187	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
2	1	数据库	\N	\N	\N	2	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
3	1	数据库管理系统	\N	\N	\N	3	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
4	1	数据库系统	\N	\N	\N	4	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
5	1	数据管理技术的产生和发展	\N	\N	\N	5	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
6	1	数据建模	\N	\N	\N	6	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
7	1	概念模型	\N	\N	\N	7	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
8	1	数据模型的三要素	\N	\N	\N	8	f	f	75d114fea431d41f6a2f859e59c32193c9e081de7f26df6300c4a0d1bcede084
9	1	层次模型	\N	\N	\N	9	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
10	1	网状模型	\N	\N	\N	10	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
11	1	关系模型	\N	\N	\N	11	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
12	1	其他数据模型	\N	\N	\N	12	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
13	1	模式的概念	\N	\N	\N	13	f	f	dfc6b2bff4d4dc1d9ca1450b69427bea5baff058558809ae4d882b86f2e4fad9
14	1	三级模式结构	\N	\N	\N	14	f	f	1ee84f98cb4667a8992706f607cc49c1a6b680061eda2dc31884e7f97b5edf65
15	1	两级映像与数据独立性	\N	\N	\N	15	f	f	3785edacd430cf31a7f782126bc27165ff030ee540a2a47e3d71e1321f499791
16	1	数据库系统的组成	\N	\N	\N	16	f	f	dfc6b2bff4d4dc1d9ca1450b69427bea5baff058558809ae4d882b86f2e4fad9
17	1	数据库系统的体系结构	\N	\N	\N	17	f	f	dfc6b2bff4d4dc1d9ca1450b69427bea5baff058558809ae4d882b86f2e4fad9
18	1	域、笛卡尔积和关系	\N	\N	\N	18	f	f	0a4bd405df2608cb62706d4b4107e7dccf188d64dce8e4f67e8082e92c49d6c8
19	1	关系模式的定义	\N	\N	\N	19	f	f	0a4bd405df2608cb62706d4b4107e7dccf188d64dce8e4f67e8082e92c49d6c8
20	1	候选码、主码和主属性	\N	\N	\N	20	f	f	5b280772a12c75c10dd7308fca318f2defccae0b06d840d605d867e783b768dd
21	1	关系数据库和关系模型存储结构	\N	\N	\N	21	f	f	0a4bd405df2608cb62706d4b4107e7dccf188d64dce8e4f67e8082e92c49d6c8
22	1	基本的关系操作	\N	\N	\N	22	f	f	1bffc9d97d430f364027ce4691c73d60c974cd53489d379ed3230b1fee8ce2ce
23	1	关系数据语言的分类	\N	\N	\N	23	f	f	8ba388da31415db0432246ac018e77a179f6c296d22ecaf0cda4b57dca5f0ce7
24	1	实体完整性规则	\N	\N	\N	24	f	f	fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43
25	1	外码	\N	\N	\N	25	f	f	fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43
26	1	参照完整性约束	\N	\N	\N	26	f	f	fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43
27	1	用户定义的完整性约束	\N	\N	\N	27	f	f	fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43
28	1	传统的集合运算	\N	\N	\N	28	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
29	1	关系运算-选择	\N	\N	\N	29	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
30	1	关系运算-投影	\N	\N	\N	30	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
31	1	关系运算-连接	\N	\N	\N	31	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
32	1	关系运算-除	\N	\N	\N	32	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
33	1	元组关系演算语言ALPHA	\N	\N	\N	33	f	f	8e5073b70108afcc85ef5958f4083512169e3eec98eec7da8698dd82939c5765
34	1	域关系演算语言QBE	\N	\N	\N	34	f	f	8e5073b70108afcc85ef5958f4083512169e3eec98eec7da8698dd82939c5765
35	1	SQL的产生与发展	\N	\N	\N	35	f	f	2311a74f5150dd9cc582bd1802a7e83f6425449d1a52c6a432abdb0a7b11db1c
36	1	SQL的特点	\N	\N	\N	36	f	f	2311a74f5150dd9cc582bd1802a7e83f6425449d1a52c6a432abdb0a7b11db1c
37	1	SQL语言的基本概念	\N	\N	\N	37	f	f	2311a74f5150dd9cc582bd1802a7e83f6425449d1a52c6a432abdb0a7b11db1c
38	1	模式的定义与删除	\N	\N	\N	38	f	f	604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7
39	1	基本表的定义、删除与修改	\N	\N	\N	39	f	f	604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7
40	1	SQL中的数据类型	\N	\N	\N	40	f	f	604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7
41	1	索引的建立与删除	\N	\N	\N	41	f	f	6cc34647bcd1ec720f5a61d1f6a0dd426b5a708fa463b470f4cedd13b5fb8ec0
42	1	数据字典	\N	\N	\N	42	f	f	604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7
43	1	SQL查询语句一般形式	\N	\N	\N	43	f	f	e64d485f95c7a05f1fc7d6e7c96ed74217ab9298ea9b032657ec16e2f51299e8
44	1	选择表中若干列	\N	\N	\N	44	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
45	1	通过DISTINCT消除重复元组	\N	\N	\N	45	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
46	1	通过比较运算符、BETWEEN以及IN谓词来选择元组	\N	\N	\N	46	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
47	1	通过字符匹配来选择元组	\N	\N	\N	47	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
48	1	涉及空值的查询	\N	\N	\N	48	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
49	1	多重条件查询	\N	\N	\N	49	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
50	1	ORDER BY子句	\N	\N	\N	50	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
51	1	聚集函数	\N	\N	\N	51	f	f	50d9f9cf846ca820f00f7807280f1fef302f8871b868805f8bb7781377d1c234
52	1	GROUP BY和HAVING	\N	\N	\N	52	f	f	69258ee7e39922820a702709e20aa18572bcd8014547d345380fb4461f53f9db
53	1	LIMIT子句	\N	\N	\N	53	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
54	1	等值与非等值连接、自然连接、复合连接	\N	\N	\N	54	f	f	ac98d14ae8dc342d6e7c7cd9d3bb0a4981cdc8bc900f08ceda6250bdabbacae7
55	1	自身连接	\N	\N	\N	55	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
56	1	外连接	\N	\N	\N	56	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
57	1	多表连接	\N	\N	\N	57	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
58	1	嵌套查询的概念	\N	\N	\N	58	f	f	b8b062ac30f7bccc3d39647a111571dc3062fa008c098b55f23d952a89f3aae4
59	1	IN、比较运算符和ANY（ALL）引出的子查询	\N	\N	\N	59	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
60	1	EXISTS谓词的子查询	\N	\N	\N	60	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
61	1	集合查询	\N	\N	\N	61	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
62	1	基于派生表的查询	\N	\N	\N	62	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
63	1	插入数据	\N	\N	\N	63	f	f	2915cd05320f700697d747823a1692f342b25777be34922146275cd7a81bcae4
64	1	修改数据	\N	\N	\N	64	f	f	2915cd05320f700697d747823a1692f342b25777be34922146275cd7a81bcae4
65	1	删除数据	\N	\N	\N	65	f	f	2915cd05320f700697d747823a1692f342b25777be34922146275cd7a81bcae4
66	1	空值的处理	\N	\N	\N	66	f	f	3dcc716e92e2954082a68000a38e63338bd8e7b1ae6f534ec0b5d2e3be57bdaa
67	1	定义视图	\N	\N	\N	67	f	f	47aa2ed9810fcf42831b0b23a779c6e4193a1a83754f68332000690c86e86626
68	1	查询视图	\N	\N	\N	68	f	f	47aa2ed9810fcf42831b0b23a779c6e4193a1a83754f68332000690c86e86626
69	1	更新视图	\N	\N	\N	69	f	f	47aa2ed9810fcf42831b0b23a779c6e4193a1a83754f68332000690c86e86626
70	1	视图的作用	\N	\N	\N	70	f	f	5389325d9dfd885c5b0b25be7e3b64115a979a5c4066ef6f14b747be85386738
71	1	数据库的不安全因素	\N	\N	\N	71	f	f	836b7e0a924f121eee58851297d25fedbd543f44510965aa9104d81dcfbf5d33
72	1	安全标准简介	\N	\N	\N	72	f	f	9e681b289e0459106a6c7bab7f58ea0ee22ddfb96aecbc2361c4a1df05ec7068
73	1	用户身份鉴别	\N	\N	\N	73	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
75	1	自主存取控制方法	\N	\N	\N	75	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
76	1	授予与收回对数据的操作权限	\N	\N	\N	76	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
77	1	数据库角色	\N	\N	\N	77	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
78	1	强制存取控制方法	\N	\N	\N	78	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
79	1	视图机制	\N	\N	\N	79	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
80	1	审计	\N	\N	\N	80	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
81	1	数据加密	\N	\N	\N	81	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
82	1	其他安全性保护	\N	\N	\N	82	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
83	1	数据库完整性概述	\N	\N	\N	83	f	f	75cfdf4db434e9837a33d24bd785c255bc2f6a9776920f5c37b0ee1d11bc092a
84	1	定义实体完整性	\N	\N	\N	84	f	f	37a50e195c458681681de97b755e2264c7c85cc71fdcc34c0ca0a9735281354b
85	1	实体完整性检查和违约处理	\N	\N	\N	85	f	f	37a50e195c458681681de97b755e2264c7c85cc71fdcc34c0ca0a9735281354b
86	1	定义参照完整性	\N	\N	\N	86	f	f	f7a162a1b51d1513ad49b0a736051c1d197cb0d571579761b0bdb415541edc47
87	1	参照完整性检查和违约处理	\N	\N	\N	87	f	f	f7a162a1b51d1513ad49b0a736051c1d197cb0d571579761b0bdb415541edc47
88	1	属性上的约束	\N	\N	\N	88	f	f	923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37
89	1	元组上的约束	\N	\N	\N	89	f	f	923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37
90	1	完整性约束命名子句	\N	\N	\N	90	f	f	923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37
91	1	域的完整性限制	\N	\N	\N	91	f	f	923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37
92	1	定义触发器	\N	\N	\N	92	f	f	457fb3349d4bea6f383296dd447b118fee189503cf6247ec8fb6a18e6a82d426
93	1	执行触发器	\N	\N	\N	93	f	f	457fb3349d4bea6f383296dd447b118fee189503cf6247ec8fb6a18e6a82d426
94	1	删除触发器	\N	\N	\N	94	f	f	457fb3349d4bea6f383296dd447b118fee189503cf6247ec8fb6a18e6a82d426
95	1	第一范式的定义	\N	\N	\N	95	f	f	e623be599c6b33521f7863ceee1a24ff4f55479e13d99a6a604243ec083ed847
96	1	关系模式设计中的存在的问题	\N	\N	\N	96	f	f	15b2ef8bb437b70f2f54304d9cccca70880c330fd04c4529e79ea59c3e3c3a76
97	1	数据依赖定义和主要类型	\N	\N	\N	97	f	f	15b2ef8bb437b70f2f54304d9cccca70880c330fd04c4529e79ea59c3e3c3a76
98	1	关系模式的简化表示	\N	\N	\N	98	f	f	15b2ef8bb437b70f2f54304d9cccca70880c330fd04c4529e79ea59c3e3c3a76
99	1	函数依赖的定义和确定方式	\N	\N	\N	99	f	f	7531e95fbe2474dfe359661bf62b21132ff08a109b75bf94411d721c67116a2d
100	1	平凡函数依赖与非平凡函数依赖	\N	\N	\N	100	f	f	87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8
101	1	完全函数依赖与部分函数依赖	\N	\N	\N	101	f	f	87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8
102	1	传递函数依赖	\N	\N	\N	102	f	f	87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8
103	1	多值依赖和4NF	\N	\N	\N	103	f	f	87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8
104	1	候选码、主码	\N	\N	\N	104	f	f	4834c6de49eabde638bb9910a6ab3b06b8069b785b55cb474b3b29da0b7872e3
105	1	外码.	\N	\N	\N	105	f	f	67b4016572c2c54f710f751ab78b69b2175e9ef64aee462616ee6a1425f2bd68
106	1	各种范式之间的关系	\N	\N	\N	106	f	f	86805ee19f69e3cb771d5619e255b2114d17ac6627e2afb273a02958833e2da5
107	1	规范化的概念	\N	\N	\N	107	f	f	86805ee19f69e3cb771d5619e255b2114d17ac6627e2afb273a02958833e2da5
108	1	投影分解法的作用	\N	\N	\N	108	f	f	86805ee19f69e3cb771d5619e255b2114d17ac6627e2afb273a02958833e2da5
109	1	2NF 定义以及潜在异常	\N	\N	\N	109	f	f	a9a3cd6cbdba3f5c3daa5586f6dd93f8bc07e7c74db156ba9e969541d692c913
110	1	3NF 定义以及潜在异常	\N	\N	\N	110	f	f	0e6b06444c78ce4a46954af438cc86295229ca30cbfe89b545355c7d71b4d595
111	1	BCNF 定义以及性质	\N	\N	\N	111	f	f	2263ee68717afade2d99725a507daa70a058dba2e216f6a6757741d73f65c6fb
112	1	Armstrong公理系统定义及证明	\N	\N	\N	112	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
113	1	Armstrong推理规则及导出规则	\N	\N	\N	113	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
114	1	函数依赖闭包	\N	\N	\N	114	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
115	1	Armstrong公理系统的有效性与完备性	\N	\N	\N	115	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
116	1	函数依赖集等价	\N	\N	\N	116	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
117	1	最小函数依赖集	\N	\N	\N	117	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
118	1	极小化函数依赖集	\N	\N	\N	118	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
119	1	模式分解的三个定义	\N	\N	\N	119	f	f	f333dea7f4ab7073f2a3d01926b7dba615a8e6210266e6f491b0cdacec1173aa
120	1	无损连接的模式分解定义	\N	\N	\N	120	f	f	8c31a7417cfbd5ab7fb4da5cd0a60e6f7e55aa7b87219e720fa4947e5b1bc704
121	1	分解的无损连接性和保持函数依赖性	\N	\N	\N	121	f	f	51a3f6d4c6147ec2c31a4c16231c6e76203f1a724696745794e59321324e2a5e
122	1	判别一个分解的无损连接性	\N	\N	\N	122	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
123	1	（合成法）转换为3NF的保持函数依赖的分解	\N	\N	\N	123	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
124	1	转换为3NF既有无损连接性又保持函数依赖的分解	\N	\N	\N	124	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
125	1	（分解法）转换为BCNF的无损连接分解	\N	\N	\N	125	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
126	1	达到4NF的具有无损连接性的分解	\N	\N	\N	126	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
127	1	数据库设计的特点	\N	\N	\N	127	f	f	e4d79d84c1746015b5e12d762da199d7e73f39648beb085bbecca475977242f4
128	1	数据库设计的方法	\N	\N	\N	128	f	f	e4d79d84c1746015b5e12d762da199d7e73f39648beb085bbecca475977242f4
129	1	数据库设计的基本步骤	\N	\N	\N	129	f	f	d77d7d141f24782c3a65752aff10a952e14ff8c83ea03e009dd3a43d83f64b50
130	1	数据库设计过程中的各级模式	\N	\N	\N	130	f	f	e4d79d84c1746015b5e12d762da199d7e73f39648beb085bbecca475977242f4
131	1	需求分析的任务	\N	\N	\N	131	f	f	41af8c595bf811a0a945b1ac1d7c971d3ab7fc96662894822c71b4557339f5fa
132	1	需求分析的方法	\N	\N	\N	132	f	f	41af8c595bf811a0a945b1ac1d7c971d3ab7fc96662894822c71b4557339f5fa
133	1	数据字典.	\N	\N	\N	133	f	f	41af8c595bf811a0a945b1ac1d7c971d3ab7fc96662894822c71b4557339f5fa
134	1	实体之间的联系	\N	\N	\N	134	f	f	dce69ac2f82da6654ac96b9fefc68032dce75526e507fbd539f4f663d9e3b8ac
135	1	E-R 图	\N	\N	\N	135	f	f	dce69ac2f82da6654ac96b9fefc68032dce75526e507fbd539f4f663d9e3b8ac
136	1	ISA 联系	\N	\N	\N	136	f	f	419071a0c4fd4719bb1d9dd0388e94ed1d5ff2041078d055c55d0c4555df4aa7
137	1	基数约束	\N	\N	\N	137	f	f	419071a0c4fd4719bb1d9dd0388e94ed1d5ff2041078d055c55d0c4555df4aa7
138	1	Part-of 联系	\N	\N	\N	138	f	f	419071a0c4fd4719bb1d9dd0388e94ed1d5ff2041078d055c55d0c4555df4aa7
139	1	实体与属性的划分原则	\N	\N	\N	139	f	f	6a73d0ba052b168e628c8ac5206803d034d790fa9ba9f8b85f6e3c3ea281dfad
140	1	E-R 图的集成	\N	\N	\N	140	f	f	6a73d0ba052b168e628c8ac5206803d034d790fa9ba9f8b85f6e3c3ea281dfad
141	1	E-R 图向关系模型的转换	\N	\N	\N	141	f	f	cab0ab266063288391779f5fd5c99d04f6a43a8c84427e3e59020d8f9b27bfe7
142	1	数据模型的优化	\N	\N	\N	142	f	f	cab0ab266063288391779f5fd5c99d04f6a43a8c84427e3e59020d8f9b27bfe7
143	1	设计用户外模式	\N	\N	\N	143	f	f	cab0ab266063288391779f5fd5c99d04f6a43a8c84427e3e59020d8f9b27bfe7
144	1	数据库物理设计的内容和方法	\N	\N	\N	144	f	f	15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b
145	1	选择关系模式存取方法	\N	\N	\N	145	f	f	15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b
146	1	确定数据库的存储结构	\N	\N	\N	146	f	f	15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b
147	1	评价数据库的物理结构	\N	\N	\N	147	f	f	15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b
148	1	数据的载入和应用程序的调试	\N	\N	\N	148	f	f	86d3e1f60d30cd9c9f613ffd77b81e1262c110fb091dde493ac723788468b853
149	1	数据库的试运行	\N	\N	\N	149	f	f	86d3e1f60d30cd9c9f613ffd77b81e1262c110fb091dde493ac723788468b853
150	1	数据库的运行和维护	\N	\N	\N	150	f	f	86d3e1f60d30cd9c9f613ffd77b81e1262c110fb091dde493ac723788468b853
151	1	SQL 语言表达能力的限制	\N	\N	\N	151	f	f	76bf99ff3caab93690ed6c76765f5df5d8aad7233bad400f46ce3f70593b2095
152	1	扩展 SQL 语言的功能	\N	\N	\N	152	f	f	76bf99ff3caab93690ed6c76765f5df5d8aad7233bad400f46ce3f70593b2095
153	1	通过高级语言实现复杂应用	\N	\N	\N	153	f	f	76bf99ff3caab93690ed6c76765f5df5d8aad7233bad400f46ce3f70593b2095
154	1	过程化 SQL 的块结构	\N	\N	\N	154	f	f	4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77
155	1	变量和常量的定义	\N	\N	\N	155	f	f	4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77
156	1	流程控制	\N	\N	\N	156	f	f	4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77
157	1	游标的定义和使用	\N	\N	\N	157	f	f	4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77
158	1	存储过程及用户接口	\N	\N	\N	158	f	f	fbf09d6457e59168713323c478508b065e549b6b3acc6876506dacc1389e65ab
159	1	存储函数（自定义函数）	\N	\N	\N	159	f	f	fbf09d6457e59168713323c478508b065e549b6b3acc6876506dacc1389e65ab
160	1	JDBC 工作原理	\N	\N	\N	160	f	f	8ba4cc0a2f9b871df63257a026341bf7dc7d71a8b4c6fbfa03ac92fa6303bcb0
161	1	JDBC APIs 基础	\N	\N	\N	161	f	f	8ba4cc0a2f9b871df63257a026341bf7dc7d71a8b4c6fbfa03ac92fa6303bcb0
162	1	使用 JDBC 操纵数据库的工作流程	\N	\N	\N	162	f	f	8ba4cc0a2f9b871df63257a026341bf7dc7d71a8b4c6fbfa03ac92fa6303bcb0
163	1	MVC框架的概念	\N	\N	\N	163	f	f	9d683e38e7718fd425c02af3ba7f1efd34f10167398323b485bce0fd56e4b320
164	1	逻辑组织方式与物理组织方式	\N	\N	\N	164	f	f	5cade9e43e909942c553903c3e9242b476d933a15293ec84d116129382cebb72
165	1	记录表示	\N	\N	\N	165	f	f	5cade9e43e909942c553903c3e9242b476d933a15293ec84d116129382cebb72
166	1	块的组织	\N	\N	\N	166	f	f	5cade9e43e909942c553903c3e9242b476d933a15293ec84d116129382cebb72
167	1	关系表的组织	\N	\N	\N	167	f	f	35ef5decc31cb475eb26decbd3af929baaf66c28a459b2af3cf627a838083f77
168	1	顺序表索引	\N	\N	\N	168	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
169	1	辅助索引	\N	\N	\N	169	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
170	1	B+树索引	\N	\N	\N	170	f	f	76c47207d48e65a91e9ff36b6ffc289e4d4687c294e6b6e7e37a687809688f0d
171	1	哈希索引	\N	\N	\N	171	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
172	1	位图索引	\N	\N	\N	172	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
173	1	物理存储系统	\N	\N	\N	173	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
174	1	元数据管理	\N	\N	\N	174	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
175	1	缓冲区管理	\N	\N	\N	175	f	f	1bd5ea15834f392d452b781e519bfe1e45406f0d63d210fc04ebb773fd01ce91
176	1	页面置换策略	\N	\N	\N	176	f	f	1bd5ea15834f392d452b781e519bfe1e45406f0d63d210fc04ebb773fd01ce91
177	1	DCL/DDL语句的处理	\N	\N	\N	177	f	f	70a83d888eae7db0a477a4e66f139f11709b60b21861801c79669e320bb199c2
178	1	DML语句的处理	\N	\N	\N	178	f	f	e7fa4568d0700c14f9e6f288c51233eb98b0fdad7635248dae41c968fa5242ae
179	1	查询语句的处理	\N	\N	\N	179	f	f	70a83d888eae7db0a477a4e66f139f11709b60b21861801c79669e320bb199c2
180	1	通过全表扫描实现选择操作	\N	\N	\N	180	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
181	1	通过索引扫描实现选择操作	\N	\N	\N	181	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
182	1	排序操作-内排	\N	\N	\N	182	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
183	1	排序操作-外排	\N	\N	\N	183	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
184	1	嵌套循环连接	\N	\N	\N	184	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
185	1	索引嵌套循环连接	\N	\N	\N	185	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
186	1	哈希连接	\N	\N	\N	186	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
188	1	Grace哈希连接	\N	\N	\N	188	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
189	1	混合哈希连接	\N	\N	\N	189	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
190	1	去重操作	\N	\N	\N	190	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
191	1	聚合操作	\N	\N	\N	191	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
192	1	集合操作	\N	\N	\N	192	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
193	1	查询优化概述	\N	\N	\N	193	f	f	0ebaae4d5ef7b75e9b3a664c32826adbd8cc8e09905c0393cb5660f2deedbc61
194	1	选择运算的相关规则	\N	\N	\N	194	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
195	1	投影运算的相关规则	\N	\N	\N	195	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
196	1	连接运算的相关规则	\N	\N	\N	196	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
197	1	去重运算的相关规则	\N	\N	\N	197	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
198	1	聚集运算的相关规则	\N	\N	\N	198	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
199	1	集合运算的相关规则	\N	\N	\N	199	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
200	1	语法树的启发式优化	\N	\N	\N	200	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
201	1	基于启发式规则的诱惑	\N	\N	\N	201	f	f	c0c5d8258c30bf0b6a6c86588621b7cf6c082dde456d0823fc17b80f44f19829
202	1	基于代价估计的优化	\N	\N	\N	202	f	f	c0c5d8258c30bf0b6a6c86588621b7cf6c082dde456d0823fc17b80f44f19829
203	1	物化和流水线执行方式	\N	\N	\N	203	f	f	60036fb6fd036cf12e70c34db1fa21bef0207ccfc1ebdf877ab251895daf8d91
204	1	火山模型和向量执行模型	\N	\N	\N	204	f	f	60036fb6fd036cf12e70c34db1fa21bef0207ccfc1ebdf877ab251895daf8d91
205	1	并行化执行和编译执行技术	\N	\N	\N	205	f	f	60036fb6fd036cf12e70c34db1fa21bef0207ccfc1ebdf877ab251895daf8d91
206	1	事务的定义	\N	\N	\N	206	f	f	78cbfe09e971d83884d94dcaa4cdcef583183d8b706072e9e256b08b2603e689
207	1	事务的ACID特性	\N	\N	\N	207	f	f	f1b3a28abcc51dfe8e462abd0b8cf19ab6d604c144080c4fa68c061f6e841d51
208	1	事务读写访问模式	\N	\N	\N	208	f	f	49e0b60dd031d99bd2e0c974e0ecc976956f9ace18bf8a3faa3798359dcf9970
209	1	事务故障	\N	\N	\N	209	f	f	8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d
210	1	系统故障	\N	\N	\N	210	f	f	8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d
211	1	介质故障	\N	\N	\N	211	f	f	8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d
212	1	用户错误	\N	\N	\N	212	f	f	8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d
213	1	各类故障下数据一致性破坏	\N	\N	\N	213	f	f	c3f3035e68f984809366150d4392fc5b662b4b503860ca595d60fb1583b8e5af
214	1	日志文件	\N	\N	\N	214	f	f	5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89
215	1	WAL日志	\N	\N	\N	215	f	f	5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89
216	1	备份	\N	\N	\N	216	f	f	5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89
217	1	具有检查点的恢复、数据库镜像	\N	\N	\N	217	f	f	5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89
218	1	系统正常运行时的日志记录	\N	\N	\N	218	f	f	3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5
219	1	WAL算法的实现	\N	\N	\N	219	f	f	3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5
220	1	模糊检查点	\N	\N	\N	220	f	f	3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5
221	1	系统故障恢复	\N	\N	\N	221	f	f	3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5
222	1	并发控制的核心目标	\N	\N	\N	222	f	f	4c182297508d13d353fa3dc4a26f108520370d29c26963fffc2445dab1119728
223	1	并发控制的主要思想	\N	\N	\N	223	f	f	4c182297508d13d353fa3dc4a26f108520370d29c26963fffc2445dab1119728
224	1	可串行化	\N	\N	\N	224	f	f	7d66bf885f641263360d24ca1ca0feb57ebb78f7e2ae5f548ad4dcd4f6ab4702
225	1	可重复读	\N	\N	\N	225	f	f	92ab3a4ba229ef56bdd1904eddf391dec17dd08159552376af738791921e5dd3
226	1	读已提交	\N	\N	\N	226	f	f	35185a01c6dfaa18a0980464d49d8cbbe580b3352a0a571a558fe0675077e6d8
227	1	读未提交	\N	\N	\N	227	f	f	72620739a7a90d013de3edef4c67c5aee3312db7c3ea2c37f1e11a7e0c5ff40d
228	1	封锁的定义	\N	\N	\N	228	f	f	c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242
229	1	排他锁	\N	\N	\N	229	f	f	c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242
230	1	共享锁	\N	\N	\N	230	f	f	c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242
231	1	锁相容矩阵	\N	\N	\N	231	f	f	c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242
232	1	表	\N	\N	\N	232	f	f	01dc4584209f1cac1fab199ee9ecfb626ad29eaa6ccf0c3227c7e9b2345ef4a6
233	1	记录	\N	\N	\N	233	f	f	01dc4584209f1cac1fab199ee9ecfb626ad29eaa6ccf0c3227c7e9b2345ef4a6
234	1	活锁	\N	\N	\N	234	f	f	e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a
235	1	死锁	\N	\N	\N	235	f	f	e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a
236	1	死锁的预防	\N	\N	\N	236	f	f	e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a
237	1	死锁的诊断与解除	\N	\N	\N	237	f	f	e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a
238	1	调度与串行调度	\N	\N	\N	238	f	f	ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905
239	1	可串性化调度	\N	\N	\N	239	f	f	ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905
240	1	冲突可串性化调度	\N	\N	\N	240	f	f	ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905
241	1	基于优先图的冲突可串行化验证	\N	\N	\N	241	f	f	ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905
242	1	两阶段封锁协议概念	\N	\N	\N	242	f	f	8aebe42f4c223db0cd73c84420d32510ed6b121c6c139dab2cf6e7438f1effda
243	1	严格与强严格两阶段封锁协议	\N	\N	\N	243	f	f	8aebe42f4c223db0cd73c84420d32510ed6b121c6c139dab2cf6e7438f1effda
244	1	如何定序	\N	\N	\N	244	f	f	a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b
245	1	如何检验	\N	\N	\N	245	f	f	a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b
246	1	托马斯写	\N	\N	\N	246	f	f	a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b
247	1	级联回滚	\N	\N	\N	247	f	f	a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b
248	1	读取阶段	\N	\N	\N	248	f	f	92c9d52bbd22ad19a7c17056744abc3fc6e99a06312b7e4e88f05d81a6557c3d
249	1	验证阶段	\N	\N	\N	249	f	f	92c9d52bbd22ad19a7c17056744abc3fc6e99a06312b7e4e88f05d81a6557c3d
250	1	写阶段	\N	\N	\N	250	f	f	92c9d52bbd22ad19a7c17056744abc3fc6e99a06312b7e4e88f05d81a6557c3d
251	1	多版本并发控制实现技术	\N	\N	\N	251	f	f	ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11
252	1	快照隔离	\N	\N	\N	252	f	f	ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11
253	1	写偏序	\N	\N	\N	253	f	f	ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11
254	1	垃圾回收	\N	\N	\N	254	f	f	ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11
255	2	数据	\N	\N	\N	1	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
256	2	数据库	\N	\N	\N	2	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
257	2	数据库管理系统	\N	\N	\N	3	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
258	2	数据库系统	\N	\N	\N	4	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
259	2	数据管理技术的产生和发展	\N	\N	\N	5	f	f	75c4b3a4357eba8226f178a465c26ea7cf910d7a9e096c07a4f0f79823a823ce
260	2	数据建模	\N	\N	\N	6	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
261	2	概念模型	\N	\N	\N	7	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
262	2	数据模型的三要素	\N	\N	\N	8	f	f	75d114fea431d41f6a2f859e59c32193c9e081de7f26df6300c4a0d1bcede084
263	2	层次模型	\N	\N	\N	9	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
264	2	网状模型	\N	\N	\N	10	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
265	2	关系模型	\N	\N	\N	11	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
266	2	其他数据模型	\N	\N	\N	12	f	f	1b540510ed8efb86bc045cf159a1db5e5e83cd9118de87ac89004a9952256917
267	2	模式的概念	\N	\N	\N	13	f	f	dfc6b2bff4d4dc1d9ca1450b69427bea5baff058558809ae4d882b86f2e4fad9
268	2	三级模式结构	\N	\N	\N	14	f	f	1ee84f98cb4667a8992706f607cc49c1a6b680061eda2dc31884e7f97b5edf65
323	2	更新视图	\N	\N	\N	69	f	f	47aa2ed9810fcf42831b0b23a779c6e4193a1a83754f68332000690c86e86626
269	2	两级映像与数据独立性	\N	\N	\N	15	f	f	3785edacd430cf31a7f782126bc27165ff030ee540a2a47e3d71e1321f499791
270	2	数据库系统的组成	\N	\N	\N	16	f	f	dfc6b2bff4d4dc1d9ca1450b69427bea5baff058558809ae4d882b86f2e4fad9
271	2	数据库系统的体系结构	\N	\N	\N	17	f	f	dfc6b2bff4d4dc1d9ca1450b69427bea5baff058558809ae4d882b86f2e4fad9
272	2	域、笛卡尔积和关系	\N	\N	\N	18	f	f	0a4bd405df2608cb62706d4b4107e7dccf188d64dce8e4f67e8082e92c49d6c8
273	2	关系模式的定义	\N	\N	\N	19	f	f	0a4bd405df2608cb62706d4b4107e7dccf188d64dce8e4f67e8082e92c49d6c8
274	2	候选码、主码和主属性	\N	\N	\N	20	f	f	5b280772a12c75c10dd7308fca318f2defccae0b06d840d605d867e783b768dd
275	2	关系数据库和关系模型存储结构	\N	\N	\N	21	f	f	0a4bd405df2608cb62706d4b4107e7dccf188d64dce8e4f67e8082e92c49d6c8
276	2	基本的关系操作	\N	\N	\N	22	f	f	1bffc9d97d430f364027ce4691c73d60c974cd53489d379ed3230b1fee8ce2ce
277	2	关系数据语言的分类	\N	\N	\N	23	f	f	8ba388da31415db0432246ac018e77a179f6c296d22ecaf0cda4b57dca5f0ce7
278	2	实体完整性规则	\N	\N	\N	24	f	f	fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43
279	2	外码	\N	\N	\N	25	f	f	fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43
280	2	参照完整性约束	\N	\N	\N	26	f	f	fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43
281	2	用户定义的完整性约束	\N	\N	\N	27	f	f	fdc00bcde9002323fc0f003b1d0193dd30a3e6b423ae37d6fca0cd4f1442ee43
282	2	传统的集合运算	\N	\N	\N	28	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
283	2	关系运算-选择	\N	\N	\N	29	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
284	2	关系运算-投影	\N	\N	\N	30	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
285	2	关系运算-连接	\N	\N	\N	31	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
286	2	关系运算-除	\N	\N	\N	32	f	f	013986773fc9116dae0cd0159c26a06a5180713b2df6f6d3b177be1725c70dc4
287	2	元组关系演算语言ALPHA	\N	\N	\N	33	f	f	8e5073b70108afcc85ef5958f4083512169e3eec98eec7da8698dd82939c5765
288	2	域关系演算语言QBE	\N	\N	\N	34	f	f	8e5073b70108afcc85ef5958f4083512169e3eec98eec7da8698dd82939c5765
289	2	SQL的产生与发展	\N	\N	\N	35	f	f	2311a74f5150dd9cc582bd1802a7e83f6425449d1a52c6a432abdb0a7b11db1c
290	2	SQL的特点	\N	\N	\N	36	f	f	2311a74f5150dd9cc582bd1802a7e83f6425449d1a52c6a432abdb0a7b11db1c
291	2	SQL语言的基本概念	\N	\N	\N	37	f	f	2311a74f5150dd9cc582bd1802a7e83f6425449d1a52c6a432abdb0a7b11db1c
292	2	模式的定义与删除	\N	\N	\N	38	f	f	604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7
293	2	基本表的定义、删除与修改	\N	\N	\N	39	f	f	604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7
294	2	SQL中的数据类型	\N	\N	\N	40	f	f	604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7
295	2	索引的建立与删除	\N	\N	\N	41	f	f	6cc34647bcd1ec720f5a61d1f6a0dd426b5a708fa463b470f4cedd13b5fb8ec0
296	2	数据字典	\N	\N	\N	42	f	f	604d8711139a2b22d0ef03ca66e494ba059f6b5c99b5b14e28f418776d7e40e7
297	2	SQL查询语句一般形式	\N	\N	\N	43	f	f	e64d485f95c7a05f1fc7d6e7c96ed74217ab9298ea9b032657ec16e2f51299e8
298	2	选择表中若干列	\N	\N	\N	44	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
299	2	通过DISTINCT消除重复元组	\N	\N	\N	45	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
300	2	通过比较运算符、BETWEEN以及IN谓词来选择元组	\N	\N	\N	46	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
301	2	通过字符匹配来选择元组	\N	\N	\N	47	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
302	2	涉及空值的查询	\N	\N	\N	48	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
303	2	多重条件查询	\N	\N	\N	49	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
304	2	ORDER BY子句	\N	\N	\N	50	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
305	2	聚集函数	\N	\N	\N	51	f	f	50d9f9cf846ca820f00f7807280f1fef302f8871b868805f8bb7781377d1c234
306	2	GROUP BY和HAVING	\N	\N	\N	52	f	f	69258ee7e39922820a702709e20aa18572bcd8014547d345380fb4461f53f9db
307	2	LIMIT子句	\N	\N	\N	53	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
308	2	等值与非等值连接、自然连接、复合连接	\N	\N	\N	54	f	f	ac98d14ae8dc342d6e7c7cd9d3bb0a4981cdc8bc900f08ceda6250bdabbacae7
309	2	自身连接	\N	\N	\N	55	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
310	2	外连接	\N	\N	\N	56	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
311	2	多表连接	\N	\N	\N	57	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
312	2	嵌套查询的概念	\N	\N	\N	58	f	f	b8b062ac30f7bccc3d39647a111571dc3062fa008c098b55f23d952a89f3aae4
313	2	IN、比较运算符和ANY（ALL）引出的子查询	\N	\N	\N	59	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
314	2	EXISTS谓词的子查询	\N	\N	\N	60	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
315	2	集合查询	\N	\N	\N	61	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
316	2	基于派生表的查询	\N	\N	\N	62	f	f	1a03fc9880a7f1eb6f454639ae6fcf38eabf1d6bd928c225562f1fe428a70147
317	2	插入数据	\N	\N	\N	63	f	f	2915cd05320f700697d747823a1692f342b25777be34922146275cd7a81bcae4
318	2	修改数据	\N	\N	\N	64	f	f	2915cd05320f700697d747823a1692f342b25777be34922146275cd7a81bcae4
319	2	删除数据	\N	\N	\N	65	f	f	2915cd05320f700697d747823a1692f342b25777be34922146275cd7a81bcae4
320	2	空值的处理	\N	\N	\N	66	f	f	3dcc716e92e2954082a68000a38e63338bd8e7b1ae6f534ec0b5d2e3be57bdaa
321	2	定义视图	\N	\N	\N	67	f	f	47aa2ed9810fcf42831b0b23a779c6e4193a1a83754f68332000690c86e86626
322	2	查询视图	\N	\N	\N	68	f	f	47aa2ed9810fcf42831b0b23a779c6e4193a1a83754f68332000690c86e86626
324	2	视图的作用	\N	\N	\N	70	f	f	5389325d9dfd885c5b0b25be7e3b64115a979a5c4066ef6f14b747be85386738
325	2	数据库的不安全因素	\N	\N	\N	71	f	f	836b7e0a924f121eee58851297d25fedbd543f44510965aa9104d81dcfbf5d33
326	2	安全标准简介	\N	\N	\N	72	f	f	9e681b289e0459106a6c7bab7f58ea0ee22ddfb96aecbc2361c4a1df05ec7068
327	2	用户身份鉴别	\N	\N	\N	73	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
328	2	存取控制	\N	\N	\N	74	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
329	2	自主存取控制方法	\N	\N	\N	75	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
330	2	授予与收回对数据的操作权限	\N	\N	\N	76	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
331	2	数据库角色	\N	\N	\N	77	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
332	2	强制存取控制方法	\N	\N	\N	78	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
333	2	视图机制	\N	\N	\N	79	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
334	2	审计	\N	\N	\N	80	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
335	2	数据加密	\N	\N	\N	81	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
336	2	其他安全性保护	\N	\N	\N	82	f	f	24027e81d067193961ec76b6c5c3ae7dccaec4e8cd3170cf95f1e47d0a632b51
337	2	数据库完整性概述	\N	\N	\N	83	f	f	75cfdf4db434e9837a33d24bd785c255bc2f6a9776920f5c37b0ee1d11bc092a
338	2	定义实体完整性	\N	\N	\N	84	f	f	37a50e195c458681681de97b755e2264c7c85cc71fdcc34c0ca0a9735281354b
339	2	实体完整性检查和违约处理	\N	\N	\N	85	f	f	37a50e195c458681681de97b755e2264c7c85cc71fdcc34c0ca0a9735281354b
340	2	定义参照完整性	\N	\N	\N	86	f	f	f7a162a1b51d1513ad49b0a736051c1d197cb0d571579761b0bdb415541edc47
341	2	参照完整性检查和违约处理	\N	\N	\N	87	f	f	f7a162a1b51d1513ad49b0a736051c1d197cb0d571579761b0bdb415541edc47
342	2	属性上的约束	\N	\N	\N	88	f	f	923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37
343	2	元组上的约束	\N	\N	\N	89	f	f	923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37
344	2	完整性约束命名子句	\N	\N	\N	90	f	f	923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37
345	2	域的完整性限制	\N	\N	\N	91	f	f	923f61134ef9b6297b7a07c27032891d8664b3daf517f2ac2e5b161f422afd37
346	2	定义触发器	\N	\N	\N	92	f	f	457fb3349d4bea6f383296dd447b118fee189503cf6247ec8fb6a18e6a82d426
347	2	执行触发器	\N	\N	\N	93	f	f	457fb3349d4bea6f383296dd447b118fee189503cf6247ec8fb6a18e6a82d426
348	2	删除触发器	\N	\N	\N	94	f	f	457fb3349d4bea6f383296dd447b118fee189503cf6247ec8fb6a18e6a82d426
349	2	第一范式的定义	\N	\N	\N	95	f	f	e623be599c6b33521f7863ceee1a24ff4f55479e13d99a6a604243ec083ed847
350	2	关系模式设计中的存在的问题	\N	\N	\N	96	f	f	15b2ef8bb437b70f2f54304d9cccca70880c330fd04c4529e79ea59c3e3c3a76
351	2	数据依赖定义和主要类型	\N	\N	\N	97	f	f	15b2ef8bb437b70f2f54304d9cccca70880c330fd04c4529e79ea59c3e3c3a76
352	2	关系模式的简化表示	\N	\N	\N	98	f	f	15b2ef8bb437b70f2f54304d9cccca70880c330fd04c4529e79ea59c3e3c3a76
353	2	函数依赖的定义和确定方式	\N	\N	\N	99	f	f	7531e95fbe2474dfe359661bf62b21132ff08a109b75bf94411d721c67116a2d
354	2	平凡函数依赖与非平凡函数依赖	\N	\N	\N	100	f	f	87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8
355	2	完全函数依赖与部分函数依赖	\N	\N	\N	101	f	f	87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8
356	2	传递函数依赖	\N	\N	\N	102	f	f	87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8
357	2	多值依赖和4NF	\N	\N	\N	103	f	f	87ad517ad688d7b746b68da83345299d8cdd222c0e3f04a38780cfc993228ef8
358	2	候选码、主码	\N	\N	\N	104	f	f	4834c6de49eabde638bb9910a6ab3b06b8069b785b55cb474b3b29da0b7872e3
359	2	外码.	\N	\N	\N	105	f	f	67b4016572c2c54f710f751ab78b69b2175e9ef64aee462616ee6a1425f2bd68
360	2	各种范式之间的关系	\N	\N	\N	106	f	f	86805ee19f69e3cb771d5619e255b2114d17ac6627e2afb273a02958833e2da5
361	2	规范化的概念	\N	\N	\N	107	f	f	86805ee19f69e3cb771d5619e255b2114d17ac6627e2afb273a02958833e2da5
362	2	投影分解法的作用	\N	\N	\N	108	f	f	86805ee19f69e3cb771d5619e255b2114d17ac6627e2afb273a02958833e2da5
363	2	2NF 定义以及潜在异常	\N	\N	\N	109	f	f	a9a3cd6cbdba3f5c3daa5586f6dd93f8bc07e7c74db156ba9e969541d692c913
364	2	3NF 定义以及潜在异常	\N	\N	\N	110	f	f	0e6b06444c78ce4a46954af438cc86295229ca30cbfe89b545355c7d71b4d595
365	2	BCNF 定义以及性质	\N	\N	\N	111	f	f	2263ee68717afade2d99725a507daa70a058dba2e216f6a6757741d73f65c6fb
366	2	Armstrong公理系统定义及证明	\N	\N	\N	112	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
367	2	Armstrong推理规则及导出规则	\N	\N	\N	113	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
368	2	函数依赖闭包	\N	\N	\N	114	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
369	2	Armstrong公理系统的有效性与完备性	\N	\N	\N	115	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
370	2	函数依赖集等价	\N	\N	\N	116	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
371	2	最小函数依赖集	\N	\N	\N	117	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
372	2	极小化函数依赖集	\N	\N	\N	118	f	f	d9518502235ad6cc07c8ac7711aeef41ad33584e8df295786125402f9077c02a
373	2	模式分解的三个定义	\N	\N	\N	119	f	f	f333dea7f4ab7073f2a3d01926b7dba615a8e6210266e6f491b0cdacec1173aa
374	2	无损连接的模式分解定义	\N	\N	\N	120	f	f	8c31a7417cfbd5ab7fb4da5cd0a60e6f7e55aa7b87219e720fa4947e5b1bc704
375	2	分解的无损连接性和保持函数依赖性	\N	\N	\N	121	f	f	51a3f6d4c6147ec2c31a4c16231c6e76203f1a724696745794e59321324e2a5e
376	2	判别一个分解的无损连接性	\N	\N	\N	122	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
377	2	（合成法）转换为3NF的保持函数依赖的分解	\N	\N	\N	123	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
378	2	转换为3NF既有无损连接性又保持函数依赖的分解	\N	\N	\N	124	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
379	2	（分解法）转换为BCNF的无损连接分解	\N	\N	\N	125	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
380	2	达到4NF的具有无损连接性的分解	\N	\N	\N	126	f	f	072d3b5911d9941cc2de4efc7104482fa7ec7e3775204d9a9dcd58a12586f2b3
381	2	数据库设计的特点	\N	\N	\N	127	f	f	e4d79d84c1746015b5e12d762da199d7e73f39648beb085bbecca475977242f4
382	2	数据库设计的方法	\N	\N	\N	128	f	f	e4d79d84c1746015b5e12d762da199d7e73f39648beb085bbecca475977242f4
383	2	数据库设计的基本步骤	\N	\N	\N	129	f	f	d77d7d141f24782c3a65752aff10a952e14ff8c83ea03e009dd3a43d83f64b50
384	2	数据库设计过程中的各级模式	\N	\N	\N	130	f	f	e4d79d84c1746015b5e12d762da199d7e73f39648beb085bbecca475977242f4
385	2	需求分析的任务	\N	\N	\N	131	f	f	41af8c595bf811a0a945b1ac1d7c971d3ab7fc96662894822c71b4557339f5fa
386	2	需求分析的方法	\N	\N	\N	132	f	f	41af8c595bf811a0a945b1ac1d7c971d3ab7fc96662894822c71b4557339f5fa
387	2	数据字典.	\N	\N	\N	133	f	f	41af8c595bf811a0a945b1ac1d7c971d3ab7fc96662894822c71b4557339f5fa
388	2	实体之间的联系	\N	\N	\N	134	f	f	dce69ac2f82da6654ac96b9fefc68032dce75526e507fbd539f4f663d9e3b8ac
389	2	E-R 图	\N	\N	\N	135	f	f	dce69ac2f82da6654ac96b9fefc68032dce75526e507fbd539f4f663d9e3b8ac
390	2	ISA 联系	\N	\N	\N	136	f	f	419071a0c4fd4719bb1d9dd0388e94ed1d5ff2041078d055c55d0c4555df4aa7
391	2	基数约束	\N	\N	\N	137	f	f	419071a0c4fd4719bb1d9dd0388e94ed1d5ff2041078d055c55d0c4555df4aa7
392	2	Part-of 联系	\N	\N	\N	138	f	f	419071a0c4fd4719bb1d9dd0388e94ed1d5ff2041078d055c55d0c4555df4aa7
393	2	实体与属性的划分原则	\N	\N	\N	139	f	f	6a73d0ba052b168e628c8ac5206803d034d790fa9ba9f8b85f6e3c3ea281dfad
394	2	E-R 图的集成	\N	\N	\N	140	f	f	6a73d0ba052b168e628c8ac5206803d034d790fa9ba9f8b85f6e3c3ea281dfad
395	2	E-R 图向关系模型的转换	\N	\N	\N	141	f	f	cab0ab266063288391779f5fd5c99d04f6a43a8c84427e3e59020d8f9b27bfe7
396	2	数据模型的优化	\N	\N	\N	142	f	f	cab0ab266063288391779f5fd5c99d04f6a43a8c84427e3e59020d8f9b27bfe7
397	2	设计用户外模式	\N	\N	\N	143	f	f	cab0ab266063288391779f5fd5c99d04f6a43a8c84427e3e59020d8f9b27bfe7
398	2	数据库物理设计的内容和方法	\N	\N	\N	144	f	f	15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b
399	2	选择关系模式存取方法	\N	\N	\N	145	f	f	15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b
400	2	确定数据库的存储结构	\N	\N	\N	146	f	f	15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b
401	2	评价数据库的物理结构	\N	\N	\N	147	f	f	15d2684e4eb4f23449870fee0c5e2b8086f3c56bac02119307bcafa81e4bee8b
402	2	数据的载入和应用程序的调试	\N	\N	\N	148	f	f	86d3e1f60d30cd9c9f613ffd77b81e1262c110fb091dde493ac723788468b853
403	2	数据库的试运行	\N	\N	\N	149	f	f	86d3e1f60d30cd9c9f613ffd77b81e1262c110fb091dde493ac723788468b853
404	2	数据库的运行和维护	\N	\N	\N	150	f	f	86d3e1f60d30cd9c9f613ffd77b81e1262c110fb091dde493ac723788468b853
405	2	SQL 语言表达能力的限制	\N	\N	\N	151	f	f	76bf99ff3caab93690ed6c76765f5df5d8aad7233bad400f46ce3f70593b2095
406	2	扩展 SQL 语言的功能	\N	\N	\N	152	f	f	76bf99ff3caab93690ed6c76765f5df5d8aad7233bad400f46ce3f70593b2095
407	2	通过高级语言实现复杂应用	\N	\N	\N	153	f	f	76bf99ff3caab93690ed6c76765f5df5d8aad7233bad400f46ce3f70593b2095
408	2	过程化 SQL 的块结构	\N	\N	\N	154	f	f	4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77
409	2	变量和常量的定义	\N	\N	\N	155	f	f	4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77
410	2	流程控制	\N	\N	\N	156	f	f	4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77
411	2	游标的定义和使用	\N	\N	\N	157	f	f	4828196bd43f9164b373d9ed7c1d40f47421804064d2553bff133bf5e2821f77
412	2	存储过程及用户接口	\N	\N	\N	158	f	f	fbf09d6457e59168713323c478508b065e549b6b3acc6876506dacc1389e65ab
413	2	存储函数（自定义函数）	\N	\N	\N	159	f	f	fbf09d6457e59168713323c478508b065e549b6b3acc6876506dacc1389e65ab
414	2	JDBC 工作原理	\N	\N	\N	160	f	f	8ba4cc0a2f9b871df63257a026341bf7dc7d71a8b4c6fbfa03ac92fa6303bcb0
415	2	JDBC APIs 基础	\N	\N	\N	161	f	f	8ba4cc0a2f9b871df63257a026341bf7dc7d71a8b4c6fbfa03ac92fa6303bcb0
416	2	使用 JDBC 操纵数据库的工作流程	\N	\N	\N	162	f	f	8ba4cc0a2f9b871df63257a026341bf7dc7d71a8b4c6fbfa03ac92fa6303bcb0
417	2	MVC框架的概念	\N	\N	\N	163	f	f	9d683e38e7718fd425c02af3ba7f1efd34f10167398323b485bce0fd56e4b320
418	2	逻辑组织方式与物理组织方式	\N	\N	\N	164	f	f	5cade9e43e909942c553903c3e9242b476d933a15293ec84d116129382cebb72
419	2	记录表示	\N	\N	\N	165	f	f	5cade9e43e909942c553903c3e9242b476d933a15293ec84d116129382cebb72
420	2	块的组织	\N	\N	\N	166	f	f	5cade9e43e909942c553903c3e9242b476d933a15293ec84d116129382cebb72
421	2	关系表的组织	\N	\N	\N	167	f	f	35ef5decc31cb475eb26decbd3af929baaf66c28a459b2af3cf627a838083f77
422	2	顺序表索引	\N	\N	\N	168	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
423	2	辅助索引	\N	\N	\N	169	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
424	2	B+树索引	\N	\N	\N	170	f	f	76c47207d48e65a91e9ff36b6ffc289e4d4687c294e6b6e7e37a687809688f0d
425	2	哈希索引	\N	\N	\N	171	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
426	2	位图索引	\N	\N	\N	172	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
427	2	物理存储系统	\N	\N	\N	173	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
428	2	元数据管理	\N	\N	\N	174	f	f	aa39699e5f68595bde286a93bbeda1a5861ad4327edbbfce18d1dc94cf279cac
429	2	缓冲区管理	\N	\N	\N	175	f	f	1bd5ea15834f392d452b781e519bfe1e45406f0d63d210fc04ebb773fd01ce91
430	2	页面置换策略	\N	\N	\N	176	f	f	1bd5ea15834f392d452b781e519bfe1e45406f0d63d210fc04ebb773fd01ce91
431	2	DCL/DDL语句的处理	\N	\N	\N	177	f	f	70a83d888eae7db0a477a4e66f139f11709b60b21861801c79669e320bb199c2
432	2	DML语句的处理	\N	\N	\N	178	f	f	e7fa4568d0700c14f9e6f288c51233eb98b0fdad7635248dae41c968fa5242ae
433	2	查询语句的处理	\N	\N	\N	179	f	f	70a83d888eae7db0a477a4e66f139f11709b60b21861801c79669e320bb199c2
434	2	通过全表扫描实现选择操作	\N	\N	\N	180	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
435	2	通过索引扫描实现选择操作	\N	\N	\N	181	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
436	2	排序操作-内排	\N	\N	\N	182	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
437	2	排序操作-外排	\N	\N	\N	183	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
438	2	嵌套循环连接	\N	\N	\N	184	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
439	2	索引嵌套循环连接	\N	\N	\N	185	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
440	2	哈希连接	\N	\N	\N	186	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
441	2	归并连接	\N	\N	\N	187	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
442	2	Grace哈希连接	\N	\N	\N	188	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
443	2	混合哈希连接	\N	\N	\N	189	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
444	2	去重操作	\N	\N	\N	190	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
445	2	聚合操作	\N	\N	\N	191	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
446	2	集合操作	\N	\N	\N	192	f	f	39350a25cafd13e5cb66e51b82acf814b388f9ca3dd0153dab82a35eadedd61c
447	2	查询优化概述	\N	\N	\N	193	f	f	0ebaae4d5ef7b75e9b3a664c32826adbd8cc8e09905c0393cb5660f2deedbc61
448	2	选择运算的相关规则	\N	\N	\N	194	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
449	2	投影运算的相关规则	\N	\N	\N	195	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
450	2	连接运算的相关规则	\N	\N	\N	196	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
451	2	去重运算的相关规则	\N	\N	\N	197	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
452	2	聚集运算的相关规则	\N	\N	\N	198	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
453	2	集合运算的相关规则	\N	\N	\N	199	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
454	2	语法树的启发式优化	\N	\N	\N	200	f	f	df1b2d32074fbfe5928d2f3577075ef35a788c8ef0d4fb4381abebf2538dabad
455	2	基于启发式规则的诱惑	\N	\N	\N	201	f	f	c0c5d8258c30bf0b6a6c86588621b7cf6c082dde456d0823fc17b80f44f19829
456	2	基于代价估计的优化	\N	\N	\N	202	f	f	c0c5d8258c30bf0b6a6c86588621b7cf6c082dde456d0823fc17b80f44f19829
457	2	物化和流水线执行方式	\N	\N	\N	203	f	f	60036fb6fd036cf12e70c34db1fa21bef0207ccfc1ebdf877ab251895daf8d91
458	2	火山模型和向量执行模型	\N	\N	\N	204	f	f	60036fb6fd036cf12e70c34db1fa21bef0207ccfc1ebdf877ab251895daf8d91
459	2	并行化执行和编译执行技术	\N	\N	\N	205	f	f	60036fb6fd036cf12e70c34db1fa21bef0207ccfc1ebdf877ab251895daf8d91
460	2	事务的定义	\N	\N	\N	206	f	f	78cbfe09e971d83884d94dcaa4cdcef583183d8b706072e9e256b08b2603e689
461	2	事务的ACID特性	\N	\N	\N	207	f	f	f1b3a28abcc51dfe8e462abd0b8cf19ab6d604c144080c4fa68c061f6e841d51
462	2	事务读写访问模式	\N	\N	\N	208	f	f	49e0b60dd031d99bd2e0c974e0ecc976956f9ace18bf8a3faa3798359dcf9970
463	2	事务故障	\N	\N	\N	209	f	f	8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d
464	2	系统故障	\N	\N	\N	210	f	f	8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d
465	2	介质故障	\N	\N	\N	211	f	f	8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d
466	2	用户错误	\N	\N	\N	212	f	f	8fa789a44e1b18987828f6ae8b78c9b610f43399cf6ca9f5bc6fb5870b840e3d
467	2	各类故障下数据一致性破坏	\N	\N	\N	213	f	f	c3f3035e68f984809366150d4392fc5b662b4b503860ca595d60fb1583b8e5af
468	2	日志文件	\N	\N	\N	214	f	f	5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89
469	2	WAL日志	\N	\N	\N	215	f	f	5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89
470	2	备份	\N	\N	\N	216	f	f	5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89
471	2	具有检查点的恢复、数据库镜像	\N	\N	\N	217	f	f	5a0b87f601217b759a11756c96ba64b39b3c811d3c29a1629951d4e2392b1a89
472	2	系统正常运行时的日志记录	\N	\N	\N	218	f	f	3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5
473	2	WAL算法的实现	\N	\N	\N	219	f	f	3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5
474	2	模糊检查点	\N	\N	\N	220	f	f	3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5
475	2	系统故障恢复	\N	\N	\N	221	f	f	3e261c90f92de808f644d228edd84a8690608909a6f48d4c3bfc7ff24b5c1ac5
476	2	并发控制的核心目标	\N	\N	\N	222	f	f	4c182297508d13d353fa3dc4a26f108520370d29c26963fffc2445dab1119728
477	2	并发控制的主要思想	\N	\N	\N	223	f	f	4c182297508d13d353fa3dc4a26f108520370d29c26963fffc2445dab1119728
478	2	可串行化	\N	\N	\N	224	f	f	7d66bf885f641263360d24ca1ca0feb57ebb78f7e2ae5f548ad4dcd4f6ab4702
479	2	可重复读	\N	\N	\N	225	f	f	92ab3a4ba229ef56bdd1904eddf391dec17dd08159552376af738791921e5dd3
480	2	读已提交	\N	\N	\N	226	f	f	35185a01c6dfaa18a0980464d49d8cbbe580b3352a0a571a558fe0675077e6d8
481	2	读未提交	\N	\N	\N	227	f	f	72620739a7a90d013de3edef4c67c5aee3312db7c3ea2c37f1e11a7e0c5ff40d
482	2	封锁的定义	\N	\N	\N	228	f	f	c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242
483	2	排他锁	\N	\N	\N	229	f	f	c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242
484	2	共享锁	\N	\N	\N	230	f	f	c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242
485	2	锁相容矩阵	\N	\N	\N	231	f	f	c18f56d2fcdcdf3be391aad9e90638114b42ef9bdd00cbe3b9ed88600a8c3242
486	2	表	\N	\N	\N	232	f	f	01dc4584209f1cac1fab199ee9ecfb626ad29eaa6ccf0c3227c7e9b2345ef4a6
487	2	记录	\N	\N	\N	233	f	f	01dc4584209f1cac1fab199ee9ecfb626ad29eaa6ccf0c3227c7e9b2345ef4a6
488	2	活锁	\N	\N	\N	234	f	f	e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a
489	2	死锁	\N	\N	\N	235	f	f	e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a
490	2	死锁的预防	\N	\N	\N	236	f	f	e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a
491	2	死锁的诊断与解除	\N	\N	\N	237	f	f	e1fca0b39c301af4b9622d9614ddca7dd43942e6c1cf58e54ac260884c4c493a
492	2	调度与串行调度	\N	\N	\N	238	f	f	ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905
493	2	可串性化调度	\N	\N	\N	239	f	f	ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905
494	2	冲突可串性化调度	\N	\N	\N	240	f	f	ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905
495	2	基于优先图的冲突可串行化验证	\N	\N	\N	241	f	f	ca218a03f555e5a843e50db0f776bac4e66076c88b2807a4f35a6e564dc1c905
496	2	两阶段封锁协议概念	\N	\N	\N	242	f	f	8aebe42f4c223db0cd73c84420d32510ed6b121c6c139dab2cf6e7438f1effda
497	2	严格与强严格两阶段封锁协议	\N	\N	\N	243	f	f	8aebe42f4c223db0cd73c84420d32510ed6b121c6c139dab2cf6e7438f1effda
498	2	如何定序	\N	\N	\N	244	f	f	a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b
499	2	如何检验	\N	\N	\N	245	f	f	a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b
500	2	托马斯写	\N	\N	\N	246	f	f	a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b
501	2	级联回滚	\N	\N	\N	247	f	f	a05614007debf3ba95bbff9044eefcb095c0691bf22b35304e8b07391492402b
502	2	读取阶段	\N	\N	\N	248	f	f	92c9d52bbd22ad19a7c17056744abc3fc6e99a06312b7e4e88f05d81a6557c3d
503	2	验证阶段	\N	\N	\N	249	f	f	92c9d52bbd22ad19a7c17056744abc3fc6e99a06312b7e4e88f05d81a6557c3d
504	2	写阶段	\N	\N	\N	250	f	f	92c9d52bbd22ad19a7c17056744abc3fc6e99a06312b7e4e88f05d81a6557c3d
505	2	多版本并发控制实现技术	\N	\N	\N	251	f	f	ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11
506	2	快照隔离	\N	\N	\N	252	f	f	ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11
507	2	写偏序	\N	\N	\N	253	f	f	ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11
508	2	垃圾回收	\N	\N	\N	254	f	f	ed5e150366d239dae4ef6342e00d3e7013767b143ea4b14f3e0b6473fb871b11
\.


--
-- Data for Name: knowledge_evidence; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.knowledge_evidence (id, knowledge_point_id, keywords, source_id) FROM stdin;
\.


--
-- Data for Name: message_knowledge_points; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.message_knowledge_points (message_id, knowledge_point_id, source) FROM stdin;
1	110	ai
2	110	ai
3	110	ai
4	110	ai
5	110	ai
6	110	ai
7	54	ai
8	54	ai
9	54	ai
10	54	ai
11	54	ai
12	54	ai
13	206	ai
14	206	ai
15	206	ai
16	206	ai
17	206	ai
18	206	ai
19	110	ai
20	110	ai
21	110	ai
22	110	ai
23	110	ai
24	110	ai
25	41	ai
26	41	ai
27	41	ai
28	41	ai
29	41	ai
30	41	ai
31	364	ai
32	364	ai
33	364	ai
34	364	ai
35	364	ai
36	364	ai
37	308	ai
38	308	ai
39	308	ai
40	308	ai
41	308	ai
42	308	ai
43	460	ai
44	460	ai
45	460	ai
46	460	ai
47	460	ai
48	460	ai
49	364	ai
50	364	ai
51	364	ai
52	364	ai
53	364	ai
54	364	ai
55	295	ai
56	295	ai
57	295	ai
58	295	ai
59	295	ai
60	295	ai
\.


--
-- Data for Name: message_references; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.message_references (answer_message_id, source_message_id) FROM stdin;
\.


--
-- Data for Name: question_bank_imports; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.question_bank_imports (user_id, request_id, bank_id) FROM stdin;
\.


--
-- Data for Name: question_knowledge_points; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.question_knowledge_points (question_id, knowledge_point_id, source) FROM stdin;
1	206	upload
1	207	upload
2	83	upload
3	41	upload
4	99	upload
4	110	upload
5	104	upload
6	54	upload
7	83	upload
8	206	upload
8	207	upload
9	51	upload
9	52	upload
10	207	upload
11	225	upload
11	227	upload
12	224	upload
13	460	upload
13	461	upload
14	337	upload
15	295	upload
16	353	upload
16	364	upload
17	358	upload
18	308	upload
19	337	upload
20	460	upload
20	461	upload
21	305	upload
21	306	upload
22	461	upload
23	481	upload
23	479	upload
24	478	upload
\.


--
-- Data for Name: removed_builtin_materials; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.removed_builtin_materials (course_id, source_id) FROM stdin;
\.


--
-- Data for Name: study_task_materials; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.study_task_materials (task_id, material_id) FROM stdin;
\.


--
-- Name: answer_attempts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.answer_attempts_id_seq', 8, true);


--
-- Name: assessment_attempts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.assessment_attempts_id_seq', 1, false);


--
-- Name: assessment_questions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.assessment_questions_id_seq', 1, false);


--
-- Name: chat_attachments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.chat_attachments_id_seq', 1, false);


--
-- Name: conversations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.conversations_id_seq', 10, true);


--
-- Name: courses_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.courses_id_seq', 2, true);


--
-- Name: growth_intervals_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.growth_intervals_id_seq', 1, false);


--
-- Name: growth_todos_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.growth_todos_id_seq', 1, false);


--
-- Name: knowledge_evidence_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.knowledge_evidence_id_seq', 1, false);


--
-- Name: knowledge_evidence_sources_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.knowledge_evidence_sources_id_seq', 1, false);


--
-- Name: knowledge_points_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.knowledge_points_id_seq', 508, true);


--
-- Name: material_chunks_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.material_chunks_id_seq', 1, false);


--
-- Name: materials_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.materials_id_seq', 1, false);


--
-- Name: messages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.messages_id_seq', 60, true);


--
-- Name: question_banks_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.question_banks_id_seq', 2, true);


--
-- Name: questions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.questions_id_seq', 24, true);


--
-- Name: study_tasks_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.study_tasks_id_seq', 1, false);


--
-- Name: users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.users_id_seq', 3, true);


--
-- PostgreSQL database dump complete
--

\unrestrict uxC4QFVtNYTejoMl9NhFofylz4YpsSGVjIxnbIe9ypleA4RiqeoC5zNJbp0mpqp


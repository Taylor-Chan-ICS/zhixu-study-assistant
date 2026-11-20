--
-- PostgreSQL database dump
--

\restrict YZ6W76NE9oq8MEk6OrZrHuiNrIKA7Bxfh1uplxNAgKX3HDx1OcyWoN5OGVyflcM

-- Dumped from database version 17.11 (Homebrew)
-- Dumped by pg_dump version 17.11 (Homebrew)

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

COPY public.users (id, login_name, password_hash, answer_style) FROM stdin;
1	demo_a	pbkdf2_sha256$600000$f49fbdd525bcf3a2468378556374abf9$0bfd71ff0bd99f72e50b3c75da098b79620de5b062d0039586e9c315608c3a9b	basic
2	demo_b	pbkdf2_sha256$600000$b107664674a1505c8a835bb58d203183$a72b75e7b361f62f4c55e11744928ec2dc89f0412ebfcefdb303293c372b5f16	concise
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

COPY public.question_banks (id, user_id, course_id, name, source_filename, import_request_id, created_at) FROM stdin;
1	1	1	数据库基础 · 演示题库	question_bank_sample.json	\N	2026-11-13 20:02:24.913261+08
2	2	2	数据库基础 · 演示题库	question_bank_sample.json	\N	2026-11-13 20:02:25.098157+08
\.


--
-- Data for Name: questions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.questions (id, bank_id, question_type, stem, options, answer, explanation) FROM stdin;
1	1	single_choice	以下哪项属于事务的 ACID 特性？	{"A": "原子性", "B": "任意性", "C": "重复性", "D": "可见性"}	A	ACID 包含原子性、一致性、隔离性、持久性。
2	1	multiple_choice	以下哪些可由数据库约束直接表达？	{"A": "主键唯一", "B": "外键引用有效", "C": "任意业务规则", "D": "字段非空"}	A,B,D	主键、外键和 NOT NULL 是常见完整性约束，任意业务规则未必能直接表达。
3	1	true_false	普通 B-tree 索引一定能加速任意子串匹配。	\N	错误	任意子串匹配通常不能直接利用普通 B-tree 范围定位。
4	1	short_answer	解释第三范式，并给出一个需要拆表的例子。	\N	对非平凡函数依赖 X → A，X 为超键或 A 为主属性。学生(学号,系号,系主任)存在不符合条件的传递依赖，可分解为学生与系。	判断范式须以明确的函数依赖和候选键为前提。
5	1	short_answer	什么是候选键？	\N	能够唯一标识元组且不包含多余属性的属性集合。	候选键满足唯一性与最小性。
6	1	short_answer	如何用 JOIN 关联学生表与院系表？	\N	SELECT s.name, d.name FROM students s JOIN departments d ON s.department_id = d.id;	ON 中明确关联条件。
7	1	true_false	尚未评分的作答应自动计为错误。	\N	错误	NULL 表示未知或未评分，不能当作 false。
8	1	short_answer	举例解释事务的原子性。	\N	转账的扣款与入账应全部成功或全部撤销。	不能只完成一半。
9	1	short_answer	说明 GROUP BY 与聚合函数的配合方式。	\N	GROUP BY 按指定列分组，COUNT、SUM 等对各组进行聚合。	可用 HAVING 过滤聚合后的分组。
10	1	short_answer	隔离性主要解决什么问题？	\N	控制并发事务相互影响，防止不符合所需隔离级别的读写异常。	不同隔离级别提供不同保证。
11	1	short_answer	对比脏读与不可重复读。	\N	脏读读到未提交数据；不可重复读是在同一事务中重复读取同一行而结果发生变化。	应结合数据库及隔离级别讨论。
12	1	short_answer	自行设计一个包含幻读现象的并发时间线。	\N	\N	\N
13	2	single_choice	以下哪项属于事务的 ACID 特性？	{"A": "原子性", "B": "任意性", "C": "重复性", "D": "可见性"}	A	ACID 包含原子性、一致性、隔离性、持久性。
14	2	multiple_choice	以下哪些可由数据库约束直接表达？	{"A": "主键唯一", "B": "外键引用有效", "C": "任意业务规则", "D": "字段非空"}	A,B,D	主键、外键和 NOT NULL 是常见完整性约束，任意业务规则未必能直接表达。
15	2	true_false	普通 B-tree 索引一定能加速任意子串匹配。	\N	错误	任意子串匹配通常不能直接利用普通 B-tree 范围定位。
16	2	short_answer	解释第三范式，并给出一个需要拆表的例子。	\N	对非平凡函数依赖 X → A，X 为超键或 A 为主属性。学生(学号,系号,系主任)存在不符合条件的传递依赖，可分解为学生与系。	判断范式须以明确的函数依赖和候选键为前提。
17	2	short_answer	什么是候选键？	\N	能够唯一标识元组且不包含多余属性的属性集合。	候选键满足唯一性与最小性。
18	2	short_answer	如何用 JOIN 关联学生表与院系表？	\N	SELECT s.name, d.name FROM students s JOIN departments d ON s.department_id = d.id;	ON 中明确关联条件。
19	2	true_false	尚未评分的作答应自动计为错误。	\N	错误	NULL 表示未知或未评分，不能当作 false。
20	2	short_answer	举例解释事务的原子性。	\N	转账的扣款与入账应全部成功或全部撤销。	不能只完成一半。
21	2	short_answer	说明 GROUP BY 与聚合函数的配合方式。	\N	GROUP BY 按指定列分组，COUNT、SUM 等对各组进行聚合。	可用 HAVING 过滤聚合后的分组。
22	2	short_answer	隔离性主要解决什么问题？	\N	控制并发事务相互影响，防止不符合所需隔离级别的读写异常。	不同隔离级别提供不同保证。
23	2	short_answer	对比脏读与不可重复读。	\N	脏读读到未提交数据；不可重复读是在同一事务中重复读取同一行而结果发生变化。	应结合数据库及隔离级别讨论。
24	2	short_answer	自行设计一个包含幻读现象的并发时间线。	\N	\N	\N
\.


--
-- Data for Name: answer_attempts; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.answer_attempts (id, user_id, question_id, submitted_answer, is_correct, request_id, answered_at) FROM stdin;
1	1	1	演示作答 1	\N	seed-1-1-0	2026-11-03 10:00:00+08
2	1	1	演示作答 2	\N	seed-1-1-1	2026-11-03 11:00:00+08
3	1	2	演示作答 1	\N	seed-1-2-0	2026-11-03 10:00:00+08
4	1	2	演示作答 2	\N	seed-1-2-1	2026-11-03 11:00:00+08
5	2	13	演示作答 1	\N	seed-2-13-0	2026-11-03 10:00:00+08
6	2	13	演示作答 2	\N	seed-2-13-1	2026-11-03 11:00:00+08
7	2	14	演示作答 1	\N	seed-2-14-0	2026-11-03 10:00:00+08
8	2	14	演示作答 2	\N	seed-2-14-1	2026-11-03 11:00:00+08
\.


--
-- Data for Name: materials; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.materials (id, course_id, filename, storage_key, checksum, size, created_at) FROM stdin;
\.


--
-- Data for Name: study_tasks; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.study_tasks (id, course_id, material_id, kind, status, request_id, parameters, result, progress, token, error, mode, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: assessment_questions; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.assessment_questions (id, task_id, "position", question_type, stem, options, answer, explanation, knowledge_points, sources) FROM stdin;
\.


--
-- Data for Name: assessment_attempts; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.assessment_attempts (id, question_id, submitted_answer, is_correct, request_id, answered_at) FROM stdin;
\.


--
-- Data for Name: conversations; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.conversations (id, user_id, course_id, title, created_at) FROM stdin;
1	1	1	第三范式学习笔记	2026-11-02 10:00:00+08
2	1	1	SQL 与连接	2026-11-03 10:00:00+08
3	1	1	事务与并发	2026-11-04 10:00:00+08
4	1	1	范式复习	2026-11-05 10:00:00+08
5	1	1	索引的使用	2026-11-06 10:00:00+08
6	2	2	第三范式学习笔记	2026-11-02 10:00:00+08
7	2	2	SQL 与连接	2026-11-03 10:00:00+08
8	2	2	事务与并发	2026-11-04 10:00:00+08
9	2	2	范式复习	2026-11-05 10:00:00+08
10	2	2	索引的使用	2026-11-06 10:00:00+08
\.


--
-- Data for Name: knowledge_points; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.knowledge_points (id, course_id, name, chapter, aliases, description, manually_edited) FROM stdin;
1	1	函数依赖	关系数据理论	["FD"]	函数依赖示例知识点	f
2	1	候选键	关系数据理论	["候选码"]	候选键示例知识点	f
3	1	主属性	关系数据理论	[]	主属性示例知识点	f
4	1	第一范式	关系数据理论	["1NF"]	第一范式示例知识点	f
5	1	第二范式	关系数据理论	["2NF"]	第二范式示例知识点	f
6	1	第三范式	关系数据理论	["3NF"]	第三范式示例知识点	f
7	1	BCNF	关系数据理论	["巴斯范式"]	BCNF示例知识点	f
8	1	无损连接	关系数据理论	[]	无损连接示例知识点	f
9	1	SELECT 查询	SQL	["SELECT"]	SELECT 查询示例知识点	f
10	1	连接查询	SQL	["JOIN"]	连接查询示例知识点	f
11	1	聚合函数	SQL	["COUNT", "SUM"]	聚合函数示例知识点	f
12	1	分组查询	SQL	["GROUP BY"]	分组查询示例知识点	f
13	1	子查询	SQL	[]	子查询示例知识点	f
14	1	完整性约束	SQL	["CHECK"]	完整性约束示例知识点	f
15	1	索引	SQL	["B-tree"]	索引示例知识点	f
16	1	视图	SQL	["VIEW"]	视图示例知识点	f
17	1	事务	事务管理	["ACID"]	事务示例知识点	f
18	1	原子性	事务管理	[]	原子性示例知识点	f
19	1	隔离性	事务管理	[]	隔离性示例知识点	f
20	1	持久性	事务管理	[]	持久性示例知识点	f
21	1	脏读	事务管理	[]	脏读示例知识点	f
22	1	不可重复读	事务管理	[]	不可重复读示例知识点	f
23	1	幻读	事务管理	[]	幻读示例知识点	f
24	1	死锁	事务管理	[]	死锁示例知识点	f
25	2	函数依赖	关系数据理论	["FD"]	函数依赖示例知识点	f
26	2	候选键	关系数据理论	["候选码"]	候选键示例知识点	f
27	2	主属性	关系数据理论	[]	主属性示例知识点	f
28	2	第一范式	关系数据理论	["1NF"]	第一范式示例知识点	f
29	2	第二范式	关系数据理论	["2NF"]	第二范式示例知识点	f
30	2	第三范式	关系数据理论	["3NF"]	第三范式示例知识点	f
31	2	BCNF	关系数据理论	["巴斯范式"]	BCNF示例知识点	f
32	2	无损连接	关系数据理论	[]	无损连接示例知识点	f
33	2	SELECT 查询	SQL	["SELECT"]	SELECT 查询示例知识点	f
34	2	连接查询	SQL	["JOIN"]	连接查询示例知识点	f
35	2	聚合函数	SQL	["COUNT", "SUM"]	聚合函数示例知识点	f
36	2	分组查询	SQL	["GROUP BY"]	分组查询示例知识点	f
37	2	子查询	SQL	[]	子查询示例知识点	f
38	2	完整性约束	SQL	["CHECK"]	完整性约束示例知识点	f
39	2	索引	SQL	["B-tree"]	索引示例知识点	f
40	2	视图	SQL	["VIEW"]	视图示例知识点	f
41	2	事务	事务管理	["ACID"]	事务示例知识点	f
42	2	原子性	事务管理	[]	原子性示例知识点	f
43	2	隔离性	事务管理	[]	隔离性示例知识点	f
44	2	持久性	事务管理	[]	持久性示例知识点	f
45	2	脏读	事务管理	[]	脏读示例知识点	f
46	2	不可重复读	事务管理	[]	不可重复读示例知识点	f
47	2	幻读	事务管理	[]	幻读示例知识点	f
48	2	死锁	事务管理	[]	死锁示例知识点	f
\.


--
-- Data for Name: material_chunks; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.material_chunks (id, material_id, "position", location, content) FROM stdin;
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
-- Data for Name: knowledge_evidence; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.knowledge_evidence (id, knowledge_point_id, task_id, message_id, chunk_id, source_snapshot, keywords) FROM stdin;
\.


--
-- Data for Name: message_knowledge_points; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.message_knowledge_points (message_id, knowledge_point_id, source) FROM stdin;
1	6	ai
2	6	ai
3	6	ai
4	6	ai
5	6	ai
6	6	ai
7	10	ai
8	10	ai
9	10	ai
10	10	ai
11	10	ai
12	10	ai
13	17	ai
14	17	ai
15	17	ai
16	17	ai
17	17	ai
18	17	ai
19	6	ai
20	6	ai
21	6	ai
22	6	ai
23	6	ai
24	6	ai
25	15	ai
26	15	ai
27	15	ai
28	15	ai
29	15	ai
30	15	ai
31	30	ai
32	30	ai
33	30	ai
34	30	ai
35	30	ai
36	30	ai
37	34	ai
38	34	ai
39	34	ai
40	34	ai
41	34	ai
42	34	ai
43	41	ai
44	41	ai
45	41	ai
46	41	ai
47	41	ai
48	41	ai
49	30	ai
50	30	ai
51	30	ai
52	30	ai
53	30	ai
54	30	ai
55	39	ai
56	39	ai
57	39	ai
58	39	ai
59	39	ai
60	39	ai
\.


--
-- Data for Name: message_references; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.message_references (answer_message_id, source_message_id) FROM stdin;
\.


--
-- Data for Name: question_knowledge_points; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.question_knowledge_points (question_id, knowledge_point_id, source) FROM stdin;
1	17	upload
1	18	upload
2	14	upload
3	15	upload
4	6	upload
4	1	upload
5	2	upload
6	10	upload
7	14	upload
8	17	upload
8	18	upload
9	12	upload
9	11	upload
10	19	upload
11	21	upload
11	22	upload
12	23	upload
13	41	upload
13	42	upload
14	38	upload
15	39	upload
16	30	upload
16	25	upload
17	26	upload
18	34	upload
19	38	upload
20	41	upload
20	42	upload
21	36	upload
21	35	upload
22	43	upload
23	45	upload
23	46	upload
24	47	upload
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
-- Name: conversations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.conversations_id_seq', 10, true);


--
-- Name: courses_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.courses_id_seq', 2, true);


--
-- Name: knowledge_evidence_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.knowledge_evidence_id_seq', 1, false);


--
-- Name: knowledge_points_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.knowledge_points_id_seq', 48, true);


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

SELECT pg_catalog.setval('public.users_id_seq', 2, true);


--
-- PostgreSQL database dump complete
--

\unrestrict YZ6W76NE9oq8MEk6OrZrHuiNrIKA7Bxfh1uplxNAgKX3HDx1OcyWoN5OGVyflcM


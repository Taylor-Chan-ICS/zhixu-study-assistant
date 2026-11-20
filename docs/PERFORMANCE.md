# 数据库查询性能实测（2026-11-18）

本次使用 **100,000 条合成消息**，对现有索引 `ix_message_time` 做移除／恢复对照。单会话第二页查询的 PostgreSQL 执行时间中位数由 **0.519 ms** 变为 **0.154 ms**；课程历史组合筛选未显示收益。本实验用于说明现有索引与访问路径的关系，未增加索引、修改应用表结构或证明生产环境容量。

原始证据：[逐次结果与实际执行计划](performance-results-20261118.json)；复现脚本：[benchmark_queries.py](../scripts/benchmark_queries.py)。JSON 保存查询 SQL、绑定参数、每次测量、结果编号摘要和索引恢复验证。

## 环境与方法

| 项目 | 本次记录 |
| --- | --- |
| 数据库 | PostgreSQL 17.7，x86_64 Windows，64 位 |
| Python | 项目 `.venv-win`，Python 3.12 |
| 测试连接 | `127.0.0.1:55432`，专用库 `study_assistant_perf_test` |
| 数据库迁移版本 | `005` |
| 执行开始时间 | `2026-11-18T14:06:53.696080+00:00`（北京时间 22:06:53） |
| 数据规模 | 2 个合成用户、4 门课程、400 个会话、100,000 条消息 |
| 目标索引 | B-tree `(conversation_id, created_at, id)` |
| 索引原始大小 | 6,422,528 字节，约 6.13 MiB |
| 测量 | 每条查询、每种条件预热 1 次，然后测量 9 次 |
| 计时来源 | `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` 的 `Execution Time` |

脚本通过确定性的 `generate_series` 生成数据。消息均为合成正文，按编号每分钟递增；400 个会话交错分配，每个会话在本次规模下有 250 条消息。每五条消息包含一次 `SQL`，其余正文用于模拟具有一定长度的学习记录。这种固定分布便于重跑，但不代表真实用户活动。

插入完成后对相关表执行 `ANALYZE`。先临时移除 `ix_message_time`，依次测量两条查询；再按原始定义恢复索引，依次测量两条查询。每种条件均单独预热，不清空操作系统或 PostgreSQL 缓存，不设置 `enable_seqscan` 等强制执行计划开关。每条语句超时为 15 秒。

数据库端 `Execution Time` 不含查询规划时间、客户端往返及网页处理时间。JSON 同时记录规划时间和包含驱动与 `EXPLAIN` 返回开销的客户端耗时，以下表格统一使用数据库执行时间。

## 测量结果

| 查询 | 临时移除目标索引：中位数（最小～最大）ms | 当前应用索引：中位数（最小～最大）ms | 解释 |
| --- | ---: | ---: | --- |
| 单会话消息第二页 `conversation_page` | 0.519（0.365～0.669） | 0.154（0.109～0.218） | 本次样本的两条件中位数之比约 3.37，排序节点被消除 |
| 课程历史组合筛选 `course_history` | 72.537（67.978～79.261） | 77.977（69.862～187.883） | 执行路径基本相同，未证明该索引带来收益 |

两种条件返回的有序消息编号摘要完全相同：消息页均为 50 条，历史页均为 20 条。脚本对完整编号序列计算 SHA-256 后比较，并在不一致时中止。该核对证明本次两种执行路径的结果编号及顺序一致；它不是应用功能测试的替代品。

### 单会话消息分页

参数为 `conversation_id=137`、`LIMIT 50 OFFSET 50`，按 `created_at, id` 升序。`id` 作为第二排序键保证相同时间下的稳定顺序。

临时移除目标索引后，规划器仍可使用已有的 `(conversation_id, request_id)` 唯一索引定位会话，得到 250 条消息，再通过 `top-N heapsort` 排序取页。恢复索引后，使用 `Index Scan ix_message_time` 按目标顺序访问，读取前 100 条以跳过 50 条并返回 50 条，无需单独排序。

原始记录首轮的根节点 `Shared Hit Blocks` 为 **252 → 103**，`Shared Read Blocks` 均为 0。这些数字表示执行过程中累计的共享缓冲区命中／读取计数，不是不同数据块的数量，也不能直接换算为磁盘访问次数。这个样本支持索引可减少单会话分页的排序和缓冲区访问，但不能推断深分页或大并发下具有相同比例收益。

### 课程历史组合筛选

参数为用户 1、课程 1、`status='success'`，时间范围固定为 UTC `[2026-11-20, 2026-12-20)`，正文 `LIKE '%SQL%'`，按时间与编号倒序取 20 条。未来日期仅来自固定合成数据，不是实际学习记录。

两种条件均通过消息表的并行顺序扫描、与所属用户／课程的会话集合做 Hash Join、`top-N` 排序与 `Gather Merge` 返回结果。该课程包含 100 个会话，目标索引的首列是单个 `conversation_id`；普通 B-tree 也不能有效加速任意位置子串 `LIKE '%SQL%'`。因此，本次规划器没有使用目标索引，属于合理的成本选择。

原始记录首轮根节点 `Shared Hit Blocks` 均为 **6702**，共享读取均为 0。恢复索引后的中位数略高，且出现一次 187.883 ms 的测量。本次样本少、条件按固定顺序执行，未控制其他系统活动，不能据此断言索引造成性能退化；同样不能将这条查询写成“优化后变快”。

## 结论范围与下一步

现有复合索引适合指定会话后按时间读取消息。课程历史跨多个会话并进行正文包含匹配时，本次未观察到收益，不能宣称所有查询都有统一的优化百分比。

如果历史筛选成为瓶颈，应在更接近真实的课程规模、关键词选择性和查询分布下再次测量。可比较时间筛选的访问路径、游标分页，以及保持子串语义的 `pg_trgm` 索引；全文检索的分词与匹配语义不同，需先确定产品要求。上述选项均尚未在本次实验中验证，不能作为已实现的性能提升。新增索引还需测量存储、写入和维护代价。

本次结果来自本机、预热缓存、顺序执行的少量样本，未记录 CPU／内存配置，未控制操作系统后台负载。固定的先移除后恢复顺序存在缓存与时间顺序偏差；恢复索引本身也会预热部分数据。实验没有模拟并发用户、冷启动、网络、AI 请求、上传、完整 HTTP 路径或长时间负载，不能换算为在线用户数、吞吐量或 AI 响应时间。

## Windows 复现

在项目根目录打开新的 PowerShell 终端，先安装锁定依赖并准备独立 PostgreSQL 实例。以下使用本次已有实例和仅用于本地隔离测试的 `review` 角色；其他机器需按自己的测试实例修改主机、端口、角色或连接凭据，**数据库名必须保持 `study_assistant_perf_test`**。

首次运行时创建空的专用库；已存在且包含本脚本相同规模的合成数据时跳过建库。不要对真实学习库执行本节命令。

```powershell
$perfPgBin = 'C:\Users\17850\AppData\Local\Temp\codex-db-review-20261118\pgsql\bin'
& "$perfPgBin\createdb.exe" -h 127.0.0.1 -p 55432 -U review study_assistant_perf_test
```

显式指定专用库。迁移入口会导入应用配置，因此以下仅在该迁移进程中禁用 dotenv 加载，避免读取本机 `.env`；同时使用合成测试密钥，避免依赖应用运行时密钥文件。此操作不修改配置文件。

```powershell
$env:DATABASE_URL = 'postgresql+psycopg2://review@127.0.0.1:55432/study_assistant_perf_test'
$env:AI_MODE = 'mock'
$env:DEEPSEEK_API_KEY = ''
$env:STUDY_WORKER = 'false'
$env:APP_SECRET = 'benchmark-local-only'
.\.venv-win\Scripts\python.exe -c "import dotenv,runpy,sys; dotenv.load_dotenv=lambda *a,**k: False; sys.argv=['alembic','upgrade','005']; runpy.run_module('alembic',run_name='__main__')"
.\.venv-win\Scripts\python.exe scripts/benchmark_queries.py --database-url $env:DATABASE_URL --rows 100000 --repeats 9 --output .runtime/performance-results-local.json
```

用新的终端运行上面的命令，并在完成后关闭该终端，避免将测试连接环境变量用于启动正式应用。命令固定使用本报告的迁移版本 `005`；项目后续若增加迁移，需先核对结构差异。原始报告写入 `docs/performance-results-20261118.json`；复现命令另写 `.runtime/performance-results-local.json`，以保留本次证据。

脚本仅接受 PostgreSQL 且数据库名严格等于 `study_assistant_perf_test`，在创建连接前检查。它不导入应用配置或读取 `.env`。已有数据时，脚本核对合成用户名称和表行数，规模不符则停止；这一保护不能替代使用独立测试实例和连接地址。

对目标索引的移除与原定义重建位于同一事务中，发生异常会回滚；成功后再次读取索引定义核对。原始结果中 `index.restored_and_verified` 为 `true`。本次没有修改应用迁移、没有连接或改动实际学习数据库，也没有停止共享 PostgreSQL 服务。

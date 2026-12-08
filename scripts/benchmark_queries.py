"""Reproducible, warm-cache PostgreSQL index experiment on synthetic data only.

This command refuses every database except study_assistant_perf_test. It never
reads .env, creates application users in a learning database, or drops its data.
Run migrations first; see docs/PERFORMANCE.md for the exact reproduction steps.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import time

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
DATABASE = 'study_assistant_perf_test'
INDEX = 'ix_message_time'

QUERIES = [
    {
        'id': 'conversation_page',
        'purpose': '消息页：指定会话，按时间和编号升序取第二页 50 条',
        'sql': '''SELECT id, role, content, created_at
FROM messages
WHERE conversation_id = :conversation_id
ORDER BY created_at, id
LIMIT :page_size OFFSET :page_offset''',
        'parameters': {'conversation_id': 137, 'page_size': 50, 'page_offset': 50},
    },
    {
        'id': 'course_history',
        'purpose': '课程历史：用户/课程/时间/正文 AND 筛选，倒序取 20 条',
        'sql': '''SELECT m.id, m.role, m.content, m.created_at
FROM messages m JOIN conversations c ON c.id = m.conversation_id
JOIN courses owner ON owner.id = c.course_id
WHERE owner.user_id = :user_id AND c.course_id = :course_id
  AND m.status = 'success'
  AND m.created_at >= :start_time AND m.created_at <= :end_time
  AND m.content LIKE :pattern ESCAPE '/'
ORDER BY m.created_at DESC, m.id DESC
LIMIT :page_size''',
        'parameters': {
            'user_id': 1, 'course_id': 1, 'pattern': '%SQL%', 'page_size': 20,
            'start_time': '2026-11-20T00:00:00+00:00',
            'end_time': '2026-12-20T00:00:00+00:00',
        },
    },
]


def seed(conn, rows):
    existing = conn.scalar(text('SELECT count(*) FROM users'))
    if existing:
        names = conn.scalars(text('SELECT login_name FROM users ORDER BY id')).all()
        if names != ['benchmark-user-1', 'benchmark-user-2']:
            raise RuntimeError('The dedicated performance database contains non-benchmark users; no data changed.')
        counts = {t: conn.scalar(text(f'SELECT count(*) FROM {t}'))
                  for t in ['courses', 'conversations', 'messages']}
        if counts != {'courses': 4, 'conversations': 400, 'messages': rows}:
            raise RuntimeError('Existing synthetic data has a different scale. Use a fresh dedicated performance database.')
        return False
    if conn.scalar(text('SELECT count(*) FROM courses')) or conn.scalar(text('SELECT count(*) FROM messages')):
        raise RuntimeError('Expected an empty dedicated performance database; no data changed.')
    conn.execute(text('''INSERT INTO users (id,login_name,password_hash,answer_style)
SELECT n, 'benchmark-user-' || n, 'synthetic-not-a-login-hash', 'basic'
FROM generate_series(1,2) n'''))
    conn.execute(text('''INSERT INTO courses (id,user_id,name,description,created_at)
SELECT n, 1 + (n-1)/2, '基准合成课程 ' || n,
       '仅用于性能对照，不包含真实学习记录', TIMESTAMPTZ '2026-11-01 00:00:00+00'
FROM generate_series(1,4) n'''))
    conn.execute(text('''INSERT INTO conversations (id,course_id,title,created_at)
SELECT n, 1 + ((n-1)%4), '基准合成会话 ' || n,
       TIMESTAMPTZ '2026-11-01 00:00:00+00' + n * INTERVAL '1 minute'
FROM generate_series(1,400) n'''))
    conn.execute(text('''INSERT INTO messages
 (id,conversation_id,role,content,status,mode,created_at,updated_at)
SELECT n, 1 + ((n-1)%400), 'user',
       '合成记录 ' || n || '：' || CASE WHEN n%5=0 THEN 'SQL 连接与事务' ELSE '课程学习与概念复习' END
       || repeat('。本内容只用于固定规模的数据库查询实验，不构成教材或真实用户对话',4),
       'success', 'mock',
       TIMESTAMPTZ '2026-11-01 00:00:00+00' + n * INTERVAL '1 minute',
       TIMESTAMPTZ '2026-11-01 00:00:00+00' + n * INTERVAL '1 minute'
FROM generate_series(1,:rows) n'''), {'rows': rows})
    # Keep serial sequences consistent, even though this database is not used by
    # the interactive app or its regression test fixtures.
    for table in ['users', 'courses', 'conversations', 'messages']:
        conn.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), (SELECT max(id) FROM {table}))"))
    return True


def compact_plan(node):
    fields = ['Node Type', 'Relation Name', 'Index Name', 'Scan Direction',
              'Actual Rows', 'Actual Loops', 'Shared Hit Blocks', 'Shared Read Blocks',
              'Sort Method', 'Sort Space Used', 'Rows Removed by Filter', 'Index Cond']
    result = {k: node[k] for k in fields if k in node}
    if node.get('Plans'):
        result['Plans'] = [compact_plan(child) for child in node['Plans']]
    return result


def result_digest(conn, query):
    ids = [r.id for r in conn.execute(text(query['sql']), query['parameters'])]
    return {'rows': len(ids), 'first_ids': ids[:5], 'last_ids': ids[-5:],
            'ids_sha256': hashlib.sha256(json.dumps(ids).encode()).hexdigest()}


def measure(conn, query, repeats):
    explain = text('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' + query['sql'])
    # One warm-up per condition; no disk-cache flush or planner forcing.
    conn.execute(explain, query['parameters']).scalar_one()
    runs = []
    for _ in range(repeats):
        start = time.perf_counter()
        data = conn.execute(explain, query['parameters']).scalar_one()[0]
        runs.append({'execution_ms': data['Execution Time'], 'planning_ms': data['Planning Time'],
                     'client_wall_ms': round((time.perf_counter()-start)*1000, 4),
                     'plan': compact_plan(data['Plan'])})
    execution = [r['execution_ms'] for r in runs]
    return {'repeats': repeats, 'warmups': 1, 'median_execution_ms': statistics.median(execution),
            'min_execution_ms': min(execution), 'max_execution_ms': max(execution),
            'median_client_wall_ms': statistics.median(r['client_wall_ms'] for r in runs),
            'result': result_digest(conn, query), 'runs': runs}


def run(url, rows, repeats):
    parsed = make_url(url)
    if parsed.get_backend_name() != 'postgresql' or parsed.database != DATABASE:
        raise ValueError('Refusing database: only the dedicated PostgreSQL study_assistant_perf_test is allowed.')
    engine = create_engine(parsed, pool_pre_ping=True)
    try:
        with engine.begin() as conn:
            if not conn.scalar(text("SELECT to_regclass('public.alembic_version')")):
                raise RuntimeError('Run Alembic migrations on the dedicated performance database first.')
            generated = seed(conn, rows)
        with engine.begin() as conn:
            for table in ['users', 'courses', 'conversations', 'messages']:
                conn.execute(text('ANALYZE ' + table))
            index_sql = conn.scalar(text("SELECT pg_get_indexdef(to_regclass('public.ix_message_time'))"))
            if not index_sql:
                raise RuntimeError('The expected application index is missing; no comparison was performed.')
            report = {
                'executed_at_utc': datetime.now(timezone.utc).isoformat(),
                'database': DATABASE, 'database_version': conn.scalar(text('SELECT version()')),
                'schema_revision': conn.scalar(text('SELECT version_num FROM alembic_version')),
                'synthetic_data': {'users': 2, 'courses': 4, 'conversations': 400, 'messages': rows,
                                   'created_this_run': generated,
                                   'generator': 'deterministic generate_series; four courses interleaved across 400 conversations'},
                'index': {'name': INDEX, 'definition': index_sql,
                          'size_bytes': conn.scalar(text("SELECT pg_relation_size('public.ix_message_time')"))},
                'method': {'cache': 'warm cache; one warm-up then repeated EXPLAIN ANALYZE per condition',
                           'order': ['index_temporarily_removed', 'current_application_index'],
                           'planner_forcing': False, 'statement_timeout_seconds': 15,
                           'scope': 'existing index design comparison, not a production capacity test'},
                'queries': [],
            }
        # PostgreSQL DDL is transactional. An exception rolls the DROP INDEX back.
        # On success, re-create its exact original definition before committing.
        with engine.begin() as conn:
            conn.execute(text("SET LOCAL statement_timeout = '15s'"))
            conn.execute(text('DROP INDEX public.ix_message_time'))
            results = []
            for query in QUERIES:
                results.append({**query, 'index_temporarily_removed': measure(conn, query, repeats)})
            conn.execute(text(index_sql))
            for query, result in zip(QUERIES, results):
                result['current_application_index'] = measure(conn, query, repeats)
                if result['index_temporarily_removed']['result'] != result['current_application_index']['result']:
                    raise RuntimeError('Index conditions returned different result identities.')
                before = result['index_temporarily_removed']['median_execution_ms']
                after = result['current_application_index']['median_execution_ms']
                result['median_ratio_removed_to_current'] = round(before/after, 3) if after else None
            report['queries'] = results
        with engine.connect() as conn:
            restored = conn.scalar(text("SELECT pg_get_indexdef(to_regclass('public.ix_message_time'))"))
            if restored != index_sql:
                raise RuntimeError('Index definition did not match the original after comparison.')
            report['index']['restored_and_verified'] = True
        return report
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database-url', required=True)
    parser.add_argument('--rows', type=int, default=100000)
    parser.add_argument('--repeats', type=int, default=9)
    parser.add_argument('--output', type=Path, default=ROOT/'docs/performance-results-20261118.json')
    args = parser.parse_args()
    if not 10000 <= args.rows <= 500000 or not 3 <= args.repeats <= 30:
        parser.error('rows must be 10000..500000; repeats must be 3..30')
    report = run(args.database_url, args.rows, args.repeats)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'synthetic_messages': report['synthetic_data']['messages'],
                      'index_restored': report['index']['restored_and_verified'],
                      'results': [{'query': q['id'],
                                   'removed_median_ms': q['index_temporarily_removed']['median_execution_ms'],
                                   'current_median_ms': q['current_application_index']['median_execution_ms'],
                                   'ratio': q['median_ratio_removed_to_current']}
                                  for q in report['queries']]}, ensure_ascii=False))


if __name__ == '__main__':
    main()

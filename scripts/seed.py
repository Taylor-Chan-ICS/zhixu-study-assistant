"""B: non-destructive demo initialization. Never run against a production database."""
import csv
import json
from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy import select, text
from app.db import Session
from app.models import (User, Course, KnowledgePoint, Conversation, Message, MessageKnowledgePoint,
                        QuestionBank, Question, QuestionKnowledgePoint, AnswerAttempt)
from app.security import hash_password
from app.history import last_week, TZ

ROOT = Path(__file__).resolve().parent.parent
POINTS = [
    ('函数依赖', ['FD'], '关系数据理论'), ('候选键', ['候选码'], '关系数据理论'),
    ('主属性', [], '关系数据理论'), ('第一范式', ['1NF'], '关系数据理论'),
    ('第二范式', ['2NF'], '关系数据理论'), ('第三范式', ['3NF'], '关系数据理论'),
    ('BCNF', ['巴斯范式'], '关系数据理论'), ('无损连接', [], '关系数据理论'),
    ('SELECT 查询', ['SELECT'], 'SQL'), ('连接查询', ['JOIN'], 'SQL'),
    ('聚合函数', ['COUNT', 'SUM'], 'SQL'), ('分组查询', ['GROUP BY'], 'SQL'),
    ('子查询', [], 'SQL'), ('完整性约束', ['CHECK'], 'SQL'),
    ('索引', ['B-tree'], 'SQL'), ('视图', ['VIEW'], 'SQL'),
    ('事务', ['ACID'], '事务管理'), ('原子性', [], '事务管理'),
    ('隔离性', [], '事务管理'), ('持久性', [], '事务管理'),
    ('脏读', [], '事务管理'), ('不可重复读', [], '事务管理'),
    ('幻读', [], '事务管理'), ('死锁', [], '事务管理'),
]

def sample_questions():
    return [
        dict(question_type='single_choice', stem='以下哪项属于事务的 ACID 特性？', options={'A': '原子性', 'B': '任意性', 'C': '重复性', 'D': '可见性'}, answer='A', explanation='ACID 包含原子性、一致性、隔离性、持久性。', knowledge_points=['事务', '原子性']),
        dict(question_type='multiple_choice', stem='以下哪些可由数据库约束直接表达？', options={'A': '主键唯一', 'B': '外键引用有效', 'C': '任意业务规则', 'D': '字段非空'}, answer='A,B,D', explanation='主键、外键和 NOT NULL 是常见完整性约束，任意业务规则未必能直接表达。', knowledge_points=['完整性约束']),
        dict(question_type='true_false', stem='普通 B-tree 索引一定能加速任意子串匹配。', answer='错误', explanation='任意子串匹配通常不能直接利用普通 B-tree 范围定位。', knowledge_points=['索引']),
        dict(question_type='short_answer', stem='解释第三范式，并给出一个需要拆表的例子。', answer='对非平凡函数依赖 X → A，X 为超键或 A 为主属性。学生(学号,系号,系主任)存在不符合条件的传递依赖，可分解为学生与系。', explanation='判断范式须以明确的函数依赖和候选键为前提。', knowledge_points=['第三范式', '函数依赖']),
        dict(question_type='short_answer', stem='什么是候选键？', answer='能够唯一标识元组且不包含多余属性的属性集合。', explanation='候选键满足唯一性与最小性。', knowledge_points=['候选键']),
        dict(question_type='short_answer', stem='如何用 JOIN 关联学生表与院系表？', answer='SELECT s.name, d.name FROM students s JOIN departments d ON s.department_id = d.id;', explanation='ON 中明确关联条件。', knowledge_points=['连接查询']),
        dict(question_type='true_false', stem='尚未评分的作答应自动计为错误。', answer='错误', explanation='NULL 表示未知或未评分，不能当作 false。', knowledge_points=['完整性约束']),
        dict(question_type='short_answer', stem='举例解释事务的原子性。', answer='转账的扣款与入账应全部成功或全部撤销。', explanation='不能只完成一半。', knowledge_points=['事务', '原子性']),
        dict(question_type='short_answer', stem='说明 GROUP BY 与聚合函数的配合方式。', answer='GROUP BY 按指定列分组，COUNT、SUM 等对各组进行聚合。', explanation='可用 HAVING 过滤聚合后的分组。', knowledge_points=['分组查询', '聚合函数']),
        dict(question_type='short_answer', stem='隔离性主要解决什么问题？', answer='控制并发事务相互影响，防止不符合所需隔离级别的读写异常。', explanation='不同隔离级别提供不同保证。', knowledge_points=['隔离性']),
        dict(question_type='short_answer', stem='对比脏读与不可重复读。', answer='脏读读到未提交数据；不可重复读是在同一事务中重复读取同一行而结果发生变化。', explanation='应结合数据库及隔离级别讨论。', knowledge_points=['脏读', '不可重复读']),
        dict(question_type='short_answer', stem='自行设计一个包含幻读现象的并发时间线。', answer=None, explanation=None, knowledge_points=['幻读']),
    ]

def write_samples():
    target = ROOT / 'data'
    target.mkdir(exist_ok=True)
    questions = sample_questions()
    (target / 'question_bank_sample.json').write_text(json.dumps(questions, ensure_ascii=False, indent=2), encoding='utf-8')
    bad = [dict(question_type='short_answer', stem='合法示例', knowledge_points=['第三范式']),
           dict(question_type='single_choice', stem='缺少选项', knowledge_points=['不存在的知识点']),
           dict(question_type='essay', stem='未知题型')]
    (target / 'question_bank_invalid.json').write_text(json.dumps(bad, ensure_ascii=False, indent=2), encoding='utf-8')
    with (target / 'question_bank_template.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['question_type', 'stem', 'options', 'answer', 'explanation', 'knowledge_points'])
        writer.writeheader()
        for q in questions[:4]:
            row = dict(q)
            row['options'] = json.dumps(q['options'], ensure_ascii=False) if q.get('options') else ''
            row['knowledge_points'] = '|'.join(q['knowledge_points'])
            writer.writerow(row)
    with (target / 'knowledge_points.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['id', 'name', 'aliases', 'chapter'])
        for i, (name, aliases, chapter) in enumerate(POINTS, 1):
            w.writerow([i, name, '|'.join(aliases), chapter])

def seed():
    with Session() as db:
        db.execute(text('SELECT pg_advisory_xact_lock(2610202026)'))
        if db.scalar(select(User.id).where(User.login_name == 'demo_a')):
            print('Demo data already exists; nothing changed.')
            return
        if db.scalar(select(Course.id).limit(1)):
            raise RuntimeError('Demo requires an empty project database; no changes committed.')
        start, _ = last_week()
        base = start + timedelta(days=1, hours=10)
        seed_history, seed_practice = [], []
        for n, login in enumerate(['demo_a', 'demo_b']):
            u = User(login_name=login, password_hash=hash_password('StudyDemo123!'), answer_style='basic' if n == 0 else 'concise')
            db.add(u)
            db.flush()
            course = Course(user_id=u.id, name='数据库系统概论', description='关系数据理论 · SQL · 事务管理')
            db.add(course)
            db.flush()
            points = []
            for name, aliases, chapter in POINTS:
                point = KnowledgePoint(course_id=course.id, name=name, aliases=aliases, chapter=chapter, description=name + '示例知识点')
                db.add(point)
                points.append(point)
            db.flush()
            point_map = {p.name: p.id for p in points}
            topics = [('第三范式学习笔记', '第三范式'), ('SQL 与连接', '连接查询'), ('事务与并发', '事务'), ('范式复习', '第三范式'), ('索引的使用', '索引')]
            for j, (title, topic) in enumerate(topics):
                t = base + timedelta(days=j - 1)
                c = Conversation(user_id=u.id, course_id=course.id, title=title, created_at=t)
                db.add(c)
                db.flush()
                for k in range(3):
                    q = Message(conversation_id=c.id, role='user', content=f'{topic}是什么？请给出第 {k+1} 个例子。', status='success', created_at=t + timedelta(minutes=k * 2), updated_at=t)
                    db.add(q)
                    db.flush()
                    content = {'第三范式': '第三范式要求每个非平凡依赖 X → A 中，X 为超键或 A 为主属性。学生表中的系主任可拆到系表。',
                               '连接查询': '连接查询使用 JOIN 和 ON 按条件组合多张表。', '事务': '事务的 ACID 是原子性、一致性、隔离性和持久性。',
                               '索引': '索引可以帮助定位记录，但普通 B-tree 不保证加速任意子串匹配。'}[topic]
                    a = Message(conversation_id=c.id, role='assistant', content=content, status='success', reply_to_id=q.id,
                                mode='mock', created_at=t + timedelta(minutes=k * 2 + 1), updated_at=t)
                    db.add(a)
                    db.flush()
                    for m in (q, a):
                        db.add(MessageKnowledgePoint(message_id=m.id, knowledge_point_id=point_map[topic], source='ai'))
                        seed_history.append(dict(user=login, conversation_id=c.id, message_id=m.id, role=m.role, content=m.content, created_at=m.created_at.isoformat(), knowledge_point_ids=[point_map[topic]]))
            bank = QuestionBank(user_id=u.id, course_id=course.id, name='数据库基础 · 演示题库', source_filename='question_bank_sample.json')
            db.add(bank)
            db.flush()
            for index, row in enumerate(sample_questions()):
                q = Question(bank_id=bank.id, **{k: v for k, v in row.items() if k != 'knowledge_points'})
                db.add(q)
                db.flush()
                db.add_all([QuestionKnowledgePoint(question_id=q.id, knowledge_point_id=point_map[name], source='upload') for name in row['knowledge_points']])
                seed_practice.append(dict(user=login, bank_id=bank.id, question_id=q.id, **row))
                if index < 2:
                    for repeat in range(2):
                        db.add(AnswerAttempt(user_id=u.id, question_id=q.id, submitted_answer='演示作答 ' + str(repeat + 1), is_correct=None,
                                             request_id=f'seed-{u.id}-{q.id}-{repeat}', answered_at=base + timedelta(hours=repeat)))
        for table in ('courses', 'knowledge_points'):
            db.execute(text("SELECT setval(pg_get_serial_sequence(:table, 'id'), (SELECT MAX(id) FROM " + table + '))'), {'table': table})
        db.commit()
        (ROOT / 'data/history_seed.json').write_text(json.dumps({'base_date': base.isoformat(), 'messages': seed_history}, ensure_ascii=False, indent=2), encoding='utf-8')
        (ROOT / 'data/practice_seed.json').write_text(json.dumps(seed_practice, ensure_ascii=False, indent=2), encoding='utf-8')
        print('Initialized: 2 users, 2 private courses, 48 knowledge points, 10 conversations, 60 messages, 24 questions.')

if __name__ == '__main__':
    write_samples()
    seed()

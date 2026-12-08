from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app import growth
from app.models import (AnswerAttempt, AssessmentAttempt, AssessmentQuestion, Course, GrowthInterval, GrowthPlan,
                        GrowthTodo, Message, Conversation, Question, QuestionBank, StudyTask, User)

API = '/api/v1/growth'


def test_latest_verdict_per_question_across_both_sources(db, client, monkeypatch):
    midnight = datetime(2026, 11, 25, 16, tzinfo=timezone.utc)
    monkeypatch.setattr(growth, 'now', lambda: midnight + timedelta(hours=1))
    today_url = API + '/daily-summary'
    yesterday_url = today_url + '?day=2026-11-25'
    fields = ('practiced', 'graded', 'correct')
    uid = db.scalar(select(User.id).where(User.login_name == 'demo_a'))
    course = db.scalar(select(Course).where(Course.user_id == uid))
    bank = db.scalar(select(QuestionBank).where(QuestionBank.course_id == course.id))
    before = client.get(API + '/summary').json()
    today_before = client.get(today_url).json()
    yesterday_before = client.get(yesterday_url).json()
    task = StudyTask(kind='quiz', mode='openai', course_id=course.id, status='success', request_id='growth-assessment')
    db.add(task)
    db.flush()
    upload = Question(bank_id=bank.id, question_type='true_false', stem='上传题', answer='正确')
    system = AssessmentQuestion(task_id=task.id, position=1, question_type='true_false', stem='考察题',
                                answer='正确', explanation='解释')
    db.add_all([upload, system])
    db.flush()
    db.add(AnswerAttempt(user_id=uid, question_id=upload.id, is_correct=False,
                         answered_at=midnight-timedelta(seconds=1), request_id='growth-upload-yesterday',
                         submitted_answer='错误'))
    for i, correct in enumerate([False, True]):
        db.add(AnswerAttempt(user_id=uid, question_id=upload.id, is_correct=correct, answered_at=midnight,
                             request_id='growth-upload-'+str(i), submitted_answer='正确'))
    db.add(AssessmentAttempt(question_id=system.id, is_correct=None, answered_at=midnight,
                             submitted_answer='回答', request_id='growth-system'))
    db.flush()
    data = client.get(API + '/summary').json()
    assert [data[k] - before[k] for k in fields] == [2, 1, 1]
    today = client.get(today_url).json()
    yesterday = client.get(yesterday_url).json()
    assert today['day'] == today['today'] == yesterday['today'] == '2026-11-26'
    assert yesterday['day'] == '2026-11-25'
    assert [today[k] - today_before[k] for k in fields] == [2, 1, 1]
    assert [yesterday[k] - yesterday_before[k] for k in fields] == [1, 1, 0]


def test_confirmed_online_intervals_overlap_gap_and_midnight(db, client, monkeypatch):
    clock = [datetime(2026, 11, 25, 15, 59, 35, tzinfo=timezone.utc)]
    monkeypatch.setattr(growth, 'now', lambda: clock[0])
    def beat(receipt=None):
        return client.post(API + '/heartbeat', json={'receipt': receipt}).json()['receipt']
    first = beat()
    clock[0] += timedelta(seconds=10)
    other_tab = beat()
    clock[0] += timedelta(seconds=15)
    beat(first)
    clock[0] += timedelta(seconds=20)
    late = beat(other_tab)
    clock[0] += timedelta(seconds=1000)
    beat(late)
    uid = db.scalar(select(User.id).where(User.login_name == 'demo_a'))
    foreign = db.scalar(select(User.id).where(User.id != uid))
    beat(growth.receipts.dumps([foreign, int(clock[0].timestamp())-1]))
    rows = db.scalars(select(GrowthInterval).where(GrowthInterval.user_id == uid)).all()
    assert len(rows) == 1
    data = client.get(API + '/summary').json()
    assert data['online_seconds'] == 45
    assert [d['seconds'] for d in data['daily'][-2:]] == [25, 20]
    assert client.get(API + '/daily-summary').json()['online_seconds'] == 20
    assert client.get(API + '/daily-summary', params={'day': '2026-11-25'}).json()['online_seconds'] == 25
    daily = client.get(API + '/activity-range', params={'start': '2026-11-25', 'end': '2026-11-26'}).json()['daily']
    assert [day['seconds'] for day in daily] == [25, 20]
    assert client.get(API + '/activity-range', params={'start': '2026-11-26', 'end': '2026-11-25'}).status_code == 422
    assert client.get(API + '/activity-range', params={'start': '2025-01-01', 'end': '2026-11-26'}).status_code == 422


def test_question_distribution_uses_latest_owned_score_and_custom_range(db, client):
    uid = db.scalar(select(User.id).where(User.login_name == 'demo_a'))
    bank = db.scalar(select(QuestionBank).where(QuestionBank.user_id == uid))
    before = client.get(API + '/question-distribution?min_score=50&max_score=80').json()
    objective = Question(bank_id=bank.id, question_type='true_false', stem='成长统计客观题', answer='正确')
    subjective = Question(bank_id=bank.id, question_type='short_answer', stem='成长统计主观题', answer='解释')
    untouched = Question(bank_id=bank.id, question_type='true_false', stem='成长统计未做题', answer='正确')
    db.add_all([objective, subjective, untouched]); db.flush()
    stamp = datetime(2026, 11, 26, tzinfo=timezone.utc)
    db.add_all([
        AnswerAttempt(user_id=uid, question_id=objective.id, is_correct=False, answered_at=stamp,
                      request_id='dist-old', submitted_answer='错误'),
        AnswerAttempt(user_id=uid, question_id=objective.id, is_correct=True, answered_at=stamp+timedelta(seconds=1),
                      request_id='dist-new', submitted_answer='正确'),
        AnswerAttempt(user_id=uid, question_id=subjective.id, is_correct=None, grading={'score': 65}, answered_at=stamp,
                      request_id='dist-score', submitted_answer='解释'),
    ]); db.flush()
    result = client.get(API + '/question-distribution?min_score=50&max_score=80').json()
    assert result['total'] - before['total'] == 3
    assert result['full'] - before['full'] == 1
    assert result['zero'] - before['zero'] == 0
    assert result['unanswered'] - before['unanswered'] == 1
    assert result['custom'] - before['custom'] == 1
    assert client.get(API + '/question-distribution?min_score=80&max_score=50').status_code == 422


def test_todos_are_private_persistent_and_scoped_by_month(db, client):
    payload = {'day': '2026-11-30', 'title': '  复习连接查询  ', 'request_id': 'growth-todo-add'}
    created = client.post(API + '/todos', json=payload).json()
    assert created['title'] == '复习连接查询'
    assert client.post(API + '/todos', json=payload).json()['id'] == created['id']
    assert client.post(API + '/todos', json={**payload, 'title': '其他'}).status_code == 409
    url = API + '/todos/' + str(created['id'])
    assert client.patch(url, json={'done': True}).json()['done']
    assert client.get(API + '/todos', params={'month': '2026-12-01'}).json() == []
    assert client.get(API + '/todos', params={'month': '2026-11-01'}).json()[0]['done']
    other = db.scalar(select(User).where(User.login_name == 'demo_b'))
    foreign = GrowthTodo(user_id=other.id, day=growth.now().date(), title='私有待办', request_id='private-todo')
    db.add(foreign)
    db.flush()
    other_url = API + '/todos/' + str(foreign.id)
    assert client.patch(other_url, json={'done': True}).status_code == 404
    assert client.delete(other_url).status_code == 404
    assert client.delete(url).status_code == 204
    assert client.get(API + '/todos', params={'month': '2026-11-01'}).json() == []


def test_plan_uses_owned_evidence_once_per_shanghai_day(db, client, monkeypatch):
    stamp = [datetime(2026, 11, 25, 15, 55, tzinfo=timezone.utc)]
    monkeypatch.setattr(growth, 'now', lambda: stamp[0])
    monkeypatch.setattr(growth.config, 'MODE', 'openai')
    calls = []
    def generate(prompt, facts, schema):
        calls.append(facts)
        return schema(items=[{'title':'重做错题', 'detail':'先独立作答，再比较判断条件。'}])
    monkeypatch.setattr(growth.study, 'json_model', generate)
    for login in ('demo_a', 'demo_b'):
        uid = db.scalar(select(User.id).where(User.login_name == login))
        course = db.scalar(select(Course).where(Course.user_id == uid))
        chat = Conversation(user_id=uid, course_id=course.id, title='成长记录')
        bank = db.scalar(select(QuestionBank).where(QuestionBank.user_id == uid))
        q = Question(bank_id=bank.id, question_type='true_false', stem=login+' 的练习', answer='正确')
        db.add_all([chat, q])
        db.flush()
        db.add(AnswerAttempt(user_id=uid, question_id=q.id, answered_at=stamp[0], is_correct=False,
                             request_id='growth-mistake', submitted_answer='错误'))
        db.add_all([Message(conversation_id=chat.id, role='user', content=login+' 的提问?', created_at=stamp[0])
                    for _ in range(2)])
    db.flush()
    plan = client.post(API + '/plan').json()
    assert plan['day'] == '2026-11-25' and plan['mode'] == 'ai'
    assert client.post(API + '/plan').json() == plan and len(calls) == 1
    assert any(i['stem'] == 'demo_a 的练习' for i in calls[0]['mistakes_30d'])
    assert any(i['question'] == 'demo_a 的提问?' and i['count'] == 2 for i in calls[0]['repeated_questions_30d'])
    assert 'demo_b' not in str(calls[0])
    stamp[0] += timedelta(minutes=6)
    assert client.post(API + '/plan').json()['day'] == '2026-11-26' and len(calls) == 2


def test_model_failure_shows_a_saved_basic_plan(client, monkeypatch):
    monkeypatch.setattr(growth.config, 'MODE', 'openai')
    def fail(*args):
        raise growth.ai.AIError('暂不可用')
    monkeypatch.setattr(growth.study, 'json_model', fail)
    plan = client.post(API + '/plan').json()
    assert plan['mode'] == 'fallback' and plan['items']
    assert client.post(API + '/plan').json() == plan
    client.cookies.clear()
    assert client.get(API + '/summary').status_code == 401
    assert client.get(API + '/daily-summary').status_code == 401
    assert client.post(API + '/heartbeat', json={}).status_code == 401


def test_regenerated_plan_is_saved_and_preserves_suggestion_todo_keys(client, monkeypatch):
    monkeypatch.setattr(growth.config, 'MODE', 'openai')
    calls = []

    def generate(prompt, facts, schema):
        calls.append(facts)
        titles = ('复习连接查询', '解释常见范式') if len(calls) == 1 else ('练习聚合查询', '复习连接查询')
        return schema(items=[{'title': title, 'detail': '独立写一个例子。'} for title in titles])

    monkeypatch.setattr(growth.study, 'json_model', generate)

    def add_suggestion(plan, index):
        item = plan['items'][index]
        return client.post(API + '/todos', json={'day': plan['day'], 'title': item['title'],
                                                  'request_id': item['request_id']})

    initial = client.post(API + '/plan').json()
    first_todo = add_suggestion(initial, 0)
    assert first_todo.status_code == 201

    refreshed = client.post(API + '/plan?regenerate=true').json()
    assert refreshed['day'] == initial['day']
    assert calls[-1]['previous_suggestions'] == ['复习连接查询', '解释常见范式']
    assert refreshed['items'][0]['title'] == '练习聚合查询'
    assert client.post(API + '/plan').json() == refreshed and len(calls) == 2
    new_todo = add_suggestion(refreshed, 0)
    assert new_todo.status_code == 201
    assert new_todo.json()['id'] != first_todo.json()['id']
    assert add_suggestion(refreshed, 1).json()['id'] == first_todo.json()['id']


def test_growth_isolated_by_course_and_rejects_foreign_course(db, client, monkeypatch):
    uid = db.scalar(select(User.id).where(User.login_name == 'demo_a'))
    first = db.scalar(select(Course).where(Course.user_id == uid).order_by(Course.id))
    second = Course(user_id=uid, name='独立课程', description='')
    db.add(second); db.flush()
    foreign = db.scalar(select(Course).where(Course.user_id != uid))
    stamp = [datetime(2026, 11, 26, 1, tzinfo=timezone.utc)]
    monkeypatch.setattr(growth, 'now', lambda: stamp[0])
    def params(course): return {'course_id': course.id}
    a = client.post(API + '/heartbeat', json={'course_id': first.id}).json()['receipt']
    stamp[0] += timedelta(seconds=20)
    client.post(API + '/heartbeat', json={'course_id': second.id, 'receipt': a})
    assert client.get(API + '/summary', params=params(second)).json()['online_seconds'] == 0
    client.post(API + '/heartbeat', json={'course_id': first.id, 'receipt': a})
    assert client.get(API + '/summary', params=params(first)).json()['online_seconds'] >= 20
    assert client.get(API + '/summary', params=params(foreign)).status_code == 404
    created = client.post(API + '/todos', params=params(first), json={
        'day': '2026-11-26', 'title': '仅此课程', 'request_id': 'course-specific-todo'}).json()
    shared = client.get(API + '/todos', params={**params(second), 'month': '2026-11-01'}).json()
    assert any(item['id'] == created['id'] for item in shared)
    assert client.patch(API + '/todos/' + str(created['id']), params=params(second), json={'done': True}).json()['done']
    assert client.get(API + '/todos', params={**params(first), 'month': '2026-11-01'}).json()[0]['done']
    bank = QuestionBank(user_id=uid, course_id=second.id, name='隔离测试题库', source_filename='test.txt')
    db.add(bank); db.flush()
    question = Question(bank_id=bank.id, question_type='true_false', stem='只属于第二门课', answer='正确')
    db.add(question); db.flush()
    assert client.get(API + '/question-distribution', params=params(second)).json()['total'] == 1
    assert client.get(API + '/summary', params=params(second)).json()['practiced'] == 0
    plan_a = client.post(API + '/plan', params=params(first)).json()
    plan_b = client.post(API + '/plan', params=params(second)).json()
    assert plan_a['items'][0]['request_id'] != plan_b['items'][0]['request_id']
    assert client.post(API + '/plan', params=params(foreign)).status_code == 404
    assert client.post(API + '/plan?regenerate=true', params=params(foreign)).status_code == 404


def test_first_open_conflict_returns_existing_plan(db, client, monkeypatch):
    # A second request can miss the initial SELECT, then lose the atomic INSERT.
    monkeypatch.setattr(growth, 'now', lambda: datetime(2026, 12, 8, 3, tzinfo=timezone.utc))
    saved = client.post(API + '/plan')
    assert saved.status_code == 200
    original_get = db.get
    lookups = []

    def get_after_missed_read(model, key, **options):
        if model is GrowthPlan:
            lookups.append(key)
            if len(lookups) == 1:
                return None
        return original_get(model, key, **options)

    def unexpected_generation(*args, **kwargs):
        raise AssertionError('A losing request should reuse the saved plan')

    monkeypatch.setattr(db, 'get', get_after_missed_read)
    monkeypatch.setattr(growth, 'plan_evidence', unexpected_generation)
    replay = client.post(API + '/plan')
    assert replay.status_code == 200 and replay.json() == saved.json()
    assert len(lookups) == 2 and lookups[0] == lookups[1]

"""Account model choices must reach real wire payloads and durable job snapshots."""
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

import httpx
import pytest
from sqlalchemy import select

from app import ai, config, study
from app.models import Course, Material, MaterialChunk, StudyTask, User, AssessmentQuestion
from app.preferences import ANSWER_STYLES


def controlled_http(monkeypatch, handler):
    real = httpx.Client
    monkeypatch.setattr(config, 'MODE', 'deepseek')
    monkeypatch.setattr(config, 'API_KEY', 'controlled-model-test-key')
    monkeypatch.setattr(ai.httpx, 'Client', lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(ai.time, 'sleep', lambda seconds: None)


def response(content):
    return httpx.Response(200, json={'choices': [{'finish_reason': 'stop', 'message': {'content': content}}]})


class CatalogDB:
    def scalars(self, query):
        return []

    def get(self, cls, key):
        return NS(id=key, name='数据库系统概论')


@pytest.mark.parametrize('style', list(ANSWER_STYLES))
def test_chat_style_and_account_model_reach_completion_payload(monkeypatch, style):
    seen = []

    def handler(request):
        payload = json.loads(request.content)
        seen.append(payload)
        assert payload['model'] == 'deepseek-v4-pro'
        assert ANSWER_STYLES[style]['prompt'] in payload['messages'][0]['content']
        assert payload['thinking'] == {'type': 'disabled'}
        return response('{"content":"条件明确的课程解释。"}')

    controlled_http(monkeypatch, handler)
    monkeypatch.setattr(ai, 'course_materials', lambda *args: [])
    user = NS(id=1, answer_style=style, ai_model='deepseek-v4-pro')
    answer, _, _ = ai.generate(CatalogDB(), user, NS(id=2, course_id=3), NS(id=4, content='解释事务'), [])
    assert answer.content == '条件明确的课程解释。' and len(seen) == 1
    assert ai.current_model() == config.MODEL


def test_format_recovery_keeps_selected_model_and_resets_after_failure(monkeypatch):
    models = []

    def handler(request):
        models.append(json.loads(request.content)['model'])
        return response('invalid json')

    controlled_http(monkeypatch, handler)
    monkeypatch.setattr(ai, 'course_materials', lambda *args: [])
    user = NS(id=1, answer_style='guided', ai_model='deepseek-v4-pro')
    with pytest.raises(ai.AIError, match='两次'):
        ai.generate(CatalogDB(), user, NS(id=2, course_id=3), NS(id=4, content='解释事务'), [])
    assert models == ['deepseek-v4-pro', 'deepseek-v4-pro']
    assert ai.current_model() == config.MODEL


def test_concurrent_accounts_never_share_mutable_model_configuration(monkeypatch):
    barrier = threading.Barrier(2)
    seen = []
    mutex = threading.Lock()

    def handler(request):
        payload = json.loads(request.content)
        with mutex:
            seen.append((payload['messages'][0]['content'], payload['model']))
        return response('{}')

    controlled_http(monkeypatch, handler)
    initial = config.MODEL

    def call(model):
        with ai.model_scope(model):
            barrier.wait(timeout=5)
            ai.completion([{'role': 'user', 'content': model}], False)
        return ai.current_model()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(call, ['deepseek-flash', 'deepseek-v4-pro']))
    assert set(seen) == {('deepseek-flash', 'deepseek-flash'), ('deepseek-v4-pro', 'deepseek-v4-pro')}
    assert results == [initial, initial] and config.MODEL == initial


def test_worker_model_scope_supports_legacy_jobs_and_resets_on_unexpected_error(monkeypatch):
    calls = []

    def process(db, task):
        calls.append(ai.current_model())
        if task.id == 3:
            raise RuntimeError('controlled unexpected failure')

    monkeypatch.setattr(study, '_process_task', process)
    study.process_task(None, NS(id=1, parameters={'ai_model': 'deepseek-v4-pro'}))
    study.process_task(None, NS(id=2, parameters={}))
    with pytest.raises(RuntimeError, match='controlled'):
        study.process_task(None, NS(id=3, parameters={'ai_model': 'deepseek-v4-pro'}))
    assert calls == ['deepseek-v4-pro', config.MODEL, 'deepseek-v4-pro']
    assert ai.current_model() == config.MODEL


def test_task_snapshots_account_model_and_idempotent_replay_keeps_original(db):
    user = db.scalar(select(User).where(User.login_name == 'demo_a'))
    course = db.scalar(select(Course).where(Course.user_id == user.id).order_by(Course.id))
    user.ai_model = 'deepseek-v4-pro'
    request_id = uuid.uuid4().hex
    params = {'basis': 'materials', 'count': 1}
    first = study.create_task(db, course.id, 'quiz', request_id, params)
    assert first.parameters['ai_model'] == 'deepseek-v4-pro'
    assert params == {'basis': 'materials', 'count': 1}
    user.ai_model = 'deepseek-flash'
    replay = study.create_task(db, course.id, 'quiz', request_id, params)
    assert replay.id == first.id and replay.parameters['ai_model'] == 'deepseek-v4-pro'
    newer = study.create_task(db, course.id, 'quiz', uuid.uuid4().hex, params)
    assert newer.parameters['ai_model'] == 'deepseek-flash'


def test_quiz_worker_uses_creation_time_model_after_account_switch(db, monkeypatch):
    user = db.scalar(select(User).where(User.login_name == 'demo_a'))
    course = Course(user_id=user.id, name='模型任务验收', description='受控测试')
    db.add(course)
    db.flush()
    material = Material(course_id=course.id, filename='model-test.md', storage_key=uuid.uuid4().hex,
                        checksum=uuid.uuid4().hex * 2, size=30)
    db.add(material)
    db.flush()
    chunk = MaterialChunk(material_id=material.id, position=0, location='第 1 段', content='事务具有原子性与持久性。')
    db.add(chunk)
    db.flush()
    user.ai_model = 'deepseek-v4-pro'
    monkeypatch.setattr(config, 'MODE', 'deepseek')
    task = study.create_task(db, course.id, 'quiz', uuid.uuid4().hex, {'basis': 'materials', 'count': 1})
    user.ai_model = 'deepseek-flash'
    db.commit()
    models = []

    def handler(request):
        payload = json.loads(request.content)
        models.append(payload['model'])
        return response(json.dumps({'title': '受控考察', 'questions': [{
            'question_type': 'short_answer', 'stem': '什么是事务的原子性？', 'options': None,
            'answer': '全部完成或全部回滚。', 'explanation': '事务作为整体执行。',
            'knowledge_points': ['事务'], 'source_ids': [f'c{chunk.id}'],
        }]}, ensure_ascii=False))

    controlled_http(monkeypatch, handler)
    claimed = study.claim(db, task.id)
    study.process_task(db, claimed)
    db.expire_all()
    completed = db.get(StudyTask, task.id)
    assert completed.status == 'success' and completed.parameters['ai_model'] == 'deepseek-v4-pro'
    assert models == ['deepseek-v4-pro']
    assert db.scalar(select(AssessmentQuestion).where(AssessmentQuestion.task_id == task.id)) is not None
    assert ai.current_model() == config.MODEL


"""Selected models reach the wire, including on retries and in queued jobs."""
import json
import uuid
from types import SimpleNamespace as NS

import httpx
import pytest
from sqlalchemy import select

from app import ai, config, study
from app.models import Course, Material, MaterialChunk, StudyTask, User, AssessmentQuestion
from app.preferences import ANSWER_STYLES


def controlled_http(monkeypatch, handler):
    real = httpx.Client
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(config, 'API_KEY', 'controlled-model-test-key')
    monkeypatch.setattr(ai.httpx, 'Client', lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(ai.time, 'sleep', lambda seconds: None)


def response(content):
    return httpx.Response(200, json={'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': content}]}]})


class CatalogDB:
    def scalars(self, query):
        return []

    def get(self, cls, key):
        return NS(id=key, name='数据库系统概论')


@pytest.mark.parametrize('style', list(ANSWER_STYLES))
def test_style_and_astra_reach_wire_for_legacy_account(monkeypatch, style):
    seen = []

    def handler(request):
        payload = json.loads(request.content)
        seen.append(payload)
        assert payload['model'] == config.MODEL
        assert ANSWER_STYLES[style]['prompt'] in payload['input'][0]['content']
        assert payload['text']['format'] == {'type':'json_object'}
        return response('{"content":"条件明确的课程解释。"}')

    controlled_http(monkeypatch, handler)
    monkeypatch.setattr(ai, 'course_materials', lambda *args: [])
    user = NS(id=1, answer_style=style, ai_model='deepseek-reasoner')
    answer, _, _ = ai.generate(CatalogDB(), user, NS(id=2, course_id=3), NS(id=4, content='解释事务'), [])
    assert answer.content == '条件明确的课程解释。' and len(seen) == 1


def test_format_recovery_keeps_selected_model(monkeypatch):
    models = []

    def handler(request):
        models.append(json.loads(request.content)['model'])
        return response('invalid json')

    controlled_http(monkeypatch, handler)
    monkeypatch.setattr(ai, 'course_materials', lambda *args: [])
    user = NS(id=1, answer_style='guided', ai_model='gpt-6.1-terra')
    with pytest.raises(ai.AIError, match='两次'):
        ai.generate(CatalogDB(), user, NS(id=2, course_id=3), NS(id=4, content='解释事务'), [])
    assert models == ['gpt-6.1-terra', 'gpt-6.1-terra']


def test_astra_replays_reasoning_and_function_result(monkeypatch):
    reasoning = {'type': 'reasoning', 'id': 'rs_1', 'summary': [], 'encrypted_content': 'opaque'}
    call = {'type': 'function_call', 'call_id': 'c1', 'name': 'search_history', 'arguments': '{}'}
    payloads = []

    def handler(request):
        body = json.loads(request.content)
        payloads.append(body)
        if len(payloads) == 1:
            assert body['include'] == ['reasoning.encrypted_content']
            assert body['tools'][0]['name'] == 'search_history'
            return httpx.Response(200, json={'status': 'completed', 'output': [reasoning, call]})
        assert body['input'][-3:-1] == [reasoning, call]
        result = body['input'][-1]
        assert result['type'] == 'function_call_output' and result['call_id'] == 'c1'
        assert json.loads(result['output'])['records'] == []
        return response('{"content":"没有找到相关历史。"}')

    controlled_http(monkeypatch, handler)
    monkeypatch.setattr(ai, 'course_materials', lambda *args: [])
    monkeypatch.setattr(ai, 'run_search', lambda *args, **kwargs: [])
    answer, trace, _ = ai.generate(CatalogDB(), NS(id=1, answer_style='basic'),
                                   NS(id=2, course_id=3), NS(id=4, content='查找本课程的历史'), [])
    assert answer.content == '没有找到相关历史。' and len(payloads) == 2
    assert 'opaque' not in str(trace)


def test_new_tasks_snapshot_selection_and_replay_preserves_task(db):
    user = db.scalar(select(User).where(User.login_name == 'demo_a'))
    course = db.scalar(select(Course).where(Course.user_id == user.id).order_by(Course.id))
    user.ai_model = 'gpt-6.2-sol'
    request_id = uuid.uuid4().hex
    params = {'basis': 'materials', 'count': 1}
    first = study.create_task(db, course.id, 'quiz', request_id, params)
    assert first.parameters['ai_model'] == 'gpt-6.2-sol'
    assert params == {'basis': 'materials', 'count': 1}
    user.ai_model = 'gpt-5.6-luna'
    replay = study.create_task(db, course.id, 'quiz', request_id, params)
    assert replay.id == first.id and replay.parameters['ai_model'] == 'gpt-6.2-sol'
    newer = study.create_task(db, course.id, 'quiz', uuid.uuid4().hex, params)
    assert newer.parameters['ai_model'] == 'gpt-5.6-luna'


@pytest.mark.parametrize('model', ['gpt-6.2-sol', 'deepseek-flash', 'deepseek-v4-pro'])
def test_quiz_worker_uses_model_snapshot_after_account_switch(db, monkeypatch, model):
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
    user.ai_model = model
    deep = model.startswith('deepseek-')
    monkeypatch.setattr(config, 'DEEPSEEK_API_KEY', 'test-deepseek')
    monkeypatch.setattr(config, 'MODE', 'openai')
    task = study.create_task(db, course.id, 'quiz', uuid.uuid4().hex, {'basis': 'materials', 'count': 1})
    user.ai_model = 'gpt-5.6-luna'
    db.commit()
    models = []

    def handler(request):
        payload = json.loads(request.content)
        assert request.url.host == ('api.deepseek.com' if deep else 'api.openai.com')
        models.append(payload['model'])
        return response(json.dumps({'title': '受控考察', 'questions': [{
            'question_type': 'short_answer', 'stem': '什么是事务的原子性？', 'options': None,
            'answer': '全部完成或全部回滚。', 'explanation': '事务作为整体执行。',
            'knowledge_points': ['事务'], 'source_ids': [f'c{chunk.id}'],
        }]}, ensure_ascii=False))

    controlled_http(monkeypatch, handler)
    assert study.claim(db, task.id, deepseek=not deep) is None
    claimed = study.claim(db, task.id, deepseek=deep)
    study.process_task(db, claimed)
    db.expire_all()
    completed = db.get(StudyTask, task.id)
    assert completed.status == 'success' and completed.parameters['ai_model'] == model
    assert models == [model]
    assert db.scalar(select(AssessmentQuestion).where(AssessmentQuestion.task_id == task.id)) is not None



def test_retry_legacy_task_adopts_astra_and_keeps_scope(client, db, monkeypatch):
    user = db.scalar(select(User).where(User.login_name == 'demo_a'))
    course = db.scalar(select(Course).where(Course.user_id == user.id).order_by(Course.id))
    params = {'basis': 'history', 'count': 2, 'ai_model': 'deepseek-reasoner'}
    task = StudyTask(course_id=course.id, kind='quiz', mode='deepseek', status='failed',
                     request_id=uuid.uuid4().hex, parameters=params, result={'batches': [1]}, progress=30)
    user.ai_model = 'deepseek-chat'
    db.add(task)
    db.commit()
    monkeypatch.setattr(config, 'MODE', 'openai')
    assert client.get('/api/v1/me').json()['ai_model'] == config.MODEL
    result = client.post(f'/api/v1/study-tasks/{task.id}/retry')
    assert result.status_code == 202
    db.refresh(task)
    assert (task.status, task.mode, task.result, task.progress) == ('pending', 'openai', {}, 0)
    assert task.parameters == {**params, 'ai_model': config.MODEL}

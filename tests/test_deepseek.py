"""Exercise both real adapters using synthetic data and an in-memory HTTP transport."""
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

import httpx
import pytest

from app import ai, ai_status, config, grading, growth, model_catalog, study
from app.ai_queue import Busy, GenerationQueue, chat_ticket

FLASH = 'deepseek-flash'
PRO = 'deepseek-v4-pro'


def connect(monkeypatch, handler):
    real = httpx.Client
    monkeypatch.setattr(config, 'MODE', 'openai')
    monkeypatch.setattr(config, 'API_KEY', 'openai-fixture')
    monkeypatch.setattr(config, 'DEEPSEEK_API_KEY', 'deepseek-fixture')
    monkeypatch.setattr(httpx, 'Client', lambda **kw: real(transport=httpx.MockTransport(handler), **kw))


def completed(value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return {'status': 'completed', 'output': [
        {'type': 'message', 'content': [{'type': 'output_text', 'text': text}]}]}


def test_catalogue_ownership_selection_and_diagnostics(monkeypatch):
    calls = []

    def handler(request):
        deep = request.url.host == 'api.deepseek.com'
        calls.append(request.url.host)
        assert request.headers['authorization'] == 'Bearer ' + ('deepseek-fixture' if deep else 'openai-fixture')
        assert request.url.path == ('/models' if deep else '/v1/models')
        # A provider cannot advertise the other one's models.
        ids = [FLASH, FLASH, config.MODEL, 'unsupported'] if deep else [config.MODEL, PRO]
        return httpx.Response(200, json={'data': [{'id': m} for m in ids]})

    connect(monkeypatch, handler)
    user = NS(ai_model=FLASH)
    options = ai_status.models(user)
    assert [m['id'] for m in options['models']] == [config.MODEL, FLASH]
    assert model_catalog.validate_model_selection(FLASH) == FLASH
    with pytest.raises(model_catalog.HTTPException) as error:
        model_catalog.validate_model_selection(PRO)
    assert error.value.status_code == 503
    status = ai_status.check(user)
    assert status['provider'] == 'DeepSeek' and status['status'] == 'verified'
    assert calls.count('api.openai.com') == 1
    assert 'fixture' not in str([status, options])


@pytest.mark.parametrize('failed', ['api.deepseek.com', 'api.openai.com'])
def test_catalogue_outage_is_isolated(monkeypatch, failed):
    def handler(request):
        if request.url.host == failed:
            return httpx.Response(401, text='private upstream detail')
        return httpx.Response(200, json={'data': [{'id': config.MODEL}, {'id': PRO}]})

    connect(monkeypatch, handler)
    options, notice = model_catalog.model_options()
    assert [item['id'] for item in options] == ([config.MODEL] if failed == 'api.deepseek.com' else [PRO])
    assert '401' in notice and 'private' not in notice


def test_missing_credential_does_not_route_to_other_provider(monkeypatch):
    connect(monkeypatch, lambda request: pytest.fail('no network call expected'))
    monkeypatch.setattr(config, 'DEEPSEEK_API_KEY', '')
    assert ai_status.configuration(NS(ai_model=FLASH))['status'] == 'not_configured'
    with ai.model_scope(FLASH), pytest.raises(ai.AIError, match='DeepSeek'):
        ai.completion([], False)
    assert ai._request_model.get() is None


def test_deepseek_stream_only_shows_answer_and_discards_reasoning(monkeypatch):
    def handler(request):
        assert str(request.url) == 'https://api.deepseek.com/responses'
        payload = json.loads(request.content)
        assert payload['stream'] and payload['model'] == FLASH
        assert 'include' not in payload and 'store' not in payload
        assert payload['text']['format']['type'] == 'json_object'
        assert payload['reasoning']['effort'] == 'none'
        events = [
            {'type': 'response.reasoning_text.delta', 'delta': 'sensitive reasoning'},
            {'type': 'response.output_item.added', 'item': {'type': 'message', 'id': 'answer'}},
            {'type': 'response.output_text.delta', 'item_id': 'answer', 'content_index': 0,
             'delta': '{"content":"原子性","reference_ids":[]}'},
            {'type': 'response.completed', 'response': completed({'content': '原子性'})},
        ]
        return httpx.Response(200, text=''.join('event: ' + e['type'] + '\ndata: ' +
                                                json.dumps(e) + '\n\n' for e in events))

    connect(monkeypatch, handler)
    shown = []
    token = ai.preview_sink.set(shown.append)
    try:
        with ai.model_scope(FLASH):
            result = ai.completion([{'role': 'user', 'content': 'JSON'}], True)
    finally:
        ai.preview_sink.reset(token)
    assert json.loads(result['content']) == {'content': '原子性'}
    assert shown[-1] == '原子性' and 'sensitive' not in str([result, shown])


def test_history_tool_context_and_material_citations(monkeypatch):
    calls = []
    reasoning = {'type': 'reasoning', 'content': [{'type': 'reasoning_text', 'text': 'private thought'}]}
    tool = {'type': 'function_call', 'name': 'search_history', 'call_id': 'c1', 'arguments': '{}'}

    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload)
        assert request.headers['authorization'] == 'Bearer deepseek-fixture'
        assert payload['model'] == PRO and payload['input'][0]['role'] == 'system'
        assert payload['reasoning']['effort'] == 'low'
        if len(calls) == 1:
            assert '事务的原子性' in str(payload['input']) and '前一轮' in str(payload['input'])
            assert payload['tools'][0]['name'] == 'search_history'
            return httpx.Response(200, json={'status': 'completed', 'output': [reasoning, tool]})
        assert payload['input'][-3:-1] == [reasoning, tool]
        assert payload['input'][-1]['call_id'] == 'c1'
        return httpx.Response(200, json=completed({'content': '见课件和历史。',
                                                  'material_reference_ids': [12], 'reference_ids': [7]}))

    def history(db, user, conv, question, args, trace, allowed, **kwargs):
        allowed.add(7)
        return [{'id': 7, 'content': '历史内容'}]

    connect(monkeypatch, handler)
    monkeypatch.setattr(ai, 'run_search', history)
    monkeypatch.setattr(ai, 'course_materials', lambda *args: [{'id': 12, 'content': '事务的原子性'}])
    db = NS(scalars=lambda query: [], get=lambda *args: NS(id=1, name='数据库'))
    user = NS(id=1, answer_style='basic', ai_model=PRO)
    answer, trace, allowed = ai.generate(db, user, NS(id=2, course_id=1), NS(id=4, content='再查一下历史'),
                                         [NS(id=3, role='assistant', content='前一轮')])
    assert answer.reference_ids == [7] and allowed == {7}
    assert trace[-1]['records'][0]['id'] == 12 and len(calls) == 2
    assert 'private thought' not in str([trace, answer])


def test_structured_grading_plan_and_blank_retry(monkeypatch):
    answers = iter(['  ', {'score': 90, 'feedback': '思路正确。'},
                    {'items': [{'title': '复习事务', 'detail': '用一个例子解释原子性。'}]}])

    def handler(request):
        assert request.url.host == 'api.deepseek.com'
        payload = json.loads(request.content)
        assert payload['model'] == FLASH and 'tools' not in payload
        return httpx.Response(200, json=completed(next(answers)))

    connect(monkeypatch, handler)
    question = NS(stem='什么是事务？', question_type='short_answer', options=None, answer='一个工作单元', explanation='')
    assert grading.grade(NS(ai_model=FLASH), question, '逻辑工作单元')[1]['score'] == 90
    with ai.model_scope(FLASH):
        assert study.json_model('生成计划', {}, growth.PlanOutput).items[0].title == '复习事务'


def test_image_support_and_text_budget(monkeypatch):
    images = [{'role': 'user', 'content': [{'type': 'input_image', 'image_url': 'data:image/png;base64,' + 'A'*90000}]}]
    assert ai.message_size(images) < ai.PROMPT_MAX_CHARS
    def handler(request):
        body = json.loads(request.content)
        assert body['model'] == FLASH and body['input'] == images
        return httpx.Response(200, json=completed('{}'))
    connect(monkeypatch, handler)
    with ai.model_scope(PRO), pytest.raises(ai.AIError, match='不支持图片'):
        ai.completion(images, False)
    with ai.model_scope(FLASH):
        assert ai.completion(images, False) == {'content': '{}'}


@pytest.mark.parametrize('status, expected, attempts', [(401, '密钥', 1), (402, '余额', 1), (429, '频繁', 2),
                                                       (503, '暂时不可用', 2), (None, '超时', 2)])
def test_deepseek_errors_are_bounded_and_sanitized(monkeypatch, caplog, status, expected, attempts):
    calls = []
    def handler(request):
        calls.append(request.url.host)
        if status is None:
            raise httpx.ReadTimeout('private upstream detail')
        return httpx.Response(status, text='private upstream detail')

    connect(monkeypatch, handler)
    monkeypatch.setattr(ai.time, 'sleep', lambda _: None)
    with ai.model_scope(PRO), pytest.raises(ai.AIError, match=expected) as error:
        ai.completion([], False)
    assert calls == ['api.deepseek.com'] * attempts
    for secret in ('deepseek-fixture', 'openai-fixture', 'private upstream detail'):
        assert secret not in str(error.value) + caplog.text
    assert ai.generations.active.total() == 0


def test_saturated_provider_does_not_reserve_global_slots_or_leak_tickets():
    queue = GenerationQueue(2, {'openai': 1, 'deepseek': 2}, 1, 2)
    ticket = ('session', 'request')
    started = threading.Event()
    def waiting():
        token = chat_ticket.set(ticket)
        try:
            with queue.slot('openai'):
                started.set()
        finally:
            chat_ticket.reset(token)
    with ThreadPoolExecutor(1) as pool:
        with queue.slot('openai'):
            future = pool.submit(waiting)
            with queue.changed:
                assert queue.changed.wait_for(lambda: queue.queued(ticket), 1)
            with pytest.raises(Busy), queue.slot('openai'):
                pytest.fail('queue overflow')
            with queue.slot('deepseek'):
                assert queue.active.total() == 2 and not started.is_set()
            assert not queue.queued(('other', 'request'))
        future.result(timeout=2)
    assert started.is_set() and not queue.queued(ticket)
    assert queue.active.total() == 0 and not any(queue.lines.values())


def test_global_cap_timeout_and_exception_release():
    queue = GenerationQueue(1, {'deepseek': 2, 'openai': 2}, 1, .02)
    with pytest.raises(ValueError), queue.slot('deepseek'):
        with pytest.raises(Busy), queue.slot('openai'):
            pytest.fail('global limit')
        raise ValueError
    with queue.slot('openai'):
        assert queue.active.total() == 1
    assert not any(queue.lines.values()) and not queue.tickets


def test_deepseek_online_flows_in_isolated_db(client, db, monkeypatch):
    responses = iter([{'content': '事务是一个工作单元。'}, {'content': '它具有原子性。'},
                      {'items': [{'title': '重做事务题', 'detail': '写出原子性定义。'}]}])
    def handler(request):
        assert request.url.host == 'api.deepseek.com'
        if request.method == 'GET':
            return httpx.Response(200, json={'data': [{'id': FLASH}]})
        payload = json.loads(request.content)
        assert payload['model'] == FLASH
        if '再讲一点' in str(payload['input']):
            assert '事务是一个工作单元' in str(payload['input'])
        return httpx.Response(200, json=completed(next(responses)))

    connect(monkeypatch, handler)
    api = '/api/v1'
    selected = client.patch(api+'/me/preferences', json={'ai_model': FLASH})
    assert selected.json()['ai_model'] == FLASH
    assert client.get(api+'/ai/status').json()['provider'] == 'DeepSeek'
    cid = client.post(api+'/conversations', json={'title': '事务测试'}).json()['id']
    for question in ['事务是什么？', '再讲一点']:
        reply = client.post(f'{api}/conversations/{cid}/messages',
                            json={'content': question, 'request_id': uuid.uuid4().hex})
        assert reply.json()['answer']['mode'] == 'deepseek', reply.text
        assert 'fixture' not in reply.text
    plan = client.post(api+'/growth/plan?regenerate=true')
    assert plan.json()['mode'] == 'ai', plan.text


@pytest.mark.parametrize('model, event, expected', [
    ('gpt-6.2-astra', {'type': 'error', 'error': {'type': 'insufficient_quota',
                                                'code': 'credit_balance_exhausted'}}, 'OpenAI 账户余额'),
    (FLASH, {'type': 'error', 'code': 'rate_limit_exceeded'}, 'DeepSeek 服务请求过于频繁'),
    (PRO, {'type': 'response.failed', 'response': {'status': 'failed',
                                                   'error': {'code': 'insufficient_balance'}}}, 'DeepSeek 账户余额'),
    (FLASH, {'type': 'error', 'code': 'unknown'}, 'DeepSeek 生成失败'),
])
def test_stream_error_is_not_retried_as_network_failure(monkeypatch, model, event, expected):
    calls = []
    def handler(request):
        calls.append(request.url.host)
        return httpx.Response(200, text='data: ' + json.dumps(dict(event, message='private')) + '\n\n')

    connect(monkeypatch, handler)
    shown = []
    token = ai.preview_sink.set(shown.append)
    try:
        with ai.model_scope(model), pytest.raises(ai.AIError, match=expected) as exc:
            ai.completion([], True)
    finally:
        ai.preview_sink.reset(token)
    assert len(calls) == 1 and not any(shown)
    assert 'private' not in str(exc.value)


def test_http_quota_type_overrides_retryable_status(monkeypatch):
    calls = []
    def handler(request):
        calls.append(request.url.host)
        return httpx.Response(429, json={'error': {'type': 'insufficient_quota', 'message': 'private'}})

    connect(monkeypatch, handler)
    with ai.model_scope(FLASH), pytest.raises(ai.AIError, match='DeepSeek 账户余额') as exc:
        ai.completion([], False)
    assert len(calls) == 1 and 'private' not in str(exc.value)


def test_pro_extends_read_only_without_changing_other_models(monkeypatch):
    limits = []

    def handler(request):
        limits.append(request.extensions['timeout'])
        return httpx.Response(200, json=completed({'content': 'ok'}))

    connect(monkeypatch, handler)
    monkeypatch.setattr(config, 'AI_TIMEOUT', 35.0)
    monkeypatch.setattr(config, 'DEEPSEEK_PRO_READ_TIMEOUT', 100)
    for model in (PRO, FLASH, 'gpt-6.2-astra'):
        with ai.model_scope(model):
            ai.completion([], False)
    with ai.model_scope(PRO):
        ai.completion([], False, read_timeout=150)
    assert [t['read'] for t in limits] == [100, 35, 35, 150]
    assert all(t['connect'] == t['write'] == t['pool'] == 35 for t in limits)
    assert ai_status.configuration(NS(ai_model=PRO))['timeout_seconds'] == 100
    monkeypatch.setattr(config, 'AI_TIMEOUT', 120.0)
    assert config.ai_read_timeout(PRO) == 120

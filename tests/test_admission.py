import asyncio
import uuid

import httpx
import pytest
from sqlalchemy import select
from starlette.responses import JSONResponse

from app import ai, config
from app.admission import ApiAdmission
from app.models import Message


def test_queue_accepts_burst_and_releases_slots_after_errors():
    async def run():
        active = peak = 0

        async def endpoint(scope, receive, send):
            nonlocal active, peak
            if scope['path'].endswith('/fail'):
                raise RuntimeError('test')
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(.005)
            active -= 1
            await JSONResponse({})(scope, receive, send)

        gate = ApiAdmission(endpoint)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(gate), base_url='http://test') as client:
            with pytest.raises(RuntimeError):
                await client.get('/api/v1/fail')
            results = await asyncio.gather(*(client.get('/api/v1/courses') for _ in range(100)))
            assert all(r.status_code == 200 for r in results)
            assert peak == 12 and gate.regular.waiting == 0
    asyncio.run(run())


def test_busy_is_bounded_and_cancelled_waiter_is_removed():
    async def run():
        async def endpoint(scope, receive, send):
            await JSONResponse({})(scope, receive, send)

        gate = ApiAdmission(endpoint, regular=1, max_waiters=1, timeout=.05)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(gate), base_url='http://test') as client:
            assert await gate.regular.enter()
            waiter = asyncio.create_task(client.get('/api/v1/courses'))
            await asyncio.sleep(0)
            full = await client.get('/api/v1/courses')
            assert full.status_code == 503 and full.headers['retry-after'] == '3'
            assert (await client.get('/static/app.js')).is_success
            waiter.cancel()
            with pytest.raises(asyncio.CancelledError):
                await waiter
            expired = await client.get('/api/v1/courses')
            assert expired.status_code == 503 and expired.json()['error']['code'] == 'busy'
            assert gate.regular.waiting == 0
            gate.regular.slots.release()
            assert (await client.get('/api/v1/courses')).is_success
    asyncio.run(run())


def test_chat_keeps_slot_until_write_finishes_even_after_disconnect():
    async def run():
        task = asyncio.get_running_loop().create_future()

        async def endpoint(scope, receive, send):
            if scope['path'].endswith('/messages'):
                scope.setdefault('state', {})['chat_generation'] = task
                raise OSError('disconnected')
            await JSONResponse({})(scope, receive, send)

        gate = ApiAdmission(endpoint, chat=1, max_waiters=0)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(gate), base_url='http://test') as client:
            with pytest.raises(OSError):
                await client.post('/api/v1/conversations/1/messages')
            assert (await client.post('/api/v1/messages/1/retry')).status_code == 503
            assert (await client.get('/api/v1/courses')).is_success
            task.set_result(None)
            await asyncio.sleep(0)
            assert (await client.post('/api/v1/messages/1/retry')).is_success
    asyncio.run(run())


def test_chat_releases_transactions_for_tool_and_format_retry(client, db, monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    steps = []

    def history(session, *args, **kwargs):
        session.scalar(select(Message.id).limit(1))
        steps.append('search')
        return []

    def completion(messages, tools):
        assert not db.in_transaction()
        steps.append('model')
        if len(steps) == 1:
            return {'output': [], 'tool_calls': [
                {'call_id': 'one', 'name': 'search_history', 'arguments': '{}'}]}
        if len(steps) == 3:
            return {'content': 'invalid'}
        return {'content': '{"content":"主键唯一标识一条记录。"}'}

    monkeypatch.setattr(ai, 'run_search', history)
    monkeypatch.setattr(ai, 'completion', completion)
    cid = client.post('/api/v1/conversations', json={'title': '测试'}).json()['id']
    path = f'/api/v1/conversations/{cid}/messages'
    body = {'content': '主键是什么？', 'request_id': uuid.uuid4().hex}
    first = client.post(path, json=body).json()
    assert first['question']['status'] == 'success'
    assert first['answer']['content'] == '主键唯一标识一条记录。'
    assert client.post(path, json=body).json()['answer']['id'] == first['answer']['id']
    assert steps == ['model', 'search', 'model', 'model']


def test_chat_queue_private_ticket_and_timeout():
    async def run():
        async def endpoint(scope, receive, send):
            await JSONResponse({})(scope, receive, send)

        gate = ApiAdmission(endpoint, chat=1, chat_timeout=.25)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(gate), base_url='http://test') as c:
            headers = {'X-Chat-Ticket': uuid.uuid4().hex, 'Cookie': 'study_session=one'}
            assert await gate.chat.enter()
            waiting = asyncio.create_task(c.post('/api/v1/messages/1/retry', headers=headers))
            await asyncio.sleep(0)
            path = '/api/v1/chat-queue'
            assert (await c.get(path, headers=headers)).json() == {'queued': True}
            other = {**headers, 'Cookie': 'study_session=two'}
            assert (await c.get(path, headers=other)).json() == {'queued': False}
            assert (await waiting).status_code == 503
            assert not gate.queued
            gate.chat.slots.release()
    asyncio.run(run())


def test_login_burst_cannot_take_save_slots():
    async def run():
        async def endpoint(scope, receive, send):
            await JSONResponse({})(scope, receive, send)

        gate = ApiAdmission(endpoint, max_waiters=0)
        assert gate.login.timeout == 45
        assert await gate.login.enter() and await gate.login.enter()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(gate), base_url='http://test') as client:
            assert (await client.post('/api/v1/auth/login')).status_code == 503
            assert (await client.post('/api/v1/assessment-questions/1/attempts')).is_success
            gate.login.slots.release()
            gate.login.slots.release()
            assert (await client.post('/api/v1/auth/login')).is_success
    asyncio.run(run())

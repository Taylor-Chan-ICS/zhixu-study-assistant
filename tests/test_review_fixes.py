"""Regression cases for issues found in the 2026-11-13 review."""
import json
import uuid
from datetime import timedelta
import httpx
import pytest
from sqlalchemy import select, func
from app import ai, config
from app.models import User, Course, Message, Conversation, KnowledgePoint, MessageKnowledgePoint, now
from app.security import hash_password

A = '/api/v1'

def create_chat(client):
    return client.post(A + '/conversations', json={'title': 'Review regression'}).json()['id']

def test_password_whitespace_preserved(client, db):
    db.add(User(login_name='space_password', password_hash=hash_password(' spaces matter ')))
    db.commit()
    assert client.post(A + '/auth/login', json={'login_name': ' space_password ', 'password': ' spaces matter '}).status_code == 200
    assert client.post(A + '/auth/login', json={'login_name': 'space_password', 'password': 'spaces matter'}).status_code == 401

def test_history_counts_are_owned_successful_messages(client, db):
    cid = create_chat(client)
    initial = {p['id']: p['history_count'] for p in client.get(A + '/knowledge-points').json()}
    for status in ('success', 'pending', 'failed'):
        m = Message(conversation_id=cid, role='user', content='counts', status=status)
        db.add(m); db.flush()
        db.add(MessageKnowledgePoint(message_id=m.id, knowledge_point_id=6, source='manual'))
    other = db.scalar(select(Conversation).join(Course).join(User).where(User.login_name == 'demo_b'))
    m = Message(conversation_id=other.id, role='user', content='not mine', status='success')
    db.add(m); db.flush()
    db.add(MessageKnowledgePoint(message_id=m.id, knowledge_point_id=db.scalar(select(KnowledgePoint.id).where(KnowledgePoint.course_id==other.course_id,KnowledgePoint.catalog_number==110)), source='manual'))
    db.commit()
    points = client.get(A + '/knowledge-points').json()
    assert next(p['history_count'] for p in points if p['id'] == 6) == initial[6] + 1
    assert all(isinstance(p['history_count'], int) for p in points)

def test_exact_message_anchor_pagination_and_permissions(client, db):
    cid = create_chat(client)
    moment = now()
    rows = [Message(conversation_id=cid, role='user', content=f'line {i}', status='success', created_at=moment) for i in range(56)]
    db.add_all(rows); db.commit()
    anchor = rows[52].id
    result = client.get(f'{A}/conversations/{cid}/messages', params={'anchor_id': anchor}).json()
    assert result['page'] == 2 and anchor in [m['id'] for m in result['items']]
    assert len(result['items']) == 6
    foreign = db.scalar(select(Message).join(Conversation).join(Course).join(User).where(User.login_name == 'demo_b'))
    assert client.get(f'{A}/conversations/{cid}/messages', params={'anchor_id': foreign.id}).status_code == 404
    assert client.get(f'{A}/conversations/{foreign.conversation_id}/messages', params={'anchor_id': foreign.id}).status_code == 404

def test_retry_cannot_start_second_generation(client, db, monkeypatch):
    cid = create_chat(client)
    failed = Message(conversation_id=cid, role='user', content='old failed', status='failed')
    active = Message(conversation_id=cid, role='user', content='still generating', status='pending', generation_token='active')
    db.add_all([failed, active]); db.commit()
    def unexpected(*args):
        pytest.fail('A second generation must not start')
    monkeypatch.setattr(ai, 'generate', unexpected)
    assert client.post(f'{A}/messages/{failed.id}/retry').status_code == 409
    assert db.get(Message, active.id).generation_token == 'active'

@pytest.mark.parametrize('operation', ['send', 'retry', 'delete'])
def test_interrupted_generation_does_not_block_conversation(client, db, operation):
    cid = create_chat(client)
    old = Message(conversation_id=cid, role='user', content='第三范式', status='pending', generation_token='abandoned',
                  updated_at=now() - timedelta(seconds=config.GENERATION_LEASE + 5))
    db.add(old); db.commit()
    if operation == 'send':
        r = client.post(f'{A}/conversations/{cid}/messages', json={'content': '事务是什么', 'request_id': uuid.uuid4().hex})
        assert r.status_code == 200 and r.json()['answer']
        db.refresh(old)
        assert old.status == 'failed' and old.generation_token is None
    elif operation == 'retry':
        r = client.post(f'{A}/messages/{old.id}/retry')
        assert r.status_code == 200 and r.json()['question']['id'] == old.id and r.json()['answer']
        assert db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == cid, Message.role == 'user')) == 1
    else:
        assert client.delete(f'{A}/conversations/{cid}').status_code == 200

def test_pending_response_reports_retry_wait(client, db):
    cid = create_chat(client)
    m = Message(conversation_id=cid, role='user', content='active', status='pending', generation_token='active')
    db.add(m); db.commit()
    response = client.get(f'{A}/messages/{m.id}').json()
    assert 0 < response['retry_after_seconds'] <= config.GENERATION_LEASE + 1
    assert client.post(f'{A}/messages/{m.id}/retry').status_code == 409

def test_current_question_keeps_essential_suffix(client, db, monkeypatch):
    monkeypatch.setattr(config, 'MODE', 'openai')
    cid = create_chat(client)
    db.add(Message(conversation_id=cid, role='user', content='previous ' * 700, status='success'))
    db.commit()
    question = '完整的长表结构和样例。' * 550 + '\n最终约束：只查询未付款的订单。'
    def fake(messages, tools):
        assert messages[-1]['content'] == question
        assert messages[-1]['content'].endswith('只查询未付款的订单。')
        assert messages[-2]['content'].endswith('[较早消息已截断]')
        assert '不是教材全文' in messages[0]['content']
        return {'content': json.dumps({'content': '已依据最后的约束回答', 'knowledge_point_ids': [], 'reference_ids': []})}
    monkeypatch.setattr(ai, 'completion', fake)
    r = client.post(f'{A}/conversations/{cid}/messages', json={'content': question, 'request_id': uuid.uuid4().hex})
    assert r.json()['question']['status'] == 'success'

@pytest.mark.parametrize('reason', ['max_output_tokens', 'content_filter', 'unknown_reason'])
def test_incomplete_model_outputs_are_not_accepted(monkeypatch, reason):
    monkeypatch.setattr(config, 'API_KEY', 'test-placeholder')
    real = httpx.Client
    def handler(request):
        assert json.loads(request.content)['max_output_tokens'] == config.AI_MAX_TOKENS
        return httpx.Response(200, json={'status':'incomplete','incomplete_details':{'reason':reason},'output':[{'type':'message','content':[{'type':'output_text','text':'{"content":"partial"}'}]}]})
    monkeypatch.setattr(ai.httpx, 'Client', lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    with pytest.raises(ai.AIError):
        ai.completion([{'role': 'user', 'content': 'test'}], False)

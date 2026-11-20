"""Validated Chen diagrams survive message storage and stay private to owners."""
import copy
import uuid
import xml.etree.ElementTree as ET

import pytest
from sqlalchemy import select

from app import ai, chen
from app.models import Conversation, KnowledgePoint, Message, MessageReference, User
from app.schemas import AIAnswer


A = '/api/v1'


def diagram_payload():
    return {
        'kind': 'chen_er', 'title': '学生选课示例',
        'entities': [
            {'id': 'student', 'name': '学生', 'attributes': [{'name': '学号', 'key': True}, {'name': '姓名', 'key': False}]},
            {'id': 'course', 'name': '课程', 'attributes': [{'name': '课程号', 'key': True}, {'name': '课程名', 'key': False}]},
        ],
        'relationships': [{'id': 'enroll', 'name': '选修',
            'participants': [{'entity': 'student', 'cardinality': 'M'}, {'entity': 'course', 'cardinality': 'N'}],
            'attributes': [{'name': '成绩', 'key': False}]}],
    }


def new_chat(client):
    response = client.post(A + '/conversations', json={'title': '陈氏 ER 图测试'})
    assert response.status_code == 201
    return response.json()['id']


def send_diagram(client, monkeypatch, cid, *, content='示例图片如下。', payload=None, refs=(), tag_ids=()):
    answer = AIAnswer(content=content, diagram=payload or diagram_payload(), reference_ids=list(refs), knowledge_point_ids=list(tag_ids))
    monkeypatch.setattr(ai, 'generate', lambda *args: (answer, [], set(refs)))
    response = client.post(A + f'/conversations/{cid}/messages', json={
        'content': '请画一个陈氏 ER 图示例', 'request_id': uuid.uuid4().hex,
    })
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['question']['status'] == 'success', result
    return result


def test_generated_diagram_persists_with_content_tags_and_references(client, db, monkeypatch):
    cid = new_chat(client)
    conversation = db.get(Conversation, cid)
    source = Message(conversation_id=cid, role='user', status='success', content='陈氏图历史依据')
    db.add(source)
    db.flush()
    point = db.scalar(select(KnowledgePoint).where(KnowledgePoint.course_id == conversation.course_id))
    result = send_diagram(client, monkeypatch, cid, refs=[source.id], tag_ids=[point.id])
    question, answer = result['question'], result['answer']
    assert question['diagram'] is None
    assert answer['content'] == '示例图片如下。'
    assert answer['reference_ids'] == [source.id]
    assert [tag['id'] for tag in answer['knowledge_points']] == [point.id]
    descriptor = answer['diagram']
    assert descriptor == {
        'kind': 'chen_er', 'title': '学生选课示例',
        'svg_url': A + f'/messages/{answer["id"]}/diagram.svg',
        'download_url': A + f'/messages/{answer["id"]}/diagram.svg?download=true',
    }
    db.expire_all()
    stored = db.get(Message, answer['id'])
    trace = [entry for entry in stored.tool_trace if entry['tool'] == 'chen_diagram']
    assert len(trace) == 1
    assert trace[0]['diagram'] == chen.ChenDiagram.model_validate(diagram_payload()).model_dump(mode='json')
    assert db.scalar(select(MessageReference).where(MessageReference.answer_message_id == answer['id'])).source_message_id == source.id
    assert client.get(A + f'/messages/{answer["id"]}').json()['diagram'] == descriptor
    listing = client.get(A + f'/conversations/{cid}/messages').json()['items']
    assert next(item for item in listing if item['id'] == answer['id'])['diagram'] == descriptor
    history = client.get(A + '/history', params={'keyword': '示例图片如下', 'course_id': conversation.course_id}).json()['items']
    assert next(item for item in history if item['id'] == answer['id'])['diagram'] == descriptor


def test_svg_inline_and_download_headers_and_safe_xml(client, monkeypatch):
    cid = new_chat(client)
    payload = diagram_payload()
    payload['entities'][0]['name'] = '学生<&'
    result = send_diagram(client, monkeypatch, cid, payload=payload)
    descriptor = result['answer']['diagram']
    svg = client.get(descriptor['svg_url'])
    assert svg.status_code == 200
    assert svg.headers['content-type'].startswith('image/svg+xml')
    assert svg.headers['content-disposition'] == f'inline; filename="chen-er-{result["answer"]["id"]}.svg"'
    assert svg.headers['cache-control'] == 'private, no-store'
    assert svg.headers['x-content-type-options'] == 'nosniff'
    xml = ET.fromstring(svg.content)
    assert xml.tag == '{http://www.w3.org/2000/svg}svg'
    assert any(node.text == '学生<&' for node in xml.iter())
    assert '&lt;' in svg.text and '&amp;' in svg.text
    assert all(node.tag.rsplit('}', 1)[-1] not in {'script', 'foreignObject', 'image', 'use'} for node in xml.iter())
    assert all(not key.lower().startswith('on') and key not in {'href', '{http://www.w3.org/1999/xlink}href'} for node in xml.iter() for key in node.attrib)
    downloaded = client.get(descriptor['download_url'])
    assert downloaded.status_code == 200 and downloaded.content == svg.content
    assert downloaded.headers['content-disposition'].startswith('attachment;')


def test_diagram_download_requires_auth_and_message_ownership(client, db, monkeypatch):
    cid = new_chat(client)
    own = send_diagram(client, monkeypatch, cid)['answer']['diagram']['svg_url']
    other = db.scalar(select(User).where(User.login_name == 'demo_b'))
    foreign_conv = db.scalar(select(Conversation).where(Conversation.user_id == other.id))
    foreign_question = Message(conversation_id=foreign_conv.id, role='user', status='success', content='其他账号问题')
    db.add(foreign_question)
    db.flush()
    foreign = Message(conversation_id=foreign_conv.id, role='assistant', status='success', content='其他账号图', reply_to_id=foreign_question.id,
        tool_trace=[{'tool': 'chen_diagram', 'diagram': diagram_payload()}])
    db.add(foreign)
    db.flush()
    assert client.get(A + f'/messages/{foreign.id}/diagram.svg').status_code == 404
    assert client.get(own).status_code == 200
    client.post(A + '/auth/logout')
    assert client.get(own).status_code == 401


@pytest.mark.parametrize('role,status,trace', [
    ('assistant', 'success', []),
    ('user', 'success', [{'tool': 'chen_diagram', 'diagram': diagram_payload()}]),
    ('assistant', 'failed', [{'tool': 'chen_diagram', 'diagram': diagram_payload()}]),
    ('assistant', 'success', [{'tool': 'chen_diagram', 'diagram': {'kind': 'chen_er', 'title': '损坏结构'}}]),
])
def test_legacy_user_failed_or_invalid_diagram_messages_have_no_image(client, db, role, status, trace):
    cid = new_chat(client)
    question = Message(conversation_id=cid, role='user', status='success', content='旧问题')
    db.add(question)
    db.flush()
    message = Message(conversation_id=cid, role=role, status=status, content='保留原正文',
        reply_to_id=question.id if role=='assistant' else None, tool_trace=copy.deepcopy(trace))
    db.add(message)
    db.flush()
    data = client.get(A + f'/messages/{message.id}').json()
    assert data['content'] == '保留原正文' and data['diagram'] is None
    assert client.get(A + f'/messages/{message.id}/diagram.svg').status_code == 404


def test_plain_answers_remain_compatible_and_never_get_fake_diagram(client, monkeypatch):
    cid = new_chat(client)
    monkeypatch.setattr(ai, 'generate', lambda *args: (AIAnswer(content='普通文字解释'), [], set()))
    result = client.post(A + f'/conversations/{cid}/messages', json={'content': '解释候选键', 'request_id': uuid.uuid4().hex}).json()
    answer = result['answer']
    assert answer['content'] == '普通文字解释' and answer['diagram'] is None
    assert all(entry['tool'] != 'chen_diagram' for entry in answer['tool_trace'])

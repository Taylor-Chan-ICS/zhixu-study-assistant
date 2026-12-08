"""Validated Chen diagrams survive message storage and stay private to owners."""
import copy
import json
import uuid
import xml.etree.ElementTree as ET

import pytest
from sqlalchemy import select

from app import ai, chen, config
from app.models import Conversation, Course, KnowledgePoint, Message, MessageReference, User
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
    foreign_conv = db.scalar(select(Conversation).join(Course).where(Course.user_id == other.id))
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


def test_mundell_fleming_question_creates_a_saved_economics_image(client, db):
    cid = new_chat(client)
    response = client.post(A + f'/conversations/{cid}/messages', json={
        'content': '帮我画一下蒙代尔-弗莱明模型', 'request_id': uuid.uuid4().hex,
    })
    assert response.status_code == 200, response.text
    result = response.json()['answer']
    descriptor = result['diagram']
    assert descriptor['kind'] == 'economics' and '```' not in result['content']
    db.expire_all()
    stored = db.get(Message, result['id'])
    assert any(entry['tool'] == 'economics_diagram' for entry in stored.tool_trace)
    course_id = db.get(Conversation, cid).course_id
    history = client.get(A + '/history', params={'keyword': '产出', 'course_id': course_id}).json()['items']
    assert next(item for item in history if item['id'] == result['id'])['diagram'] == descriptor
    svg = client.get(descriptor['svg_url'])
    assert svg.status_code == 200 and svg.headers['content-type'].startswith('image/svg+xml')
    xml = ET.fromstring(svg.content)
    ns = {'svg': 'http://www.w3.org/2000/svg'}
    labels = {element.text for element in xml.findall('.//svg:text', ns)}
    assert {'产出 Y', '名义汇率 e', 'E₀'} <= labels
    assert len(xml.findall('.//svg:polyline', ns)) == 2
    downloaded = client.get(descriptor['download_url'])
    assert downloaded.content == svg.content
    assert downloaded.headers['content-disposition'] == f'attachment; filename="economics-{result["id"]}.svg"'


@pytest.mark.parametrize('course,question,kind,title,x_label,y_label,curves', [
    ('中级微观经济学', '画出供给曲线和需求曲线，并标出均衡点', 'economics', '供求均衡', '数量 Q', '价格 P', [
        {'label': '供给', 'points': [{'x': 0, 'y': 0}, {'x': 6, 'y': 6}]},
        {'label': '需求', 'points': [{'x': 0, 'y': 6}, {'x': 6, 'y': 0}]},
    ]),
    ('大学物理', '画出从静止开始加速度为 2 m/s² 的速度–时间图', 'coordinate_plot',
     '匀加速运动', '时间 t (s)', '速度 v (m/s)', [
        {'label': 'v = 2t', 'points': [{'x': 0, 'y': 0}, {'x': 3, 'y': 6}]},
    ]),
])
def test_fresh_courses_generate_and_serve_coordinate_images(
        client, db, monkeypatch, course, question, kind, title, x_label, y_label, curves):
    created = client.post(A + '/courses', json={'name': course})
    assert created.status_code == 201, created.text
    course_id = created.json()['id']
    chat = client.post(A + '/conversations', json={'title': title, 'course_id': course_id})
    assert chat.status_code == 201, chat.text
    cid = chat.json()['id']
    monkeypatch.setattr(config, 'MODE', 'openai')

    calls = []
    def completion(messages, tools):
        assert f'kind="{kind}"' in messages[0]['content']
        context = json.loads(messages[1]['content'])['course_context']
        assert context['course'] == {'id': course_id, 'name': course}
        assert context['material_excerpts'] == []
        calls.append(tools)
        result = {'content': '```text\n| /\n+----\n```'}
        if len(calls) == 2:
            result['content'] = '图中展示变量关系。'
            result['diagram'] = {'kind': kind, 'title': title, 'x_label': x_label, 'y_label': y_label,
                                 'curves': curves, 'points': [{'x': 3, 'y': 3, 'label': 'E'}] if kind == 'economics' else []}
        return {'content': json.dumps(result)}

    monkeypatch.setattr(ai, 'completion', completion)
    response = client.post(A + f'/conversations/{cid}/messages', json={
        'content': question, 'request_id': uuid.uuid4().hex,
    })
    assert response.status_code == 200, response.text
    answer = response.json()['answer']
    assert calls == [True, False] and answer['content'] == '图中展示变量关系。'
    assert db.get(Conversation, cid).course_id == course_id
    assert answer['diagram']['kind'] == kind
    svg = client.get(answer['diagram']['svg_url'])
    assert svg.status_code == 200 and svg.headers['content-type'].startswith('image/svg+xml')
    root = ET.fromstring(svg.content)
    ns = {'svg': 'http://www.w3.org/2000/svg'}
    assert {x_label, y_label} <= {label.text for label in root.findall('.//svg:text', ns)}
    assert len(root.findall('.//svg:polyline', ns)) == len(curves)


@pytest.mark.parametrize('course,question,title,labels,directed', [
    ('自动控制原理', '画出传感器采样、数据处理和反馈控制的流程图', '反馈控制流程',
     ['传感器采样', '数据处理', '反馈控制'], True),
    ('中国古典文学', '画《红楼梦》中贾宝玉、林黛玉和薛宝钗的人物关系图', '红楼梦人物关系',
     ['贾宝玉', '林黛玉', '薛宝钗'], False),
])
def test_engineering_and_literature_diagrams_are_saved_and_downloadable(
        client, db, monkeypatch, course, question, title, labels, directed):
    created = client.post(A + '/courses', json={'name': course})
    assert created.status_code == 201, created.text
    course_id = created.json()['id']
    chat = client.post(A + '/conversations', json={'title': title, 'course_id': course_id})
    assert chat.status_code == 201, chat.text
    cid = chat.json()['id']
    monkeypatch.setattr(config, 'MODE', 'openai')

    def completion(messages, tools):
        assert 'kind="concept_graph"' in messages[0]['content']
        context = json.loads(messages[1]['content'])['course_context']
        assert context['course'] == {'id': course_id, 'name': course} and context['material_excerpts'] == []
        return {'content': json.dumps({'content': f'{title}如下。', 'diagram': {
            'kind': 'concept_graph', 'title': title, 'directed': directed,
            'nodes': [{'id': key, 'label': label} for key, label in zip(('a', 'b', 'c'), labels)],
            'edges': [{'source': 'a', 'target': 'b', 'label': '连接' if directed else '表亲'},
                      {'source': 'a', 'target': 'c'}],
        }})}

    monkeypatch.setattr(ai, 'completion', completion)
    response = client.post(A + f'/conversations/{cid}/messages', json={
        'content': question, 'request_id': uuid.uuid4().hex,
    })
    assert response.status_code == 200, response.text
    answer = response.json()['answer']
    descriptor = answer['diagram']
    assert descriptor['kind'] == 'concept_graph'
    db.expire_all()
    assert any(entry['tool'] == 'concept_graph' for entry in db.get(Message, answer['id']).tool_trace)
    history = client.get(A + '/history', params={'keyword': title, 'course_id': course_id}).json()['items']
    assert next(item for item in history if item['id'] == answer['id'])['diagram'] == descriptor
    svg = client.get(descriptor['svg_url'])
    assert svg.status_code == 200 and svg.headers['content-type'].startswith('image/svg+xml')
    xml = ET.fromstring(svg.content)
    svg_text = ''.join(xml.itertext())
    assert all(label in svg_text for label in labels)
    downloaded = client.get(descriptor['download_url'])
    assert downloaded.content == svg.content
    assert downloaded.headers['content-disposition'].startswith('attachment;')

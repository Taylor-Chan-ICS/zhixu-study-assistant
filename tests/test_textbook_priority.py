"""Select a course's knowledge source without discarding other study material."""

from io import BytesIO
import json
from zipfile import ZipFile

import pytest
from pypdf import PdfWriter
from sqlalchemy import select

from app import ai, config, course_knowledge, study
from app.models import KnowledgePoint, Message, MessageKnowledgePoint, StudyTask


API = '/api/v1'


@pytest.fixture(autouse=True)
def private_material_files(monkeypatch, tmp_path):
    monkeypatch.setattr(study, 'FILES', tmp_path)


def upload(client, course_id, filename, content, *, category='slides', attachment_only=False):
    result = client.post(f'{API}/courses/{course_id}/materials',
                         data={'category': category, 'attachment_only': str(attachment_only).lower()},
                         files={'file': (filename, content)})
    assert result.status_code == 202, result.text
    return result.json()


def upload_textbook(client, course_id):
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=600)
    writer.add_outline_item('第一章 导言', 0)
    output = BytesIO()
    writer.write(output)
    return upload(client, course_id, '教材.pdf', output.getvalue(), category='textbook', attachment_only=True)


def run_material_task(db, material):
    tid = material['task']['id']
    task = study.claim(db, tid)
    assert task is not None
    study.process_task(db, task)
    db.expire_all()
    task = db.get(StudyTask, tid)
    assert task.status == 'success', task.error
    return task


def test_custom_notebook_prefers_textbook_and_resumes_courseware_when_removed(client, db, monkeypatch):
    created = client.post(f'{API}/courses', json={'name': '人文地理学'})
    assert created.status_code == 201, created.text
    cid = created.json()['id']
    notebook_url = f'{API}/courses/{cid}/notebook'
    calls = []

    def extract(sources, **kwargs):
        source = sources[0]
        calls.append(source['filename'])
        return study.MaterialExtraction(summary='课件整理', points=[study.Point(
            name=source['filename'], chapter='第一章 导言', description=source['content'],
            keywords=['课件术语'], source_ids=[source['id']],
        )])

    monkeypatch.setattr(study, 'extract_batch', extract)
    prior = upload(client, cid, '第一份课件.txt', '人口迁移会改变人口空间分布。'.encode())
    run_material_task(db, prior)
    added = client.post(f'{API}/courses/{cid}/knowledge-points', json={
        'name': '我的课堂笔记', 'chapter': '第一章 导言', 'description': '用课堂案例核对概念。',
    })
    assert added.status_code == 201, added.text
    original = client.get(notebook_url).json()
    assert original['knowledge_source'] == 'materials'
    assert {p['name'] for p in original['points']} == {'第一份课件.txt', '我的课堂笔记'}
    assert original['keywords'][0]['name'] == '课件术语'

    book = upload_textbook(client, cid)
    preferred = client.get(notebook_url).json()
    assert preferred['knowledge_source'] == 'textbook'
    assert preferred['textbook_outline']['material_id'] == book['id']
    assert [p['name'] for p in preferred['points']] == ['我的课堂笔记']
    assert preferred['keywords'] == []

    subsequent = upload(client, cid, '第二份课件.txt', '交通条件影响城市的空间形态。'.encode())
    stored = run_material_task(db, subsequent)
    assert calls == ['第一份课件.txt']
    detail = client.get(f"{API}/materials/{subsequent['id']}").json()
    assert detail['chunks'][0]['content'] == '交通条件影响城市的空间形态。'
    names = set(db.scalars(select(KnowledgePoint.name).where(KnowledgePoint.course_id == cid)))
    assert names == {'第一份课件.txt', '我的课堂笔记'}

    removed = client.delete(f"{API}/materials/{book['id']}")
    assert removed.status_code == 204, removed.text
    db.expire_all()
    assert db.get(StudyTask, stored.id).status == 'pending'
    run_material_task(db, subsequent)
    fallback = client.get(notebook_url).json()
    assert fallback['knowledge_source'] == 'materials'
    assert {p['name'] for p in fallback['points']} == {'第一份课件.txt', '第二份课件.txt', '我的课堂笔记'}
    assert calls == ['第一份课件.txt', '第二份课件.txt']


def test_textbook_points_link_existing_and_new_questions_in_their_own_course(client, db, monkeypatch):
    course = client.post(f'{API}/courses', json={'name': '中级宏观经济学'}).json()['id']
    book = upload_textbook(client, course)
    outline = client.post(f"{API}/materials/{book['id']}/textbook-outline").json()
    study.process_task(db, study.claim(db, outline['id']))
    conv = client.post(f'{API}/conversations', json={'title': '开放经济', 'course_id': course}).json()['id']

    def saved_pair(text, reply, *, manual=False):
        question = Message(conversation_id=conv, role='user', content=text,
                           tool_trace=[{'tool': 'manual_tags'}] if manual else None)
        db.add(question)
        db.flush()
        answer = Message(conversation_id=conv, role='assistant', content=reply, reply_to_id=question.id,
                         tool_trace=[{'tool': 'manual_tags'}] if manual else None)
        db.add(answer)
        db.commit()
        return question, answer

    old_question, old_answer = saved_pair('给我这张示意图。', '这是蒙代尔–弗莱明基本模型的示意图。短期物价固定，产品市场与货币市场同时均衡。')
    cleared, _ = saved_pair('解释蒙代尔—弗莱明模型', '这个问题是关于开放经济的。', manual=True)
    point_name = '蒙代尔-弗莱明模型的外生变量与两市场共同均衡'
    note = {'name': point_name, 'description': '小型开放经济的短期模型。'}
    generic = {'name': '模型', 'description': '用简化假设研究经济问题。'}
    broad_point = KnowledgePoint(course_id=course, name='模型', chapter='第一章', description=generic['description'])
    specific_wrong = {'name': '固定汇率下的蒙代尔-弗莱明模型：固定名义汇率，货币供给调整',
                      'description': '固定名义汇率时，货币供给调整。'}
    wrong_point = KnowledgePoint(course_id=course, name=specific_wrong['name'], chapter='第一章',
                                 description=specific_wrong['description'], textbook_generated=True)
    db.add_all([broad_point, wrong_point])
    db.flush()
    db.add_all([MessageKnowledgePoint(message_id=message.id, knowledge_point_id=point.id, source='ai')
                for message in (old_question, old_answer) for point in (broad_point, wrong_point)])
    task = StudyTask(course_id=course, material_id=book['id'], kind='book_notes', request_id='old-book-notes',
                     status='failed', mode='openai', parameters={'chapter_index': 0},
                     result={'units': [], 'current_unit': {'path': '0', 'batches': 1, 'points': [generic, note, specific_wrong]},
                             'chat_match_revision': 2})
    db.add(task)
    db.commit()

    assert study.index_legacy_book_notes(db)
    assert not study.index_legacy_book_notes(db)
    tags = client.get(f'{API}/knowledge-points', params={'course_id': course}).json()
    assert {tag['name']: tag['history_count'] for tag in tags} == {'模型': 0, point_name: 2, specific_wrong['name']: 0}
    point_id = next(tag['id'] for tag in tags if tag['name'] == point_name)
    point_ref = {'id': point_id, 'name': point_name}
    for message in (old_question, old_answer):
        assert client.get(f'{API}/messages/{message.id}').json()['knowledge_points'] == [point_ref]
    assert client.get(f'{API}/messages/{cleared.id}').json()['knowledge_points'] == []

    unrelated = KnowledgePoint(course_id=course, name='旧课件独有主题', chapter='补充', description='旧笔记')
    db.add(unrelated)
    db.commit()
    monkeypatch.setattr(config, 'MODE', 'openai')

    def complete(messages, tools):
        context = next(message['content'] for message in messages
                       if message['role'] == 'user' and '"course_context"' in message['content'])
        assert point_name in context
        assert unrelated.name not in context
        return {'content': '{"content":"这个模型用于小型开放经济。","knowledge_point_ids":[' + str(wrong_point.id) + ',' + str(point_id) + ']}'}

    monkeypatch.setattr(ai, 'completion', complete)
    opened = client.post(f'{API}/conversations/{conv}/messages', json={
        'content': '蒙代尔—弗莱明模型适用于什么经济体？', 'request_id': 'new-book-question',
    }).json()
    assert opened['question']['knowledge_points'] == opened['answer']['knowledge_points'] == [point_ref]
    plotted = client.post(f'{API}/conversations/{conv}/messages', json={
        'content': '请画蒙代尔–弗莱明模型示意图', 'request_id': 'new-book-diagram',
    }).json()
    assert plotted['answer']['diagram']
    assert plotted['question']['knowledge_points'] == plotted['answer']['knowledge_points'] == [point_ref]
    result = client.get(f'{API}/history', params={'course_id': course, 'knowledge_point_ids': point_id}).json()
    assert result['total'] == 6
    notebook = client.get(f'{API}/courses/{course}/notebook').json()
    assert notebook['points'] == []
    assert notebook['textbook_outline']['chapters'][0]['units'][0]['points'] == [generic, note, specific_wrong]
    assert client.delete(f"{API}/materials/{book['id']}").status_code == 204
    assert [point['name'] for point in client.get(f'{API}/courses/{course}/notebook').json()['points']] == [broad_point.name, unrelated.name]
    assert client.get(f'{API}/messages/{old_answer.id}').json()['knowledge_points'] == [point_ref]


def test_custom_chat_assigns_zero_to_five_relevant_existing_points(client, db, monkeypatch):
    course = client.post(f'{API}/courses', json={'name': '经济学专题'}).json()['id']
    other = client.post(f'{API}/courses', json={'name': '文学专题'}).json()['id']
    topics = ['边际消费倾向', '财政乘数', '货币供给', '通货膨胀', '实际利率', '投资需求', '供给冲击']
    points = [KnowledgePoint(course_id=course, name=topic, chapter='经济学',
                             description=topic, manually_edited=True) for topic in topics]
    external = KnowledgePoint(course_id=other, name='叙事视角', chapter='文学', description='叙事视角')
    db.add_all([*points, external])
    db.commit()
    ids = [point.id for point in points]
    conv = client.post(f'{API}/conversations', json={'course_id': course, 'title': '课程专题'}).json()['id']
    monkeypatch.setattr(config, 'MODE', 'openai')
    selected = []

    def complete(messages, tools):
        instruction = messages[0]['content']
        assert '0 至 5 个' in instruction and '无可靠匹配时返回空数组' in instruction
        return {'content': json.dumps({'content': '相关概念及其解释。', 'knowledge_point_ids': selected})}

    monkeypatch.setattr(ai, 'completion', complete)

    def send(text, request_id):
        response = client.post(f'{API}/conversations/{conv}/messages',
                               json={'content': text, 'request_id': request_id})
        assert response.status_code == 200, response.text
        result = response.json()
        question_ids = {point['id'] for point in result['question']['knowledge_points']}
        answer_ids = {point['id'] for point in result['answer']['knowledge_points']}
        assert question_ids == answer_ids
        return result['question']['id'], question_ids

    zero_id, tags = send('请把“通货膨胀”四个字改成蓝色字体。', 'custom-tag-zero')
    assert tags == set()
    course_knowledge.backfill_message_points(db, course, points)
    db.commit()
    assert client.get(f'{API}/messages/{zero_id}').json()['knowledge_points'] == []
    selected = [ids[1], ids[0]]
    _, tags = send('边际消费倾向如何影响财政乘数？', 'custom-tag-two')
    assert tags == set(ids[:2])
    selected = [external.id, ids[6], ids[4], ids[2], ids[0], ids[1], ids[2], ids[3], ids[5]]
    message_id, tags = send('综合分析这些经济学因素。', 'custom-tag-five')
    assert tags == {ids[6], ids[4], ids[2], ids[0], ids[1]}
    response = client.put(f'{API}/messages/{message_id}/knowledge-points', json={'knowledge_point_ids': ids[:6]})
    assert response.status_code == 422
    response = client.put(f'{API}/messages/{message_id}/knowledge-points', json={'knowledge_point_ids': []})
    assert response.status_code == 200 and response.json()['knowledge_points'] == []


def test_database_preset_keeps_its_knowledge_points_and_existing_study_flow(client, db, monkeypatch):
    courses = client.get(f'{API}/courses').json()
    cid = next(course['id'] for course in courses if course['name'] == '数据库系统概论')
    notebook_url = f'{API}/courses/{cid}/notebook'
    original = client.get(notebook_url).json()['points']
    legacy = KnowledgePoint(course_id=cid, name='旧版自动整理的数据库定义', chapter=original[0]['chapter'])
    db.add(legacy)
    db.flush()
    book = upload_textbook(client, cid)
    assert client.post(f"{API}/materials/{book['id']}/textbook-notes").status_code == 409
    calls = []

    def extract(sources, **kwargs):
        calls.append(sources[0]['filename'])
        return study.MaterialExtraction(summary='预置课程课件补充', points=[])

    monkeypatch.setattr(study, 'extract_batch', extract)
    material = upload(client, cid, '课程课件.txt', '数据库完整性约束可以限制数据。'.encode())
    run_material_task(db, material)
    notebook = client.get(notebook_url).json()
    assert notebook['knowledge_source'] == 'preset'
    assert [(p['id'], p['name'], p['chapter'], p['description']) for p in notebook['points']] == [
        (p['id'], p['name'], p['chapter'], p['description']) for p in original
    ]
    assert db.get(KnowledgePoint, legacy.id) is not None
    assert calls == ['课程课件.txt']


def test_textbook_uploaded_during_courseware_job_prevents_late_knowledge_write(client, db, monkeypatch):
    created = client.post(f'{API}/courses', json={'name': '经济地理学'})
    assert created.status_code == 201, created.text
    cid = created.json()['id']

    def extract_after_upload(sources):
        upload_textbook(client, cid)
        return study.MaterialExtraction(summary='旧整理任务', points=[study.Point(
            name='长途贸易', description='这段课件整理在教材上传后返回。',
            keywords=['贸易'], source_ids=[sources[0]['id']],
        )])

    monkeypatch.setattr(study, 'extract_batch', extract_after_upload)
    material = upload(client, cid, '课件.txt', '交通影响贸易成本。'.encode())
    run_material_task(db, material)
    names = list(db.scalars(select(KnowledgePoint.name).where(KnowledgePoint.course_id == cid)))
    assert names == []
    assert client.get(f'{API}/courses/{cid}/notebook').json()['knowledge_source'] == 'textbook'


def test_docx_textbook_uses_its_own_text_and_excludes_courseware(client, db, monkeypatch):
    cid = client.post(f'{API}/courses', json={'name': '城市地理学'}).json()['id']
    content = BytesIO()
    with ZipFile(content, 'w') as doc:
        doc.writestr('word/document.xml',
                     '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                     '<w:body><w:p><w:r><w:t>城市土地利用</w:t></w:r></w:p></w:body></w:document>')
    book = upload(client, cid, '教材.docx', content.getvalue(), category='textbook')
    slides = upload(client, cid, '补充课件.txt', b'Supplementary slides')
    calls = []

    def extract(sources):
        source = sources[0]
        calls.append(source['filename'])
        return study.MaterialExtraction(summary='教材内容', points=[study.Point(
            name=source['content'], description='城市土地利用类型', chapter='土地利用',
            keywords=['土地利用'], source_ids=[source['id']],
        )])

    monkeypatch.setattr(study, 'extract_batch', extract)
    run_material_task(db, book)
    run_material_task(db, slides)
    response = client.get(f'{API}/courses/{cid}/notebook').json()
    assert calls == ['教材.docx']
    assert response['knowledge_source'] == 'textbook'
    assert [row['name'] for row in response['points']] == ['城市土地利用']
    assert [row['name'] for row in response['keywords']] == ['土地利用']

"""Select a course's knowledge source without discarding other study material."""

from io import BytesIO
from zipfile import ZipFile

import pytest
from pypdf import PdfWriter
from sqlalchemy import select

from app import study
from app.models import KnowledgePoint, StudyTask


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

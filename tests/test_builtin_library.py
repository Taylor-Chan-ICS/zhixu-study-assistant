"""Private, traceable local course sources and full-course lexical retrieval."""
import hashlib
import json
import uuid

import pytest
from sqlalchemy import func, select

from app import ai, builtin_library, study
from app.models import (
    AssessmentQuestion, Conversation, Course, Material, MaterialChunk, Message,
    Question, StudyTask,
)


A = '/api/v1'


@pytest.fixture
def local_catalog(monkeypatch, tmp_path):
    sources = [
        {
            'source_id': 'teacher-normalization', 'title': '教师课件 第六章 范式',
            'path': 'D:/课程资料/第六章.pptx', 'sha256': 'a' * 64,
            'kind': 'lecture', 'chapter': 6,
            'parts': [
                {'location': '第 12 张幻灯片', 'content': '第三范式要求每个非平凡函数依赖的决定因素是超码，或者其右部属性为主属性。'},
                {'location': '第 13 张幻灯片', 'content': 'BCNF 要求每个非平凡函数依赖的决定因素都是超码。'},
            ],
        },
        {
            'source_id': 'lab-query', 'title': '实验三 SQL 查询',
            'path': 'D:/课程资料/实验三.docx', 'sha256': 'b' * 64,
            'kind': 'lab', 'chapter': 'SQL',
            'parts': [{'location': '第 4 段', 'content': 'SELECT 与 JOIN 可以连接学生、课程和选课关系。'}],
        },
    ]
    catalog = tmp_path / 'catalog.json'
    payload = {'schema_version': 1, 'version': 'test-library-v1', 'sources': sources}
    catalog.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
    files = tmp_path / 'materials'
    files.mkdir()
    monkeypatch.setattr(builtin_library, 'CATALOG', catalog)
    monkeypatch.setattr(study, 'FILES', files)
    builtin_library._read_catalog.cache_clear()
    return payload, catalog, files


def register_student(client, name='library_student'):
    assert client.post(A + '/auth/logout').status_code == 200
    response = client.post(A + '/auth/register', json={
        'login_name': name, 'password': 'LibraryStudy123!',
    })
    assert response.status_code == 201, response.text
    courses = client.get(A + '/courses').json()
    assert len(courses) == 1 and courses[0]['name'] == '数据库系统概论'
    return response.json()['id'], courses[0]['id']


def install(client, course_id):
    response = client.post(A + f'/courses/{course_id}/builtin-library')
    assert response.status_code == 200, response.text
    return response.json()


def test_install_exposes_traceable_local_text_without_ai_or_learning_history(client, db, local_catalog, monkeypatch):
    payload, _, _ = local_catalog
    uid, cid = register_student(client)

    def forbidden_model_call(*args, **kwargs):
        raise AssertionError('Local library installation must not generate model content')

    monkeypatch.setattr(ai, 'completion', forbidden_model_call)
    question_count = db.scalar(select(func.count()).select_from(Question))
    assessment_count = db.scalar(select(func.count()).select_from(AssessmentQuestion))
    result = install(client, cid)
    assert result['available'] and result['installed'] == result['source_count'] == 2
    assert result['chunk_count'] == 3 and result['version'] == 'test-library-v1'
    assert '未进行 AI' in result['notice']

    materials = client.get(A + f'/courses/{cid}/materials').json()
    assert materials['total'] == 2
    for material in materials['items']:
        assert material['filename'].endswith('（预置文字版）.md')
        task = material['task']
        assert task['status'] == 'success' and task['mode'] == 'local'
        assert task['parameters']['builtin'] is True
        assert task['parameters']['source_title'] in {s['title'] for s in payload['sources']}
        assert len(task['parameters']['source_sha256']) == 64
        detail = client.get(A + f"/materials/{material['id']}").json()
        assert detail['total'] == len(detail['chunks'])
        assert detail['chunks'] and all(p['location'] and p['content'] for p in detail['chunks'])
        downloaded = client.get(A + f"/materials/{material['id']}/file")
        assert downloaded.status_code == 200
        text = downloaded.content.decode('utf-8')
        assert '来源文件：' in text and '原文件 SHA256：' in text
        assert builtin_library.EXTRACTION_NOTICE in text
        stored = db.get(Material, material['id'])
        assert hashlib.sha256(downloaded.content).hexdigest() == stored.checksum

    hits = ai.course_materials(db, cid, '第三范式')
    assert hits and hits[0]['location'] == '第 12 张幻灯片'
    assert hits[0]['filename'].endswith('（预置文字版）.md')
    assert client.get(A + '/history', params={'course_id': cid}).json()['total'] == 0
    assert db.scalar(select(func.count()).select_from(Conversation).join(Course).where(Course.user_id == uid)) == 0
    assert db.scalar(select(func.count()).select_from(Message).join(Conversation).join(Course).where(Course.user_id == uid)) == 0
    assert db.scalar(select(func.count()).select_from(Question)) == question_count
    assert db.scalar(select(func.count()).select_from(AssessmentQuestion)) == assessment_count


def test_repeated_install_keeps_same_rows_files_and_user_uploaded_material(client, db, local_catalog):
    _, _, files = local_catalog
    _, cid = register_student(client)
    personal = Material(course_id=cid, filename='我的复习笔记.txt', storage_key=uuid.uuid4().hex,
                        checksum=uuid.uuid4().hex, size=12)
    db.add(personal)
    db.flush()
    db.add(MaterialChunk(material_id=personal.id, position=1, location='我的笔记', content='自己记录的学习内容。'))
    db.commit()
    install(client, cid)
    first_ids = [m.id for m in db.scalars(select(Material).where(Material.course_id == cid).order_by(Material.id))]
    chunk_count = db.scalar(select(func.count()).select_from(MaterialChunk).join(Material).where(Material.course_id == cid))
    task_ids = [t.id for t in db.scalars(select(StudyTask).where(StudyTask.course_id == cid))]
    original_files = {p.name: p.read_bytes() for p in files.iterdir()}

    assert install(client, cid)['installed'] == 0
    assert [m.id for m in db.scalars(select(Material).where(Material.course_id == cid).order_by(Material.id))] == first_ids
    assert db.scalar(select(func.count()).select_from(MaterialChunk).join(Material).where(Material.course_id == cid)) == chunk_count
    assert [t.id for t in db.scalars(select(StudyTask).where(StudyTask.course_id == cid))] == task_ids
    assert {p.name: p.read_bytes() for p in files.iterdir()} == original_files
    assert db.get(Material, personal.id).filename == '我的复习笔记.txt'


def test_other_accounts_cannot_install_view_download_or_search_private_sources(client, db, local_catalog):
    _, cid = register_student(client, 'library_owner')
    install(client, cid)
    mid = client.get(A + f'/courses/{cid}/materials').json()['items'][0]['id']
    _, foreign_cid = register_student(client, 'library_other')
    for path in [f'/courses/{cid}/builtin-library', f'/courses/{cid}/materials', f'/materials/{mid}', f'/materials/{mid}/file']:
        response = client.post(A + path) if path.endswith('/builtin-library') else client.get(A + path)
        assert response.status_code == 404, (path, response.text)
    assert ai.course_materials(db, foreign_cid, '第三范式') == []
    own_install = install(client, foreign_cid)
    assert own_install['installed'] == 2
    foreign_mid = client.get(A + f'/courses/{foreign_cid}/materials').json()['items'][0]['id']
    assert foreign_mid != mid


def test_library_is_not_injected_into_other_subjects(client, db, local_catalog):
    created = client.post(A + '/courses', json={'name': '数据结构'})
    assert created.status_code == 201
    cid = created.json()['id']
    response = client.post(A + f'/courses/{cid}/builtin-library')
    assert response.status_code == 409
    assert client.get(A + f'/courses/{cid}/materials').json()['total'] == 0
    assert db.scalar(select(func.count()).select_from(StudyTask).where(StudyTask.course_id == cid)) == 0


def test_invalid_catalog_is_rejected_before_any_partial_database_install(client, db, local_catalog):
    payload, catalog, files = local_catalog
    _, cid = register_student(client)
    payload['sources'][1]['parts'][0]['content'] = ' '
    catalog.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(ValueError, match='空白文本'):
        client.post(A + f'/courses/{cid}/builtin-library')
    assert db.scalar(select(func.count()).select_from(Material).where(Material.course_id == cid)) == 0
    assert db.scalar(select(func.count()).select_from(StudyTask).where(StudyTask.course_id == cid)) == 0
    assert list(files.iterdir()) == []


def test_missing_catalog_reports_unavailable_without_synthetic_materials(client, db, local_catalog, monkeypatch, tmp_path):
    _, cid = register_student(client)
    monkeypatch.setattr(builtin_library, 'CATALOG', tmp_path / 'missing.json')
    result = install(client, cid)
    assert result['available'] is False and result['installed'] == 0
    assert db.scalar(select(func.count()).select_from(Material).where(Material.course_id == cid)) == 0


def test_old_chapter_remains_searchable_after_more_than_1200_newer_chunks(client, db):
    response = client.post(A + '/courses', json={'name': '完整资料检索验证'})
    assert response.status_code == 201
    cid = response.json()['id']
    old = Material(course_id=cid, filename='第一章.txt', storage_key=uuid.uuid4().hex,
                   checksum=uuid.uuid4().hex, size=100)
    db.add(old)
    db.flush()
    old_chunk = MaterialChunk(material_id=old.id, position=1, location='第 2 页', content='数据库三级模式提供数据独立性。')
    db.add(old_chunk)
    newer = Material(course_id=cid, filename='后续课堂资料.txt', storage_key=uuid.uuid4().hex,
                     checksum=uuid.uuid4().hex, size=10000)
    db.add(newer)
    db.flush()
    db.add_all(MaterialChunk(material_id=newer.id, position=i, location=f'片段 {i}', content='链表栈队列。')
               for i in range(1, 1202))
    db.commit()
    hits = ai.course_materials(db, cid, '数据独立性')
    assert [h['id'] for h in hits] == [old_chunk.id]
    assert hits[0]['filename'] == '第一章.txt' and hits[0]['location'] == '第 2 页'


def test_repeated_outlines_do_not_displace_definition_text(client, db):
    cid=client.post(A+'/courses',json={'name':'目录去重验证'}).json()['id']
    material=Material(course_id=cid,filename='规范化课件.txt',storage_key=uuid.uuid4().hex,
                      checksum=uuid.uuid4().hex,size=2000)
    db.add(material);db.flush()
    outline='6.2.1 函数依赖\n6.2.2 码\n6.2.3 范式\n6.2.5 第三范式\n6.2.6 BCNF'
    texts=[outline]*5+['第三范式（3NF）\n对每个非平凡函数依赖X→A，X为超键或者A为主属性。',
                            'BCNF\n对每个非平凡函数依赖X→A，决定因素X必须是超键，没有主属性例外。']
    db.add_all(MaterialChunk(material_id=material.id,position=i,location=f'第{i}页',content=text)
               for i,text in enumerate(texts,1));db.commit()
    hits=ai.course_materials(db,cid,'第三范式和BCNF')
    assert len({h['content'] for h in hits})==len(hits)
    assert any('X为超键或者A为主属性' in h['content'] for h in hits)
    assert any('没有主属性例外' in h['content'] for h in hits)


def test_ambiguous_formula_is_visible_with_warning_but_excluded_from_answers_and_quizzes(client, db, local_catalog):
    payload,path,_=local_catalog
    payload['sources'][0]['parts'].append({'location':'第 14 张幻灯片','content':'歧义公式：第三范式和BCNF的否定符号可能丢失。',
                                         'usable_for_retrieval':False,'extraction_note':'公式符号提取歧义，请回看原PPT。'})
    path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    _,cid=register_student(client);install(client,cid)
    material=next(m for m in client.get(A+f'/courses/{cid}/materials').json()['items'] if '第六章' in m['filename'])
    detail=client.get(A+f'/materials/{material["id"]}').json()
    assert detail['extraction_warnings'] and '回看原PPT' in detail['extraction_warnings'][0]
    quarantined=next(c for c in detail['chunks'] if c['location']=='第 14 张幻灯片')
    assert all(h['id']!=quarantined['id'] for h in ai.course_materials(db,cid,'第三范式和BCNF'))
    sources=study.chunk_sources(db,StudyTask(course_id=cid,kind='quiz',parameters={'basis':'materials'}))
    assert len(sources)==3 and all(s['chunk_id']!=quarantined['id'] for s in sources)

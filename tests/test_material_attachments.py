"""Original files remain private and separate from extracted retrieval text."""
import asyncio
import hashlib
import json
from datetime import timedelta
from pathlib import Path
from urllib.parse import unquote

import pytest
from sqlalchemy import func, select

from app import ai, material_attachments as attachments, materials, study, textbook
from app.course_defaults import DEFAULT_KNOWLEDGE_POINTS
from app.models import AssessmentQuestion, KnowledgeEvidence, Material, MaterialChunk, StudyTask, now
from test_builtin_library import install, local_catalog, register_student


A = '/api/v1'


@pytest.fixture(autouse=True)
def private_files(monkeypatch, tmp_path):
    files = tmp_path / 'uploads'
    files.mkdir()
    monkeypatch.setattr(study, 'FILES', files)
    return files


@pytest.fixture
def original_files(local_catalog):
    payload, catalog, files = local_catalog
    originals = {}
    manifest = {'schema_version': 1, 'sources': [], 'attachments': []}
    for number, source in enumerate(payload['sources']):
        body = b'PK-original-office-file-' + str(number).encode()
        checksum = hashlib.sha256(body).hexdigest()
        source['sha256'] = checksum
        key = 'shared-attachment-' + checksum
        (files / key).write_bytes(body)
        manifest['sources'].append({'source_id': source['source_id'], 'filename': Path(source['path']).name,
                                    'storage_key': key, 'sha256': checksum, 'size': len(body)})
        originals[source['source_id']] = body
    pdf = b'%PDF-1.7\nscanned-textbook-original\n%%EOF\n'
    checksum = hashlib.sha256(pdf).hexdigest()
    key = 'shared-attachment-' + checksum
    (files / key).write_bytes(pdf)
    manifest['attachments'].append({'source_id': 'scanned-textbook', 'title': '扫描教材', 'filename': '教材.pdf',
                                    'storage_key': key, 'sha256': checksum, 'size': len(pdf),
                                    'notice': '扫描正文未 OCR、未纳入问答'})
    originals['scanned-textbook'] = pdf
    catalog.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
    return manifest, catalog.with_name('attachments.json'), originals


def publish_manifest(original_files):
    manifest, path, originals = original_files
    path.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
    return manifest, originals


def rows(client, cid):
    return client.get(A + f'/courses/{cid}/materials').json()['items']


@pytest.mark.parametrize('status', ['pending', 'running', 'success'])
def test_delete_upload_removes_file_and_sources_and_allows_reupload(client, db, status):
    cid = client.post(A + '/courses', json={'name': '资料删除测试'}).json()['id']
    url = A + f'/courses/{cid}/materials'
    files = {'file': ('链表笔记.txt', '链表由节点和指针组成。'.encode())}
    row = client.post(url, files=files).json()
    mid, tid = row['id'], row['task']['id']
    cached = attachments.managed_path(db.get(Material, mid).storage_key)
    if status != 'pending':
        task = study.claim(db, tid)
    if status == 'success':
        study.process_task(db, task)
        assert task.status == 'success'
        assert db.scalar(select(KnowledgeEvidence.id).where(KnowledgeEvidence.task_id == tid))
        quiz = study.create_task(db, cid, 'quiz', 'quiz-before-delete', {'basis': 'materials', 'count': 1})
        db.commit()
        study.process_task(db, study.claim(db, quiz.id))
        question = db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.task_id == quiz.id)).one()
        quiz.material_id = mid
        previous_update = now() - timedelta(days=1)
        quiz.updated_at = previous_update
        db.commit()

    assert cached.is_file()
    path = A + f'/materials/{mid}'
    assert client.delete(path).status_code == 204
    assert client.delete(path).status_code == 404
    if status == 'running':
        study.process_task(db, task)
    assert rows(client, cid) == [] and not cached.exists()
    for suffix in ('', '/original', '/preview', '/file'):
        assert client.get(path + suffix).status_code == 404
    assert client.post(A + f'/study-tasks/{tid}/retry').status_code == 404
    assert not db.scalar(select(MaterialChunk.id).where(MaterialChunk.material_id == mid))
    assert not db.scalar(select(KnowledgeEvidence.id).where(KnowledgeEvidence.task_id == tid))
    if status == 'success':
        assert client.get(A + f'/courses/{cid}/assessments').json()['total'] == 1
        assert db.get(AssessmentQuestion, question.id).sources
        db.expire_all()
        assert quiz.material_id is None and quiz.updated_at > previous_update
    uploaded = client.post(url, files=files)
    assert uploaded.status_code == 202 and uploaded.json()['id'] != mid


def test_deleted_presets_stay_deleted_only_in_the_owning_course(client, original_files):
    _, originals = publish_manifest(original_files)
    _, cid = register_student(client, 'delete_presets')
    install(client, cid)
    before = rows(client, cid)
    removed = [m for m in before if m['attachment_only'] or m['task']['parameters']['source_id'] == 'lab-query']
    for material in removed:
        assert client.delete(A + f'/materials/{material["id"]}').status_code == 204
    again = install(client, cid)
    assert again['installed'] == again['attachment_installed'] == 0
    remaining = rows(client, cid)
    assert len(remaining) == len(before) - len(removed)
    _, other = register_student(client, 'keep_presets')
    assert client.delete(A + f'/materials/{remaining[0]["id"]}').status_code == 404
    install(client, other)
    assert len(rows(client, other)) == len(before)
    for material in rows(client, other):
        source_id = material['task']['parameters']['source_id']
        assert client.get(material['original_file']['download_url']).content == originals[source_id]


def test_delete_restores_uploaded_attachment_if_commit_fails(client, db, monkeypatch):
    cid = client.post(A + '/courses', json={'name': '附件删除测试'}).json()['id']
    row = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'},
                      files={'file': ('附件.pdf', b'attachment')}).json()
    path = A + f'/materials/{row["id"]}'
    def fail_commit():
        raise RuntimeError('commit failed')
    with monkeypatch.context() as patch:
        patch.setattr(db, 'commit', fail_commit)
        with pytest.raises(RuntimeError, match='commit failed'):
            client.delete(path)
    db.rollback()
    assert client.get(path + '/original').content == b'attachment'
    assert client.delete(path).status_code == 204
    assert not list(study.FILES.iterdir())


def test_rename_windows_source_with_an_existing_directory_in_its_filename(client, db, local_catalog):
    payload, catalog, _ = local_catalog
    source = payload['sources'][0]
    source['path'] = r'D:\大三上\数据库系统概论\s-c-sc.sql'
    source['parts'][0].update(usable_for_retrieval=False, extraction_note='请核对原文')
    catalog.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
    _, cid = register_student(client, 'legacy_filename')
    install(client, cid)
    row = next(item for item in rows(client, cid) if item['task']['parameters']['source_id'] == source['source_id'])
    path = A + f'/materials/{row["id"]}'
    name = 's-c-sc（预置文字版）.md'
    stored = db.get(Material, row['id'])
    assert stored.filename == name
    assert row['extraction_warnings'] == [source['parts'][0]['location'] + '：请核对原文']

    # Simulate a material installed on macOS before Windows source paths were recognized.
    old_directory = 'D:\\大三上\\数据库系统概论\\'
    stored.filename = old_directory + name
    db.commit()
    detail = client.get(path).json()
    assert detail['filename'] == detail['display_name'] == name
    assert detail['extraction_warnings'] == row['extraction_warnings']
    assert all(hit['id'] != detail['chunks'][0]['id'] for hit in ai.course_materials(db, cid, '第三范式'))
    text = client.get(row['text_file_url'])
    assert unquote(text.headers['content-disposition']).endswith(name)

    for entered, expected in [(name, name), (name.replace('s-c-sc', '选课练习'), '选课练习（预置文字版）.md'),
                              (old_directory + '关系模式', '关系模式.md')]:
        response = client.patch(path, json={'display_name': entered})
        assert response.status_code == 200, response.text
        assert response.json()['display_name'] == expected
    assert client.patch(path, json={'display_name': old_directory + r'其他\讲义'}).status_code == 422
    assert install(client, cid)['installed'] == 0
    assert next(item for item in rows(client, cid) if item['id'] == row['id'])['display_name'] == '关系模式.md'
    downloaded = client.get(row['text_file_url'])
    assert downloaded.content == text.content
    assert unquote(downloaded.headers['content-disposition']).endswith('关系模式.md')


def test_existing_library_gets_originals_without_changing_text_ids_or_citations(client, db, original_files):
    _, cid = register_student(client, 'attachment_backfill')
    assert install(client, cid)['installed'] == 2
    before = rows(client, cid)
    before_ids = {row['id'] for row in before}
    before_tasks = {row['task']['id'] for row in before}
    chunks = [(c.id, c.material_id, c.content) for c in db.scalars(select(MaterialChunk).join(Material).where(Material.course_id == cid))]
    downloaded = {row['id']: client.get(A + f'/materials/{row["id"]}/file').content for row in before}
    renamed_id = before[0]['id']
    renamed = client.patch(A + f'/materials/{renamed_id}', json={'display_name': '课堂讲义'})
    assert renamed.status_code == 200
    assert renamed.json()['display_name'] == '课堂讲义.md'
    publish_manifest(original_files)

    result = install(client, cid)
    assert result['installed'] == 0 and result['attachment_installed'] == 1
    assert result['attachment_updated'] == 2 and result['attachment_count'] == 3
    assert result['source_count'] == 2 and result['chunk_count'] == 3
    after = rows(client, cid)
    text_rows = [row for row in after if not row['attachment_only']]
    assert {row['id'] for row in text_rows} == before_ids
    assert {row['task']['id'] for row in text_rows} == before_tasks
    assert [(c.id, c.material_id, c.content) for c in db.scalars(select(MaterialChunk).join(Material).where(Material.course_id == cid))] == chunks
    for row in text_rows:
        assert row['filename'].endswith('（预置文字版）.md')
        assert row['display_name'].endswith(('.pptx', '.docx'))
        assert row['original_file']['available'] is True
        assert 'storage_key' not in row['original_file']
        text_file = client.get(row['text_file_url'])
        assert text_file.content == downloaded[row['id']]
        if row['id'] == renamed_id:
            original = row['original_file']
            original_name = '课堂讲义' + Path(original['filename']).suffix
            assert row['display_name'] == original_name
            assert unquote(text_file.headers['content-disposition']).endswith('课堂讲义.md')
            original_file = client.get(original['download_url'])
            assert unquote(original_file.headers['content-disposition']).endswith(original_name)
    repeated = install(client, cid)
    assert repeated['installed'] == repeated['attachment_installed'] == repeated['attachment_updated'] == 0
    assert {row['id'] for row in rows(client, cid)} == {row['id'] for row in after}


def test_original_bytes_mime_pdf_inline_and_range_preserve_original_files(client, original_files):
    _, originals = publish_manifest(original_files)
    _, cid = register_student(client, 'attachment_download')
    install(client, cid)
    for row in rows(client, cid):
        source_id = row['task']['parameters']['source_id']
        original = row['original_file']
        response = client.get(original['download_url'])
        assert response.status_code == 200 and response.content == originals[source_id]
        assert response.headers['content-disposition'].startswith('attachment;')
        suffix = Path(original['filename']).suffix
        assert response.headers['content-type'].startswith(attachments.MIME_TYPES[suffix])
        if suffix == '.pdf':
            assert row['preview_url'] == original['preview_url']
            inline = client.get(original['preview_url'])
            assert inline.headers['content-disposition'].startswith('inline;')
            ranged = client.get(original['preview_url'], headers={'Range': 'bytes=0-7'})
            assert ranged.status_code == 206 and ranged.content == originals[source_id][:8]
            assert ranged.headers['content-range'] == f'bytes 0-7/{len(originals[source_id])}'
            assert client.get(A + f'/materials/{row["id"]}/file').content == originals[source_id]
        else:
            assert original['preview_url'] is None
            assert client.get(original['download_url'] + '?inline=true').headers['content-disposition'].startswith('attachment;')


def test_repository_originals_are_available_only_to_builtin_materials(client, original_files, monkeypatch, tmp_path):
    manifest, originals = publish_manifest(original_files)
    repo_files = tmp_path / 'course_attachments'
    repo_files.mkdir()
    monkeypatch.setattr(attachments, 'COURSE_ORIGINALS', repo_files)
    for entry in manifest['sources'] + manifest['attachments']:
        attachments.managed_path(entry['storage_key']).rename(repo_files / entry['filename'])
        assert attachments.available_path(entry) is None
    _, cid = register_student(client, 'repository_originals')
    install(client, cid)
    for row in rows(client, cid):
        original = row['original_file']
        assert original['available'] is True
        source_id = row['task']['parameters']['source_id']
        assert client.get(original['download_url']).content == originals[source_id]
        if row['attachment_only']:
            assert client.get(A + f'/materials/{row["id"]}/file').content == originals[source_id]
            (repo_files / original['filename']).write_bytes(b'version https://git-lfs.github.com/spec/v1\n')
            assert client.get(original['download_url']).status_code == 404
            assert not client.get(A + f'/materials/{row["id"]}').json()['original_file']['available']


def test_original_endpoints_require_login_and_course_ownership(client, original_files):
    publish_manifest(original_files)
    _, cid = register_student(client, 'attachment_owner')
    install(client, cid)
    book = rows(client, cid)[0]
    original = book['original_file']
    path = A + f'/materials/{book["id"]}'
    renamed = client.patch(path, json={'display_name': '期末复习教材'})
    assert renamed.status_code == 200
    assert renamed.json()['display_name'] == '期末复习教材.pdf'
    assert unquote(client.get(original['preview_url']).headers['content-disposition']).endswith('期末复习教材.pdf')
    client.post(A + '/auth/logout')
    assert client.get(original['download_url']).status_code == 401
    _, other_cid = register_student(client, 'attachment_foreign')
    assert client.get(original['download_url']).status_code == 404
    assert client.patch(path, json={'display_name': '其他账号名称'}).status_code == 404
    # The shared immutable cache still produces separate per-account materials.
    install(client, other_cid)
    other = rows(client, other_cid)[0]
    assert other['display_name'] == original['filename']
    assert client.get(other['original_file']['download_url']).status_code == 200


def test_missing_or_tampered_original_metadata_cannot_expose_external_files(client, db, original_files, tmp_path):
    publish_manifest(original_files)
    _, cid = register_student(client, 'attachment_missing')
    install(client, cid)
    row = next(item for item in rows(client, cid) if not item['attachment_only'])
    task = db.get(StudyTask, row['task']['id'])
    metadata = task.parameters['original_attachment']
    attachments.managed_path(metadata['storage_key']).unlink()
    assert client.get(row['original_file']['download_url']).status_code == 404
    assert client.get(A + f'/materials/{row["id"]}').json()['original_file']['available'] is False
    outside = tmp_path / 'private.pdf'
    outside.write_bytes(b'PRIVATE')
    for unsafe in ('../private.pdf', '..\\private.pdf', str(outside), 'C:\\private.pdf'):
        task.parameters = {**task.parameters, 'original_attachment': {**metadata, 'storage_key': unsafe}}
        db.commit()
        assert client.get(row['original_file']['download_url']).status_code == 404
        assert client.get(A + f'/materials/{row["id"]}').json()['original_file'] is None


def test_attachment_only_textbook_has_no_retrieval_or_quiz_sources(client, db, original_files):
    publish_manifest(original_files)
    _, cid = register_student(client, 'attachment_no_knowledge')
    install(client, cid)
    book = next(item for item in rows(client, cid) if item['attachment_only'])
    assert book['text_file_url'] is None
    assert book['task']['status'] == 'success' and book['task']['mode'] == 'local'
    assert book['task']['covered_source_ids'] == [] and '未 OCR' in book['task']['notice']
    assert client.get(A + f'/materials/{book["id"]}').json()['total'] == 0
    assert db.scalar(select(func.count()).select_from(MaterialChunk).where(MaterialChunk.material_id == book['id'])) == 0
    assert all(hit['material_id'] != book['id'] for hit in ai.course_materials(db, cid, '第三范式'))
    assert all(source['material_id'] != book['id'] for source in study.chunk_sources(db, StudyTask(course_id=cid, kind='quiz', parameters={'basis': 'materials'})))


@pytest.mark.parametrize('filename', ['扫描材料.pdf', '旧版课件.ppt', '旧版讲义.doc'])
def test_attachment_only_upload_never_calls_ai_or_extracts(client, db, monkeypatch, filename):
    cid = client.post(A + '/courses', json={'name': '附件课程'}).json()['id']
    def forbidden(*args, **kwargs):
        raise AssertionError('Attachment-only upload must not run extraction or AI')
    monkeypatch.setattr(study, 'create_task', forbidden)
    monkeypatch.setattr(materials, 'extract', forbidden)
    monkeypatch.setattr(ai, 'completion', forbidden)
    monkeypatch.setattr(materials, 'MAX_BYTES', 8)
    body = b'original-unparsed-binary-attachment'
    response = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'}, files={'file': (filename, body)})
    assert response.status_code == 202, response.text
    row = response.json()
    assert row['attachment_only'] and row['text_file_url'] is None
    if Path(filename).suffix in {'.ppt', '.doc'}:
        assert row['preview_url'] == A + f'/materials/{row["id"]}/preview'
    assert row['task']['status'] == 'success' and row['task']['mode'] == 'local'
    assert row['task']['ai_model'] is None and row['task']['covered_source_ids'] == []
    assert '不参与课程问答和出题' in row['task']['notice']
    assert client.get(row['original_file']['download_url']).content == body
    assert client.get(A + f'/materials/{row["id"]}').json()['chunks'] == []
    again = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'}, files={'file': (filename, body)})
    assert again.json()['id'] == row['id']
    assert db.scalar(select(func.count()).select_from(StudyTask).where(StudyTask.course_id == cid)) == 1
    assert len(list(study.FILES.iterdir())) == 1


def test_default_upload_keeps_extraction_job_and_original_download(client):
    cid = client.post(A + '/courses', json={'name': '默认提取课程'}).json()['id']
    body = '三级模式提供数据独立性。'.encode()
    response = client.post(A + f'/courses/{cid}/materials', files={'file': ('课程笔记.txt', body)})
    assert response.status_code == 202
    row = response.json()
    assert row['attachment_only'] is False and row['task']['status'] == 'pending'
    assert row['display_name'] == '课程笔记.txt'
    assert client.get(row['original_file']['download_url']).content == body
    assert row['text_file_url'] is None
    assert client.get(A + f'/materials/{row["id"]}/file').content == body
    assert client.post(A + f'/courses/{cid}/materials', files={'file': ('课程课件.ppt', b'old')}).status_code == 422


@pytest.mark.parametrize('attachment_only', ['false', 'true'])
def test_custom_material_name_persists_and_is_used_for_downloads(client, db, attachment_only):
    cid = client.post(A + '/courses', json={'name': '资料命名'}).json()['id']
    url = A + f'/courses/{cid}/materials'
    original = '数据库笔记.txt'
    content = '关系数据库的三级模式。'.encode()
    upload = client.post(url, data={'attachment_only': attachment_only, 'display_name': '  第一章讲义  '},
                         files={'file': (original, content)})
    assert upload.status_code == 202, upload.text
    row = upload.json()
    assert row['display_name'] == '第一章讲义.txt'

    path = A + f'/materials/{row["id"]}'
    renamed = client.patch(path, json={'display_name': '第二版讲义.TXT'})
    assert renamed.status_code == 200, renamed.text
    name = '第二版讲义.TXT'
    assert renamed.json()['display_name'] == name
    assert renamed.json()['task']['id'] == row['task']['id']
    assert db.get(Material, row['id']).filename == original
    assert client.get(path).json()['display_name'] == name
    assert rows(client, cid)[0]['display_name'] == name
    assert client.get(row['preview_url']).content == content
    for download_url in (path + '/file', row['original_file']['download_url']):
        response = client.get(download_url)
        assert response.content == content
        assert name in unquote(response.headers['content-disposition'])

    duplicate = client.post(url, data={'attachment_only': attachment_only, 'display_name': '  '},
                            files={'file': ('另一份笔记.md', content)})
    assert duplicate.status_code == 202, duplicate.text
    assert duplicate.json()['id'] == row['id']
    assert duplicate.json()['display_name'] == name


def test_material_rename_validates_name_and_requires_course_ownership(client):
    _, cid = register_student(client, 'rename_owner')
    url = A + f'/courses/{cid}/materials'
    files = {'file': ('笔记.txt', b'example')}
    assert client.post(url, data={'display_name': '一章/讲义'}, files=files).status_code == 422
    assert not list(study.FILES.iterdir())
    row = client.post(url, files=files).json()
    path = A + f'/materials/{row["id"]}'
    for name in ('  ', '一章/讲义', '一章\\讲义', '.', 'x' * 255):
        assert client.patch(path, json={'display_name': name}).status_code == 422
    assert client.get(path).json()['display_name'] == '笔记.txt'

    client.post(A + '/auth/logout')
    assert client.patch(path, json={'display_name': '新名称'}).status_code == 401
    register_student(client, 'rename_foreign')
    assert client.patch(path, json={'display_name': '新名称'}).status_code == 404


def test_attachment_only_can_later_be_queued_for_extraction_without_duplicate_material(client, db):
    cid = client.post(A + '/courses', json={'name': '后续整理附件'}).json()['id']
    body = '关系数据库的三级模式。'.encode()
    saved = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'}, files={'file': ('笔记.txt', body)}).json()
    assert saved['attachment_only']
    parsed = client.post(A + f'/courses/{cid}/materials', data={'display_name': '课堂笔记'},
                         files={'file': ('笔记.md', body)})
    assert parsed.status_code == 202
    row = parsed.json()
    assert row['id'] == saved['id'] and not row['attachment_only']
    assert row['display_name'] == '课堂笔记.txt'
    assert row['task']['status'] == 'pending' and row['task']['id'] != saved['task']['id']
    assert client.get(row['original_file']['download_url']).content == body
    again = client.post(A + f'/courses/{cid}/materials', files={'file': ('笔记.txt', body)}).json()
    assert again['task']['id'] == row['task']['id']
    assert again['display_name'] == row['display_name']
    assert db.scalar(select(func.count()).select_from(Material).where(Material.course_id == cid)) == 1
    assert db.scalar(select(func.count()).select_from(StudyTask).where(StudyTask.course_id == cid)) == 2
    assert len(list(study.FILES.iterdir())) == 1


def test_attachment_cache_metadata_is_not_in_public_task_parameters(client):
    cid = client.post(A + '/courses', json={'name': '私有附件元数据'}).json()['id']
    row = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'}, files={'file': ('讲义.pdf', b'%PDF-private')}).json()
    for response in (row, client.get(A + f'/materials/{row["id"]}').json(), client.get(A + f'/courses/{cid}/materials').json()['items'][0]):
        assert response['task']['parameters']['attachment_only'] is True
        assert 'original_attachment' not in response['task']['parameters']
    task = client.get(A + f'/study-tasks/{row["task"]["id"]}').json()
    assert 'original_attachment' not in task['parameters']


def test_upload_limits_and_transaction_failure_clean_partial_files(client, db, monkeypatch, private_files):
    cid = client.post(A + '/courses', json={'name': '上传清理课程'}).json()['id']
    monkeypatch.setattr(attachments, 'MAX_ATTACHMENT_BYTES', 4)
    for body, expected in [(b'12345', 413), (b'', 422)]:
        result = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'}, files={'file': ('a.pdf', body)})
        assert result.status_code == expected
        assert not list(private_files.iterdir())
    assert client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'}, files={'file': ('a.exe', b'123')}).status_code == 422
    def fail_task(*args, **kwargs):
        raise RuntimeError('simulated task write failure')
    monkeypatch.setattr(study, 'create_task', fail_task)
    with pytest.raises(RuntimeError, match='simulated task write failure'):
        client.post(A + f'/courses/{cid}/materials', files={'file': ('a.txt', b'hello')})
    assert not list(private_files.iterdir())
    assert db.scalar(select(func.count()).select_from(Material).where(Material.course_id == cid)) == 0


def test_upload_is_streamed_in_bounded_blocks(private_files):
    class StreamingFile:
        closed = False
        calls = 0
        async def read(self, size):
            assert 0 < size <= 1024 * 1024
            self.calls += 1
            return b'x' * size if self.calls <= 3 else b''
        async def close(self):
            self.closed = True
    upload = StreamingFile()
    output = private_files / 'streaming-test'
    checksum, size = asyncio.run(attachments.save_upload(upload, output, 4 * 1024 * 1024))
    assert upload.closed and upload.calls == 4
    assert size == 3 * 1024 * 1024 and output.stat().st_size == size
    assert checksum == hashlib.sha256(output.read_bytes()).hexdigest()


@pytest.mark.parametrize('key', ['../secret', '..\\secret', '/tmp/secret', 'C:\\secret', 'x/y', '', None])
def test_managed_storage_rejects_non_basename_keys(key):
    with pytest.raises(ValueError):
        attachments.managed_path(key)


@pytest.mark.parametrize('suffix', ['.doc', '.docx', '.ppt', '.pptx'])
def test_office_preview_serves_inline_pdf_and_preserves_the_original(client, db, suffix, monkeypatch, tmp_path):
    from app import material_office_preview, office_queue

    cid = client.post(A + '/courses', json={'name': 'Office 预览课程'}).json()['id']
    body = b'office-original-file'
    pdf = tmp_path / 'preview.pdf'
    pdf.write_bytes(b'%PDF-1.7\npreview\n%%EOF\n')

    def preview_office(path, filename, checksum, work):
        assert path.read_bytes() == body
        assert filename == 'document' + suffix
        assert checksum == hashlib.sha256(body).hexdigest()
        return pdf

    monkeypatch.setattr(material_office_preview, 'render', preview_office)
    monkeypatch.setattr(material_office_preview, 'CACHE', tmp_path / 'cache')
    office_queue.recover()
    row = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'},
                      files={'file': ('课程资料' + suffix, body)}).json()
    url = row['preview_url']
    assert url == A + f'/materials/{row["id"]}/preview'
    loading = client.get(url)
    assert loading.status_code == 200 and '正在读取课件预览状态' in loading.text
    assert "script-src 'self'" in loading.headers['content-security-policy']
    assert url + '?file=true' in loading.text
    assert client.post(url + '/status').json()['state'] == 'queued'
    assert office_queue.run_one()
    assert client.post(url + '/status').json()['state'] == 'ready'
    assert client.get(url + '?file=true&prepare=true').status_code == 204
    preview = client.get(url + '?file=true')
    assert preview.status_code == 200
    assert preview.headers['content-type'].startswith('application/pdf')
    assert preview.headers['content-disposition'].startswith('inline;')
    assert preview.content == pdf.read_bytes()
    assert client.get(url + '?file=true', headers={'Range': 'bytes=0-4'}).content == b'%PDF-'
    if suffix == '.pptx':
        assert 'office-reader.mjs' in client.get(url).text
    else:
        assert client.get(url).content == pdf.read_bytes()
    assert client.get(row['original_file']['download_url']).content == body
    assert not db.scalar(select(func.count()).select_from(MaterialChunk).where(MaterialChunk.material_id == row['id']))
    assert client.get(A + f'/materials/{row["id"]}').json()['preview_url'] == url
    assert rows(client, cid)[0]['preview_url'] == url


@pytest.mark.parametrize('suffix', ['.md', '.txt'])
def test_text_preview_shows_original_as_plain_text_and_requires_ownership(client, suffix):
    _, cid = register_student(client, 'preview_owner')
    filename = '学习 <资料>' + suffix
    body = '# 查询\n<script>window.location="https://example.com"</script>\nSELECT * FROM Student'
    row = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'},
                      files={'file': (filename, body.encode())}).json()
    response = client.get(row['preview_url'])
    assert response.status_code == 200
    assert response.headers['content-type'].startswith('text/plain')
    assert response.text == body
    assert response.headers['Content-Security-Policy'].startswith("default-src 'none'")
    assert response.headers['Cache-Control'] == 'private, no-store'
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    client.post(A + '/auth/logout')
    assert client.get(row['preview_url']).status_code == 401
    register_student(client, 'preview_other')
    assert client.get(row['preview_url']).status_code == 404


def test_csv_previews_grid_and_images_open_inline(client):
    _, cid = register_student(client, 'preview_csv_img')
    url = A + f'/courses/{cid}/materials'
    body = '班级,学号\n数据库,001\n'.encode()
    data = {'attachment_only': 'true'}
    row = client.post(url, data=data, files={'file': ('分组.csv', body)}).json()
    reply = client.get(row['preview_url'])
    assert reply.status_code == 200
    assert '<table' in reply.text and '001' in reply.text and '数据库' in reply.text
    assert client.patch(A + f'/materials/{row["id"]}', json={'display_name': '学号表'}).status_code == 200
    assert '<title>学号表.csv' in client.get(row['preview_url']).text
    assert client.get(row['original_file']['download_url']).content == body
    png = b'\x89PNG\r\n\x1a\n' + b'sample content'
    row = client.post(url, data=data, files={'file': ('图示.png', png)}).json()
    reply = client.get(row['preview_url'])
    assert reply.status_code == 200 and reply.content == png
    assert reply.headers['content-type'] == 'image/png'
    assert reply.headers['content-disposition'].startswith('inline;')
    assert client.get(row['original_file']['download_url']).headers['content-disposition'].startswith('attachment;')
    row = client.post(url, data=data, files={'file': ('错误.png', b'<html>not an image</html>')}).json()
    assert client.get(row['preview_url']).status_code == 422


def test_unreadable_and_oversized_originals_keep_a_download_link(client, monkeypatch, tmp_path):
    from app import material_office_preview, office_queue

    _, cid = register_student(client, 'preview_errors')
    row = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'},
                      files={'file': ('无法打开.pptx', b'damaged-presentation')}).json()
    monkeypatch.setattr(material_office_preview, 'CACHE', tmp_path / 'cache')
    office_queue.recover()
    url = row['preview_url']
    assert client.post(url + '/status').json()['state'] == 'queued'
    assert office_queue.run_one()
    assert client.post(url + '/status').json()['code'] == 422
    assert row['original_file']['download_url'] in client.get(url).text
    monkeypatch.setattr(material_office_preview, 'MAX_BYTES', 4)
    assert client.post(url + '/status').status_code == 413
    assert row['original_file']['download_url'] in client.get(url).text


def test_textbook_index_covers_syllabus_and_targets_third_normal_form():
    from types import SimpleNamespace

    assert len(textbook._index()) == len(DEFAULT_KNOWLEDGE_POINTS) == 254
    for point in DEFAULT_KNOWLEDGE_POINTS:
        ref = textbook.reference(SimpleNamespace(catalog_number=point.number, chapter=point.chapter))
        assert ref['pdf_page'] == ref['printed_page'] + 26
        assert ref['last_preview_page'] >= ref['printed_page']
    point = SimpleNamespace(catalog_number=110, chapter='第6章 关系数据理论')
    assert textbook.reference(point)['section'] == '6.2.5 3NF'
    assert textbook.reference(point)['printed_page'] == 178


def test_textbook_page_is_scoped_to_the_point_and_its_course(client, original_files, monkeypatch):
    manifest, catalog_path, _ = original_files
    metadata = manifest['attachments'][0]
    metadata['source_id'] = textbook.SOURCE_ID
    catalog_path.write_text(json.dumps(manifest), encoding='utf-8')
    monkeypatch.setattr(textbook, 'CHECKSUM', metadata['sha256'])

    def read_image(path, modified_ns, pdf_page):
        assert pdf_page == 204
        return b'\xff\xd8\xff test image'

    monkeypatch.setattr(textbook, 'page_image', read_image)
    _, cid = register_student(client, 'textbook_owner')
    point = next(point for point in client.get(A + f'/courses/{cid}/notebook').json()['points']
                 if point['catalog_number'] == 110)
    url = A + f'/knowledge-points/{point["id"]}/textbook'
    unavailable = client.get(url).json()
    assert not unavailable['available'] and unavailable['printed_page'] == 178
    install(client, cid)
    book = client.get(url).json()
    assert book['available'] and book['original_url'].endswith('?inline=true#page=204')
    page = client.get(url + '/page?page=178')
    assert page.status_code == 200 and page.headers['content-type'] == 'image/jpeg'
    assert client.get(url + '/page?page=177').status_code == 404
    assert client.get(url + '/page?page=474').status_code == 404
    client.post(A + '/auth/logout')
    assert client.get(url).status_code == 401
    register_student(client, 'textbook_other')
    assert client.get(url).status_code == 404
    assert client.get(url + '/page?page=178').status_code == 404

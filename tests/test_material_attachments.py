"""Original files remain private and separate from extracted retrieval text."""
import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app import ai, material_attachments as attachments, materials, study
from app.models import Material, MaterialChunk, StudyTask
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


def test_existing_library_gets_originals_without_changing_text_ids_or_citations(client, db, original_files):
    _, cid = register_student(client, 'attachment_backfill')
    assert install(client, cid)['installed'] == 2
    before = rows(client, cid)
    before_ids = {row['id'] for row in before}
    before_tasks = {row['task']['id'] for row in before}
    chunks = [(c.id, c.material_id, c.content) for c in db.scalars(select(MaterialChunk).join(Material).where(Material.course_id == cid))]
    downloaded = {row['id']: client.get(A + f'/materials/{row["id"]}/file').content for row in before}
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
        assert client.get(row['text_file_url']).content == downloaded[row['id']]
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
    original = rows(client, cid)[0]['original_file']
    client.post(A + '/auth/logout')
    assert client.get(original['download_url']).status_code == 401
    _, other_cid = register_student(client, 'attachment_foreign')
    assert client.get(original['download_url']).status_code == 404
    # The shared immutable cache still produces separate per-account materials.
    install(client, other_cid)
    other = rows(client, other_cid)[0]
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
    assert client.get(row['original_file']['download_url']).content == body
    assert row['text_file_url'] is None
    assert client.get(A + f'/materials/{row["id"]}/file').content == body
    assert client.post(A + f'/courses/{cid}/materials', files={'file': ('课程课件.ppt', b'old')}).status_code == 422


def test_attachment_only_can_later_be_queued_for_extraction_without_duplicate_material(client, db):
    cid = client.post(A + '/courses', json={'name': '后续整理附件'}).json()['id']
    body = '关系数据库的三级模式。'.encode()
    saved = client.post(A + f'/courses/{cid}/materials', data={'attachment_only': 'true'}, files={'file': ('笔记.txt', body)}).json()
    assert saved['attachment_only']
    parsed = client.post(A + f'/courses/{cid}/materials', files={'file': ('笔记.txt', body)})
    assert parsed.status_code == 202
    row = parsed.json()
    assert row['id'] == saved['id'] and not row['attachment_only']
    assert row['task']['status'] == 'pending' and row['task']['id'] != saved['task']['id']
    assert client.get(row['original_file']['download_url']).content == body
    again = client.post(A + f'/courses/{cid}/materials', files={'file': ('笔记.txt', body)}).json()
    assert again['task']['id'] == row['task']['id']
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

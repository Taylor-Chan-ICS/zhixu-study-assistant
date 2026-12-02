from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
from zipfile import ZipFile

import pytest

from app import material_office_preview as office, office_queue as queue


@pytest.fixture(autouse=True)
def converter_settings(monkeypatch, tmp_path):
    monkeypatch.setattr(office, 'CACHE', tmp_path / 'cache')
    monkeypatch.setattr(office, '_converter', lambda: 'test-soffice')


def attachment(tmp_path, suffix, relation_type=None):
    path = tmp_path / 'opaque-storage-key'
    if suffix in office.DOCUMENT_PARTS:
        with ZipFile(path, 'w') as archive:
            archive.writestr('[Content_Types].xml', '<Types />')
            archive.writestr(office.DOCUMENT_PARTS[suffix], '<root />')
            if relation_type:
                archive.writestr('_rels/.rels', (
                    '<Relationships>'
                    f'<Relationship TargetMode="External" Type="urn:office/{relation_type}" '
                    'Target="https://example.invalid/part"/>'
                    '</Relationships>'
                ))
    else:
        path.write_bytes(office.OLE_HEADER + b'document content')
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize('suffix,pdf_filter', [
    ('.doc', 'writer_pdf_Export'),
    ('.docx', 'writer_pdf_Export'),
    ('.ppt', 'impress_pdf_Export'),
    ('.pptx', 'impress_pdf_Export'),
])
def test_office_preview_creates_a_pdf_once_per_verified_original(
    tmp_path, monkeypatch, suffix, pdf_filter
):
    path, checksum = attachment(tmp_path, suffix)
    original = path.read_bytes()
    calls = []

    class Process:
        def __init__(self, args, **options):
            calls.append(args)
            source = Path(args[-1])
            assert source.name == 'document' + suffix
            assert source.read_bytes() == original
            assert args[1] == '-env:UserInstallation=' + (source.parent / 'profile').as_uri()
            settings = source.parent / 'profile/user/registrymodifications.xcu'
            assert 'DisableMacrosExecution' in settings.read_text(encoding='utf-8')
            assert 'APP_SECRET' not in options['env']
            assert '--headless' in args and 'pdf:' + pdf_filter in args
            source.with_suffix('.pdf').write_bytes(b'%PDF-1.7\npreview\n%%EOF\n')

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def wait(self, timeout):
            assert timeout == office.TIMEOUT_SECONDS
            return 0

    monkeypatch.setattr(office.subprocess, 'Popen', Process)
    monkeypatch.setenv('APP_SECRET', 'test-only-secret')
    queue.recover()
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda mid: queue.request(mid, path, '课程资料' + suffix.upper(), checksum), range(8)))
    assert all(result['state'] == 'queued' for result in results)
    assert queue.run_one()
    assert not queue.run_one()
    cached = office.cache_target(path.name + suffix, checksum)
    assert cached.read_bytes().startswith(b'%PDF-')
    assert path.read_bytes() == original
    assert list(office.CACHE.glob('*.pdf')) == [cached]
    monkeypatch.setattr(office, '_converter', lambda: None)
    queue.recover()
    assert queue.request(0, path, '同一文件' + suffix, checksum)['state'] == 'ready'
    for mid in range(7):
        queue.forget(mid)
    assert cached.is_file()
    queue.forget(7)
    assert not cached.exists()
    assert len(calls) == 1


def render(path, filename, checksum, tmp_path):
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=tmp_path) as work:
        return office.render(path, filename, checksum, Path(work))


def test_external_embedded_content_is_rejected_before_conversion(tmp_path, monkeypatch):
    path, checksum = attachment(tmp_path, '.docx', relation_type='image')
    monkeypatch.setattr(office, '_convert', lambda *_: pytest.fail('converter was started'))
    with pytest.raises(office.PreviewError, match='外部资源') as exc:
        render(path, '文档.docx', checksum, tmp_path)
    assert exc.value.status_code == 422
    assert not list(office.CACHE.glob('*.pdf'))


def test_missing_converter_size_and_checksum_errors_do_not_publish(tmp_path, monkeypatch):
    path, checksum = attachment(tmp_path, '.pptx', relation_type='hyperlink')
    path.write_bytes(path.read_bytes() + b'tampered')
    monkeypatch.setattr(office, '_convert', lambda *_: pytest.fail('converter was started'))
    with pytest.raises(office.PreviewError, match='校验失败') as exc:
        render(path, '课件.pptx', checksum, tmp_path)
    assert exc.value.status_code == 422

    with monkeypatch.context() as settings:
        settings.setattr(office, 'MAX_BYTES', 1)
        with pytest.raises(office.PreviewError) as exc:
            render(path, '课件.pptx', checksum, tmp_path)
        assert exc.value.status_code == 413
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(office, '_converter', lambda: None)
    with pytest.raises(office.PreviewError, match='LibreOffice') as exc:
        render(path, '课件.pptx', checksum, tmp_path)
    assert exc.value.status_code == 503
    assert not list(office.CACHE.glob('*.pdf'))


def test_timeout_stops_its_process_and_never_publishes_a_partial_pdf(tmp_path, monkeypatch):
    path, checksum = attachment(tmp_path, '.pptx', relation_type='hyperlink')
    stopped = []

    class Process:
        def __init__(self, args, **kwargs):
            Path(args[-1]).with_suffix('.pdf').write_bytes(b'%PDF-1.7\npartial')

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def wait(self, timeout):
            raise subprocess.TimeoutExpired('test-soffice', timeout)

    monkeypatch.setattr(office.subprocess, 'Popen', Process)
    monkeypatch.setattr(office, '_stop_conversion', stopped.append)
    with pytest.raises(office.PreviewError, match='超时') as exc:
        render(path, '课件.pptx', checksum, tmp_path)
    assert exc.value.status_code == 504
    assert len(stopped) == 1
    assert not list(office.CACHE.glob('*.pdf'))

def test_restart_requeues_once_then_reports_interruption(tmp_path):
    path, digest = attachment(tmp_path, '.pptx')
    queue.recover()
    queue.request(1, path, '课件.pptx', digest)
    for attempt, expected in ((1, 'queued'), (2, 'failed')):
        with queue.transaction() as db:
            db.execute("UPDATE jobs SET state='running',attempts=?", (attempt,))
        queue.recover()
        assert queue.request(1, path, '课件.pptx', digest)['state'] == expected
    assert queue.request(1, path, '课件.pptx', digest, retry=True)['state'] == 'queued'


def test_replaced_or_deleted_jobs_never_publish(tmp_path, monkeypatch):
    path, digest = attachment(tmp_path, '.pptx')
    queue.recover()
    queue.request(10, path, '课件.pptx', digest)
    def removed(source, name, checksum, work):
        queue.forget(10)
        pdf = work / 'document.pdf'
        pdf.write_bytes(b'%PDF-finished')
        return pdf
    monkeypatch.setattr(office, 'render', removed)
    assert queue.run_one()
    assert not list(office.CACHE.glob('*.pdf'))
    assert not list(office.CACHE.glob('.publish-*'))
    queue.request(10, path, 'original.pptx', digest)
    path.write_bytes(b'changed')
    queue.request(10, path, 'replacement.pptx', hashlib.sha256(path.read_bytes()).hexdigest())
    with queue.transaction() as db:
        assert db.execute('SELECT count(*) FROM jobs').fetchone()[0] == 1
        assert digest not in db.execute('SELECT key FROM jobs').fetchone()[0]


def test_queue_capacity_worker_lock_and_disk_reserve(tmp_path, monkeypatch):
    path, digest = attachment(tmp_path, '.pptx')
    with pytest.raises(office.PreviewError, match='离线'):
        queue.request(1, path, '课件.pptx', digest)
    with queue.worker_lock():
        with pytest.raises(OSError), queue.worker_lock():
            pass
        queue.recover()
    monkeypatch.setattr(queue, 'QUEUE_LIMIT', 1)
    queue.request(1, path, '课件.pptx', digest)
    with pytest.raises(office.PreviewError, match='队列已满'):
        queue.request(2, path, '课件.pptx', '0' * 64)
    monkeypatch.setattr(queue, 'DISK_RESERVE', 2**62)
    assert queue.run_one()
    assert queue.request(1, path, '课件.pptx', digest)['code'] == 507
    assert not list(office.CACHE.glob('zhixu-office-*'))

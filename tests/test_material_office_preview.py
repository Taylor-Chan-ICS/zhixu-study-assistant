import hashlib
from pathlib import Path
import subprocess
from zipfile import ZipFile

import pytest

from app import material_office_preview as office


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
    cached = office.preview(path, '课程资料' + suffix.upper(), checksum)
    assert cached.read_bytes().startswith(b'%PDF-')
    assert path.read_bytes() == original
    assert list(office.CACHE.iterdir()) == [cached]
    monkeypatch.setattr(office, '_converter', lambda: None)
    assert office.preview(path, '同一文件' + suffix, checksum) == cached
    assert len(calls) == 1


def test_external_embedded_content_is_rejected_before_conversion(tmp_path, monkeypatch):
    path, checksum = attachment(tmp_path, '.docx', relation_type='image')
    monkeypatch.setattr(office, '_convert', lambda *_: pytest.fail('converter was started'))
    with pytest.raises(office.PreviewError, match='外部资源') as exc:
        office.preview(path, '文档.docx', checksum)
    assert exc.value.status_code == 422
    assert not list(office.CACHE.iterdir())


def test_missing_converter_size_and_checksum_errors_do_not_publish(tmp_path, monkeypatch):
    path, checksum = attachment(tmp_path, '.pptx', relation_type='hyperlink')
    path.write_bytes(path.read_bytes() + b'tampered')
    monkeypatch.setattr(office, '_convert', lambda *_: pytest.fail('converter was started'))
    with pytest.raises(office.PreviewError, match='校验失败') as exc:
        office.preview(path, '课件.pptx', checksum)
    assert exc.value.status_code == 422

    with monkeypatch.context() as settings:
        settings.setattr(office, 'MAX_BYTES', 1)
        with pytest.raises(office.PreviewError) as exc:
            office.preview(path, '课件.pptx', checksum)
        assert exc.value.status_code == 413
    monkeypatch.setattr(office, '_converter', lambda: None)
    with pytest.raises(office.PreviewError, match='LibreOffice') as exc:
        office.preview(path, '课件.pptx', checksum)
    assert exc.value.status_code == 503
    assert not list(office.CACHE.iterdir())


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
        office.preview(path, '课件.pptx', checksum)
    assert exc.value.status_code == 504
    assert len(stopped) == 1
    assert not list(office.CACHE.iterdir())

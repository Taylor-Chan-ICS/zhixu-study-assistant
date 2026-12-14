"""Runtime import never overwrites source, existing resources or unsafe paths."""
import hashlib
import json
import sys
from zipfile import ZipFile

import pytest
from scripts import import_share_bundle as importer


def bundle(tmp_path,entries):
    path=tmp_path/'release.zip'
    rows=[]
    with ZipFile(path,'w') as archive:
        for name,body in entries:
            archive.writestr('release/'+name,body)
            rows.append({'path':name,'size':len(body),'sha256':hashlib.sha256(body).hexdigest()})
        archive.writestr('release/分享包文件清单.json',json.dumps({'files':rows},ensure_ascii=False))
    return path


def invoke(monkeypatch,tmp_path,archive):
    root=tmp_path/'clone';root.mkdir(exist_ok=True)
    monkeypatch.setattr(importer,'ROOT',root)
    monkeypatch.setattr(sys,'argv',['import_share_bundle.py','--archive',str(archive)])
    return root


def test_import_only_runtime_and_reuse_matching_files(monkeypatch,tmp_path):
    archive=bundle(tmp_path,[('vendor/dependency.whl',b'dependency'),('app/main.py',b'never replace source'),('.runtime/materials/shared-attachment-abc',b'original')])
    root=invoke(monkeypatch,tmp_path,archive)
    importer.main();importer.main()
    assert (root/'vendor/dependency.whl').read_bytes()==b'dependency'
    assert not (root/'app/main.py').exists()
    assert (root/'.runtime/materials/shared-attachment-abc').read_bytes()==b'original'


def test_changed_existing_resource_is_preserved(monkeypatch,tmp_path):
    archive=bundle(tmp_path,[('vendor/dependency.whl',b'new')])
    root=invoke(monkeypatch,tmp_path,archive)
    (root/'vendor').mkdir();(root/'vendor/dependency.whl').write_bytes(b'original')
    with pytest.raises(SystemExit,match='preserved'):
        importer.main()
    assert (root/'vendor/dependency.whl').read_bytes()==b'original'


def test_path_traversal_is_rejected(monkeypatch,tmp_path):
    archive=bundle(tmp_path,[('vendor/../../outside.txt',b'danger')])
    invoke(monkeypatch,tmp_path,archive)
    with pytest.raises(SystemExit,match='Unsafe'):
        importer.main()
    assert not (tmp_path/'outside.txt').exists()


def test_checksum_failure_never_publishes_partial_file(monkeypatch,tmp_path):
    archive=bundle(tmp_path,[('vendor/dependency.whl',b'new')])
    with ZipFile(archive) as reader:
        rows=json.loads(reader.read('release/分享包文件清单.json'))
    rows['files'][0]['sha256']='0'*64
    bad=tmp_path/'bad.zip'
    with ZipFile(bad,'w') as writer:
        writer.writestr('release/vendor/dependency.whl',b'new')
        writer.writestr('release/分享包文件清单.json',json.dumps(rows))
    root=invoke(monkeypatch,tmp_path,bad)
    with pytest.raises(SystemExit,match='checksum'):
        importer.main()
    assert not (root/'vendor/dependency.whl').exists()
    assert list((root/'vendor').iterdir())==[]


def test_package_metadata_uses_latest_migration_and_schema(tmp_path, monkeypatch):
    from scripts import build_share_package as builder

    versions = tmp_path / 'migrations' / 'versions'
    versions.mkdir(parents=True)
    (versions / 'test_revision.py').write_text(
        "revision = 'test_revision'\ndown_revision = None\n", encoding='utf-8'
    )
    sql = tmp_path / 'sql'
    sql.mkdir()
    (sql / 'schema.sql').write_text(
        'CREATE TABLE public.users (id integer);\n'
        'CREATE TABLE IF NOT EXISTS "public"."courses" (id integer);\n'
        'CREATE TABLE alembic_version (version_num text);\n',
        encoding='utf-8',
    )
    monkeypatch.setattr(builder, 'ROOT', tmp_path)
    assert builder.migration_metadata() == ('test_revision', 2)


def test_import_uses_package_manifest_and_recovers_current_attachments(monkeypatch, tmp_path):
    archive = bundle(tmp_path, [
        ('data/course_attachments/example.pdf', b'course file'),
        ('docs/archive/2026-11-20/分享包文件清单.json', b'historical manifest'),
    ])
    root = invoke(monkeypatch, tmp_path, archive)
    importer.main()
    assert (root / 'data/course_attachments/example.pdf').read_bytes() == b'course file'

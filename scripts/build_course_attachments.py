"""Copy selected course originals into an immutable, shared local attachment cache.

This script never changes teacher files, the text catalogue or database rows.
The resulting manifest contains cache keys and filenames, not source-machine paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEXTBOOK_NAME = '王珊《数据库系统概论》第6版.pdf'
BLOCK_BYTES = 1024 * 1024
ORIGINAL_EXTENSIONS = {'.pptx', '.docx'}
TEXTBOOK_NOTICE = '扫描版教材，仅保存原始附件；尚未OCR，未纳入问答与出题检索。'


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(BLOCK_BYTES), b''):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix=path.name + '.', suffix='.tmp', delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def cache_original(source: Path, expected_hash: str, storage: Path) -> tuple[dict, bool]:
    """Verify the original, copy atomically and verify both original and cache again."""
    before = sha256_file(source)
    if before != expected_hash:
        raise RuntimeError(f'原文件校验失败，未复制：{source.name}')
    size = source.stat().st_size
    storage_key = 'shared-attachment-' + expected_hash
    destination = storage / storage_key
    copied = False
    temporary = None
    try:
        if destination.exists():
            if not destination.is_file() or destination.stat().st_size != size or sha256_file(destination) != expected_hash:
                raise RuntimeError(f'已存在的附件缓存校验失败，未覆盖：{source.name}')
        else:
            with source.open('rb') as original, tempfile.NamedTemporaryFile(
                    mode='wb', dir=storage, prefix='attachment-copy-', suffix='.tmp', delete=False) as target:
                temporary = Path(target.name)
                digest = hashlib.sha256()
                for block in iter(lambda: original.read(BLOCK_BYTES), b''):
                    target.write(block)
                    digest.update(block)
                target.flush()
                os.fsync(target.fileno())
            if temporary.stat().st_size != size or digest.hexdigest() != expected_hash:
                raise RuntimeError(f'附件复制校验失败，未发布：{source.name}')
            os.replace(temporary, destination)
            temporary = None
            copied = True
        if source.stat().st_size != size or sha256_file(source) != before:
            raise RuntimeError(f'复制期间原文件发生变化：{source.name}')
        if destination.stat().st_size != size or sha256_file(destination) != expected_hash:
            raise RuntimeError(f'附件最终校验失败：{source.name}')
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {'filename': source.name, 'storage_key': storage_key,
            'sha256': expected_hash, 'size': size}, copied


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=PROJECT_ROOT.parents[1],
                        help='教师原文件与扫描教材所在目录')
    parser.add_argument('--catalog', type=Path, default=PROJECT_ROOT / 'data/course_library/catalog.json')
    parser.add_argument('--storage', type=Path, default=PROJECT_ROOT / '.runtime/materials')
    parser.add_argument('--output', type=Path, default=PROJECT_ROOT / 'data/course_library/attachments.json')
    parser.add_argument('--verification', type=Path,
                        default=PROJECT_ROOT / '.runtime/material-attachments-20261119/source-copy-verification.json')
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source_root = args.source_root.resolve(strict=True)
    storage = args.storage.resolve()
    storage.mkdir(parents=True, exist_ok=True)
    catalog_bytes = args.catalog.read_bytes()
    catalog_hash = hashlib.sha256(catalog_bytes).hexdigest()
    catalog = json.loads(catalog_bytes)
    if catalog.get('schema_version') != 1 or not isinstance(catalog.get('sources'), list):
        raise RuntimeError('课程文字目录格式不正确')

    sources, attachments, audits, skipped = [], [], [], []
    copied_count = 0
    for record in catalog['sources']:
        # The selected teaching files all live in the user-authorized source root.
        # Taking only the basename also permits relocating the source directory.
        filename = Path(record['path']).name
        original = source_root / filename
        expected = record['sha256']
        if not isinstance(expected, str) or len(expected) != 64:
            raise RuntimeError(f'来源SHA256格式不正确：{filename}')
        if original.suffix.lower() not in ORIGINAL_EXTENSIONS:
            # The SQL text was deliberately de-identified. Do not re-expose its original.
            if sha256_file(original) != expected:
                raise RuntimeError(f'原文件校验失败：{filename}')
            skipped.append({'source_id': record['source_id'], 'filename': filename,
                            'reason': '仅保留已脱敏文字，不提供原SQL附件。'})
            audits.append({'source_id': record['source_id'], 'source_path': str(original),
                           'sha256': expected, 'original_unchanged': True, 'copied': False,
                           'skipped': True})
            continue
        metadata, copied = cache_original(original, expected, storage)
        sources.append({'source_id': record['source_id'], **metadata})
        copied_count += copied
        audits.append({'source_id': record['source_id'], 'source_path': str(original),
                       **metadata, 'original_unchanged': True, 'copied': copied})

    textbook = source_root / TEXTBOOK_NAME
    textbook_hash = sha256_file(textbook)
    metadata, copied = cache_original(textbook, textbook_hash, storage)
    attachments.append({'source_id': 'textbook-scanned-v6',
                        'title': '数据库系统概论（第6版）教材', **metadata,
                        'notice': TEXTBOOK_NOTICE})
    copied_count += copied
    audits.append({'source_id': 'textbook-scanned-v6', 'source_path': str(textbook),
                   **metadata, 'original_unchanged': True, 'copied': copied})

    if hashlib.sha256(args.catalog.read_bytes()).hexdigest() != catalog_hash:
        raise RuntimeError('构建期间文字目录发生变化，未更新附件清单')
    # Recheck every authorized source after copying the whole batch.
    for audit in audits:
        if sha256_file(Path(audit['source_path'])) != audit['sha256']:
            raise RuntimeError('本批次原文件复核失败，未更新附件清单')
    manifest = {'schema_version': 1, 'source_catalog_version': catalog.get('version'),
                'sources': sources, 'attachments': attachments}
    manifest['version'] = hashlib.sha256(json.dumps(manifest, ensure_ascii=False,
                                                   sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
    atomic_json(args.output.resolve(), manifest)
    verification = {'status': 'passed', 'source_count': len(sources),
                    'attachment_only_count': len(attachments), 'copied_this_run': copied_count,
                    'reused_this_run': len(sources) + len(attachments) - copied_count,
                    'total_attachment_bytes': sum(row['size'] for row in sources + attachments),
                    'catalog_unchanged': True, 'catalog_sha256': catalog_hash,
                    'all_original_hashes_unchanged': True,
                    'all_cached_hashes_verified': True, 'manifest_version': manifest['version'],
                    'skipped': skipped, 'files': audits}
    atomic_json(args.verification.resolve(), verification)
    print(json.dumps({key: value for key, value in verification.items()
                      if key not in {'files', 'skipped'}}, ensure_ascii=False))


if __name__ == '__main__':
    main()

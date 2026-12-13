"""Build a Windows classmate package from the current Git checkout."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[1]
FOLDER = '知无不言_前后端完整版'
DIRECTORIES = {'app', 'web', 'migrations', 'scripts', 'sql', 'tests', 'data', 'docs', 'deploy', 'materials', 'vendor'}
ROOT_FILES = {
    '.env.example', '.gitattributes', '.gitignore', 'README.md', 'CONTRIBUTING.md',
    'alembic.ini', '.github/workflows/ci.yml', 'requirements.txt', 'requirements.lock.txt', 'requirements.windows.lock.txt',
    '双击启动_同学版.cmd', '启动新版演示.cmd', '启动知序.cmd', '启动知序.command',
    '先看这里_同学运行说明.md', '数据库系统概论_知识点清单.md', '数据准备与导入清单.md',
}
REQUIRED_FILES = ROOT_FILES | {
    'app/main.py', 'web/index.html', 'sql/schema.sql', 'data/course_library/attachments.json',
    'vendor/postgresql/pgsql/bin/pg_ctl.exe', 'vendor/licenses/PostgreSQL-17.7-legalnotice.html',
}
BLOCKED_COMPONENTS = {'.git', '.runtime', '.venv', '.venv-win', '__pycache__', 'node_modules', 'pg_wal', 'postgres-data'}
BLOCKED_SUFFIXES = {'.dump', '.key', '.log', '.pem', '.pyc', '.zip'}
TEXT_SUFFIXES = {'.cmd', '.csv', '.example', '.ini', '.js', '.json', '.md', '.ps1', '.py', '.sh', '.sql', '.txt', '.yml'}
SECRET = re.compile(
    r'\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9_]{24,})'
    r'|(?:OPENAI_API_KEY|DEEPSEEK_API_KEY|APP_SECRET)[ \t]*=[ \t]*["\x27]?[A-Za-z0-9_-]{24,}'
    r'|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'
)


def git(*arguments):
    return subprocess.check_output(['git', *arguments], cwd=ROOT).decode('utf-8')


def package_paths():
    paths = []
    for name in git('ls-files', '-z').split('\0'):
        if not name:
            continue
        path = Path(name)
        if name not in ROOT_FILES and path.parts[0] not in DIRECTORIES:
            continue
        if name.startswith('docs/screenshots/'):
            continue
        if BLOCKED_COMPONENTS.intersection(path.parts) or path.suffix.lower() in BLOCKED_SUFFIXES:
            continue
        if path.name == 'secret' or (path.name.startswith('.env') and name != '.env.example'):
            continue
        source = ROOT / path
        if source.is_symlink() or not source.is_file() or not source.resolve().is_relative_to(ROOT):
            raise RuntimeError(f'文件缺失或不在项目内：{name}')
        paths.append(name)
    missing = REQUIRED_FILES.difference(paths)
    if missing:
        raise RuntimeError(f'缺少打包文件：{", ".join(sorted(missing))}')
    if not any(name.startswith('vendor/wheels-win-py312/') and name.endswith('.whl') for name in paths):
        raise RuntimeError('缺少 Windows 离线依赖')
    return sorted(set(paths))


def attachment_index(paths):
    manifest = json.loads((ROOT / 'data/course_library/attachments.json').read_text(encoding='utf-8'))
    expected = {}
    for group in ('sources', 'attachments'):
        for item in manifest[group]:
            filename = item['filename']
            if filename != Path(filename).name or '/' in filename or '\\' in filename:
                raise RuntimeError(f'课程附件文件名无效：{filename}')
            name = f'data/course_attachments/{filename}'
            if name not in paths:
                raise RuntimeError(f'缺少课程附件：{name}')
            signature = (item['size'], item['sha256'])
            if expected.setdefault(name, signature) != signature:
                raise RuntimeError(f'课程附件清单冲突：{name}')
    return expected


def migration_metadata():
    config = Config()
    config.set_main_option('script_location', str(ROOT / 'migrations'))
    head = ScriptDirectory.from_config(config).get_current_head()
    if head is None:
        raise RuntimeError('找不到 Alembic 迁移版本')
    schema = (ROOT / 'sql/schema.sql').read_text(encoding='utf-8')
    identifier = r'(?:"[^"]+"|[A-Za-z_][\w$]*)'
    pattern = rf'^[ 	]*CREATE[ 	]+TABLE[ 	]+(?:IF NOT EXISTS[ 	]+)?(?:{identifier}\.)?({identifier})[ 	]*\('
    tables = {name.strip('"').lower() for name in re.findall(pattern, schema, flags=re.MULTILINE | re.IGNORECASE)}
    tables.discard('alembic_version')
    if not tables:
        raise RuntimeError('结构 SQL 未找到业务表')
    return head, len(tables)


def archive_file(archive, name, expected):
    checksum = hashlib.sha256()
    source = ROOT / name
    before = source.stat()
    if expected is not None and before.st_size != expected[0]:
        raise RuntimeError(f'课程附件大小不符，请检查文件或执行 git lfs pull：{name}')
    text_file = source.suffix in TEXT_SUFFIXES and before.st_size < 3_000_000
    with source.open('rb') as contents, archive.open(f'{FOLDER}/{name}', 'w', force_zip64=True) as target:
        if text_file:
            content = contents.read()
            if SECRET.search(content.decode('utf-8-sig', errors='replace')):
                raise RuntimeError(f'文件包含疑似密钥：{name}')
            checksum.update(content)
            target.write(content)
        else:
            while block := contents.read(1024 * 1024):
                checksum.update(block)
                target.write(block)
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError(f'文件在打包期间被修改：{name}')
    digest = checksum.hexdigest()
    if expected is not None and digest != expected[1]:
        raise RuntimeError(f'课程附件校验失败：{name}')
    return {'path': name, 'size': after.st_size, 'sha256': digest}


def write_json(archive, filename, data):
    encoded = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    archive.writestr(f'{FOLDER}/{filename}', encoded)
    return {'path': filename, 'size': len(encoded), 'sha256': hashlib.sha256(encoded).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / '.runtime' / f'{FOLDER}.zip')
    parser.add_argument('--stage', type=Path, help='Optional directory for temporary build files')
    args = parser.parse_args()
    output = args.output.resolve()
    sidecar = output.with_suffix('.sha256.txt')
    if output.exists() or sidecar.exists():
        parser.error('输出 ZIP 或同名校验文件已存在，请选择新路径')

    paths = package_paths()
    originals = attachment_index(set(paths))
    head, business_tables = migration_metadata()
    version = {
        'packaged_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'package': 'classmate_frontend_backend_full',
        'git_commit': git('rev-parse', 'HEAD').strip(),
        'git_tracked_changes': bool(git('status', '--porcelain', '--untracked-files=no')),
        'database_schema': head,
        'business_tables': business_tables,
        'original_attachments': len(originals),
        'attachment_bytes': sum(size for size, _ in originals.values()),
        'python_required': '3.12 x64',
        'offline_dependency_wheels': sum(
            name.startswith('vendor/wheels-win-py312/') and name.endswith('.whl') for name in paths
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    if args.stage is not None:
        args.stage.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='zhixu-package-', dir=args.stage or output.parent) as temp:
        temporary = Path(temp) / 'package.zip'
        with ZipFile(temporary, 'w', compression=ZIP_DEFLATED, compresslevel=6) as archive:
            files = [archive_file(archive, name, originals.get(name)) for name in paths]
            files.append(write_json(archive, '版本说明.json', version))
            write_json(archive, '分享包文件清单.json', {
                'files': files, 'file_count': len(files), 'bytes': sum(item['size'] for item in files),
            })
        with temporary.open('rb') as package:
            checksum = hashlib.file_digest(package, 'sha256').hexdigest()
        with output.open('xb') as target:
            try:
                with temporary.open('rb') as package:
                    while block := package.read(1024 * 1024):
                        target.write(block)
                target.flush()
            except BaseException:
                target.close()
                output.unlink()
                raise
        try:
            with sidecar.open('x', encoding='utf-8') as target:
                try:
                    target.write(f'{checksum}  {output.name}\n')
                    target.flush()
                except BaseException:
                    target.close()
                    sidecar.unlink()
                    raise
        except BaseException:
            output.unlink()
            raise
    print(json.dumps({'zip': str(output), 'sha256': checksum, 'files': len(files) + 1, **version}, ensure_ascii=False))


if __name__ == '__main__':
    main()

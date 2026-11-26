"""Install locally extracted teaching sources into an account's default course."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path, PurePosixPath

from fastapi import HTTPException
from sqlalchemy import select

from . import config
from .course_defaults import DEFAULT_COURSE_NAME
from .models import Course, Material, MaterialChunk, RemovedBuiltinMaterial, StudyTask
from . import material_attachments as attachments


CATALOG = config.ROOT / 'data' / 'course_library' / 'catalog.json'
EXTRACTION_NOTICE = '系统预置的本地文字提取，未进行 AI 自动整理；图片、复杂公式和扫描正文不包含在文字检索中。'


@lru_cache(maxsize=2)
def _read_catalog(path, modified, size):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('schema_version') != 1 or not isinstance(data.get('sources'), list):
        raise ValueError('预置课程资料目录格式不正确')
    if not data['sources'] or len(data['sources']) > 200:
        raise ValueError('预置课程资料数量不正确')
    exclusions = set()
    warnings = {}
    for source in data['sources']:
        if not source.get('source_id') or not source.get('title') or not source.get('parts'):
            raise ValueError('预置资料缺少来源或文本')
        for part in source['parts']:
            if not isinstance(part.get('content'), str) or not part['content'].strip():
                raise ValueError('预置资料包含空白文本')
            if not part.get('location') or len(part['location']) > 120 or len(part['content']) > 4500:
                raise ValueError('预置资料的位置或片段长度不正确')
        notes = [p['location']+'：'+p['extraction_note'] for p in source['parts'] if p.get('extraction_note')]
        # Older POSIX installs kept Windows directories in the persisted material filename.
        for name in {source_filename(source), _text_filename(source['path'])}:
            warnings[name] = notes
            exclusions.update((name, p['location']) for p in source['parts'] if p.get('usable_for_retrieval') is False)
    data['_exclusions'] = exclusions
    data['_warnings'] = warnings
    return data


def load_catalog():
    if not CATALOG.is_file():
        return None
    stat = CATALOG.stat()
    return _read_catalog(str(CATALOG), stat.st_mtime_ns, stat.st_size)


def _text_filename(path):
    return PurePosixPath(path).stem[:210] + '（预置文字版）.md'


def source_filename(source):
    return _text_filename(attachments.filename_basename(source['path']))


def retrieval_exclusions():
    catalog = load_catalog()
    return catalog['_exclusions'] if catalog else set()


def extraction_warnings(filename):
    catalog = load_catalog()
    return catalog['_warnings'].get(filename, []) if catalog else []


def extracted_file(source):
    heading = ('# ' + source['title'] + '\n\n来源文件：' + Path(source['path']).name +
               '\n原文件 SHA256：' + source['sha256'] + '\n\n' + EXTRACTION_NOTICE + '\n\n')
    body = '\n\n'.join('## ' + p['location'] + '\n\n' + p['content'] for p in source['parts'])
    return (heading + body + '\n').encode('utf-8')


def install_library(db, course):
    """Reuse the existing material/chunk/task schema; caller commits atomically."""
    if course.name != DEFAULT_COURSE_NAME:
        raise HTTPException(409, '预置资料仅用于默认的数据库系统概论课程，其他课程请自行上传资料')
    catalog = load_catalog()
    if catalog is None:
        return {'available': False, 'installed': 0, 'notice': '预置资料目录尚未生成，可以继续课程问答。'}
    manifest = attachments.load_manifest(CATALOG.with_name('attachments.json'))
    source_files = {item['source_id']: item for item in manifest['sources']}
    known_sources = {source['source_id']: source for source in catalog['sources']}
    for source_id, item in source_files.items():
        if source_id not in known_sources or item['sha256'] != known_sources[source_id]['sha256']:
            raise ValueError('预置附件与文字资料的来源校验值不一致')
    # A course lock serializes first-open, refresh, and concurrent browser tabs.
    db.scalar(select(Course.id).where(Course.id == course.id).with_for_update())
    removed = set(db.scalars(select(RemovedBuiltinMaterial.source_id).where(RemovedBuiltinMaterial.course_id == course.id)))
    existing = {m.checksum: m for m in db.scalars(select(Material).where(Material.course_id == course.id))}
    from .study import FILES

    installed = attachment_updated = attachment_installed = 0
    for source in catalog['sources']:
        if source['source_id'] in removed:
            continue
        content = extracted_file(source)
        checksum = hashlib.sha256(content).hexdigest()
        if checksum in existing:
            material = existing[checksum]
            task = db.scalar(select(StudyTask).where(StudyTask.material_id == material.id,
                             StudyTask.kind == 'material').order_by(StudyTask.id.desc()))
            metadata = source_files.get(source['source_id'])
            if (metadata and task and (task.parameters or {}).get('builtin')
                    and task.parameters.get('source_id') == source['source_id']):
                original = attachments.attachment_metadata(metadata)
                if task.parameters.get('original_attachment') != original:
                    task.parameters = {**task.parameters, 'original_attachment': original}
                    attachment_updated += 1
            continue
        # Immutable local cache files are not exposed without course ownership.
        key = 'builtin-' + hashlib.sha256(f'{course.id}:{checksum}'.encode()).hexdigest()
        path = FILES / key
        if not path.exists():
            try:
                with path.open('xb') as output:
                    output.write(content)
            except FileExistsError:
                pass
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise RuntimeError('预置资料缓存校验失败')
        name = source_filename(source)
        material = Material(course_id=course.id, filename=name, storage_key=key,
                            checksum=checksum, size=len(content))
        db.add(material)
        db.flush()
        chunks = [MaterialChunk(material_id=material.id, position=i,
                                location=part['location'], content=part['content'])
                  for i, part in enumerate(source['parts'], 1)]
        db.add_all(chunks)
        db.flush()
        parameters = {'builtin': True, 'source_id': source['source_id'],
                      'source_title': source['title'], 'source_sha256': source['sha256'],
                      'source_kind': source['kind'], 'chapter': source.get('chapter', '')}
        if source['source_id'] in source_files:
            parameters['original_attachment'] = attachments.attachment_metadata(source_files[source['source_id']])
        db.add(StudyTask(course_id=course.id, material_id=material.id, kind='material',
                         status='success', progress=100, mode='local',
                         request_id='builtin-' + hashlib.sha256((source['source_id']+checksum).encode()).hexdigest(),
                         parameters=parameters,
                         result={'summaries': [EXTRACTION_NOTICE],
                                 'covered_source_ids': [f'c{chunk.id}' for chunk in chunks],
                                 'notice': EXTRACTION_NOTICE}))
        existing[checksum] = material
        installed += 1
    for item in manifest['attachments']:
        if item['source_id'] in removed:
            continue
        metadata = attachments.attachment_metadata(item)
        if item['sha256'] in existing:
            material = existing[item['sha256']]
            task = db.scalar(select(StudyTask).where(StudyTask.material_id == material.id,
                             StudyTask.kind == 'material').order_by(StudyTask.id.desc()))
            if (task and (task.parameters or {}).get('builtin')
                    and task.parameters.get('source_id') == item['source_id']
                    and task.parameters.get('original_attachment') != metadata):
                task.parameters = {**task.parameters, 'original_attachment': metadata}
                attachment_updated += 1
            continue
        # Material.storage_key is globally unique; its metadata references the
        # shared immutable file, so each account need not copy a large textbook.
        key = 'builtin-file-' + hashlib.sha256(f'{course.id}:{item["sha256"]}'.encode()).hexdigest()
        material = Material(course_id=course.id, filename=item['filename'], storage_key=key,
                            checksum=item['sha256'], size=item['size'])
        db.add(material)
        db.flush()
        notice = item['notice'] + '；' + attachments.ATTACHMENT_NOTICE
        db.add(StudyTask(course_id=course.id, material_id=material.id, kind='material',
                         status='success', progress=100, mode='local',
                         request_id='builtin-file-' + hashlib.sha256((item['source_id']+item['sha256']).encode()).hexdigest(),
                         parameters={'builtin': True, 'attachment_only': True, 'source_id': item['source_id'],
                                     'source_title': item['title'], 'original_attachment': metadata},
                         result={'summaries': [notice], 'covered_source_ids': [], 'notice': notice}))
        existing[item['sha256']] = material
        attachment_installed += 1
    db.flush()
    return {'available': True, 'installed': installed, 'version': catalog['version'],
            'source_count': len(catalog['sources']),
            'chunk_count': sum(len(s['parts']) for s in catalog['sources']),
            'attachment_count': len(manifest['sources']) + len(manifest['attachments']),
            'attachment_installed': attachment_installed, 'attachment_updated': attachment_updated,
            'notice': EXTRACTION_NOTICE}

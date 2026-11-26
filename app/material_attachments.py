"""Resolve uploaded attachments and original files from the built-in course."""
import hashlib
import json
import logging
import os
import re
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException

from . import config


COURSE_ORIGINALS = config.ROOT / 'data' / 'course_attachments'
MAX_ATTACHMENT_BYTES = int(os.getenv('MATERIAL_ATTACHMENT_MAX_BYTES', str(250 * 1024 * 1024)))
if MAX_ATTACHMENT_BYTES < 1:
    raise RuntimeError('Material attachment limit must be positive')
ATTACHMENT_NOTICE = '仅保存原文件附件，未提取正文、未进行 AI 整理，不参与课程问答和出题。'
MIME_TYPES = {
    '.pdf': 'application/pdf',
    '.ppt': 'application/vnd.ms-powerpoint',
    '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    '.doc': 'application/msword',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.txt': 'text/plain',
    '.md': 'text/markdown',
    '.csv': 'text/csv',
    '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
}


def filename_basename(filename: str) -> str:
    """Extract the filename regardless of the source system's path separator."""
    return filename.replace('\\', '/').rsplit('/', 1)[-1]


def valid_filename(filename):
    return (isinstance(filename, str) and 0 < len(filename) <= 255
            and '/' not in filename and '\\' not in filename
            and not any(ord(char) < 32 for char in filename)
            and Path(filename).suffix.lower() in EXTENSIONS)


def managed_path(storage_key):
    """Never follow metadata to a source path or outside the managed cache."""
    from .study import FILES
    if not isinstance(storage_key, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}', storage_key):
        raise ValueError('附件缓存标识不正确')
    root = FILES.resolve()
    path = (root / storage_key).resolve()
    if path.parent != root:
        raise ValueError('附件缓存路径不正确')
    return path


@contextmanager
def remove_owned_file(storage_key):
    """Stage the private file until its material deletion commits."""
    if storage_key.startswith('shared-attachment-'):
        yield
        return
    path = managed_path(storage_key).with_name(storage_key)
    staged = path.with_name('.removing-' + uuid.uuid4().hex)
    try:
        path.rename(staged)
    except FileNotFoundError:
        yield
        return
    except OSError as exc:
        raise HTTPException(409, '文件暂时无法移除，请稍后重试') from exc
    try:
        yield
    except BaseException:
        staged.replace(path)
        raise
    try:
        staged.unlink()
    except OSError:
        logging.getLogger(__name__).warning('Could not clean up removed material cache %s', staged.name)


# Chat attachments live in their own directory and are kept apart from course materials.
CHAT_FILES = config.RUNTIME / 'chat_attachments'
CHAT_FILES.mkdir(exist_ok=True)
# 文档类：可提取正文文字后参与问答
CHAT_DOC_EXTENSIONS = {'.pdf', '.pptx', '.docx', '.txt', '.md'}
# 表格类：把单元格内容提取为文字（csv 用标准库，xlsx 用 openpyxl）
CHAT_SHEET_EXTENSIONS = {'.csv', '.xlsx'}
# 图片类：以多模态方式让模型直接看图
CHAT_IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
# 完整白名单：文档 + 表格 + 图片
CHAT_EXTENSIONS = CHAT_DOC_EXTENSIONS | CHAT_SHEET_EXTENSIONS | CHAT_IMAGE_EXTENSIONS
MAX_CHAT_ATTACHMENTS = 5

IMAGE_MIME_TYPES = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.webp': 'image/webp',
}
MIME_TYPES.update(IMAGE_MIME_TYPES)
EXTENSIONS = frozenset(MIME_TYPES)
INLINE_EXTENSIONS = {'.pdf'} | IMAGE_MIME_TYPES.keys()
# 文件头魔数：防止把其他文件改个图片扩展名混进来
IMAGE_SIGNATURES = {
    '.png': (b'\x89PNG\r\n\x1a\n',),
    '.jpg': (b'\xff\xd8\xff',),
    '.jpeg': (b'\xff\xd8\xff',),
    '.gif': (b'GIF87a', b'GIF89a'),
    '.webp': (b'RIFF',),
}


def chat_managed_path(storage_key):
    """Resolve a chat attachment strictly inside the chat attachment directory."""
    if not isinstance(storage_key, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}', storage_key):
        raise ValueError('附件缓存标识不正确')
    root = CHAT_FILES.resolve()
    path = (root / storage_key).resolve()
    if path.parent != root:
        raise ValueError('附件缓存路径不正确')
    return path


def valid_chat_filename(filename):
    return (isinstance(filename, str) and 0 < len(filename) <= 255
            and '/' not in filename and '\\' not in filename
            and not any(ord(char) < 32 for char in filename)
            and Path(filename).suffix.lower() in CHAT_EXTENSIONS)


def chat_file_kind(filename):
    """按扩展名返回附件分类：document / sheet / image，不在白名单返回 None。"""
    ext = Path(filename).suffix.lower()
    if ext in CHAT_DOC_EXTENSIONS:
        return 'document'
    if ext in CHAT_SHEET_EXTENSIONS:
        return 'sheet'
    if ext in CHAT_IMAGE_EXTENSIONS:
        return 'image'
    return None


def valid_image_bytes(filename, content):
    """用文件头魔数确认图片真实类型；webp 额外校验 WEBP 标记，防止改扩展名伪装。"""
    ext = Path(filename).suffix.lower()
    signatures = IMAGE_SIGNATURES.get(ext, ())
    if not any(content.startswith(sig) for sig in signatures):
        return False
    if ext == '.webp' and (len(content) < 12 or content[8:12] != b'WEBP'):
        return False
    return True


def attachment_metadata(value):
    if not isinstance(value, dict) or not valid_filename(value.get('filename')):
        raise ValueError('附件文件名不正确')
    checksum, size = value.get('sha256'), value.get('size')
    if not isinstance(checksum, str) or not re.fullmatch(r'[a-f0-9]{64}', checksum):
        raise ValueError('附件校验值不正确')
    if isinstance(size, bool) or not isinstance(size, int) or size < 1:
        raise ValueError('附件大小不正确')
    managed_path(value.get('storage_key'))
    return {key: value[key] for key in ('filename', 'storage_key', 'sha256', 'size')}


def load_manifest(path):
    """A missing optional manifest preserves the earlier text-only library."""
    if not path.is_file():
        return {'sources': [], 'attachments': []}
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if data.get('schema_version') != 1:
        raise ValueError('预置附件目录格式不正确')
    result = {}
    ids = set()
    for group in ('sources', 'attachments'):
        items = data.get(group, [])
        if not isinstance(items, list) or len(items) > 200:
            raise ValueError('预置附件目录数量不正确')
        result[group] = []
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get('source_id'), str) or not item['source_id']:
                raise ValueError('预置附件缺少来源标识')
            if item['source_id'] in ids:
                raise ValueError('预置附件来源重复')
            ids.add(item['source_id'])
            clean = attachment_metadata(item)
            clean['source_id'] = item['source_id']
            if group == 'attachments':
                if not isinstance(item.get('title'), str) or not item['title'].strip():
                    raise ValueError('预置附件缺少标题')
                clean['title'] = item['title']
                clean['notice'] = item.get('notice') or ATTACHMENT_NOTICE
            result[group].append(clean)
    return result


def original_metadata(material, parameters):
    try:
        if 'original_attachment' in parameters:
            return attachment_metadata(parameters['original_attachment'])
        if parameters.get('builtin'):
            return None
        return attachment_metadata({'filename': material.filename, 'storage_key': material.storage_key,
                                    'sha256': material.checksum, 'size': material.size})
    except (ValueError, OSError, RuntimeError):
        return None


def available_path(metadata, *, builtin=False):
    if metadata is None:
        return None
    try:
        path = managed_path(metadata['storage_key'])
        if path.is_file() and path.stat().st_size == metadata['size']:
            return path
        if (builtin and metadata['storage_key'] == 'shared-attachment-' + metadata['sha256']
                and valid_filename(metadata['filename'])):
            root = COURSE_ORIGINALS.resolve()
            path = (root / metadata['filename']).resolve()
            # A Git LFS pointer has a different size from the original attachment.
            if path.parent == root and path.is_file() and path.stat().st_size == metadata['size']:
                return path
    except (ValueError, OSError, RuntimeError):
        pass
    return None


def original_descriptor(material, parameters):
    metadata = original_metadata(material, parameters)
    if metadata is None:
        return None
    url = f'/api/v1/materials/{material.id}/original'
    return {'filename': metadata['filename'], 'size': metadata['size'],
            'available': available_path(metadata, builtin=parameters.get('builtin') is True) is not None, 'download_url': url,
            'preview_url': url + '?inline=true' if Path(metadata['filename']).suffix.lower() in INLINE_EXTENSIONS else None}


async def save_upload(file, path, limit):
    """Hash while writing bounded blocks; large scanned PDFs stay off the heap."""
    checksum, size = hashlib.sha256(), 0
    try:
        with path.open('xb') as output:
            while block := await file.read(1024 * 1024):
                size += len(block)
                if size > limit:
                    raise HTTPException(413, f'文件不能超过 {limit / 1024 / 1024:g} MB，请拆分上传')
                checksum.update(block)
                output.write(block)
        if not size:
            raise HTTPException(422, '文件为空')
        return checksum.hexdigest(), size
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

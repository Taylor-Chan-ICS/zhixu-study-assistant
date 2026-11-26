"""A: strict parsing and user-bound, short-lived previews. No database writes here."""
import csv
import io
import json
import time
import uuid
from pathlib import Path
from fastapi import HTTPException
from sqlalchemy import select
from .config import RUNTIME, MAX_UPLOAD_BYTES, MAX_QUESTIONS
from .models import KnowledgePoint

MAX_BYTES = MAX_UPLOAD_BYTES
PREVIEWS = RUNTIME / 'previews'
PREVIEWS.mkdir(exist_ok=True)
TYPES = {'single_choice', 'multiple_choice', 'true_false', 'short_answer', 'extended_answer', 'code'}

def normalize_rows(db, course_id, rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_QUESTIONS:
        raise HTTPException(422, f'题库必须含 1～{MAX_QUESTIONS} 道题')
    directory = list(db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id == course_id)).all())
    mapping = {s.casefold(): p.id for p in directory for s in [p.name, str(p.id)] + p.aliases}
    items, errors = [], []
    for index, row in enumerate(rows, 1):
        try:
            if not isinstance(row, dict):
                raise ValueError('每题必须是对象')
            allowed = {'question_type', 'stem', 'options', 'answer', 'explanation', 'knowledge_points'}
            if set(row) - allowed:
                raise ValueError('包含未知字段：' + ', '.join(map(str, set(row) - allowed)))
            kind, stem = row.get('question_type'), row.get('stem')
            if kind not in TYPES:
                raise ValueError('不支持的 question_type')
            if not isinstance(stem, str) or not stem.strip() or len(stem) > 12000:
                raise ValueError('stem 必须是 1～12000 字符的题干')
            options = row.get('options') or None
            if isinstance(options, str):
                options = json.loads(options)
            if kind in ('single_choice', 'multiple_choice'):
                if not isinstance(options, dict) or not 2 <= len(options) <= 10 or not all(isinstance(k, str) and k and isinstance(v, str) and v.strip() for k, v in options.items()):
                    raise ValueError('选择题 options 必须是含 2～10 个选项的 JSON 对象')
            elif options is not None:
                raise ValueError('非选择题无需 options')
            tags = row.get('knowledge_points') or []
            if isinstance(tags, str):
                tags = [s.strip() for s in tags.split('|') if s.strip()]
            if not isinstance(tags, list) or len(tags) > 40:
                raise ValueError('knowledge_points 应为数组或用 | 分隔的名称')
            tag_ids = []
            for tag in tags:
                if not isinstance(tag, (str, int)) or str(tag).casefold() not in mapping:
                    raise ValueError('未知知识点：' + str(tag))
                tag_ids.append(mapping[str(tag).casefold()])
            for key in ('answer', 'explanation'):
                if row.get(key) is not None and (not isinstance(row[key], str) or len(row[key]) > 20000):
                    raise ValueError(key + ' 必须是文本且不超过 20000 字符')
            if kind == 'code' and not (row.get('answer') or '').strip():
                raise ValueError('代码题需要提供参考代码，供 AI 批改')
            items.append(dict(question_type=kind, stem=stem.strip(), options=options,
                              answer=row.get('answer') or None, explanation=row.get('explanation') or None,
                              knowledge_point_ids=sorted(set(tag_ids))))
        except (ValueError, TypeError) as e:
            errors.append({'row': index, 'error': str(e)})
    return items, errors

def parse_upload(db, course_id, filename, content):
    if len(content) > MAX_BYTES:
        raise HTTPException(413, f'文件不能超过 {MAX_BYTES / 1024 / 1024:g} MB')
    try:
        text = content.decode('utf-8-sig')
        if filename.lower().endswith('.json'):
            rows = json.loads(text)
        elif filename.lower().endswith('.csv'):
            reader = csv.DictReader(io.StringIO(text), strict=True)
            if not reader.fieldnames or not {'question_type', 'stem'}.issubset(reader.fieldnames):
                raise ValueError('CSV 缺少 question_type 或 stem 列')
            if len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError('CSV 列名重复')
            rows = []
            for row in reader:
                rows.append(row)
                if len(rows) > MAX_QUESTIONS:
                    raise ValueError(f'题目数超过 {MAX_QUESTIONS}')
        else:
            raise ValueError('只支持 .csv 和 .json 文件')
    except (UnicodeError, ValueError, csv.Error, RecursionError) as e:
        raise HTTPException(422, '文件解析失败：' + str(e))
    return normalize_rows(db, course_id, rows)

def save_preview(user_id, course_id, filename, items):
    for p in PREVIEWS.glob('*.json'):
        try:
            if p.stat().st_mtime < time.time() - 900:
                p.unlink(missing_ok=True)
        except FileNotFoundError:
            pass
    token = uuid.uuid4().hex
    payload = dict(user_id=user_id, course_id=course_id, filename=Path(filename).name[:255],
                   expires=time.time() + 900, items=items)
    target = PREVIEWS / (token + '.json')
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
    target.chmod(0o600)
    return token

def load_preview(token, user_id):
    try:
        payload = json.loads((PREVIEWS / (token + '.json')).read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, '导入预览不存在或已过期，请重新上传')
    if payload['user_id'] != user_id:
        raise HTTPException(404, '导入预览不存在或已过期，请重新上传')
    if payload['expires'] < time.time():
        raise HTTPException(410, '导入预览已过期，请重新上传')
    return payload

import sqlite3
import logging
import uuid
from pathlib import Path
from typing import Optional, Literal, List
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from pypdf.errors import PdfReadError
from pydantic import Field, model_validator
from sqlalchemy import select, func, delete, update, or_
from sqlalchemy.orm import Session as DBSession, contains_eager
from sqlalchemy.dialects.postgresql import insert
from . import config, study, materials, material_preview, material_attachments as attachments
from . import office_queue, material_office_preview, material_table_preview, textbook
from .drafts import clear_submitted_draft
from .db import get_db
from . import grading
from .security import current_user
from .course_defaults import DEFAULT_COURSE_NAME
from .courses import add_preset_points, own_course, share_preset_contents, uses_preset_catalog
from .history import valid_tags
from .model_catalog import effective_model, model_mode
from .material_categories import CategoryChoice, infer_category
from .schemas import Input, Attempt, SearchArgs
from .models import (User, Course, Conversation, Message, Material, MaterialChunk, RemovedBuiltinMaterial,
    StudyTask, StudyTaskMaterial, KnowledgePoint, KnowledgeEvidence, KnowledgeEvidenceSource, MessageKnowledgePoint,
    QuestionKnowledgePoint, AssessmentQuestion, AssessmentQuestionTopic, AssessmentAttempt, now)

router=APIRouter(prefix='/api/v1')

class CourseInput(Input):
    name: str=Field(min_length=1,max_length=160)
    description: str=Field(default='',max_length=3000)

class MaterialRename(Input):
    display_name: str = Field(min_length=1, max_length=255)

class MaterialCategoryChange(Input):
    category: CategoryChoice

class QuizInput(SearchArgs):
    request_id: str=Field(min_length=8,max_length=80)
    basis: Literal['history','materials']='history'
    count: int=Field(default=5,ge=1,le=10)
    difficulty: Literal['基础','适中','进阶']='适中'
    question_type: Optional[Literal['single_choice','multiple_choice','true_false','short_answer','extended_answer','code']]=None

class RecommendedQuizInput(Input):
    request_id: str=Field(min_length=8,max_length=80)
    count: int=Field(default=5,ge=1,le=10)
    difficulty: Literal['基础','适中','进阶']='适中'
    topic_key: Optional[str]=Field(default=None,min_length=1,max_length=160)

class PointInput(Input):
    name: str=Field(min_length=1,max_length=100)
    chapter: str=Field(min_length=1,max_length=100)
    description: str=Field(min_length=1,max_length=3000)

class PointEdit(PointInput):
    merge_into: Optional[int]=Field(default=None,gt=0)


def task_data(t):
    result=t.result or {}
    parameters={key:value for key,value in (t.parameters or {}).items() if key not in {'original_attachment','recommendation_sources','recommendation_prior_stems'}}
    return dict(id=t.id,course_id=t.course_id,material_id=t.material_id,kind=t.kind,status=t.status,progress=t.progress,
        error=t.error,mode=t.mode,created_at=t.created_at,updated_at=t.updated_at,parameters=parameters,
        ai_model=(t.parameters or {}).get('ai_model') if t.mode!='local' else None,
        summaries=result.get('summaries',[]),covered_source_ids=result.get('covered_source_ids',[]),
        title=result.get('title'),question_count=result.get('question_count',0),requested_count=result.get('requested_count'),
        selected_sources=result.get('selected_sources',[]),available_source_count=result.get('available_source_count'),notice=result.get('notice'),
        recommendation=(t.parameters or {}).get('recommendation'))


def own_task(db,user,tid,*,lock=False):
    query=select(StudyTask).join(Course).where(StudyTask.id==tid,Course.user_id==user.id)
    row=db.scalar(query.with_for_update(of=StudyTask) if lock else query)
    if not row:raise HTTPException(404,'任务不存在')
    return row


def material_task(db, mid):
    return db.scalar(select(StudyTask).join(StudyTaskMaterial)
                     .where(StudyTaskMaterial.material_id == mid, StudyTask.kind == 'material')
                     .order_by(StudyTask.id.desc()).limit(1))


def book_outline_request_id(mid):
    return f'book-outline-{mid}'


def book_outline_task(db, cid, mid):
    return db.scalar(select(StudyTask).join(StudyTaskMaterial).where(
        StudyTask.course_id == cid, StudyTaskMaterial.material_id == mid,
        StudyTask.kind == 'book_outline', StudyTask.request_id == book_outline_request_id(mid)))


def book_notes_tasks(db, material):
    rows = db.scalars(select(StudyTask).join(StudyTaskMaterial).where(StudyTask.course_id == material.course_id,
                      StudyTaskMaterial.material_id == material.id, StudyTask.kind == 'book_notes')).all()
    return {row.parameters['chapter_index']: row for row in rows}


def course_textbook(db, cid, mid=None):
    latest = select(StudyTask.id).join(StudyTaskMaterial).where(
        StudyTaskMaterial.material_id == Material.id, StudyTask.kind == 'material')
    latest = latest.order_by(StudyTask.id.desc()).limit(1).correlate(Material).scalar_subquery()
    query = (select(Material, StudyTask.parameters).outerjoin(StudyTask, StudyTask.id == latest)
             .where(Material.course_id == cid).order_by(Material.id.desc()))
    if mid is not None:
        query = query.where(Material.id == mid)
    indexed_edition = None
    for material, parameters in db.execute(query.execution_options(populate_existing=True)):
        parameters = parameters or {}
        original = attachments.original_metadata(material, parameters)
        filename = original['filename'] if original else material.filename
        if (Path(filename).suffix.lower() in {'.pdf', '.docx'}
                and (effective_material_category(material, filename, parameters)[0] == 'textbook'
                     or material.checksum == textbook.CHECKSUM and material.category_source != 'manual')):
            path = attachments.available_path(original, builtin=parameters.get('builtin') is True)
            if path is not None:
                if not parameters.get('builtin'):
                    return material, filename, path
                if material.checksum == textbook.CHECKSUM:
                    indexed_edition = material, filename, path
    return indexed_edition


def notebook_textbook_outline(db, cid, *, preset, available):
    if available is None:
        return None
    material, filename, path = available
    task = book_outline_task(db, cid, material.id)
    is_pdf = Path(filename).suffix.lower() == '.pdf'
    entries = (task.result or {}).get('entries', []) if task and task.status == 'success' else []
    last_page = None
    if is_pdf and task and task.status == 'success':
        try:
            last_page = textbook.pdf_page_count(path, path.stat().st_mtime_ns)
        except (OSError, ValueError, KeyError, TypeError, PdfReadError, RecursionError):
            pass
    chapters = []
    if entries and is_pdf and not preset:
        notes = book_notes_tasks(db, material)
        for index in range(len(entries)):
            job = notes.get(index)
            result = (job.result or {}) if job else {}
            units = list(result.get('units', []))
            partial = result.get('current_unit', {})
            if partial.get('points'):
                units.append({'path': partial['path'], 'status': 'running', 'points': partial['points']})
            chapters.append({'path': str(index), 'status': job.status if job else 'ready',
                             'error': job.error if job else None,
                             'units': units})
    return {
        'material_id': material.id, 'title': material_filename(material, filename),
        'status': task.status if task else 'ready',
        'error': task.error if task else None,
        'entries': entries,
        'chapter_notes_enabled': bool(chapters and config.MODE != 'mock'),
        'chapters': chapters,
        'original_url': f'/api/v1/materials/{material.id}/original?inline=true' if is_pdf else None,
        'last_page': last_page,
        'task_id': task.id if task else None,
    }


def effective_material_category(m, filename, parameters):
    if m.category_source == 'manual':
        return m.category, 'manual', False
    fallback = infer_category(filename, parameters.get('source_kind'), m.display_name)
    if fallback == 'textbook':
        return fallback, m.category_source if m.category == fallback else 'rule', False
    return m.category or fallback, m.category_source, bool(m.classification_request_id)


def material_data(db,m):
    from .builtin_library import extraction_warnings
    t=material_task(db,m.id)
    parameters=(t.parameters or {}) if t else {}
    original=attachments.original_descriptor(m,parameters)
    attachment_only=bool(parameters.get('attachment_only'))
    original_name=original['filename'] if original else m.filename
    display_name=material_filename(m,original_name)
    category, category_source, classification_pending = effective_material_category(m,original_name,parameters)
    preview_url=None
    if original and original['available']:
        preview_url=original['preview_url'] or f'/api/v1/materials/{m.id}/preview'
    return dict(id=m.id,filename=attachments.filename_basename(m.filename),course_id=m.course_id,size=m.size,created_at=m.created_at,task=task_data(t) if t else None,
                display_name=display_name,original_file=original,attachment_only=attachment_only,preview_url=preview_url,
                category=category,category_source=category_source,classification_pending=classification_pending,
                text_file_url=f'/api/v1/materials/{m.id}/file' if parameters.get('builtin') and not attachment_only else None,
                extraction_warnings=extraction_warnings(m.filename) if t and t.mode=='local' else [])


def own_material(db,user,mid,*,lock=False):
    query=select(Material).join(Course).where(Material.id==mid,Course.user_id==user.id)
    row=db.scalar(query.with_for_update(of=Material) if lock else query)
    if not row:raise HTTPException(404,'资料不存在')
    return row


def lock_material_course(db, user, mid):
    cid = db.scalar(select(Course.id).join(Material).where(Course.user_id == user.id, Material.id == mid)
                    .with_for_update(of=Course))
    if cid is None:
        raise HTTPException(404, '资料不存在')
    return cid


def assign_material_category(db, material, category, parameters):
    original = attachments.original_metadata(material, parameters)
    filename = attachments.filename_basename(original['filename'] if original else material.filename)
    material.classification_request_id = None
    if category not in (None, 'auto'):
        material.category, material.category_source = category, 'manual'
        return
    fallback = infer_category(filename, parameters.get('source_kind'), material.display_name)
    material.category, material.category_source = fallback, 'rule'
    if category == 'auto' and fallback != 'textbook' and config.MODE != 'mock':
        request_id = 'classify-' + uuid.uuid4().hex
        study.create_task(db, material.course_id, 'classify', request_id,
                          {'filename': filename, 'attachment_only': bool(parameters.get('attachment_only'))},
                          material_id=material.id)
        material.classification_request_id = request_id


def named_material_filename(name: str, original_filename: str) -> str:
    suffix = Path(original_filename).suffix
    if not name.lower().endswith(suffix.lower()):
        name += suffix
    if not attachments.valid_filename(name) or not Path(name).stem.strip(' .'):
        if '/' in name or '\\' in name:
            raise HTTPException(422, '文件名不能包含 / 或 \\，请去掉文件夹路径')
        if len(name) > 255:
            raise HTTPException(422, '文件名加上扩展名最多 255 个字符')
        raise HTTPException(422, '请输入有效文件名，扩展名前需要有名称，且不能包含控制字符')
    return name


def set_material_display_name(material, name, parameters):
    original = attachments.original_metadata(material, parameters)
    filename = original['filename'] if original else material.filename
    basename = attachments.filename_basename(filename)
    # A dialog already open before the fix may still submit this material's old directory.
    old_directory = filename.removesuffix(basename)
    material.display_name = named_material_filename(name.removeprefix(old_directory), basename)


def material_filename(material, filename):
    """Apply the custom name with the suffix of the file being served."""
    if not material.display_name:
        return attachments.filename_basename(filename)
    name = Path(material.display_name)
    suffix = Path(filename).suffix
    if name.suffix.lower() == suffix.lower():
        return material.display_name
    return name.stem[:255 - len(suffix)] + suffix


@router.post('/courses',status_code=201)
def create_course(body:CourseInput,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    c=Course(user_id=user.id,**body.model_dump());db.add(c);db.flush()
    if c.name == DEFAULT_COURSE_NAME:
        add_preset_points(db, c)
    db.commit()
    return dict(id=c.id,name=c.name,description=c.description)

@router.get('/courses/{cid}')
def course_detail(cid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    c=own_course(db,user,cid)
    return dict(id=c.id,name=c.name,description=c.description)

@router.patch('/courses/{cid}')
def rename_course(cid:int,body:CourseInput,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    c=own_course(db,user,cid);c.name,c.description=body.name,body.description;db.commit()
    return dict(id=c.id,name=c.name,description=c.description)

@router.post('/courses/{cid}/materials',status_code=202)
async def upload_material(cid:int,file:UploadFile=File(...),attachment_only:bool=Form(False),
                          display_name:str=Form('',max_length=255),category:Optional[CategoryChoice]=Form(None),
                          user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    own_course(db,user,cid)
    filename=attachments.filename_basename(file.filename or '')
    supported=attachments.EXTENSIONS if attachment_only else materials.EXTENSIONS
    if not attachments.valid_filename(filename) or Path(filename).suffix.lower() not in supported:
        await file.close()
        detail='仅保存附件支持 PDF、PPT、PPTX、DOC、DOCX、TXT、Markdown、CSV、XLSX 和常见图片' if attachment_only else '提取正文支持 PDF、PPTX、DOCX、TXT、Markdown'
        raise HTTPException(422,detail+'，文件名最长255字符')
    name=display_name.strip()
    key=uuid.uuid4().hex
    path=attachments.managed_path(key)
    try:
        checksum,size=await attachments.save_upload(file,path,attachments.MAX_ATTACHMENT_BYTES if attachment_only else materials.MAX_BYTES)
        db.scalar(select(Course).where(Course.id==cid).with_for_update())
        old=db.scalar(select(Material).where(Material.course_id==cid,Material.checksum==checksum))
        if old:
            previous=material_task(db,old.id)
            parameters=(previous.parameters or {}) if previous else {}
            if name:
                set_material_display_name(old,name,parameters)
            if not attachment_only and parameters.get('attachment_only'):
                # A later extraction request upgrades an ordinary saved attachment,
                # while retaining its material ID, original file and checksum.
                cached=attachments.available_path(attachments.original_metadata(old,parameters))
                if (Path(old.filename).suffix.lower() not in materials.EXTENSIONS
                        or cached is None or cached!=attachments.managed_path(old.storage_key)):
                    raise HTTPException(409,'该附件暂不能直接整理，请转换为可提取文字的 PDF、PPTX、DOCX 或文本文件后再上传')
                study.create_task(db,cid,'material','material-'+key,material_id=old.id)
                parameters = {**parameters, 'attachment_only': False}
            if (category is not None and old.category_source != 'manual'
                    and (category != 'auto' or (old.category_source != 'ai' and not old.classification_request_id))):
                assign_material_category(db,old,category,parameters)
            study.resume_material_knowledge(db, cid)
            path.unlink(missing_ok=True)
            db.commit()
            return material_data(db,old)
        m=Material(course_id=cid,filename=filename,storage_key=key,checksum=checksum,size=size,
                   display_name=named_material_filename(name,filename) if name else None)
        db.add(m);db.flush()
        if attachment_only:
            metadata={'filename':filename,'storage_key':key,'sha256':checksum,'size':size}
            db.add(StudyTask(course_id=cid,material_id=m.id,kind='material',request_id='material-'+key,
                             status='success',progress=100,mode='local',
                             parameters={'attachment_only':True,'original_attachment':metadata},
                             result={'summaries':[attachments.ATTACHMENT_NOTICE],'covered_source_ids':[],
                                     'notice':attachments.ATTACHMENT_NOTICE}))
        else:
            study.create_task(db,cid,'material','material-'+key,material_id=m.id)
        assign_material_category(db,m,category,{'attachment_only':attachment_only})
        db.commit()
    except BaseException:
        db.rollback();path.unlink(missing_ok=True);raise
    return material_data(db,m)

@router.post('/courses/{cid}/builtin-library')
def initialize_builtin_library(cid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    from .builtin_library import install_library
    result=install_library(db,own_course(db,user,cid))
    db.commit()
    return result

@router.get('/courses/{cid}/materials')
def list_materials(cid:int,page:int=Query(1,ge=1),user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    own_course(db,user,cid)
    q=select(Material).where(Material.course_id==cid)
    total=db.scalar(select(func.count()).select_from(q.subquery()))
    return dict(items=[material_data(db,m) for m in db.scalars(q.order_by(Material.id.desc()).offset((page-1)*20).limit(20))],total=total,page=page,page_size=20)

@router.get('/materials/{mid}')
def material_detail(mid:int,page:int=Query(1,ge=1),user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    m=own_material(db,user,mid)
    result=material_data(db,m)
    result['chunks']=[dict(id=c.id,location=c.location,content=c.content) for c in db.scalars(select(MaterialChunk).where(MaterialChunk.material_id==mid).order_by(MaterialChunk.position).offset((page-1)*20).limit(20))]
    result['page']=page
    result['total']=db.scalar(select(func.count()).select_from(MaterialChunk).where(MaterialChunk.material_id==mid))
    return result

@router.patch('/materials/{mid}')
def rename_material(mid:int,body:MaterialRename,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    cid = lock_material_course(db, user, mid)
    m=own_material(db,user,mid,lock=True)
    task=material_task(db,mid)
    parameters=(task.parameters or {}) if task else {}
    set_material_display_name(m,body.display_name,parameters)
    study.resume_material_knowledge(db, cid)
    db.commit()
    return material_data(db,m)

@router.patch('/materials/{mid}/category')
def change_material_category(mid:int,body:MaterialCategoryChange,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    cid = lock_material_course(db,user,mid)
    m=own_material(db,user,mid,lock=True)
    if body.category != 'auto' or not m.classification_request_id:
        task=material_task(db,mid)
        assign_material_category(db,m,body.category,(task.parameters or {}) if task else {})
        study.resume_material_knowledge(db, cid)
        db.commit()
    return material_data(db,m)


@router.post('/materials/{mid}/textbook-outline', status_code=202)
def request_textbook_outline(mid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    cid = lock_material_course(db, user, mid)
    if course_textbook(db, cid, mid) is None:
        raise HTTPException(409, '请选择有可用 PDF 或 DOCX 原件的上传教材')
    request_id = book_outline_request_id(mid)
    task = db.scalar(select(StudyTask).where(StudyTask.course_id == cid, StudyTask.request_id == request_id)
                     .with_for_update())
    if task is None:
        task = study.create_task(db, cid, 'book_outline', request_id, material_id=mid)
    elif task.status == 'failed':
        task.mode, task.status, task.progress, task.error, task.result = model_mode(user.ai_model), 'pending', 0, None, {}
        task.parameters = {'ai_model': effective_model(user.ai_model)}
        task.updated_at = now()
    db.commit()
    return task_data(task)


@router.post('/materials/{mid}/textbook-notes', status_code=202)
def request_textbook_notes(mid: int, retry_failed: bool = True, user: User = Depends(current_user),
                           db: DBSession = Depends(get_db)):
    cid = lock_material_course(db, user, mid)
    if uses_preset_catalog(db, cid):
        raise HTTPException(409, study.PRESET_NOTES_NOTICE)
    selection = course_textbook(db, cid, mid)
    outline = book_outline_task(db, cid, mid)
    if selection is None or Path(selection[1]).suffix.lower() != '.pdf':
        raise HTTPException(409, '请选择有可用 PDF 原件的上传教材')
    if not outline or outline.status != 'success' or not outline.result.get('entries'):
        raise HTTPException(409, '请先读取教材目录')
    if config.MODE == 'mock':
        raise HTTPException(409, '请连接在线 AI 后整理教材')
    existing = book_notes_tasks(db, selection[0])
    for index in range(len(outline.result['entries'])):
        task = existing.get(index)
        if task is None:
            study.create_task(db, cid, 'book_notes', f'book-notes-{mid}-{index}',
                              parameters={'chapter_index': index}, material_id=mid)
        elif task.status == 'failed' and retry_failed:
            task.mode, task.status, task.error, task.token = model_mode(user.ai_model), 'pending', None, None
            task.parameters = {**task.parameters, 'ai_model': effective_model(user.ai_model)}
            task.updated_at = now()
    db.commit()
    return {'material_id': mid, 'chapters': len(outline.result['entries'])}


@router.get('/materials/{mid}/textbook-outline/page')
def textbook_outline_page(mid: int, page: int = Query(ge=1), user: User = Depends(current_user),
                          db: DBSession = Depends(get_db)):
    material = own_material(db, user, mid)
    task = book_outline_task(db, material.course_id, mid)
    if task is None or task.status != 'success':
        raise HTTPException(404, '教材原页不可用')
    available = course_textbook(db, material.course_id, mid)
    if available is None or Path(available[1]).suffix.lower() != '.pdf':
        raise HTTPException(404, '教材原页不可用')
    path = available[2]
    try:
        modified_ns = path.stat().st_mtime_ns
        if page > textbook.pdf_page_count(path, modified_ns):
            raise HTTPException(404, '教材页码超出范围')
        image = textbook.outline_page_image(path, modified_ns, page)
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, PdfReadError,
            RecursionError) as exc:
        raise HTTPException(422, '无法显示教材原页，请打开教材 PDF') from exc
    return Response(image, media_type='image/jpeg', headers={'Cache-Control': 'private, no-store'})


@router.delete('/materials/{mid}', status_code=204)
def delete_material(mid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    # Upload, preset installation and material finalization take the same course lock first.
    cid = lock_material_course(db, user, mid)
    material = own_material(db, user, mid, lock=True)
    tasks = db.execute(select(StudyTask.id, StudyTask.parameters).join(StudyTaskMaterial)
                       .where(StudyTaskMaterial.material_id == mid,
                              StudyTask.kind.in_(('material', 'classify', 'book_outline', 'book_notes')))
                       .with_for_update(of=StudyTask)).all()
    task_ids = [task.id for task in tasks]
    for _, parameters in tasks:
        if parameters.get('builtin') and parameters.get('source_id'):
            db.execute(insert(RemovedBuiltinMaterial).values(course_id=cid, source_id=parameters['source_id'])
                       .on_conflict_do_nothing())
    chunks = select(MaterialChunk.id).where(MaterialChunk.material_id == mid)
    db.execute(delete(KnowledgeEvidenceSource).where(or_(KnowledgeEvidenceSource.chunk_id.in_(chunks),
                                                         KnowledgeEvidenceSource.task_id.in_(task_ids))))
    db.execute(delete(StudyTask).where(StudyTask.id.in_(task_ids)))
    # Keep past quizzes and their answers if a legacy task points directly to this material.
    linked_tasks = select(StudyTaskMaterial.task_id).where(StudyTaskMaterial.material_id == mid)
    db.execute(update(StudyTask).where(StudyTask.id.in_(linked_tasks)).values(updated_at=now()))
    db.execute(delete(StudyTaskMaterial).where(StudyTaskMaterial.material_id == mid))
    db.delete(material)
    db.flush()
    study.resume_material_knowledge(db, cid)
    with attachments.remove_owned_file(material.storage_key):
        db.commit()
    try:
        office_queue.forget(mid)
    except (OSError, sqlite3.Error):
        logging.getLogger(__name__).exception('Preview cleanup failed for material %s', mid)
    return Response(status_code=204)

@router.get('/materials/{mid}/file')
def material_file(mid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    m=own_material(db,user,mid)
    task=material_task(db,mid)
    parameters=(task.parameters or {}) if task else {}
    if parameters.get('attachment_only'):
        metadata=attachments.original_metadata(m,parameters)
        path=attachments.available_path(metadata,builtin=parameters.get('builtin') is True)
        if path is None:raise HTTPException(404,'原文件不可用')
        return FileResponse(path,filename=material_filename(m,metadata['filename']),
                            media_type=attachments.MIME_TYPES[Path(metadata['filename']).suffix.lower()])
    try:path=attachments.managed_path(m.storage_key)
    except (ValueError,OSError,RuntimeError):raise HTTPException(404,'原文件不可用')
    if not path.is_file():raise HTTPException(404,'原文件不可用')
    return FileResponse(path,filename=material_filename(m,m.filename),media_type='application/octet-stream')

@router.get('/materials/{mid}/original')
def original_file(mid:int,inline:bool=Query(False),user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    m=own_material(db,user,mid)
    task=material_task(db,mid)
    parameters=(task.parameters or {}) if task else {}
    metadata=attachments.original_metadata(m,parameters)
    path=attachments.available_path(metadata,builtin=parameters.get('builtin') is True)
    if path is None:raise HTTPException(404,'原文件附件不可用')
    suffix=Path(metadata['filename']).suffix.lower()
    if inline and suffix in attachments.IMAGE_MIME_TYPES:
        with path.open('rb') as source:
            if not attachments.valid_image_bytes(metadata['filename'], source.read(16)):
                raise HTTPException(422,'图片内容与扩展名不符或文件已损坏')
    return FileResponse(path,filename=material_filename(m,metadata['filename']),media_type=attachments.MIME_TYPES[suffix],
                        content_disposition_type='inline' if inline and suffix in attachments.INLINE_EXTENSIONS else 'attachment')

@router.get('/materials/{mid}/preview', response_class=HTMLResponse)
def preview_material(mid: int, file: bool = Query(False), prepare: bool = Query(False), user: User = Depends(current_user),
                     db: DBSession = Depends(get_db)):
    material = own_material(db, user, mid)
    task = material_task(db, mid)
    parameters = task.parameters or {} if task else {}
    metadata = attachments.original_metadata(material, parameters)
    path = attachments.available_path(metadata, builtin=parameters.get('builtin') is True)
    filename = metadata['filename'] if metadata else material.filename
    display_name = material_filename(material, filename)
    if path is None:
        return material_preview.preview_error(display_name, '文件暂不可用。', status_code=404)
    suffix = Path(filename).suffix.lower()
    download_url = f'/api/v1/materials/{mid}/original'
    if suffix in attachments.INLINE_EXTENSIONS:
        return RedirectResponse(download_url + '?inline=true')
    if suffix in material_table_preview.SHEET_EXTENSIONS:
        return material_table_preview.render(path, display_name, download_url)
    if suffix in material_preview.TEXT_EXTENSIONS:
        return material_preview.render_text(path, display_name, download_url)
    if suffix in material_office_preview.OFFICE_EXTENSIONS:
        pdf = material_office_preview.cache_target(filename, metadata['sha256'])
        if (file or prepare or suffix != '.pptx') and material_office_preview.is_pdf(pdf):
            if prepare:
                return Response(status_code=204)
            return FileResponse(pdf, filename=Path(display_name).stem + '.pdf', media_type='application/pdf',
                                content_disposition_type='inline', headers={'Cache-Control': 'private, no-store',
                                'Content-Security-Policy': "default-src 'none'; frame-ancestors 'self'"})
        if file or prepare:
            return material_preview.preview_error(display_name, '预览尚未就绪，请重新打开课件。', download_url, status_code=409)
        return material_preview.office_reader(display_name, mid, download_url, slides=suffix == '.pptx')
    return material_preview.preview_error(display_name, '该文件类型无法在线打开。', download_url, status_code=415)


@router.post('/materials/{mid}/preview/status')
def office_preview_status(mid: int, retry: bool = False, user: User = Depends(current_user),
                          db: DBSession = Depends(get_db)):
    material = own_material(db, user, mid, lock=True)
    task = material_task(db, mid)
    parameters = task.parameters or {} if task else {}
    metadata = attachments.original_metadata(material, parameters)
    path = attachments.available_path(metadata, builtin=parameters.get('builtin') is True)
    if path is None:
        raise HTTPException(404, '原文件已移除或暂不可用。')
    try:
        result = office_queue.request(mid, path, metadata['filename'], metadata['sha256'], retry=retry)
    except material_office_preview.PreviewError as exc:
        raise HTTPException(exc.status_code, str(exc))
    except (OSError, sqlite3.Error):
        raise HTTPException(503, '无法读取预览任务，请稍后重试。')
    return result


@router.get('/study-tasks/{tid}')
def get_task(tid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    return task_data(own_task(db,user,tid))

@router.post('/study-tasks/{tid}/retry',status_code=202)
def retry_task(tid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    t=own_task(db,user,tid,lock=True)
    if t.kind=='memory':raise HTTPException(410,study.RETIRED_MEMORY)
    if t.kind=='classify':raise HTTPException(409,'请从资料分类操作重新归档')
    if t.kind in ('book_outline','book_notes'):raise HTTPException(409,'请在教材目录中重试整理')
    if t.status=='running' and t.updated_at>now()-timedelta(seconds=study.LEASE):
        raise HTTPException(409,'任务仍在处理，请稍后刷新')
    if t.status=='success':return task_data(t)
    if t.mode != model_mode(user.ai_model) or (t.parameters or {}).get('ai_model') != effective_model(user.ai_model):
        t.mode = model_mode(user.ai_model)
        t.result, t.progress = {}, 0
        t.parameters = {**(t.parameters or {}), 'ai_model': effective_model(user.ai_model)}
    t.status,t.token,t.error,t.updated_at='pending',None,None,now();db.commit()
    return task_data(t)


def make_quiz_job(db,user,cid,body):
    own_course(db,user,cid)
    valid_tags(db,cid,body.knowledge_point_ids)
    if body.start_time and body.end_time and body.start_time>=body.end_time:
        raise HTTPException(422,'开始时间必须早于结束时间')
    params=body.model_dump(mode='json',exclude={'request_id','limit'})
    if params.get('question_type') is None:
        params.pop('question_type', None)
    if params.get('basis')=='materials' and (body.knowledge_point_ids or body.start_time or body.end_time):
        raise HTTPException(422,'课件出题不使用聊天时间/知识点筛选，请清空筛选后重试')
    # Preserve the cutoff across repeated requests even if new messages have arrived.
    old=db.scalar(select(StudyTask).where(StudyTask.course_id==cid,StudyTask.request_id==body.request_id))
    cutoff=(old.parameters.get('cutoff_id') if old else None)
    if cutoff is None:
        cutoff=db.scalar(select(func.max(Message.id)).join(Conversation).where(Conversation.course_id==cid,Message.status=='success')) or 0
    params['cutoff_id']=cutoff
    task=study.create_task(db,cid,'quiz',body.request_id,params);db.commit()
    return task_data(task)

@router.post('/courses/{cid}/memory',deprecated=True)
def organize_memory(cid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    own_course(db,user,cid)
    raise HTTPException(410,study.RETIRED_MEMORY)

@router.post('/courses/{cid}/assessments',status_code=202)
def create_assessment(cid:int,body:QuizInput,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    return make_quiz_job(db,user,cid,body)

@router.get('/courses/{cid}/recommendations')
def recommendations(cid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    from .recommendations import performance_summary
    return performance_summary(db,user,cid)

@router.post('/courses/{cid}/recommended-assessments',status_code=202)
def create_recommended_assessment(cid:int,body:RecommendedQuizInput,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    from .recommendation_service import create_recommended_task
    task=create_recommended_task(db,user,cid,body)
    db.commit()
    return task_data(task)

@router.get('/courses/{cid}/assessments')
def assessments(cid:int,page:int=Query(1,ge=1),user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    own_course(db,user,cid)
    q=select(StudyTask).where(StudyTask.course_id==cid,StudyTask.kind=='quiz')
    total=db.scalar(select(func.count()).select_from(q.subquery()))
    return dict(items=[task_data(t) for t in db.scalars(q.order_by(StudyTask.id.desc()).offset((page-1)*20).limit(20))],total=total,page=page,page_size=20)

@router.get('/courses/{cid}/notebook')
def notebook(cid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    """Return the knowledge notebook and its active `knowledge_source`."""
    own_course(db,user,cid)
    points=db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id==cid).order_by(KnowledgePoint.catalog_number, KnowledgePoint.id)).all()
    evidence=db.scalars(select(KnowledgeEvidence).join(KnowledgePoint).where(KnowledgePoint.course_id==cid).order_by(KnowledgeEvidence.id)).all()
    preset = any(point.catalog_number is not None for point in points)
    book = course_textbook(db, cid)
    textbook_first = book is not None and not preset
    book_task_ids = set()
    if preset:
        points = [point for point in points if point.catalog_number is not None]
    elif textbook_first:
        # PDF chapters have their own notes. A DOCX can use its extracted paragraphs.
        if Path(book[1]).suffix.lower() == '.docx':
            book_task_ids = set(db.scalars(select(StudyTask.id).where(
                StudyTask.course_id == cid, StudyTask.material_id == book[0].id, StudyTask.kind == 'material')))
        supported_ids = {row.knowledge_point_id for row in evidence if row.task_id in book_task_ids}
        points = [point for point in points if point.manually_edited or point.id in supported_ids]
    elif any(point.textbook_generated for point in points):
        from .course_knowledge import active_points
        points = active_points(db, cid, points)
    visible_ids = {point.id for point in points}
    keywords={}
    counts = {}
    for e in evidence:
        if e.knowledge_point_id not in visible_ids:
            continue
        counts[e.knowledge_point_id] = counts.get(e.knowledge_point_id, 0) + 1
        if textbook_first and e.task_id not in book_task_ids:
            continue
        for word in e.keywords:
            keywords.setdefault(word,set()).add(e.knowledge_point_id)
    tasks=db.execute(select(StudyTask,Material.display_name,Material.filename)
                     .outerjoin(StudyTask.material_link).outerjoin(Material, Material.id == StudyTaskMaterial.material_id)
                     .options(contains_eager(StudyTask.material_link))
                     .where(StudyTask.course_id==cid,StudyTask.kind=='material')
                     .order_by(StudyTask.id.desc()).limit(40)).all()
    return dict(points=[dict(id=p.id,name=p.name,chapter=p.chapter,description=p.description,catalog_number=p.catalog_number,manually_edited=p.manually_edited,
                    evidence_count=counts.get(p.id, 0)) for p in points],
        keywords=[dict(name=k,knowledge_point_ids=sorted(v)) for k,v in keywords.items()],
        knowledge_source='preset' if preset else 'textbook' if textbook_first else 'materials',
        textbook_outline=notebook_textbook_outline(db, cid, preset=preset, available=book),
        tasks=[dict(task_data(t),material_name=display_name or attachments.filename_basename(filename or ''))
               for t,display_name,filename in tasks])

@router.post('/courses/{cid}/knowledge-points',status_code=201)
def add_point(cid:int,body:PointInput,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    course=db.scalar(select(Course).where(Course.id==cid,Course.user_id==user.id).with_for_update())
    if not course:
        raise HTTPException(404,'课程不存在')
    points=db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id==cid)).all()
    if any(p.catalog_number is not None for p in points):
        raise HTTPException(409,'预置知识点由课程清单维护')
    for point in points:
        if body.name.casefold() in {name.casefold() for name in [point.name,*point.aliases]}:
            raise HTTPException(409,'已有知识点使用该名称或别名：'+point.name)
    point=KnowledgePoint(course_id=cid,**body.model_dump(),aliases=[],manually_edited=True)
    db.add(point)
    db.commit()
    return dict(id=point.id,name=point.name)

@router.get('/knowledge-points/{pid}/sources')
def point_sources(pid:int,page:int=Query(1,ge=1),user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    p=db.get(KnowledgePoint,pid)
    if not p:raise HTTPException(404,'知识点不存在')
    own_course(db,user,p.course_id)
    q=select(KnowledgeEvidence).where(KnowledgeEvidence.knowledge_point_id==pid)
    items=[]
    for e in db.scalars(q.order_by(KnowledgeEvidence.id.desc()).offset((page-1)*20).limit(20)):
        chunk=db.get(MaterialChunk,e.chunk_id) if e.chunk_id else None
        message=db.get(Message,e.message_id) if e.message_id else None
        task = db.get(StudyTask, e.task_id) if chunk is None and message is None else None
        location = chunk.location if chunk else '历史消息快照'
        if task is not None and task.kind == 'book_notes':
            location = '教材知识卡片'
        items.append(dict(id=e.id,task_id=e.task_id,message_id=e.message_id,conversation_id=message.conversation_id if message else None,
            material_id=chunk.material_id if chunk else None,location=location,
            content=e.source_snapshot,keywords=e.keywords))
    return dict(items=items,page=page,page_size=20,total=db.scalar(select(func.count()).select_from(q.subquery())))

def owned_textbook(db, user, pid):
    point = db.scalar(select(KnowledgePoint).join(Course).where(
        KnowledgePoint.id == pid, Course.user_id == user.id))
    if point is None:
        raise HTTPException(404, '知识点不存在')
    reference = textbook.reference(point)
    if reference is None:
        raise HTTPException(404, '这个知识点暂无教材对应页')
    match = db.execute(select(Material, StudyTask).select_from(Material)
                       .join(StudyTaskMaterial, StudyTaskMaterial.material_id == Material.id)
                       .join(StudyTask, StudyTask.id == StudyTaskMaterial.task_id)
                       .where(Material.course_id == point.course_id, Material.checksum == textbook.CHECKSUM,
                              StudyTask.course_id == point.course_id, StudyTask.kind == 'material',
                              StudyTask.parameters['source_id'].astext == textbook.SOURCE_ID,
                              StudyTask.parameters['builtin'].astext == 'true')
                       .order_by(StudyTask.id.desc()).limit(1)).first()
    if match is None:
        return reference, None, None
    material, task = match
    metadata = attachments.original_metadata(material, task.parameters)
    path = attachments.available_path(metadata, builtin=True) if metadata and metadata['sha256'] == textbook.CHECKSUM else None
    return reference, material.id, path


@router.get('/knowledge-points/{pid}/textbook')
def point_textbook(pid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    reference, material_id, path = owned_textbook(db, user, pid)
    original_url = (f'/api/v1/materials/{material_id}/original?inline=true#page={reference["pdf_page"]}'
                    if path is not None else None)
    return {**reference, 'original_url': original_url, 'available': path is not None}


@router.get('/knowledge-points/{pid}/textbook/page')
def point_textbook_page(pid: int, page: int = Query(ge=1), user: User = Depends(current_user),
                        db: DBSession = Depends(get_db)):
    reference, _, path = owned_textbook(db, user, pid)
    if path is None or not reference['printed_page'] <= page <= reference['last_preview_page']:
        raise HTTPException(404, '教材原页不可用')
    try:
        image = textbook.page_image(path, path.stat().st_mtime_ns, page + textbook.PAGE_OFFSET)
    except (OSError, ValueError, KeyError, IndexError, PdfReadError) as exc:
        raise HTTPException(422, '无法显示教材原页，请打开教材 PDF') from exc
    return Response(image, media_type='image/jpeg', headers={'Cache-Control': 'private, no-store'})


@router.patch('/knowledge-points/{pid}')
def edit_point(pid:int,body:PointEdit,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    p=db.get(KnowledgePoint,pid)
    if not p:raise HTTPException(404,'知识点不存在')
    own_course(db,user,p.course_id)
    db.scalar(select(Course).where(Course.id==p.course_id).with_for_update())
    if p.catalog_number is not None:
        raise HTTPException(409,'预置知识点由课程清单维护')
    if body.merge_into:
        target=db.get(KnowledgePoint,body.merge_into)
        if not target or target.course_id!=p.course_id or target.id==p.id:raise HTTPException(422,'合并目标必须是同课程的其他知识点')
        for model,key in [(MessageKnowledgePoint,'message_id'),(QuestionKnowledgePoint,'question_id')]:
            rows=db.scalars(select(model).where(model.knowledge_point_id==p.id)).all()
            for row in rows:
                db.execute(insert(model).values(**{key:getattr(row,key),'knowledge_point_id':target.id,'source':row.source}).on_conflict_do_nothing())
            db.execute(delete(model).where(model.knowledge_point_id==p.id))
        db.execute(update(KnowledgeEvidence).where(KnowledgeEvidence.knowledge_point_id==p.id).values(knowledge_point_id=target.id))
        db.execute(update(AssessmentQuestionTopic).where(
            AssessmentQuestionTopic.knowledge_point_id == p.id).values(knowledge_point_id=target.id))
        aliases = list(dict.fromkeys(target.aliases + [p.name] + p.aliases))
        if target.catalog_number is None:
            target.aliases = aliases
        else:
            # Preserve course-specific aliases without modifying a template shared by other courses.
            target.preset_content_id, = share_preset_contents(db, [dict(
                chapter=target.chapter, aliases=aliases, description=target.description)])
        target.manually_edited=True;db.delete(p);db.commit()
        return dict(id=target.id,name=target.name)
    if p.name != body.name:
        p.aliases=list(dict.fromkeys(p.aliases+[p.name]))
    p.name,p.chapter,p.description,p.manually_edited=body.name,body.chapter,body.description,True
    db.commit();return dict(id=p.id,name=p.name)

@router.get('/assessments/{tid}/questions')
def assessment_questions(tid:int,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    task=own_task(db,user,tid)
    if task.kind!='quiz':raise HTTPException(404,'考察不存在')
    items=[]
    for q in db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.task_id==tid).order_by(AssessmentQuestion.position)):
        attempts=db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.question_id==q.id)
                           .order_by(AssessmentAttempt.answered_at,AssessmentAttempt.id)).all()
        row=dict(id=q.id,position=q.position,draft=q.practice_draft,question_type=q.question_type,stem=q.stem,options=q.options,knowledge_points=q.knowledge_points,
            attempts=[dict(id=a.id,submitted_answer=a.submitted_answer,is_correct=a.is_correct,
                           grading=grading.display_grading(a),answered_at=a.answered_at) for a in attempts])
        if attempts:
            row.update(answer=q.answer,explanation=q.explanation,sources=q.sources)
        else:
            row['source_count']=len(q.sources)
        items.append(row)
    return dict(task=task_data(task),items=items)

@router.post('/assessment-questions/{qid}/attempts',status_code=201)
def submit_assessment(qid:int,body:Attempt,user:User=Depends(current_user),db:DBSession=Depends(get_db)):
    return save_assessment(db, user, qid, body.submitted_answer, body.request_id, draft_revision=body.draft_revision)


@router.post('/assessment-questions/{qid}/attachment-attempts', status_code=201)
def submit_assessment_attachment(qid:int, request_id:str=Form(..., min_length=8, max_length=80),
        submitted_answer:str=Form('', max_length=12000), attachment:UploadFile=File(...), draft_revision: Optional[str] = Form(None, max_length=40),
        user:User=Depends(current_user), db:DBSession=Depends(get_db)):
    return save_assessment(db, user, qid, submitted_answer, request_id, grading.read_attachment(attachment), draft_revision=draft_revision)


def stored_assessment_attempt(db, qid, request_id, answer, attachment):
    old = db.scalar(select(AssessmentAttempt).where(
        AssessmentAttempt.question_id == qid, AssessmentAttempt.request_id == request_id))
    if old and (old.submitted_answer != answer
                or (old.grading or {}).get('attachment') != (attachment[0] if attachment else None)):
        raise HTTPException(409, '相同请求标识不能用于不同作答')
    return old


def save_assessment(db, user, qid, answer, request_id, attachment=None, draft_revision=None):
    q = db.get(AssessmentQuestion, qid)
    if not q:
        raise HTTPException(404, '题目不存在')
    task = own_task(db, user, q.task_id)
    if attachment is None and q.question_type != 'code':
        answer = answer.strip()
    a = stored_assessment_attempt(db, qid, request_id, answer, attachment)
    if a is None:
        if attachment and q.question_type not in grading.ATTACHMENT_TYPES:
            raise HTTPException(422, '仅简答题和综合题支持作答附件')
        if q.question_type == 'single_choice' and answer not in (q.options or {}):
            raise HTTPException(422, '请选择有效选项')
        if q.question_type == 'multiple_choice' and not grading.choice_keys(answer, q.options, multiple=True):
            raise HTTPException(422, '请选择有效选项')
        if q.question_type == 'true_false' and answer not in ('正确', '错误'):
            raise HTTPException(422, '请选择正确或错误')
        submitted_revision = (q.practice_draft or {}).get('revision') if draft_revision is None else draft_revision
        answered_at = now()
        # Waiting for the model needs neither a transaction nor a row lock.
        db.commit()
        correct, feedback = grading.grade(user, q, answer, attachment, offline=task.mode == 'mock')
        own_task(db, user, q.task_id)
        if not db.scalar(select(AssessmentQuestion.id).where(
                AssessmentQuestion.id == qid, AssessmentQuestion.task_id == q.task_id).with_for_update()):
            raise HTTPException(404, '题目不存在')
        statement = insert(AssessmentAttempt).values(question_id=qid, submitted_answer=answer,
            request_id=request_id, is_correct=correct, grading=feedback, answered_at=answered_at).on_conflict_do_nothing(
            index_elements=['question_id', 'request_id']).returning(AssessmentAttempt)
        a = db.scalar(statement)
        if a is None:
            a = stored_assessment_attempt(db, qid, request_id, answer, attachment)
        else:
            clear_submitted_draft(db, AssessmentQuestion, qid, submitted_revision)
        db.commit()
    return dict(id=a.id, is_correct=a.is_correct, grading=grading.display_grading(a), submitted_answer=a.submitted_answer,
                answer=q.answer, explanation=q.explanation, sources=q.sources)

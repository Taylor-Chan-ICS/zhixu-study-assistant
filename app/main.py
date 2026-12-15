import json
import logging
import re
import uuid
from types import SimpleNamespace
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional, List
from urllib.parse import quote, urlparse
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.openapi.utils import get_openapi
from sqlalchemy import select, func, delete, update, or_, and_, literal, case, union_all
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession, contains_eager
from . import config, ai, chat_stream, course_knowledge, imports, study, material_attachments, diagrams, question_topics, grading, question_pdf
from .admission import ApiAdmission
from .growth import router as growth_router
from .study_api import router as study_router
from .ai_status import router as ai_status_router
from .pwa import router as pwa_router
from .drafts import clear_submitted_draft, router as draft_router
from .db import Session as DatabaseSession, get_db
from .models import (User, Course, Conversation, Message, KnowledgePoint, MessageKnowledgePoint,
                     MessageReference, Question, QuestionBank, QuestionBankImport, QuestionKnowledgePoint,
                     AnswerAttempt, AssessmentQuestion, AssessmentQuestionTopic, AssessmentAttempt, StudyTask, ChatAttachment, now)
from .schemas import AIAnswer, Login, Register, Preference, NewConversation, SendMessage, Tags, ConfirmImport, Attempt, SearchArgs, QuestionExport, QuestionPDF
from .security import current_user, signer, verify_password, hash_password
from .history import history_excerpt, history_excerpt_pattern, history_keyword_plan, history_query, valid_tags
from .courses import own_course, ensure_default_course, uses_preset_catalog
from .model_catalog import effective_model, model_mode, validate_model_selection

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    import os
    import subprocess
    import sys
    # Linux deployment runs the worker in its own resource-limited systemd unit.
    office_process = None
    if sys.platform != 'linux' and os.getenv('OFFICE_WORKER', 'auto') == 'auto' and os.getenv('STUDY_WORKER') != 'false':
        office_process = subprocess.Popen([sys.executable, '-m', 'app.office_queue'], cwd=config.ROOT)
    stop = study.start_worker() if os.getenv('STUDY_WORKER', 'true').lower() == 'true' else None
    try:
        yield
    finally:
        if stop:
            stop.set()
        if office_process and office_process.poll() is None:
            office_process.terminate()
            office_process.wait(timeout=10)

app = FastAPI(title='知序 · 个人学习助手', version='0.2.0', description='自建课程、课件知识整理、学习记忆与历史考察。', lifespan=lifespan)
API = '/api/v1'
app.add_middleware(ApiAdmission)
app.include_router(draft_router)
app.include_router(growth_router)
app.include_router(study_router)
app.include_router(ai_status_router)
app.include_router(pwa_router)

@app.middleware('http')
async def same_origin(request, call_next):
    if request.url.path.startswith(API) and request.method in ('POST', 'PATCH', 'PUT', 'DELETE'):
        origin = request.headers.get('origin')
        if request.headers.get('x-requested-with') != 'StudyAssistant' or (origin and urlparse(origin).netloc != request.headers.get('host')):
            return JSONResponse({'error': {'code': 'csrf', 'message': '请求来源校验失败'}}, status_code=403)
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    if request.url.path not in ('/docs', '/redoc'):
        response.headers.setdefault('Content-Security-Policy', "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
    if request.url.path.startswith(API):
        response.headers.setdefault('Cache-Control', 'private, no-store' if request.url.path.endswith('/diagram.svg') else 'no-store')
    elif request.url.path == '/' or request.url.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'no-cache'
    return response

@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse({'error': {'code': str(exc.status_code), 'message': exc.detail}}, status_code=exc.status_code)

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse({'error': {'code': 'validation', 'message': '请求参数不合法',
                         'details': [{'location': list(e['loc']), 'message': e['msg']} for e in exc.errors()]}}, status_code=422)

@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse({'error': {'code': 'conflict', 'message': '记录冲突或违反数据库约束，请刷新后重试'}}, status_code=409)

@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    logging.getLogger(__name__).error('Request failed: %s', type(exc).__name__)
    return JSONResponse({'error': {'code': 'internal', 'message': '操作未完成，请稍后重试'}}, status_code=500)

def own_conv(db, user, cid, lock=False):
    q = select(Conversation).join(Course).where(Conversation.id == cid, Course.user_id == user.id)
    if lock:
        q = q.with_for_update(of=Conversation)
    row = db.scalar(q)
    if not row:
        raise HTTPException(404, '会话不存在')
    return row

def own_message(db, user, mid):
    m = db.scalar(select(Message).join(Conversation).join(Course).where(Message.id == mid, Course.user_id == user.id))
    if not m:
        raise HTTPException(404, '消息不存在')
    return m

def own_bank(db, user, bid, lock=False):
    q = select(QuestionBank).join(Course).where(QuestionBank.id == bid, Course.user_id == user.id)
    if lock:
        q = q.with_for_update(of=QuestionBank)
    b = db.scalar(q)
    if not b:
        raise HTTPException(404, '题库不存在')
    return b

def own_question(db, user, qid):
    q = db.scalar(select(Question).join(QuestionBank).join(Course).where(Question.id == qid, Course.user_id == user.id))
    if not q:
        raise HTTPException(404, '题目不存在')
    return q

def page_result(db, query, serializer, page, size):
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.scalars(query.offset((page - 1) * size).limit(size)).all()
    return {'items': [serializer(r) for r in rows], 'total': total, 'page': page, 'page_size': size}

def attachment_data(a):
    return dict(id=a.id, filename=a.filename, size=a.size, checksum=a.checksum,
                download_url=API + '/chat-attachments/' + str(a.id) + '/file',
                created_at=a.created_at)

def message_data(db, m):
    tags = db.scalars(select(KnowledgePoint).join(MessageKnowledgePoint).where(MessageKnowledgePoint.message_id == m.id)).all()
    refs = db.scalars(select(MessageReference.source_message_id).where(MessageReference.answer_message_id == m.id)).all()
    attachments = db.scalars(select(ChatAttachment).where(ChatAttachment.message_id == m.id).order_by(ChatAttachment.id)).all()
    retry_after = max(0, int((m.updated_at + timedelta(seconds=config.GENERATION_LEASE) - now()).total_seconds()) + 1) if m.status == 'pending' else 0
    material_refs = [r for t in (m.tool_trace or []) if t.get('tool') == 'course_materials' for r in t.get('records', [])]
    assessment = next((t['task_id'] for t in (m.tool_trace or []) if t.get('tool') == 'assessment'), None)
    recommendation = next((t.get('recommendation') for t in (m.tool_trace or []) if t.get('tool') == 'learning_recommendation'), None)
    return dict(material_references=material_refs, assessment_task_id=assessment, recommendation=recommendation, diagram=diagrams.diagram_descriptor(m), id=m.id, conversation_id=m.conversation_id, role=m.role, content=m.content, status=m.status, retry_after_seconds=retry_after,
                reply_to_id=m.reply_to_id, created_at=m.created_at, error=m.error, mode=m.mode,
                knowledge_points=[dict(id=p.id, name=p.name) for p in tags], reference_ids=list(refs),
                attachments=[attachment_data(a) for a in attachments], tool_trace=m.tool_trace or [])

def bank_data(db, b):
    return dict(id=b.id, name=b.name, course_id=b.course_id, source_filename=b.source_filename, created_at=b.created_at,
                question_count=db.scalar(select(func.count()).select_from(Question).where(Question.bank_id == b.id)))

def question_data(db, q):
    tags = db.scalars(select(KnowledgePoint).join(QuestionKnowledgePoint).where(QuestionKnowledgePoint.question_id == q.id)).all()
    return dict(id=q.id, bank_id=q.bank_id, question_type=q.question_type, stem=q.stem, options=q.options,
                knowledge_points=[dict(id=p.id, name=p.name) for p in tags])

def attempt_data(a):
    return dict(id=a.id, question_id=a.question_id, submitted_answer=a.submitted_answer,
                is_correct=a.is_correct, grading=grading.display_grading(a), answered_at=a.answered_at)

@app.get(API + '/health')
def health(db: DBSession = Depends(get_db)):
    db.execute(select(1))
    return {'status': 'ok', 'ai_mode': config.MODE, 'model': config.MODEL, 'timezone': 'Asia/Shanghai',
            'limits': {'upload_bytes': config.MAX_UPLOAD_BYTES, 'questions': config.MAX_QUESTIONS, 'material_bytes': study.materials.MAX_BYTES, 'material_attachment_bytes': material_attachments.MAX_ATTACHMENT_BYTES, 'material_text': study.materials.MAX_TEXT, 'material_parts': study.materials.MAX_PARTS}}

@app.post(API + '/auth/login')
def login(body: Login, response: Response, db: DBSession = Depends(get_db)):
    u = db.scalar(select(User).where(User.login_name == body.login_name))
    if not u and body.login_name != body.login_name.lower():
        u = db.scalar(select(User).where(User.login_name == body.login_name.lower()))
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, '账号或密码错误')
    ensure_default_course(db, u)
    db.commit()
    response.set_cookie('study_session', signer.dumps({'user_id': u.id}), httponly=True, secure=config.COOKIE_SECURE, samesite='strict', max_age=86400)
    return {'id': u.id, 'login_name': u.login_name, 'answer_style': u.answer_style, 'ai_model': effective_model(u.ai_model)}

@app.post(API + '/auth/register', status_code=201)
def register(body: Register, request: Request, response: Response, db: DBSession = Depends(get_db)):
    try:
        signed_in = current_user(request, db)
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        signed_in = None
    if signed_in:
        raise HTTPException(409, '请先退出当前账号，再注册新账号')
    duplicate = '该账号已被使用，请换一个账号'
    if db.scalar(select(User.id).where(func.lower(User.login_name) == body.login_name)) is not None:
        raise HTTPException(409, duplicate)
    user = User(login_name=body.login_name, password_hash=hash_password(body.password), answer_style='basic')
    # Canonical usernames and the existing UNIQUE constraint resolve concurrent
    # registrations; the savepoint also keeps the surrounding session usable.
    try:
        with db.begin_nested():
            db.add(user)
            db.flush()
            ensure_default_course(db, user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, duplicate) from None
    response.set_cookie('study_session', signer.dumps({'user_id': user.id}), httponly=True,
                        secure=config.COOKIE_SECURE, samesite='strict', max_age=86400)
    return {'id': user.id, 'login_name': user.login_name, 'answer_style': user.answer_style, 'ai_model': effective_model(user.ai_model)}

@app.post(API + '/auth/logout')
def logout(response: Response):
    response.delete_cookie('study_session')
    return {'ok': True}

@app.get(API + '/me')
def me(user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    # A valid session from the earlier empty-account flow should also open the
    # default course without requiring the learner to log out first.
    ensure_default_course(db, user)
    db.commit()
    return {'id': user.id, 'login_name': user.login_name, 'answer_style': user.answer_style, 'ai_model': effective_model(user.ai_model)}

@app.patch(API + '/me/preferences')
def preferences(body: Preference, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    # Verify every requested change before mutating the account. A model catalogue
    # failure must not partially save a style submitted in the same request.
    selected_model = validate_model_selection(body.ai_model) if 'ai_model' in body.model_fields_set else None
    if 'answer_style' in body.model_fields_set:
        user.answer_style = body.answer_style
    if 'ai_model' in body.model_fields_set:
        user.ai_model = selected_model
    db.commit()
    return {'answer_style': user.answer_style, 'ai_model': effective_model(user.ai_model)}

@app.get(API + '/courses')
def courses(user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    return [{'id': c.id, 'name': c.name, 'description': c.description} for c in db.scalars(select(Course).where(Course.user_id == user.id).order_by(Course.id))]

@app.get(API + '/knowledge-points')
def knowledge_points(course_id: Optional[int] = None, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    """List organized course topics and existing message tags for history filters."""
    course_id = own_course(db, user, course_id).id
    counts = (select(MessageKnowledgePoint.knowledge_point_id.label('point_id'), func.count().label('message_count'))
              .join(Message, Message.id == MessageKnowledgePoint.message_id).join(Conversation)
              .where(Conversation.course_id == course_id, Message.status == 'success')
              .group_by(MessageKnowledgePoint.knowledge_point_id).subquery())
    rows = db.execute(select(KnowledgePoint, func.coalesce(counts.c.message_count, 0))
                      .outerjoin(counts, counts.c.point_id == KnowledgePoint.id)
                      .where(KnowledgePoint.course_id == course_id).order_by(KnowledgePoint.catalog_number, KnowledgePoint.id)).all()
    active_ids = {point.id for point in course_knowledge.active_points(db, course_id, [p for p, _ in rows])}
    return [dict(id=p.id, name=p.name, chapter=p.chapter, aliases=p.aliases, description=p.description,
                 catalog_number=p.catalog_number, history_count=count) for p, count in rows if p.id in active_ids or count]

def expire_stale_generations(db, cid):
    db.execute(update(Message).where(Message.conversation_id == cid, Message.status == 'pending',
               Message.updated_at < now() - timedelta(seconds=config.GENERATION_LEASE))
               .values(status='failed', error='上次回答生成已中断，可重新尝试。', generation_token=None))

@app.get(API + '/conversations')
def conversations(course_id: Optional[int] = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    course_id = own_course(db, user, course_id).id
    q = select(Conversation).where(Conversation.course_id == course_id).order_by(Conversation.created_at.desc(), Conversation.id.desc())
    return page_result(db, q, lambda c: dict(id=c.id, title=c.title, course_id=c.course_id, created_at=c.created_at), page, page_size)

@app.post(API + '/conversations', status_code=201)
def create_conversation(body: NewConversation, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    course = own_course(db, user, body.course_id)
    c = Conversation(course_id=course.id, title=body.title)
    db.add(c)
    db.commit()
    return {'id': c.id, 'title': c.title}

@app.delete(API + '/conversations/{cid}')
def delete_conversation(cid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    c = own_conv(db, user, cid, lock=True)
    expire_stale_generations(db, cid)
    if db.scalar(select(Message.id).where(Message.conversation_id == cid, Message.status == 'pending')):
        raise HTTPException(409, '会话正在生成回答，请稍后删除')
    db.delete(c)
    db.commit()
    return {'ok': True}

@app.get(API + '/conversations/{cid}/messages')
def messages(cid: int, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=100), anchor_id: Optional[int] = Query(None, gt=0),
             user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    own_conv(db, user, cid)
    if anchor_id is not None:
        anchor = db.scalar(select(Message).where(Message.id == anchor_id, Message.conversation_id == cid))
        if not anchor:
            raise HTTPException(404, '引用消息不属于此会话或已删除')
        before = db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == cid,
                         or_(Message.created_at < anchor.created_at, and_(Message.created_at == anchor.created_at, Message.id < anchor.id))))
        page = before // page_size + 1
    q = select(Message).where(Message.conversation_id == cid).order_by(Message.created_at, Message.id)
    return page_result(db, q, lambda m: message_data(db, m), page, page_size)

@app.get(API + '/messages/{mid}')
def message_detail(mid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    return message_data(db, own_message(db, user, mid))

@app.get(API + '/messages/{mid}/diagram.svg')
def message_diagram(mid: int, download: bool = Query(False), user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    message = own_message(db, user, mid)
    diagram = diagrams.message_diagram(message)
    if diagram is None:
        raise HTTPException(404, '这条消息没有可显示的图')
    disposition = 'attachment' if download else 'inline'
    filename = diagram.kind.replace('_', '-')
    return Response(content=diagrams.render_svg(diagram), media_type='image/svg+xml', headers={
        'Content-Disposition': f'{disposition}; filename="{filename}-{message.id}.svg"',
        'Cache-Control': 'private, no-store',
        'X-Content-Type-Options': 'nosniff',
    })

@app.put(API + '/messages/{mid}/knowledge-points')
def update_tags(mid: int, body: Tags, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    """Replace message tags; custom courses allow zero to five knowledge points."""
    m = own_message(db, user, mid)
    c = own_conv(db, user, m.conversation_id)
    db.scalar(select(Course.id).where(Course.id == c.course_id).with_for_update())
    db.refresh(m)
    if m.status == 'pending':
        raise HTTPException(409, '生成完成后可修改知识点')
    ids = valid_tags(db, c.course_id, body.knowledge_point_ids)
    if not uses_preset_catalog(db, c.course_id) and len(ids) > course_knowledge.MAX_MESSAGE_POINTS:
        raise HTTPException(422, '每条问答最多关联 5 个知识点')
    db.execute(delete(MessageKnowledgePoint).where(MessageKnowledgePoint.message_id == mid))
    db.add_all([MessageKnowledgePoint(message_id=mid, knowledge_point_id=i, source='manual') for i in ids])
    m.tool_trace=[t for t in (m.tool_trace or []) if t.get('tool')!='manual_tags']+[{'tool':'manual_tags'}]
    db.commit()
    return message_data(db, m)

def generation_result(db, q):
    a = db.scalar(select(Message).where(Message.reply_to_id == q.id, Message.role == 'assistant'))
    return {'question': message_data(db, q), 'answer': message_data(db, a) if a else None}

def do_generate(db, user, c, q, model=None):
    token = q.generation_token
    model = model or effective_model(user.ai_model)
    try:
        context = list(reversed(db.scalars(select(Message).where(Message.conversation_id == c.id,
                    Message.id <= q.id, Message.status.in_(['success', 'pending'])).order_by(Message.created_at.desc(), Message.id.desc()).limit(16)).all()))
        # Release the read transaction before the external network call.
        db.commit()
        from .recommendation_service import is_recommendation_request, create_recommended_task
        if is_recommendation_request(q.content):
            from .study_api import RecommendedQuizInput
            from .recommendations import performance_summary
            try:
                task=create_recommended_task(db,user,c.course_id,RecommendedQuizInput(request_id='chat-recommend-'+str(q.id)))
                recommendation=task.parameters['recommendation']
                answer=AIAnswer(content=recommendation['reason']+'\n\n已据此创建“'+recommendation['topic']+'”推荐练习，生成后可点击下方入口作答。',
                                knowledge_point_ids=recommendation.get('knowledge_point_ids',[]))
                trace=[{'tool':'assessment','task_id':task.id},{'tool':'learning_recommendation','recommendation':recommendation}]
            except HTTPException as exc:
                if exc.status_code!=409:raise
                summary=performance_summary(db,user,c.course_id)
                candidate=next(iter(summary['recommendations']),None)
                reason=candidate['reason']+'\n\n' if candidate else ''
                answer=AIAnswer(content=reason+str(exc.detail)+'\n\n可先在“考察练习”完成本课程的客观题，或查看已有错题的解析；未评分题不计入正确率。')
                trace=[{'tool':'learning_recommendation','recommendation':candidate}]
            allowed=set()
        elif re.search(r'考考我|(?:根据|基于).{0,80}(?:历史|聊过|聊天).{0,30}出题', q.content):
            from .study_api import make_quiz_job, QuizInput
            task = make_quiz_job(db, user, c.course_id, QuizInput(request_id='chat-quiz-' + str(q.id)))
            answer = AIAnswer(content='已根据本课程历史创建考察。题目生成后，可以点击下方入口逐题作答并查看解析。')
            trace, allowed = [{'tool': 'assessment', 'task_id': task['id']}], set()
        else:
            # Keep the accepted model even if another tab changes the account mid-stream.
            learner = SimpleNamespace(id=user.id, answer_style=user.answer_style, ai_model=model)
            answer, trace, allowed = ai.generate(db, learner, c, q, context)
        db.scalar(select(Course).where(Course.id == c.course_id).with_for_update())
        current = db.scalar(select(Message).where(Message.id == q.id).with_for_update().execution_options(populate_existing=True))
        if current.status != 'pending' or current.generation_token != token:
            db.rollback()
            raise HTTPException(409, '生成任务已被其他请求接管，请刷新')
        ids = answer.knowledge_point_ids
        if not uses_preset_catalog(db, c.course_id):
            points = course_knowledge.active_points(db, c.course_id)
            ids = course_knowledge.selected_ids(points, q.content, answer.content, ids)
        ids = valid_tags(db, c.course_id, ids)
        refs = set(answer.reference_ids)
        if not refs.issubset(allowed):
            raise ai.AIError('引用不属于本轮工具结果')
        actual = set(db.scalars(select(Message.id).join(Conversation).join(Course).where(Message.id.in_(refs), Course.user_id == user.id,
                      Conversation.course_id == c.course_id, Message.status == 'success')).all())
        if refs != actual:
            raise ai.AIError('引用源已失效，请重新检索')
        # The model supplies bounded semantic data, never executable SVG/HTML.
        # Reuse the durable JSONB trace, so old conversations need no migration.
        trace = [entry for entry in trace if entry.get('tool') not in diagrams.DIAGRAM_TOOLS]
        if answer.diagram is not None:
            trace.append(diagrams.diagram_record(answer.diagram))
        a = Message(conversation_id=c.id, role='assistant', content=answer.content, status='success', reply_to_id=q.id,
                    mode=model_mode(model), tool_trace=trace)
        db.add(a)
        db.flush()
        # Preserve manually assigned tags if any arrived during generation.
        manual = db.scalar(select(MessageKnowledgePoint.message_id).where(MessageKnowledgePoint.message_id == q.id, MessageKnowledgePoint.source == 'manual').limit(1))
        if not manual and not any(t.get('tool')=='manual_tags' for t in (q.tool_trace or [])):
            db.execute(delete(MessageKnowledgePoint).where(MessageKnowledgePoint.message_id == q.id))
            db.add_all([MessageKnowledgePoint(message_id=q.id, knowledge_point_id=i, source='ai') for i in ids])
        db.add_all([MessageKnowledgePoint(message_id=a.id, knowledge_point_id=i, source='ai') for i in ids])
        db.add_all([MessageReference(answer_message_id=a.id, source_message_id=i) for i in refs])
        q.status, q.error, q.generation_token = 'success', None, None
        db.commit()
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        current = db.scalar(select(Message).where(Message.id == q.id).with_for_update().execution_options(populate_existing=True))
        if current and current.generation_token == token:
            current.status = 'failed'
            current.generation_token = None
            current.error = str(e) if isinstance(e, ai.AIError) else '回答生成或保存失败，请重试。'
            db.commit()
        else:
            db.rollback()
        if not isinstance(e, ai.AIError):
            logging.getLogger(__name__).error('Generation failed: %s', type(e).__name__)
    return generation_result(db, q)

def reply_to_message(request, db, user, conversation, question):
    if request.headers.get('accept') != chat_stream.MIME:
        return do_generate(db, user, conversation, question)
    user_id, cid, mid, token = user.id, conversation.id, question.id, question.generation_token
    model = effective_model(user.ai_model)

    def generate():
        # A stream has its own session. FastAPI closes request dependencies
        # before a StreamingResponse starts on the project's pinned version.
        with DatabaseSession() as session:
            saved = session.get(Message, mid)
            if saved is None:
                raise HTTPException(404, '问题已不存在')
            if saved.generation_token != token:
                return generation_result(session, saved)
            return do_generate(session, session.get(User, user_id), session.get(Conversation, cid), saved, model)

    return chat_stream.response(generate, request.state)


def staged_attachments(db, cid, attachment_ids):
    """Validate reference files before any message row is created, so a rejected
    request never leaves a pending message that blocks the conversation."""
    if not attachment_ids:
        return []
    ordered = list(dict.fromkeys(attachment_ids))
    rows = db.scalars(select(ChatAttachment).where(ChatAttachment.id.in_(ordered))
                     .order_by(ChatAttachment.id).with_for_update()).all()
    found = {a.id: a for a in rows}
    if any(i not in found for i in ordered):
        raise HTTPException(404, '附件不存在或已失效，请重新选择后上传')
    for i in ordered:
        a = found[i]
        if a.staged_conversation_id != cid:
            raise HTTPException(422, '附件不属于当前会话或已被使用，请重新选择')
    return [found[i] for i in ordered]

@app.post(API + '/conversations/{cid}/messages')
def send_message(cid: int, body: SendMessage, request: Request, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    c = own_conv(db, user, cid, lock=True)
    expire_stale_generations(db, cid)
    old = db.scalar(select(Message).where(Message.conversation_id == cid, Message.request_id == body.request_id))
    if old:
        if old.content != body.content:
            raise HTTPException(409, '相同请求标识不能用于不同问题')
        return generation_result(db, old)
    if db.scalar(select(Message.id).where(Message.conversation_id == cid, Message.status == 'pending')):
        raise HTTPException(409, '此会话仍有正在生成的回答，请先等待或重试原问题')
    staged = staged_attachments(db, cid, body.attachment_ids)
    q = Message(conversation_id=cid, role='user', content=body.content, status='pending', request_id=body.request_id,
                generation_token=uuid.uuid4().hex, mode=model_mode(user.ai_model))
    db.add(q)
    if staged:
        db.flush()
        for attachment in staged:
            attachment.message_id = q.id
            attachment.staged_conversation_id = None
    db.commit()
    return reply_to_message(request, db, user, c, q)

@app.post(API + '/conversations/{cid}/attachments', status_code=201)
async def upload_chat_attachment(cid: int, file: UploadFile = File(...),
                                 user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    own_conv(db, user, cid)
    filename = Path((file.filename or '').replace('\\', '/')).name
    if not material_attachments.valid_chat_filename(filename):
        await file.close()
        raise HTTPException(422, '支持文档 PDF/PPTX/DOCX/TXT/MD、表格 CSV/XLSX、图片 PNG/JPG/JPEG/GIF/WEBP，文件名最长255字符')
    staged = db.scalars(select(ChatAttachment).where(ChatAttachment.staged_conversation_id == cid)).all()
    if len(staged) >= material_attachments.MAX_CHAT_ATTACHMENTS:
        await file.close()
        raise HTTPException(422, f'每条消息最多上传 {material_attachments.MAX_CHAT_ATTACHMENTS} 个附件')
    key = 'chat-' + uuid.uuid4().hex
    path = material_attachments.chat_managed_path(key)
    checksum, size = await material_attachments.save_upload(file, path, config.MAX_UPLOAD_BYTES)
    # 图片额外校验文件头魔数，防止把其他文件改个图片扩展名混进来
    if material_attachments.chat_file_kind(filename) == 'image':
        if not material_attachments.valid_image_bytes(filename, path.read_bytes()):
            path.unlink(missing_ok=True)
            raise HTTPException(422, '图片内容与扩展名不符或文件已损坏，请重新选择真实图片')
    a = ChatAttachment(staged_conversation_id=cid, filename=filename,
                       storage_key=key, checksum=checksum, size=size)
    db.add(a)
    db.commit()
    db.refresh(a)
    return attachment_data(a)

@app.delete(API + '/conversations/{cid}/attachments/{aid}', status_code=204)
def delete_chat_attachment(cid: int, aid: int, user: User = Depends(current_user),
                           db: DBSession = Depends(get_db)):
    own_conv(db, user, cid)
    a = db.get(ChatAttachment, aid, with_for_update=True)
    if not a or a.conversation_id != cid:
        raise HTTPException(404, '附件不存在')
    if a.message_id is not None:
        raise HTTPException(422, '已发送的附件不能移除')
    material_attachments.chat_managed_path(a.storage_key).unlink(missing_ok=True)
    db.delete(a)
    db.commit()
    return Response(status_code=204)

@app.get(API + '/chat-attachments/{aid}/file')
def download_chat_attachment(aid: int, user: User = Depends(current_user),
                             db: DBSession = Depends(get_db)):
    a = db.get(ChatAttachment, aid)
    if not a:
        raise HTTPException(404, '附件不存在')
    # Ownership check: raises unless the attachment's conversation belongs to the user.
    own_conv(db, user, a.conversation_id)
    full = material_attachments.chat_managed_path(a.storage_key)
    if not full.is_file():
        raise HTTPException(404, '附件文件已丢失')
    ext = Path(a.filename).suffix.lower()
    return FileResponse(full, filename=a.filename,
                        media_type=material_attachments.MIME_TYPES.get(ext))

@app.post(API + '/messages/{mid}/retry')
def retry_message(mid: int, request: Request, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    q = own_message(db, user, mid)
    c = own_conv(db, user, q.conversation_id, lock=True)
    expire_stale_generations(db, c.id)
    db.refresh(q)
    if q.role != 'user':
        raise HTTPException(422, '只能重试用户问题')
    if q.status == 'success':
        return generation_result(db, q)
    if q.status == 'pending':
        raise HTTPException(409, '回答正在生成，请稍后刷新')
    if db.scalar(select(Message.id).where(Message.conversation_id == c.id, Message.status == 'pending', Message.id != q.id)):
        raise HTTPException(409, '此会话有另一个问题正在生成，请稍后重试')
    q.mode = model_mode(user.ai_model)
    q.status, q.error, q.generation_token, q.updated_at = 'pending', None, uuid.uuid4().hex, now()
    db.commit()
    return reply_to_message(request, db, user, c, q)

@app.get(API + '/history')
def search_history(course_id: Optional[int] = None, keyword: Optional[str] = Query(None, max_length=200),
                   start_time: Optional[datetime] = None, end_time: Optional[datetime] = None,
                   knowledge_point_ids: List[int] = Query(default=[]), page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                   sort: Literal['auto', 'relevance', 'recent', 'oldest'] = 'auto', role: Optional[Literal['user', 'assistant']] = None,
                   user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    course_id = own_course(db, user, course_id).id
    try:
        args = SearchArgs(start_time=start_time, end_time=end_time, keyword=keyword, knowledge_point_ids=knowledge_point_ids)
    except ValueError:
        raise HTTPException(422, '时间必须包含时区，且筛选参数需合法')
    order = sort
    if sort in ('auto', 'relevance'):
        order = 'relevance' if args.keyword else 'recent'
    groups, suggestion = history_keyword_plan(db, course_id, args.keyword)
    pattern = history_excerpt_pattern(groups)
    q = history_query(db, user.id, course_id, args, match_groups=groups, sort=order, role=role)

    def serialize_message(message):
        data = message_data(db, message)
        if pattern is not None:
            data['search_excerpt'] = history_excerpt(message.content, pattern)
        return data

    result = page_result(db, q, serialize_message, page, page_size)
    result['sort'] = order
    result['suggested_keyword'] = suggestion if result['total'] == 0 else None
    result['filters'] = {**args.model_dump(mode='json'), 'role': role}
    return result

@app.post(API + '/question-banks/preview')
def preview(file: UploadFile = File(...), course_id: Optional[int] = Query(None, gt=0), user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    course_id = own_course(db, user, course_id).id
    content = file.file.read(imports.MAX_BYTES + 1)
    filename = file.filename or ''
    items, errors = imports.parse_upload(db, course_id, filename, content)
    preview_id = imports.save_preview(user.id, course_id, filename, items) if not errors else None
    return dict(preview_id=preview_id, valid_count=len(items), errors=errors, items=items[:20], expires_in=900 if preview_id else None)

@app.post(API + '/question-banks/confirm', status_code=201)
def confirm(body: ConfirmImport, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    # Serialize confirmation per user to make the idempotency check atomic.
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    existing = db.scalar(select(QuestionBank).join(QuestionBankImport).where(
        QuestionBankImport.user_id == user.id, QuestionBankImport.request_id == body.preview_id))
    if existing:
        return bank_data(db, existing)
    payload = imports.load_preview(body.preview_id, user.id)
    own_course(db, user, payload['course_id'])
    for item in payload['items']:
        valid_tags(db, payload['course_id'], item['knowledge_point_ids'])
    b = QuestionBank(course_id=payload['course_id'], name=body.name, source_filename=payload['filename'])
    try:
        db.add(b)
        db.flush()
        db.add(QuestionBankImport(user_id=user.id, request_id=body.preview_id, bank_id=b.id))
        for item in payload['items']:
            fields = {k: v for k, v in item.items() if k != 'knowledge_point_ids'}
            q = Question(bank_id=b.id, **fields)
            db.add(q)
            db.flush()
            db.add_all([QuestionKnowledgePoint(question_id=q.id, knowledge_point_id=i, source='upload') for i in item['knowledge_point_ids']])
        db.commit()
    except Exception:
        db.rollback()
        raise
    return bank_data(db, b)

@app.get(API + '/question-banks')
def banks(course_id: Optional[int] = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
          user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    course_id = own_course(db, user, course_id).id
    q = select(QuestionBank).where(QuestionBank.course_id == course_id).order_by(QuestionBank.created_at.desc(), QuestionBank.id.desc())
    return page_result(db, q, lambda b: bank_data(db, b), page, page_size)

@app.get(API + '/question-banks/{bid}')
def bank_detail(bid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    return bank_data(db, own_bank(db, user, bid))

@app.delete(API + '/question-banks/{bid}')
def delete_bank(bid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    b = own_bank(db, user, bid, lock=True)
    if db.scalar(select(AnswerAttempt.id).join(Question).where(Question.bank_id == bid).limit(1)):
        raise HTTPException(409, '题库已有作答记录，不能删除')
    db.delete(b)
    db.commit()
    return {'ok': True}

@app.get(API + '/my-questions')
def my_questions(course_id: Optional[int] = None, question_type: Optional[str] = None,
                 source: Optional[str] = None, status: Optional[Literal['answered', 'draft', 'unanswered']] = None,
                 min_score: Optional[int] = Query(None, ge=0, le=100),
                 max_score: Optional[int] = Query(None, ge=0, le=100),
                 knowledge_point_id: List[int] = Query(default=[]),
                 page: int = Query(1, ge=1), user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    cid = own_course(db, user, course_id).id
    if (min_score is not None or max_score is not None) and status != 'answered':
        raise HTTPException(422, '请先选择“已完成”，再按得分筛选')
    if min_score is not None and max_score is not None and min_score > max_score:
        raise HTTPException(422, '得分下界不能高于上界')
    catalog = question_topics.catalog(db, cid)
    lookup = question_topics.aliases(catalog)
    uploaded = select(literal('upload').label('source'), Question.id.label('id'), Question.question_type,
                      Question.stem, Question.practice_draft.is_not(None).label('has_draft'), literal(None).cast(StudyTask.id.type).label('task_id')).join(
        QuestionBank, QuestionBank.id == Question.bank_id).where(QuestionBank.course_id == cid)
    generated = select(literal('system').label('source'), AssessmentQuestion.id.label('id'),
                       AssessmentQuestion.question_type.label('question_type'), AssessmentQuestion.stem,
                       AssessmentQuestion.practice_draft.is_not(None).label('has_draft'), StudyTask.id.label('task_id')).join(
        StudyTask, StudyTask.id == AssessmentQuestion.task_id).where(StudyTask.course_id == cid, StudyTask.status == 'success')
    if knowledge_point_id:
        point_ids = set(valid_tags(db, cid, knowledge_point_id))
        matching_keys = [name for name, point in lookup.items() if point.id in point_ids]
        uploaded = uploaded.where(Question.id.in_(select(QuestionKnowledgePoint.question_id)
                                                   .where(QuestionKnowledgePoint.knowledge_point_id.in_(point_ids))))
        # Unlinked historical labels can become recognizable after catalogue edits.
        matching_topics = select(AssessmentQuestionTopic.question_id).where(or_(
            AssessmentQuestionTopic.knowledge_point_id.in_(point_ids),
            and_(AssessmentQuestionTopic.knowledge_point_id.is_(None),
                 AssessmentQuestionTopic.label_snapshot.in_(matching_keys))))
        generated = generated.where(AssessmentQuestion.id.in_(matching_topics))
    questions = union_all(uploaded, generated).subquery()
    upload_last = select(AnswerAttempt.id, AnswerAttempt.is_correct, AnswerAttempt.grading).where(
        AnswerAttempt.question_id == questions.c.id, AnswerAttempt.user_id == user.id,
        questions.c.source == 'upload').order_by(AnswerAttempt.answered_at.desc(), AnswerAttempt.id.desc()).limit(1).lateral()
    system_last = select(AssessmentAttempt.id, AssessmentAttempt.is_correct, AssessmentAttempt.grading).where(
        AssessmentAttempt.question_id == questions.c.id, questions.c.source == 'system'
    ).order_by(AssessmentAttempt.answered_at.desc(), AssessmentAttempt.id.desc()).limit(1).lateral()
    attempted = func.coalesce(upload_last.c.id, system_last.c.id)
    correct = func.coalesce(upload_last.c.is_correct, system_last.c.is_correct)
    score = grading.attempt_score(questions.c.question_type, correct,
                                  func.coalesce(upload_last.c.grading, system_last.c.grading))
    outcome = case((questions.c.has_draft, 'draft'), (attempted.is_(None), 'unanswered'), else_='answered')
    query = select(questions.c.source, questions.c.id, questions.c.question_type, questions.c.stem, questions.c.task_id,
                   outcome.label('status'), score.label('score')).select_from(questions).outerjoin(
        upload_last, literal(True)).outerjoin(system_last, literal(True))
    if question_type:
        query = query.where(questions.c.question_type == question_type)
    if source:
        query = query.where(questions.c.source == source)
    if status:
        query = query.where(outcome == status)
    if min_score is not None:
        query = query.where(score >= min_score)
    if max_score is not None:
        query = query.where(score <= max_score)
    size = 20
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = [dict(row) for row in db.execute(
        query.order_by(questions.c.source, questions.c.id.desc()).limit(size).offset((page - 1) * size)
    ).mappings()]
    uploaded_ids = [item['id'] for item in items if item['source'] == 'upload']
    generated_ids = [item['id'] for item in items if item['source'] == 'system']
    uploaded_points = {}
    if uploaded_ids:
        rows = db.execute(select(QuestionKnowledgePoint.question_id, KnowledgePoint.name)
                          .join(KnowledgePoint, KnowledgePoint.id == QuestionKnowledgePoint.knowledge_point_id)
                          .where(QuestionKnowledgePoint.question_id.in_(uploaded_ids), KnowledgePoint.course_id == cid)
                          .order_by(KnowledgePoint.id))
        for question_id, name in rows:
            uploaded_points.setdefault(question_id, []).append(name)
    generated_points = {}
    if generated_ids:
        by_id = {point.id: point for point in catalog}
        rows = db.scalars(select(AssessmentQuestionTopic).where(
            AssessmentQuestionTopic.question_id.in_(generated_ids)).order_by(
            AssessmentQuestionTopic.question_id, AssessmentQuestionTopic.position))
        for entry in rows:
            point = (by_id.get(entry.knowledge_point_id) if entry.knowledge_point_id is not None
                     else lookup.get(entry.label_snapshot))
            if point:
                generated_points.setdefault(entry.question_id, {})[point.name] = None
    for item in items:
        item['knowledge_points'] = (uploaded_points.get(item['id'], []) if item['source'] == 'upload'
                                    else list(generated_points.get(item['id'], {})))
    return {'items': items, 'total': total, 'page': page, 'page_size': size}


def lock_library_assessment_task(db, user, qid):
    scope = (select(StudyTask).select_from(StudyTask).join(Course)
             .join(AssessmentQuestion, AssessmentQuestion.task_id == StudyTask.id)
             .where(AssessmentQuestion.id == qid, Course.user_id == user.id, StudyTask.status == 'success'))
    # Knowledge point merges also take the course lock before touching assessment topics.
    course_id = db.scalar(scope.with_only_columns(Course.id).with_for_update(of=Course, key_share=True))
    if course_id is None:
        raise HTTPException(404, '题目不存在')
    task = db.scalar(scope.where(Course.id == course_id).with_for_update(of=StudyTask))
    if task is None:
        raise HTTPException(404, '题目不存在')
    return task


@app.delete(API + '/my-questions/{source}/{qid}')
def delete_library_question(source: Literal['upload', 'system'], qid: int,
                            user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    if source == 'upload':
        question = own_question(db, user, qid)
        own_bank(db, user, question.bank_id, lock=True)
        question_model, attempt_model = Question, AnswerAttempt
    else:
        task = lock_library_assessment_task(db, user, qid)
        question_model, attempt_model = AssessmentQuestion, AssessmentAttempt
    if db.scalar(select(question_model.id).where(question_model.id == qid).with_for_update()) is None:
        raise HTTPException(404, '题目不存在')
    db.execute(delete(attempt_model).where(attempt_model.question_id == qid))
    db.execute(delete(question_model).where(question_model.id == qid))
    if source == 'system':
        remaining = db.scalar(select(func.count()).select_from(AssessmentQuestion).where(AssessmentQuestion.task_id == task.id))
        task.result = {**(task.result or {}), 'question_count': remaining}
    db.commit()
    return {'ok': True}


@app.post(API + '/my-questions/{source}/{qid}/knowledge-points')
def classify_question_topics(source: Literal['upload', 'system'], qid: int,
                             user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    if source == 'upload':
        question = own_question(db, user, qid)
        course_id = own_bank(db, user, question.bank_id).course_id
    else:
        question = db.scalar(select(AssessmentQuestion).join(StudyTask)
                             .join(Course, Course.id == StudyTask.course_id)
                             .where(AssessmentQuestion.id == qid, Course.user_id == user.id,
                                    StudyTask.status == 'success'))
        if question is None:
            raise HTTPException(404, '题目不存在')
        course_id = db.get(StudyTask, question.task_id).course_id
    if config.MODE == 'mock':
        raise HTTPException(409, '请连接在线模型后使用 AI 标注')
    points = question_topics.catalog(db, course_id)
    if not points:
        return {'knowledge_points': []}
    try:
        ids = question_topics.classify(points, user, question)
    except ai.AIError as exc:
        raise HTTPException(502, str(exc)) from None
    if not ids:
        return {'knowledge_points': []}
    if source == 'system':
        task = lock_library_assessment_task(db, user, qid)
        course_id = task.course_id
    current = [point for point in question_topics.catalog(db, course_id, refresh=source == 'system')
               if point.id in ids]
    if not current:
        return {'knowledge_points': []}
    if source == 'upload':
        own_bank(db, user, question.bank_id, lock=True)
        own_question(db, user, qid)
        existing = set(db.scalars(select(QuestionKnowledgePoint.knowledge_point_id)
                                 .where(QuestionKnowledgePoint.question_id == qid)))
        db.add_all([QuestionKnowledgePoint(question_id=qid, knowledge_point_id=point.id, source='manual')
                    for point in current if point.id not in existing])
    else:
        question = db.get(AssessmentQuestion, qid, with_for_update=True, populate_existing=True)
        if question is None:
            raise HTTPException(404, '题目不存在')
        question.topic_entries = [AssessmentQuestionTopic(position=i, knowledge_point_id=point.id,
                                                         label_snapshot=point.name)
                                  for i, point in enumerate(current, 1)]
    db.commit()
    return {'knowledge_points': [point.name for point in current]}


@app.get(API + '/questions')
def questions(course_id: Optional[int] = None, bank_id: Optional[int] = None, question_type: Optional[str] = None,
              keyword: Optional[str] = Query(None, max_length=200), knowledge_point_ids: List[int] = Query(default=[]),
              page: int = Query(1, ge=1), page_size: int = Query(12, ge=1, le=100),
              user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    course_id = own_course(db, user, course_id).id
    ids = valid_tags(db, course_id, knowledge_point_ids)
    q = select(Question).join(QuestionBank).where(QuestionBank.course_id == course_id)
    if bank_id is not None:
        own_bank(db, user, bank_id)
        q = q.where(Question.bank_id == bank_id)
    if question_type:
        if question_type not in imports.TYPES:
            raise HTTPException(422, '无效题型')
        q = q.where(Question.question_type == question_type)
    if keyword:
        q = q.where(Question.stem.contains(keyword, autoescape=True))
    if ids:
        q = q.where(Question.id.in_(select(QuestionKnowledgePoint.question_id).where(QuestionKnowledgePoint.knowledge_point_id.in_(ids))))
    result = page_result(db, q.order_by(Question.id), lambda r: {**question_data(db, r), 'status': 'draft' if r.practice_draft else 'unanswered'}, page, page_size)
    ids = [item['id'] for item in result['items'] if item['status'] == 'unanswered']
    if ids:
        answered = set(db.scalars(select(AnswerAttempt.question_id).where(AnswerAttempt.question_id.in_(ids),
                                  AnswerAttempt.user_id == user.id).distinct()))
        for item in result['items']:
            if item['id'] in answered:
                item['status'] = 'answered'
    return result

@app.get(API + '/questions/{qid}')
def question_detail(qid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    q = own_question(db, user, qid)
    return {**question_data(db, q), 'draft': q.practice_draft}

@app.post(API + '/question-export')
def question_export(body: QuestionExport, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    items = export_question_items(body, user, db, body.include_answers)
    return JSONResponse({'items': items}, headers={'Cache-Control': 'no-store'})


@app.post(API + '/question-export/pdf')
def question_export_pdf(body: QuestionPDF, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    items = export_question_items(body, user, db, body.layout != 'exercise')
    db.rollback()
    document = question_pdf.question_pages(items, body)
    headers = {'Cache-Control': 'no-store'}
    if body.preview:
        return JSONResponse(document, headers=headers)
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', body.title)[:100] + '.pdf'
    headers['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(filename, safe='')}"
    return Response(question_pdf.render_pdf(document, body.title), media_type='application/pdf', headers=headers)


def export_question_items(body, user, db, include_answers):
    course = own_course(db, user, body.course_id)
    items = {}

    def add_item(source, question, source_title, points):
        item = dict(source=source, id=question.id, question_type=question.question_type,
                    stem=question.stem, options=question.options, source_title=source_title,
                    knowledge_points=points)
        if include_answers:
            item.update(answer=question.answer, explanation=question.explanation)
        items[source, question.id] = item

    uploaded_ids = [ref.id for ref in body.questions if ref.source == 'upload']
    if uploaded_ids:
        rows = db.execute(select(Question, QuestionBank.name).join(QuestionBank).where(
            Question.id.in_(uploaded_ids),
            QuestionBank.course_id == course.id)).all()
        points = {}
        for question_id, name in db.execute(
            select(QuestionKnowledgePoint.question_id, KnowledgePoint.name)
            .join(KnowledgePoint)
            .where(QuestionKnowledgePoint.question_id.in_([question.id for question, _ in rows]),
                   KnowledgePoint.course_id == course.id)
            .order_by(KnowledgePoint.id)
        ):
            points.setdefault(question_id, []).append(name)
        for question, title in rows:
            add_item('upload', question, title, points.get(question.id, []))

    generated_ids = [ref.id for ref in body.questions if ref.source == 'system']
    if generated_ids:
        rows = db.scalars(select(AssessmentQuestion).join(AssessmentQuestion.task)
                          .options(contains_eager(AssessmentQuestion.task)).where(
                              AssessmentQuestion.id.in_(generated_ids), StudyTask.kind == 'quiz',
                              StudyTask.status == 'success', StudyTask.course_id == course.id))
        for question in rows:
            title = (question.task.result or {}).get('title') or '系统生成考察'
            add_item('system', question, title, question.knowledge_points or [])

    if len(items) != len(body.questions):
        raise HTTPException(404, '有题目已移除或不属于当前课程，请重新打开导出')
    return [items[ref.source, ref.id] for ref in body.questions]

@app.get(API + '/questions/{qid}/reference')
def reference(qid: int, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    q = own_question(db, user, qid)
    return {'answer': q.answer, 'explanation': q.explanation, 'source': '上传文件原始内容'}

@app.post(API + '/questions/{qid}/attempts', status_code=201)
def submit_attempt(qid: int, body: Attempt, user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    return save_attempt(qid, body.submitted_answer, body.request_id, user, db, draft_revision=body.draft_revision)


@app.post(API + '/questions/{qid}/attachment-attempts', status_code=201)
def submit_attachment_attempt(qid: int, request_id: str = Form(..., min_length=8, max_length=80),
                              submitted_answer: str = Form('', max_length=12000), attachment: UploadFile = File(...), draft_revision: Optional[str] = Form(None, max_length=40),
                              user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    return save_attempt(qid, submitted_answer, request_id, user, db, grading.read_attachment(attachment), draft_revision=draft_revision)


def stored_answer_attempt(db, user, qid, request_id, answer, attachment):
    old = db.scalar(select(AnswerAttempt).where(AnswerAttempt.user_id == user.id, AnswerAttempt.request_id == request_id))
    if old and (old.question_id != qid or old.submitted_answer != answer
                or (old.grading or {}).get('attachment') != (attachment[0] if attachment else None)):
        raise HTTPException(409, '相同请求标识不能用于不同作答')
    return old


def save_attempt(qid, answer, request_id, user, db, attachment=None, draft_revision=None):
    q = own_question(db, user, qid)
    if attachment is None and q.question_type != 'code':
        answer = answer.strip()
    old = stored_answer_attempt(db, user, qid, request_id, answer, attachment)
    if old:
        return attempt_data(old)
    if attachment and q.question_type not in grading.ATTACHMENT_TYPES:
        raise HTTPException(422, '仅简答题和综合题支持作答附件')
    submitted_revision = (q.practice_draft or {}).get('revision') if draft_revision is None else draft_revision
    answered_at = now()
    # End the read transaction before potentially waiting for the model.
    db.commit()
    correct, feedback = grading.grade(user, q, answer, attachment)
    # Serialize the final write against deletion of the same question bank.
    own_bank(db, user, q.bank_id, lock=True)
    own_question(db, user, qid)
    statement = insert(AnswerAttempt).values(user_id=user.id, question_id=qid, submitted_answer=answer,
        request_id=request_id, is_correct=correct, grading=feedback, answered_at=answered_at).on_conflict_do_nothing(
        index_elements=['user_id', 'request_id']).returning(AnswerAttempt)
    a = db.scalar(statement)
    if a is None:
        a = stored_answer_attempt(db, user, qid, request_id, answer, attachment)
    else:
        clear_submitted_draft(db, Question, qid, submitted_revision)
    db.commit()
    return attempt_data(a)

@app.get(API + '/questions/{qid}/attempts')
def attempts(qid: int, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
             user: User = Depends(current_user), db: DBSession = Depends(get_db)):
    own_question(db, user, qid)
    q = select(AnswerAttempt).where(AnswerAttempt.question_id == qid, AnswerAttempt.user_id == user.id).order_by(AnswerAttempt.answered_at.desc(), AnswerAttempt.id.desc())
    return page_result(db, q, attempt_data, page, page_size)

@app.get('/')
def home():
    return FileResponse(config.ROOT / 'web/index.html')

app.mount('/static', StaticFiles(directory=str(config.ROOT / 'web')), name='static')

@app.get('/samples/{filename}')
def sample_download(filename: str):
    # Never expose history_seed/practice_seed through the public download endpoint.
    if filename not in {'question_bank_template.csv', 'question_bank_sample.json', 'question_bank_invalid.json', 'sql_code_sample.json', 'knowledge_points.csv'}:
        raise HTTPException(404, '文件不存在')
    return FileResponse(config.ROOT / 'data' / filename, filename=filename)

def openapi_schema():
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes, description=app.description)
    for path in schema['paths'].values():
        for method, operation in path.items():
            if method in ('post', 'put', 'patch', 'delete'):
                operation.setdefault('parameters', []).append({'name': 'X-Requested-With', 'in': 'header', 'required': True,
                    'schema': {'type': 'string', 'default': 'StudyAssistant'}, 'description': '同源写请求校验标识'})
    app.openapi_schema = schema
    return schema

app.openapi = openapi_schema

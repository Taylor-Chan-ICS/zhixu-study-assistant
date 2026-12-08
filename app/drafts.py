"""Private, ungraded answer drafts for uploaded and generated questions."""
from typing import Literal, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from . import grading
from .db import get_db
from .models import AssessmentQuestion, Course, Question, QuestionBank, StudyTask, User
from .security import current_user

router = APIRouter(prefix='/api/v1/my-questions')
Source = Literal['system', 'upload']


def owned_question(db, user, source, qid, lock=False):
    if source == 'upload':
        model = Question
        query = select(model).join(QuestionBank).join(Course).where(Course.user_id == user.id)
    else:
        model = AssessmentQuestion
        query = select(model).join(StudyTask).join(Course).where(Course.user_id == user.id, StudyTask.status == 'success')
    query = query.where(model.id == qid)
    if lock:
        query = query.with_for_update(of=model)
    question = db.scalar(query)
    if question is None:
        raise HTTPException(404, '题目不存在')
    return question


@router.put('/{source}/{qid}/draft')
def save_draft(source: Source, qid: int, answer: str = Form('', max_length=12000),
               revision: Optional[str] = Form(None, max_length=40), keep_attachment: bool = Form(False),
               attachment: Optional[UploadFile] = File(None), user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    question = owned_question(db, user, source, qid, lock=True)
    previous = question.practice_draft or {}
    if revision != previous.get('revision'):
        raise HTTPException(409, '暂存作答已有更新，请重新打开题目')
    filename = previous.get('filename') if keep_attachment else None
    if attachment is not None:
        if question.question_type not in grading.ATTACHMENT_TYPES:
            raise HTTPException(422, '仅简答题和综合题支持作答附件')
        content = attachment.file.read(grading.LIMIT + 1)
        attachment.file.seek(0)
        metadata, _ = grading.read_attachment(attachment)
        filename = metadata['filename']
        question.draft_file = content
    elif not keep_attachment:
        question.draft_file = None
    if not answer.strip() and not filename:
        raise HTTPException(422, '请先填写作答或添加附件')
    draft = {'answer': answer, 'filename': filename, 'revision': uuid4().hex}
    question.practice_draft = draft
    db.commit()
    return draft


@router.get('/{source}/{qid}/draft/file')
def draft_file(source: Source, qid: int, revision: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    question = owned_question(db, user, source, qid)
    draft = question.practice_draft or {}
    if draft.get('revision') != revision or not draft.get('filename'):
        raise HTTPException(404, '暂存附件已变更，请重新打开题目')
    # Read the bytes and verify the revision in the same database snapshot.
    model = type(question)
    content = db.scalar(select(model.draft_file).where(model.id == qid, model.practice_draft['revision'].astext == revision))
    if content is None:
        raise HTTPException(404, '暂存附件已变更，请重新打开题目')
    return Response(content=content, media_type='application/octet-stream', headers={'Content-Disposition':'attachment'})


def clear_submitted_draft(db, model, qid, revision):
    if revision:
        db.execute(update(model).where(model.id == qid, model.practice_draft['revision'].astext == revision)
                   .values(practice_draft=None, draft_file=None).execution_options(synchronize_session='fetch'))

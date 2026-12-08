"""Account-scoped receipts for question-bank imports."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError

from app import imports
from app.db import Session
from app.main import confirm
from app.models import Course, Question, QuestionBank, QuestionBankImport, User
from app.schemas import ConfirmImport


def test_import_scope_and_delete(db):
    first, second = [db.scalar(select(Course).join(User).where(User.login_name == name))
                     for name in ('demo_a', 'demo_b')]
    other_course = Course(user_id=first.user_id, name='另一门课程')
    db.add(other_course)
    db.flush()
    banks = [QuestionBank(course_id=c.id, name='小测', source_filename='quiz.json')
             for c in (first, second, other_course)]
    db.add_all(banks)
    db.flush()
    token = uuid4().hex
    for bank, course in zip(banks, (first, second)):
        db.add(QuestionBankImport(bank_id=bank.id, user_id=course.user_id, import_request_id=token))
    db.flush()
    # A second course of the same user shares the account's request namespace.
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(QuestionBankImport(bank_id=banks[2].id, user_id=first.user_id, import_request_id=token))
        db.flush()
    with pytest.raises(IntegrityError, match='Import owner differs'), db.begin_nested():
        db.add(QuestionBankImport(bank_id=banks[2].id, user_id=second.user_id, import_request_id=uuid4().hex))
        db.flush()
    with pytest.raises(IntegrityError, match='Cannot move a question bank'), db.begin_nested():
        banks[0].course_id = second.id
        db.flush()
    db.delete(banks[0])
    db.flush()
    assert db.scalars(select(QuestionBankImport.bank_id).where(
        QuestionBankImport.import_request_id == token)).all() == [banks[1].id]


def test_simultaneous_bank_confirmations_return_one_bank():
    # Each caller opens an independent committed transaction on the dedicated test DB.
    name = 'bank_parallel_' + uuid4().hex
    with Session() as db:
        user = User(login_name=name, password_hash='unused')
        db.add(user)
        db.flush()
        course = Course(user_id=user.id, name='并发导入')
        db.add(course)
        db.commit()
        uid, cid = user.id, course.id

    gate = Barrier(2)
    try:
        items = [dict(question_type='short_answer', stem='解释主键', answer='唯一标识',
                      options=None, explanation='', knowledge_point_ids=[])]
        token = imports.save_preview(uid, cid, 'quiz.json', items)
        body = ConfirmImport(preview_id=token, name='并发导入')

        def submit():
            with Session() as db:
                db.execute(text("SET LOCAL statement_timeout = '10s'"))
                learner = db.get(User, uid)
                gate.wait(timeout=10)
                return confirm(body, learner, db)['id']

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(submit) for _ in range(2)]
            ids = [f.result() for f in futures]
        assert ids[0] == ids[1]
        with Session() as db:
            assert db.scalars(select(QuestionBank.id).where(QuestionBank.course_id == cid)).all() == ids[:1]
            assert db.scalar(select(func.count()).select_from(Question).where(Question.bank_id == ids[0])) == 1
            assert db.get(QuestionBankImport, ids[0]).import_request_id == token
    finally:
        with Session() as db:
            db.execute(delete(QuestionBank).where(QuestionBank.course_id == cid))
            db.execute(delete(Course).where(Course.id == cid))
            db.execute(delete(User).where(User.id == uid))
            db.commit()

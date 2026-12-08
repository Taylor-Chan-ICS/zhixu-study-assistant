import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError

from app.models import Course, QuestionBank, QuestionBankImport, User


@pytest.mark.parametrize(('question_type', 'options', 'is_valid'), [
    ('single_choice', '{"A":"选项 A","B":"选项 B"}', True),
    ('extended_answer', None, True),
    ('extended_answer', 'null', True),
    ('code', None, True),
    ('code', 'null', True),
    ('code', '{"A":"选项 A"}', False),
    ('multiple_choice', None, False),
    ('single_choice', '["A","B"]', False),
    ('extended_answer', '{"A":"选项 A"}', False),
])
def test_db_checks_options_shape_for_all_question_types(db, question_type, options, is_valid):
    bank_id = db.scalar(select(QuestionBank.id).order_by(QuestionBank.id).limit(1))
    assert bank_id is not None
    insert = text("""
        INSERT INTO questions (bank_id, question_type, stem, options)
        VALUES (:bank_id, :question_type, '数据库选项约束回归题', CAST(:options AS jsonb))
        RETURNING id
    """)
    params = {'bank_id': bank_id, 'question_type': question_type, 'options': options}
    if is_valid:
        assert db.scalar(insert, params) is not None
    else:
        with pytest.raises(IntegrityError) as error, db.begin_nested():
            db.execute(insert, params)
        assert error.value.orig.diag.constraint_name == 'ck_options_shape'


def test_bank_import_identity_is_user_wide_and_guarded_by_course_owner(db):
    owner = db.scalar(select(User.id).where(User.login_name == 'demo_a'))
    other = db.scalar(select(User.id).where(User.login_name == 'demo_b'))
    first = db.scalar(select(Course.id).where(Course.user_id == owner))
    foreign = db.scalar(select(Course.id).where(Course.user_id == other))
    second = Course(user_id=owner, name='第二门课程')
    db.add(second)
    db.flush()
    banks = [QuestionBank(course_id=course_id, name='测试题库', source_filename='questions.json')
             for course_id in (first, second.id, foreign)]
    db.add_all(banks)
    db.flush()

    request_id = 'same-import-request'
    receipt = insert(QuestionBankImport).values(request_id=request_id)
    db.execute(receipt.values(user_id=owner, bank_id=banks[0].id))
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(receipt.values(user_id=owner, bank_id=banks[1].id))
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(receipt.values(user_id=other, bank_id=banks[1].id))

    db.execute(receipt.values(user_id=other, bank_id=banks[2].id))
    db.delete(banks[0])
    db.flush()
    assert db.get(QuestionBankImport, (owner, request_id)) is None
    assert db.get(QuestionBankImport, (other, request_id)).bank_id == banks[2].id

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.models import QuestionBank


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


def test_conversation_cannot_move_to_another_account(db):
    conversation = db.execute(text("""
        SELECT v.id, v.course_id, other.id AS other_course
        FROM conversations v JOIN courses c ON c.id = v.course_id
        JOIN courses other ON other.user_id <> c.user_id
        LIMIT 1
    """)).one()
    with pytest.raises(IntegrityError, match="Cannot move a conversation"), db.begin_nested():
        db.execute(text("UPDATE conversations SET course_id=:cid WHERE id=:vid"),
                   {"cid": conversation.other_course, "vid": conversation.id})
    assert db.scalar(text("SELECT course_id FROM conversations WHERE id=:vid"),
                     {"vid": conversation.id}) == conversation.course_id

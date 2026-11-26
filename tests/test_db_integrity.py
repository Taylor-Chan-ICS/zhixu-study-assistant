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

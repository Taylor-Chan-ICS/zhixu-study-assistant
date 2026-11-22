"""Restore the question options constraint dropped by revision 008."""
from alembic import op
import sqlalchemy as sa

revision = '009'
down_revision = '008'
branch_labels = None
depends_on = None

OPTIONS_SHAPE = """
    (question_type IN ('single_choice', 'multiple_choice')
        AND options IS NOT NULL AND jsonb_typeof(options) = 'object')
    OR
    (question_type IN ('true_false', 'short_answer', 'extended_answer')
        AND (options IS NULL OR options = 'null'::jsonb))
"""


def upgrade():
    invalid = op.get_bind().scalar(sa.text(f'SELECT count(*) FROM questions WHERE ({OPTIONS_SHAPE}) IS FALSE'))
    if invalid:
        raise RuntimeError(
            f'题库中有 {invalid} 道题的选项格式不符合约束。请备份数据库，核对这些题目后重试升级。'
            '选择题需要 JSON 对象，判断题、简答题和大题不应有选项。'
        )
    op.create_check_constraint('ck_options_shape', 'questions', OPTIONS_SHAPE)


def downgrade():
    op.drop_constraint('ck_options_shape', 'questions', type_='check')

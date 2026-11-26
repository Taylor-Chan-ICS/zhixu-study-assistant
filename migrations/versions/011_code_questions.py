"""Allow code answers without changing existing questions or attempts."""
from alembic import op
import sqlalchemy as sa

revision = '011'
down_revision = '010'
branch_labels = None
depends_on = None


def replace_checks(include_code):
    suffix = ", 'code'" if include_code else ''
    for table in ('questions', 'assessment_questions'):
        choice = "'single_choice', 'multiple_choice'" if table == 'questions' else "'single_choice'"
        name = f'ck_{table}_question_type'
        op.drop_constraint(name, table, type_='check')
        op.create_check_constraint(name, table, f"question_type IN ({choice}, 'true_false', 'short_answer', 'extended_answer'{suffix})")
    op.drop_constraint('ck_options_shape', 'questions', type_='check')
    op.create_check_constraint('ck_options_shape', 'questions',
        "(question_type IN ('single_choice', 'multiple_choice') AND options IS NOT NULL AND jsonb_typeof(options) = 'object') OR "
        f"(question_type IN ('true_false', 'short_answer', 'extended_answer'{suffix}) AND (options IS NULL OR options = 'null'::jsonb))")


def upgrade():
    replace_checks(True)


def downgrade():
    for table in ('questions', 'assessment_questions'):
        if op.get_bind().scalar(sa.text(f"SELECT EXISTS (SELECT 1 FROM {table} WHERE question_type = 'code')")):
            raise RuntimeError('已有代码题，拒绝降级以免丢失题型和作答记录。')
    replace_checks(False)

"""Allow multiple-choice questions in generated assessments."""
from alembic import op
import sqlalchemy as sa

revision = '012'
down_revision = '011'
branch_labels = None
depends_on = None


def replace_constraint(types):
    name = 'ck_assessment_questions_question_type'
    op.drop_constraint(name, 'assessment_questions', type_='check')
    op.create_check_constraint(name, 'assessment_questions', f'question_type IN ({types})')


def upgrade():
    replace_constraint("'single_choice','multiple_choice','true_false','short_answer','extended_answer','code'")


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM assessment_questions WHERE question_type = 'multiple_choice')")):
        raise RuntimeError('已有系统多选题，无法降级。')
    replace_constraint("'single_choice','true_false','short_answer','extended_answer','code'")

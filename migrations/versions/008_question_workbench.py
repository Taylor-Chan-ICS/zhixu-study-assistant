"""Question types and persisted grading results."""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision = '008'
down_revision = '007'
branch_labels = None
depends_on = None

BASE = {
    'questions': "'single_choice','multiple_choice','true_false','short_answer'",
    'assessment_questions': "'single_choice','true_false','short_answer'",
}


def replace_checks(add_extended):
    for table, values in BASE.items():
        for check in sa.inspect(op.get_bind()).get_check_constraints(table):
            if 'question_type' in check['sqltext']:
                op.drop_constraint(check['name'], table, type_='check')
        if add_extended:
            values += ",'extended_answer'"
        op.create_check_constraint(f'ck_{table}_question_type', table, f'question_type IN ({values})')


def upgrade():
    replace_checks(True)
    for table in ('answer_attempts', 'assessment_attempts'):
        op.add_column(table, sa.Column('grading', postgresql.JSONB()))


def downgrade():
    for table in BASE:
        op.execute(f"UPDATE {table} SET question_type='short_answer' WHERE question_type='extended_answer'")
    replace_checks(False)
    for table in ('answer_attempts', 'assessment_attempts'):
        op.drop_column(table, 'grading')

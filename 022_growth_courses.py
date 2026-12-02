"""Keep growth records per course; retain unattributed legacy records."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '022_growth_courses'
down_revision = '021_textbook_outline_tasks'
branch_labels = None
depends_on = None

def upgrade():
    for table in ('growth_intervals', 'growth_todos'):
        op.add_column(table, sa.Column('course_id', sa.Integer(), nullable=True))
        op.create_foreign_key('fk_' + table + '_course', table, 'courses', ['course_id'], ['id'], ondelete='CASCADE')
        op.create_index('ix_' + table + '_course', table, ['user_id', 'course_id'])
    op.create_table('growth_course_plans',
        sa.Column('course_id', sa.Integer, sa.ForeignKey('courses.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.Integer, sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('day', sa.Date, primary_key=True),
        sa.Column('generated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('mode', sa.String(16), nullable=False),
        sa.Column('items', JSONB, nullable=False))

def downgrade():
    op.drop_table('growth_course_plans')
    for table in ('growth_todos', 'growth_intervals'):
        op.drop_index('ix_' + table + '_course', table_name=table)
        op.drop_constraint('fk_' + table + '_course', table, type_='foreignkey')
        op.drop_column(table, 'course_id')

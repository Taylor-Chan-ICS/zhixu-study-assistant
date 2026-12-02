"""Make existing and new growth todos account-wide."""
from alembic import op
import sqlalchemy as sa

revision = '023_growth_shared_todos'
down_revision = '022_growth_courses'
branch_labels = None
depends_on = None

def upgrade():
    op.drop_index('ix_growth_todos_course', table_name='growth_todos')
    op.drop_constraint('fk_growth_todos_course', 'growth_todos', type_='foreignkey')
    op.drop_column('growth_todos', 'course_id')

def downgrade():
    op.add_column('growth_todos', sa.Column('course_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_growth_todos_course', 'growth_todos', 'courses', ['course_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_growth_todos_course', 'growth_todos', ['user_id', 'course_id'])

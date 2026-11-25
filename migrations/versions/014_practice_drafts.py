"""Keep one unsubmitted answer per privately owned question."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '014'
down_revision = '012'
branch_labels = None
depends_on = None


def upgrade():
    for table in ('questions', 'assessment_questions'):
        op.add_column(table, sa.Column('practice_draft', JSONB))
        op.add_column(table, sa.Column('draft_file', sa.LargeBinary))


def downgrade():
    for table in ('questions', 'assessment_questions'):
        if op.get_bind().scalar(sa.text(f'SELECT EXISTS (SELECT 1 FROM {table} WHERE practice_draft IS NOT NULL)')):
            raise RuntimeError('存在暂存作答，无法降级。')
        op.drop_column(table, 'draft_file')
        op.drop_column(table, 'practice_draft')

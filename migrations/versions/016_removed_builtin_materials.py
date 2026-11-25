"""Remember which preinstalled materials a course owner deleted."""
from alembic import op
import sqlalchemy as sa

revision = '016'
down_revision = '015'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'removed_builtin_materials',
        sa.Column('course_id', sa.Integer, sa.ForeignKey('courses.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('source_id', sa.Text, primary_key=True),
        if_not_exists=True,
    )


def downgrade():
    op.drop_table('removed_builtin_materials')

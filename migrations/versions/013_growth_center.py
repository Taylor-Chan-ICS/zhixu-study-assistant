"""Keep account-level online intervals, calendar tasks and daily learning plans."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '013'
down_revision = '011'
branch_labels = None
depends_on = None


def owner():
    return sa.Column('user_id', sa.Integer, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)


def upgrade():
    op.create_table('growth_intervals', sa.Column('id', sa.Integer, primary_key=True), owner(),
                    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=False),
                    sa.CheckConstraint('ended_at > started_at', name='ck_growth_interval_order'))
    op.create_index('ix_growth_interval_end', 'growth_intervals', ['user_id', 'ended_at'])
    op.create_table('growth_todos', sa.Column('id', sa.Integer, primary_key=True), owner(),
                    sa.Column('day', sa.Date, nullable=False), sa.Column('title', sa.String(140), nullable=False),
                    sa.Column('done', sa.Boolean, nullable=False), sa.Column('request_id', sa.String(80), nullable=False),
                    sa.UniqueConstraint('user_id', 'request_id', name='uq_growth_todo_request'))
    op.create_index('ix_growth_todo_day', 'growth_todos', ['user_id', 'day'])
    op.create_table('growth_plans', owner(), sa.Column('day', sa.Date, nullable=False),
                    sa.Column('generated_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('mode', sa.String(16), nullable=False), sa.Column('items', JSONB, nullable=False),
                    sa.PrimaryKeyConstraint('user_id', 'day'))


def downgrade():
    for table in ('growth_plans', 'growth_todos', 'growth_intervals'):
        op.drop_table(table)

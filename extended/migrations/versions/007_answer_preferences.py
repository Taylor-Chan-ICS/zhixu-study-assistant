"""Extend account preferences without replacing existing users or learning data."""
from alembic import op
import sqlalchemy as sa


revision = '007'
down_revision = '006'
branch_labels = None
depends_on = None


def _drop_style_check():
    # Initial PostgreSQL DDL assigned the unnamed check its automatic name.
    # Inspect by expression as well, supporting an existing metadata-created DB.
    for check in sa.inspect(op.get_bind()).get_check_constraints('users'):
        if 'answer_style' in check.get('sqltext', ''):
            op.drop_constraint(check['name'], 'users', type_='check')


def upgrade():
    op.add_column('users', sa.Column('ai_model', sa.String(128), nullable=True))
    _drop_style_check()
    op.create_check_constraint('ck_users_answer_style', 'users',
                               "answer_style IN ('basic','concise','detailed','guided','review')")


def downgrade():
    _drop_style_check()
    op.execute("UPDATE users SET answer_style='basic' WHERE answer_style NOT IN ('basic','concise')")
    op.create_check_constraint('users_answer_style_check', 'users', "answer_style IN ('basic','concise')")
    op.drop_column('users', 'ai_model')

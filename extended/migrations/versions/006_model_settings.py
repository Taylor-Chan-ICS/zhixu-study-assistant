from alembic import op
import sqlalchemy as sa

revision = '006'
down_revision = '005'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('model_settings', sa.dialects.postgresql.JSONB(), nullable=True))


def downgrade():
    op.drop_column('users', 'model_settings')

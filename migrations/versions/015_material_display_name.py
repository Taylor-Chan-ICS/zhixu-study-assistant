"""Allow course materials to have a custom filename."""
from alembic import op

revision = '015'
down_revision = '011'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('ALTER TABLE materials ADD COLUMN IF NOT EXISTS display_name VARCHAR(255)')


def downgrade():
    op.drop_column('materials', 'display_name')

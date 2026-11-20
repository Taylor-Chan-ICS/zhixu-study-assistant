"""Make trigger lookups independent of a SQL import's session search_path."""
from alembic import op

revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None

def upgrade():
    op.execute('ALTER FUNCTION check_study_integrity() SET search_path TO public, pg_temp')

def downgrade():
    op.execute('ALTER FUNCTION check_study_integrity() RESET search_path')

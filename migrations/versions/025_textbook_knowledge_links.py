"""Track textbook-created knowledge points after changes to course materials."""

import sqlalchemy as sa
from alembic import op

revision = '025_textbook_knowledge_links'
down_revision = '024_merge_growth_textbook'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('knowledge_points', sa.Column('textbook_generated', sa.Boolean(),
                                               nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column('knowledge_points', 'textbook_generated')
